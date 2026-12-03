"""L2 pure HTML mapping for slides: offline Reveal.js decks.

The deck DOM is clean and generic: ``<section class="hypo-slide">`` frames,
``.hypo-widget`` hosts with ``data-*`` attributes and a small
``window.HypoDeck`` runtime. Course- or brand-specific behaviour belongs in an
external theme (``web/theme.json`` or the ``web`` section of
``components.json``): extra styles and scripts, logos and an optional custom
element prefix such as ``"si-"``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import fnmatch
from html import escape
from importlib import resources
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile

from hypodoc import components, convert, document_options, slides, themes
from hypodoc.build_diagnostics import BuildDiagnostic
from hypodoc.configuration import ConfigurationError, load_frontmatter
from hypodoc.html_render import HtmlRenderError, HtmlRenderer, RenderContext, safe_theme_path


class WebSlidesError(RuntimeError):
    pass


@dataclass(frozen=True)
class WebBuildResult:
    input_path: Path
    output_path: Path
    diagnostics: tuple[BuildDiagnostic, ...] = field(default=())


WEB_SETTINGS = ("widget_tag_prefix", "styles", "scripts", "exclude_globs", "logo", "logo_light", "palette",
                "incremental")
_STRING_SETTINGS = ("widget_tag_prefix", "logo", "logo_light", "palette")
_LIST_SETTINGS = ("styles", "scripts", "exclude_globs")
MANIFEST = ".hypodoc-web-manifests.json"
LEGACY_MANIFEST = ".hypodoc-web-manifest.json"
MANIFEST_VERSION = 2
_LEGACY_ASSET = re.compile(r"(?:[0-9a-f]{12}-.+|tikz-[0-9a-f]{16}\.svg)")
ASPECT_SIZES = {"169": (1920, 1080), "43": (1440, 1080), "1610": (1920, 1200), "54": (1350, 1080),
                "149": (1680, 1080), "32": (1620, 1080)}


def web_settings(theme: str | Path, config: dict) -> dict:
    """Merge the theme's ``web`` settings: components.json then web/theme.json."""
    base = config.get("web", {})
    if base is None:
        base = {}
    if not isinstance(base, dict):
        raise WebSlidesError("components.json field 'web' must be an object.")
    settings = dict(base)
    if isinstance(theme, Path):
        manifest = theme / "web" / "theme.json"
        if manifest.is_file():
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise WebSlidesError(f"Invalid {manifest}: {exc}") from exc
            if not isinstance(data, dict):
                raise WebSlidesError(f"Invalid {manifest}: expected a JSON object.")
            web = data.get("web", data)
            if not isinstance(web, dict):
                raise WebSlidesError(f"Invalid {manifest}: field 'web' must be an object.")
            settings.update(web)
    for key in _STRING_SETTINGS:
        if key in settings and not isinstance(settings[key], str):
            raise WebSlidesError(f"Theme web setting '{key}' must be a string, not {type(settings[key]).__name__}.")
    for key in _LIST_SETTINGS:
        if key in settings and (not isinstance(settings[key], (list, tuple))
                                or not all(isinstance(item, str) and item for item in settings[key])):
            raise WebSlidesError(f"Theme web setting '{key}' must be a list of non-empty strings.")
    for key in ("styles", "scripts"):
        for item in settings.get(key, ()):
            relative = Path(item)
            if relative.is_absolute() or ".." in relative.parts or "://" in item:
                raise WebSlidesError(f"Theme web setting '{key}' entry must be a path inside web/: {item}")
    if "scripts_module" in settings and not isinstance(settings["scripts_module"], bool):
        raise WebSlidesError("Theme web setting 'scripts_module' must be a boolean.")
    if "incremental" in settings and not isinstance(settings["incremental"], bool):
        raise WebSlidesError("Theme web setting 'incremental' must be a boolean.")
    if "levels" in settings and not isinstance(settings["levels"], (list, dict)):
        raise WebSlidesError("Theme web setting 'levels' must be a list or an object.")
    prefix = settings.get("widget_tag_prefix", "")
    if prefix and not prefix.replace("-", "").isalnum():
        raise WebSlidesError(f"Invalid widget_tag_prefix: {prefix!r}")
    return settings


