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
from pathlib import Path
import shutil

from hypodoc import components, convert, document_options, slides, themes
from hypodoc.build_diagnostics import BuildDiagnostic
from hypodoc.configuration import ConfigurationError, load_frontmatter
from hypodoc.html_render import HtmlRenderError, HtmlRenderer, RenderContext


class WebSlidesError(RuntimeError):
    pass


@dataclass(frozen=True)
class WebBuildResult:
    input_path: Path
    output_path: Path
    diagnostics: tuple[BuildDiagnostic, ...] = field(default=())


WEB_SETTINGS = ("widget_tag_prefix", "styles", "scripts", "exclude_globs", "logo", "logo_light", "palette")
ASPECT_SIZES = {"169": (1920, 1080), "43": (1440, 1080), "1610": (1920, 1200), "54": (1350, 1080),
                "149": (1680, 1080), "32": (1620, 1080)}


def web_settings(theme: str | Path, config: dict) -> dict:
    """Merge the theme's ``web`` settings: components.json then web/theme.json."""
    settings = dict(config.get("web", {}) or {})
    if isinstance(theme, Path):
        manifest = theme / "web" / "theme.json"
        if manifest.is_file():
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise WebSlidesError(f"Invalid {manifest}: {exc}") from exc
            settings.update(data.get("web", data) if isinstance(data, dict) else {})
    prefix = settings.get("widget_tag_prefix", "")
    if prefix and not str(prefix).replace("-", "").isalnum():
        raise WebSlidesError(f"Invalid widget_tag_prefix: {prefix!r}")
    return settings


def _copy_theme_web(theme: Path, destination: Path, exclude: list[str]) -> None:
    source = theme / "web"
    if not source.is_dir():
        return
    for path in sorted(source.rglob("*")):
        relative = path.relative_to(source).as_posix()
        if path.is_dir() or any(fnmatch.fnmatch(relative, pattern) for pattern in exclude):
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)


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
    lang = convert.document_language(source)

    directory.mkdir(parents=True, exist_ok=True)
    copy_runtime(directory, reveal=True)
    theme_dir = selected if isinstance(selected, Path) else None
    if theme_dir is not None:
        _copy_theme_web(theme_dir, directory / "theme", list(settings.get("exclude_globs", [])))

    context = RenderContext(source=source, target=directory, lang=lang, answer_mode=opts.answer_mode,
                            allow_placeholders=allow_placeholders, theme_dir=theme_dir, theme_config=config,
                            widget_prefix=str(settings.get("widget_tag_prefix", "") or ""))
    renderer = HtmlRenderer(context)
    try:
        document = components.pandoc_json(normalized)
    except components.ComponentError as exc:
        raise WebSlidesError(str(exc)) from exc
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
    if theme_dir is not None and not theme_styles and (directory / "theme/theme.css").is_file():
        theme_styles = ["theme.css"]
    for style in theme_styles:
        styles.append('<link rel="stylesheet" href="theme/' + escape(str(style), quote=True) + '">')
    scripts = []
    for script in settings.get("scripts", []):
        kind = ' type="module"' if str(script).endswith(".mjs") or settings.get("scripts_module", True) else ""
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
    return WebBuildResult(source, index, tuple(context.diagnostics))