def _incremental(metadata: dict, settings: dict) -> bool:
    """Whether ::: incremental lists step in as fragments: frontmatter ``web.incremental``, else the theme's."""
    web = metadata.get("web")
    if web is None:
        return settings.get("incremental", False)
    if not isinstance(web, dict):
        raise WebSlidesError("Frontmatter 'web' must be a mapping.")
    if "incremental" not in web:
        return settings.get("incremental", False)
    if not isinstance(web["incremental"], bool):
        raise WebSlidesError("Frontmatter 'web.incremental' must be true or false.")
    return web["incremental"]


def _copy_theme_web(theme: Path, destination: Path, exclude: list[str]) -> None:
    try:
        source = safe_theme_path(theme, "web")
    except HtmlRenderError as exc:
        raise WebSlidesError(str(exc)) from exc
    if not source.is_dir():
        return
    root = theme.resolve()
    for folder, directories, names in os.walk(source):
        folder_path = Path(folder)
        for name in sorted(directories):
            if (folder_path / name).is_symlink() and not (folder_path / name).resolve().is_relative_to(root):
                raise WebSlidesError(f"Theme web directory symlink points outside the theme: {folder_path / name}")
        for name in sorted(names):
            path = folder_path / name
            relative = path.relative_to(source).as_posix()
            if any(fnmatch.fnmatch(relative, pattern) for pattern in exclude):
                continue
            try:
                origin = safe_theme_path(theme, Path("web") / relative)
            except HtmlRenderError as exc:
                raise WebSlidesError(str(exc)) from exc
            if not origin.is_file():
                raise WebSlidesError(f"Theme web resource is not a regular file: {path}")
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origin, target)


def _entries(values) -> tuple[list[str], bool]:
    """Safe manifest entries and whether every listed value was a safe entry."""
    if not isinstance(values, list):
        return [], False
    clean = [entry for entry in values if isinstance(entry, str) and _safe_entry(entry)]
    return clean, len(clean) == len(values)


@dataclass(frozen=True)
class _ManifestState:
    pages: dict[str, list[str]]
    complete: bool


def _read_json(path: Path):
    if path.is_symlink() or not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _load_manifest_state(directory: Path) -> _ManifestState | None:
    """Managed files per entry page, or ``None`` when no manifest exists at all.

    ``.hypodoc-web-manifests.json`` (version 2) maps each entry page to the
    files its last build wrote and records whether the directory's history is
    fully tracked (``complete``): only manifests started in a clean directory
    prove that no older, untracked teacher-only file remains. Unversioned,
    malformed or legacy single-list ``.hypodoc-web-manifest.json`` manifests
    are still used for cleanup but are never complete; neither is a version 2
    manifest with unknown keys or any unsafe, non-string or missing page entry.
    """
    legacy = directory / LEGACY_MANIFEST
    legacy_present = legacy.exists() or legacy.is_symlink()
    current = directory / MANIFEST
    if current.exists() or current.is_symlink():
        data = _read_json(current)
        if not isinstance(data, dict):
            return _ManifestState({}, complete=False)
        if "version" in data:
            if (type(data.get("version")) is int and data["version"] == MANIFEST_VERSION
                    and isinstance(data.get("pages"), dict) and isinstance(data.get("complete"), bool)
                    and set(data) == {"version", "complete", "pages"}):
                pages, valid = _page_entries(data["pages"])
                return _ManifestState(pages, complete=data["complete"] and valid and not legacy_present)
            return _ManifestState({}, complete=False)
        pages, _ = _page_entries(data)
        return _ManifestState(pages, complete=False)
    if legacy_present:
        data = _read_json(legacy)
        if not isinstance(data, list):
            return _ManifestState({}, complete=False)
        entries, _ = _entries(data)
        pages = [entry for entry in entries if "/" not in entry and entry.lower().endswith((".html", ".htm"))]
        return _ManifestState({(pages[0] if len(pages) == 1 else "index.html"): entries}, complete=False)
    return None


def _page_entries(data: dict) -> tuple[dict[str, list[str]], bool]:
    """Safe entries per page and whether the whole ``pages`` mapping was well formed."""
    pages: dict[str, list[str]] = {}
    valid = bool(data)
    for name, values in data.items():
        if not isinstance(name, str) or not _safe_entry(name):
            valid = False
            continue
        entries, ok = _entries(values)
        if not ok or name not in entries:
            valid = False
        pages[name] = entries
    if not pages:
        valid = False
    return pages, valid


def _has_deck_traces(directory: Path, index_name: str) -> bool:
    """Whether ``directory`` already holds files that look like an earlier deck."""
    if not directory.is_dir():
        return False
    index = directory / index_name
    if index.exists() or index.is_symlink():
        return True
    if any(entry.suffix.lower() in {".html", ".htm"} and (entry.is_file() or entry.is_symlink())
           for entry in directory.iterdir()):
        return True
    for name in ("vendor", "theme", "assets"):
        folder = directory / name
        if folder.is_symlink() or (folder.is_dir()
                                   and any(path.is_file() or path.is_symlink() for path in folder.rglob("*"))):
            return True
    return False


def _legacy_assets(directory: Path) -> set[str]:
    """Decks built before any manifest existed: HypoDoc-named copied assets."""
    assets = directory / "assets"
    if not assets.is_dir() or assets.is_symlink():
        return set()
    return {"assets/" + path.name for path in assets.iterdir()
            if path.is_file() and not path.is_symlink() and _LEGACY_ASSET.fullmatch(path.name)}


def _safe_entry(entry: str) -> bool:
    relative = Path(entry)
    return (bool(entry) and not relative.is_absolute() and ".." not in relative.parts
            and entry not in {MANIFEST, LEGACY_MANIFEST})


def _has_untracked_pages(directory: Path, pages: dict[str, list[str]], index_name: str) -> bool:
    """Whether ``directory`` holds an entry page that ``pages`` does not account for."""
    if not directory.is_dir():
        return False
    index = directory / index_name
    if (index.exists() or index.is_symlink()) and index_name not in pages:
        return True
    tracked = set(pages) | {entry for entries in pages.values() for entry in entries}
    return any(entry.suffix.lower() in {".html", ".htm"} and (entry.is_file() or entry.is_symlink())
               and entry.name not in tracked for entry in directory.iterdir())


def _is_trusted_target(directory: Path, state: _ManifestState | None, index_name: str) -> bool:
    """Whether every earlier file in ``directory`` is provably attributed to a tracked build."""
    if state is None:
        return not _has_deck_traces(directory, index_name)
    return state.complete and not _has_untracked_pages(directory, state.pages, index_name)


def _check_student_target(directory: Path, index_name: str) -> None:
    """Refuse a student build over an earlier deck whose files cannot be attributed.

    Without a complete manifest, teacher-only files (answer assets, widget data
    such as ``solutions.json``) cannot be told apart from user files, so they
    would silently survive in the student deck.
    """
    state = _load_manifest_state(directory)
    if _is_trusted_target(directory, state, index_name):
        return
    if state is not None:
        raise WebSlidesError(
            f"Refusing to build the student deck into {directory}: its HypoDoc manifest is incomplete, malformed, "
            "or was created over an earlier un-manifested or legacy deck, so historical teacher-only files cannot "
            "be proven absent. Use an empty output directory or clear the old deck first.")
    raise WebSlidesError(
        f"Refusing to build the student deck into {directory}: it holds an earlier deck without a HypoDoc "
        "manifest, so teacher-only files cannot be identified and removed. Use an empty output directory "
        "or clear the old deck first.")


def _current_umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _replace_file(target: Path, write) -> None:
    """Atomically replace ``target`` while keeping normal publish permissions."""
    descriptor, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=target.parent)
    os.close(descriptor)
    try:
        write(temp_name)
        mode = stat.S_IMODE(target.stat().st_mode) if target.is_file() else 0o666 & ~_current_umask()
        os.chmod(temp_name, mode)
        os.replace(temp_name, target)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        raise


def _publish(staging: Path, directory: Path, index_name: str) -> None:
    """Replace the managed files of ``directory`` with the staged build.

    Files listed for ``index_name`` by its previous build but absent now (for
    example teacher-only answer images) are removed unless another entry page
    in the same directory still lists them; unmanaged user files stay. Every
    output path is checked before anything in ``directory`` is touched.
    """
    fresh = sorted(path.relative_to(staging).as_posix() for path in staging.rglob("*") if path.is_file())
    state = _load_manifest_state(directory)
    complete = _is_trusted_target(directory, state, index_name)
    if state is None:
        pages: dict[str, list[str]] = {}
        previous = _legacy_assets(directory)
    else:
        pages = dict(state.pages)
        previous = (set(pages.get(index_name, ())) if pages
                    else (_legacy_assets(directory) if not state.complete else set()))
    others = set().union(*(set(entries) for name, entries in pages.items() if name != index_name))
    stale_entries = (previous - set(fresh)) - others
    ordered = [entry for entry in fresh if entry != index_name] + ([index_name] if index_name in fresh else [])

    manifest_path = directory / MANIFEST
    if manifest_path.is_symlink() or (manifest_path.exists() and not manifest_path.is_file()):
        raise WebSlidesError(f"Refusing to replace non-file output path: {manifest_path}")
    for entry in ordered:
        current = directory
        rel_parts: list[str] = []
        for part in Path(entry).parts[:-1]:
            rel_parts.append(part)
            current = current / part
            rel = "/".join(rel_parts)
            if current.is_symlink() or (current.exists() and not current.is_dir() and rel not in stale_entries):
                raise WebSlidesError(f"Output path is not a plain directory: {current}")
        target = directory / entry
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise WebSlidesError(f"Refusing to replace non-file output path: {target}")

    root = directory.resolve()
    for entry in sorted(stale_entries):
        stale = directory / entry
        if stale.is_file() and not stale.is_symlink() and stale.resolve().is_relative_to(root):
            stale.unlink()
            parent = stale.parent
            while parent != directory and parent.is_dir() and not any(parent.iterdir()):
                parent.rmdir()
                parent = parent.parent
    for entry in ordered:
        target = directory / entry
        target.parent.mkdir(parents=True, exist_ok=True)
        _replace_file(target, lambda temp, origin=staging / entry: shutil.copyfile(origin, temp))
    pages[index_name] = fresh
    payload = json.dumps({"version": MANIFEST_VERSION, "complete": complete, "pages": dict(sorted(pages.items()))},
                         indent=1)
    _replace_file(manifest_path, lambda temp: Path(temp).write_text(payload, encoding="utf-8"))
    legacy_path = directory / LEGACY_MANIFEST
    if legacy_path.is_file() and not legacy_path.is_symlink():
        legacy_path.unlink()


def copy_runtime(directory: Path, *, reveal: bool) -> None:
    runtime = Path(str(resources.files("hypodoc").joinpath("resources/web")))
    vendor = directory / "vendor"
    vendor.mkdir(parents=True, exist_ok=True)
    shutil.copytree(runtime / "katex", vendor / "katex", dirs_exist_ok=True)
    for name in ("hypodoc-base.css", "slides.css", "hypodeck.js"):
        shutil.copy2(runtime / name, vendor / name)
    if reveal:
        shutil.copytree(runtime / "reveal", vendor / "reveal", dirs_exist_ok=True)


def build_html(
    input_path: Path | str,
    output_path: Path | str,
    theme: str | None = None,
    answer_mode: str | None = None,
    allow_placeholders: bool = False,
) -> WebBuildResult:
    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if target.suffix.lower() in {".html", ".htm"}:
        directory, index = target.parent, target
    else:
        directory, index = target, target / "index.html"
    if directory == source.parent:
        raise WebSlidesError("Choose a separate output directory for the browser deck.")
    try:
        opts = document_options.resolve_document_options(source, answer_mode=answer_mode)
    except document_options.DocumentOptionsError as exc:
        raise WebSlidesError(str(exc)) from exc
    if opts.document_type != "beamer":
        raise WebSlidesError("HTML slides require profile: beamer.")
    try:
        selected = themes.resolve_theme(source, override=theme, document_type="beamer")
        slide_options = slides.resolve_slide_options(source)
        normalized = str(slides.normalize_slides_markdown(source))
    except (themes.ThemeError, slides.SlidesError) as exc:
        raise WebSlidesError(str(exc)) from exc
    config = components.load_theme(selected)
    settings = web_settings(selected, config)
    metadata = load_frontmatter(source)
    settings["incremental"] = _incremental(metadata, settings)
    lang = convert.document_language(source)

    if opts.answer_mode == "student":
        _check_student_target(directory, index.name)
    directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".hypodoc-web-", dir=directory) as staging_name:
        staging = Path(staging_name)
        result = _render_deck(source, staging, staging / index.name, opts, selected, config, settings, metadata,
                              lang, normalized, slide_options, allow_placeholders)
        _publish(staging, directory, index.name)
    return WebBuildResult(source, index, result)


def _render_deck(source, directory, index, opts, selected, config, settings, metadata, lang, normalized,
                 slide_options, allow_placeholders) -> tuple[BuildDiagnostic, ...]:
    copy_runtime(directory, reveal=True)
    theme_dir = selected if isinstance(selected, Path) else None
    if theme_dir is not None:
        _copy_theme_web(theme_dir, directory / "theme", list(settings.get("exclude_globs", [])))

    context = RenderContext(source=source, target=directory, lang=lang, answer_mode=opts.answer_mode,
                            allow_placeholders=allow_placeholders, theme_dir=theme_dir, theme_config=config,
                            widget_prefix=str(settings.get("widget_tag_prefix", "") or ""),
                            incremental=settings["incremental"])
    renderer = HtmlRenderer(context)
    try:
        document = components.pandoc_json(normalized)
    except components.ComponentError as exc:
        raise WebSlidesError(str(exc)) from exc
    document["blocks"] = renderer.prune_hidden(document["blocks"])
    renderer.collect_targets(document["blocks"])

    frames, section, subsection = [], "", ""
    for node in document["blocks"]:
        if node["t"] == "Header" and node["c"][0] == 1:
            section, subsection = components.plain(node["c"][2]), ""
            frames.append({"divider": section, "level": 1})
            continue
        if node["t"] == "Header" and node["c"][0] == 2:
            subsection = components.plain(node["c"][2])
            frames.append({"divider": subsection, "level": 2})
            continue
        if node["t"] == "HorizontalRule":
            continue
        if node["t"] == "Header" and node["c"][0] == 3:
            frames.append({"title": node["c"][2], "section": section, "blocks": [], "attrs": node["c"][1]})
        elif frames and "blocks" in frames[-1]:
            frames[-1]["blocks"].append(node)

    title = escape(str(metadata.get("title", "Slides")))
    subtitle = escape(str(metadata.get("subtitle", "") or ""))
    try:
        logo = renderer.asset(str(settings.get("logo", "")), theme_asset=True) if settings.get("logo") else ""
        light_logo = renderer.asset(str(settings.get("logo_light", "")), theme_asset=True) if settings.get("logo_light") else ""
    except HtmlRenderError as exc:
        raise WebSlidesError(str(exc)) from exc
    logo_attrs = ""
    if logo or light_logo:
        logo_attrs = (' data-logo-dark="' + escape(logo or light_logo, quote=True) + '" data-logo-light="'
                      + escape(light_logo or logo, quote=True) + '"')
    logo_html = ('<img class="hypo-slide-logo" alt="" src="' + escape(light_logo or logo, quote=True) + '"' + logo_attrs + ">"
                 if (logo or light_logo) else "")

    sections = []
    content_frames = [frame for frame in frames if "blocks" in frame]
    total = len(content_frames)
    if slide_options.title_page:
        author = metadata.get("author", "")
        author = ", ".join(map(str, author)) if isinstance(author, list) else str(author or "")
        meta_line = " · ".join(escape(str(x)) for x in (metadata.get("institute"), metadata.get("date")) if x)
        sections.append('<section class="hypo-slide hypo-cover" data-kind="cover">' + logo_html + "<h1>" + title
                        + "</h1>" + ("<h2>" + subtitle + "</h2>" if subtitle else "")
                        + ("<p>" + escape(author) + "</p>" if author else "")
                        + ("<p><small>" + meta_line + "</small></p>" if meta_line else "") + "</section>")
    number = 0
    try:
        for frame in frames:
            if "divider" in frame:
                show = slide_options.section_dividers if frame["level"] == 1 else slide_options.subsection_dividers
                if show:
                    sections.append('<section class="hypo-slide hypo-divider" data-kind="section" data-level="'
                                    + str(frame["level"]) + '"><h2>' + escape(frame["divider"]) + "</h2></section>")
                continue
            number += 1
            content = renderer.blocks(frame["blocks"])
            identifier, classes, pairs = frame["attrs"]
            attributes = dict(pairs)
            attributes.pop("fragile", None)
            extra = "".join(
                " " + (escape(k, quote=True) if k.startswith("data-") else "data-" + escape(k, quote=True))
                + '="' + escape(v, quote=True) + '"' for k, v in attributes.items())
            class_names = " ".join(["hypo-slide", *[c for c in classes if c not in {"fragile", "unnumbered"}]])
            footer = escape(str(metadata.get("short_title", "") or metadata.get("title", "") or ""))
            sections.append(
                "<section" + (' id="' + escape(identifier, quote=True) + '"' if identifier else "")
                + ' class="' + escape(class_names, quote=True) + '" data-section="' + escape(frame["section"], quote=True)
                + f'" data-index="{number}" data-total="{total}"' + extra + ">"
                + '<header class="hypo-slide-header"><div class="hypo-slide-heading"><div class="hypo-eyebrow">'
                + escape(frame["section"]) + "</div><h2>" + renderer.inlines(frame["title"]) + "</h2></div>" + logo_html
                + '</header><div class="hypo-slide-body"><div class="hypo-slide-content">' + content
                + '</div></div><footer class="hypo-slide-footer"><span>' + footer + '</span><span class="hypo-page">'
                + f"{number} / {total}</span></footer></section>")
        closing = metadata.get("closing")
        if closing:
            sections.append('<section class="hypo-slide hypo-divider" data-kind="closing"><h2>' + escape(str(closing)) + "</h2></section>")
    except HtmlRenderError as exc:
        raise WebSlidesError(str(exc)) from exc

    styles = ['<link rel="stylesheet" href="vendor/reveal/reveal.css">',
              '<link rel="stylesheet" href="vendor/katex/katex.min.css">',
              '<link rel="stylesheet" href="vendor/hypodoc-base.css">',
              '<link rel="stylesheet" href="vendor/slides.css">']
    theme_styles = list(settings.get("styles", []))
    if theme_dir is not None:
        for entry in (*theme_styles, *settings.get("scripts", [])):
            try:
                safe_theme_path(theme_dir, Path("web") / entry)
            except HtmlRenderError as exc:
                raise WebSlidesError(str(exc)) from exc
    if theme_dir is not None and not theme_styles and (directory / "theme/theme.css").is_file():
        theme_styles = ["theme.css"]
    for style in theme_styles:
        styles.append('<link rel="stylesheet" href="theme/' + escape(str(style), quote=True) + '">')
    scripts = []
    for script in settings.get("scripts", []):
        kind = ' type="module"' if script.endswith(".mjs") or settings.get("scripts_module", True) else ""
        scripts.append(f'<script{kind} src="theme/{escape(str(script), quote=True)}"></script>')
    for widget in sorted(renderer.widgets):
        if (directory / "theme" / "widgets" / (widget + ".js")).is_file():
            scripts.append(f'<script type="module" src="theme/widgets/{escape(widget, quote=True)}.js"></script>')
    width, height = ASPECT_SIZES.get(opts.aspectratio or "169", (1920, 1080))
    deck_config = {"width": width, "height": height, "widgetPrefix": context.widget_prefix,
                   "palette": settings.get("palette", "light")}
    html_lang = "en" if lang == "en" else "zh-CN"
    document_html = (
        f'<!doctype html>\n<html lang="{html_lang}" data-theme="{escape(str(deck_config["palette"]), quote=True)}">'
        '<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title}</title>\n" + "\n".join(styles) + "</head>\n<body>\n"
        '<button class="hypo-palette-toggle" type="button" aria-label="Toggle light/dark" title="Toggle light/dark">◐</button>\n'
        '<div class="reveal"><div class="slides">\n' + "\n".join(sections) + "\n</div></div>\n"
        '<script src="vendor/reveal/reveal.js"></script>\n'
        '<script src="vendor/katex/katex.min.js"></script>\n'
        '<script src="vendor/katex/contrib/auto-render.min.js"></script>\n'
        "<script>window.HypoDeckConfig = " + json.dumps(deck_config) + ";</script>\n"
        '<script src="vendor/hypodeck.js"></script>\n' + "\n".join(scripts) + "\n</body></html>\n"
    )
    index.write_text(document_html, encoding="utf-8")
    return tuple(context.diagnostics)
