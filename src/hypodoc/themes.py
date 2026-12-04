"""Theme preset resolution and (profile, layout, theme) compatibility rules."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re

from hypodoc.configuration import ConfigurationError, load_frontmatter, optional_scalar


class ThemeError(ValueError):
    """Raised when a document or CLI option selects an unsupported theme."""


DEFAULT_THEME = "plain"
DEFAULT_SLIDES_THEME = "simple"
SLIDE_THEMES = ("school", "academic", "lecture", "pitch", "simple", "nature", "ink", "dark", "tech")
# Slide themes drawn in more than one palette; the first is the default.
# Frontmatter `palette` picks one for the PDF and the browser deck's first view.
THEME_PALETTES = {"tech": ("dark", "light")}
THEME_REGISTRY = {
    "plain": ("book", "article"),
    "classic-readable": ("book", "article"),
    "tech-minimal": ("book", "article"),
    "warm-handbook": ("book", "article"),
    "course-notes": ("book", "article"),
    "professional-doc": ("book", "article"),
    "ink-paper": ("article",),
    **{name: ("beamer",) for name in SLIDE_THEMES},
}
# Themes that only make sense with a particular layout.
THEME_LAYOUTS = {"ink-paper": ("handout",)}
# Layouts that only support a subset of document themes.
LAYOUT_THEMES = {"handout": ("plain", "ink-paper"), "sheet": ("plain",)}
EXTERNAL_THEME_ENTRIES = ("theme.tex", "theme.json")


def valid_theme_ids(document_type: str | None = None) -> tuple[str, ...]:
    """Return supported theme IDs in registry order."""

    return tuple(
        theme_id
        for theme_id, profiles in THEME_REGISTRY.items()
        if document_type is None or document_type in profiles
    )


def describe_theme(theme_id: str) -> str:
    """Human summary used by ``hypodoc themes``: profiles plus layout limits."""

    profiles = ", ".join(THEME_REGISTRY[theme_id])
    layouts = THEME_LAYOUTS.get(theme_id)
    return f"{profiles} (layout: {', '.join(layouts)})" if layouts else profiles


def validate_theme_id(theme_id: str, document_type: str | None = None) -> str:
    """Normalize and validate a public theme ID."""

    normalized = theme_id.strip()
    if normalized in THEME_REGISTRY and (
        document_type is None or document_type in THEME_REGISTRY[normalized]
    ):
        return normalized

    supported = ", ".join(valid_theme_ids(document_type))
    target = "" if document_type is None else f" for profile {document_type!r}"
    raise ThemeError(
        f"Unsupported theme{target}: {theme_id!r}. Use one of: {supported}."
    )


def check_compatibility(document_type: str, layout: str, theme: str | Path) -> None:
    """Single rule set shared by ``init``, ``convert`` and ``build``."""

    if isinstance(theme, Path):
        if document_type != "beamer":
            raise ThemeError("External theme directories require profile: beamer.")
        return
    validate_theme_id(theme, document_type)
    required = THEME_LAYOUTS.get(theme)
    if required and layout not in required:
        raise ThemeError(f"theme: {theme} requires layout: {' or '.join(required)}.")
    allowed = LAYOUT_THEMES.get(layout)
    if allowed and theme not in allowed:
        names = {"handout": "Handouts", "sheet": "Sheets"}
        raise ThemeError(
            f"{names[layout]} currently support theme: {' or '.join(allowed)}."
        )


def is_external_theme(value: str) -> bool:
    """Distinguish a directory path from a registered theme ID."""
    return "/" in value or "\\" in value


def resolve_external_directory(value: str, base: Path) -> Path:
    """Resolve a theme directory; symlinked ancestors are fine, the target must be a theme."""

    directory = Path(value.strip().replace("\\", "/")).expanduser()
    if not directory.is_absolute():
        directory = base / directory
    if directory.is_symlink() and not directory.exists():
        raise ThemeError(f"External theme directory is a dangling symlink: {directory}")
    directory = directory.resolve()
    if not directory.exists():
        raise ThemeError(f"External theme directory does not exist: {directory}")
    if not directory.is_dir():
        raise ThemeError(f"External theme path is not a directory: {directory}")
    if not any((directory / name).is_file() for name in EXTERNAL_THEME_ENTRIES):
        raise ThemeError(
            f"External theme directory must contain theme.tex or theme.json: {directory}"
        )
    return directory


def load_theme_manifest(directory: Path) -> dict:
    """Optional ``theme.json`` (takeover/bridge settings) of an external theme."""

    manifest = directory / "theme.json"
    if not manifest.is_file():
        return {}
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ThemeError(f"Invalid theme.json in {directory}: {exc}") from exc
    if not isinstance(data, dict):
        raise ThemeError(f"theme.json must be an object: {manifest}")
    return data


BLOCK_KINDS = ("note", "info", "objective", "tip", "warning", "task", "summary", "requirement",
               "deliverable", "checklist", "rubric", "question", "hint", "answer", "solution")
_TEX_NAME = re.compile(r"[A-Za-z][A-Za-z0-9@*-]*")


@dataclass(frozen=True)
class Takeover:
    """theme.json takeover: the external theme owns class, fonts and furniture."""

    directory: Path
    document_class: str
    class_options: str = ""
    manage_fonts: bool = False
    texinputs: tuple[Path, ...] = ()
    preamble: str = ""
    after_meta: str = ""
    title_command: str = ""
    section_command: str = ""
    subsection_command: str = ""
    closing_command: str = ""
    block_mapping: tuple[tuple[str, str], ...] = ()
    files: tuple[str, ...] = ()

    def bridge_commands(self) -> str:
        lines = []
        for name, value in (("HypoTitlePage", self.title_command), ("HypoSectionPage", self.section_command),
                            ("HypoSubsectionPage", self.subsection_command)):
            if value:
                lines.append(f"\\renewcommand{{\\{name}}}{{{value}}}")
        if self.closing_command:
            lines.append(f"\\renewcommand{{\\HypoClosingPage}}[1]{{{self.closing_command}}}")
        lines.extend(f"\\HypoMapBlock{{{kind}}}{{{environment}}}" for kind, environment in self.block_mapping)
        if (self.directory / "theme.tex").is_file():
            lines.append("\\input{\\HypoThemeDir/theme.tex}")
        return "\n".join(lines)


def _text(manifest: Path, data: dict, key: str) -> str:
    value = data.get(key, "")
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return "\n".join(value)
    if not isinstance(value, str):
        raise ThemeError(f"{manifest}: {key} must be a string or a list of strings.")
    return value


def takeover_settings(theme: str | Path) -> Takeover | None:
    """Validated takeover settings, or None for built-in and theme.tex themes."""

    if not isinstance(theme, Path):
        return None
    data = load_theme_manifest(theme)
    manifest = theme / "theme.json"
    if "document_class" not in data:
        if not (theme / "theme.tex").is_file():
            raise ThemeError(f"{manifest}: a theme without theme.tex must set document_class.")
        return None
    document_class = data["document_class"]
    if not isinstance(document_class, str) or not _TEX_NAME.fullmatch(document_class):
        raise ThemeError(f"{manifest}: document_class must be a LaTeX class name.")
    manage_fonts = data.get("manage_fonts", False)
    if not isinstance(manage_fonts, bool):
        raise ThemeError(f"{manifest}: manage_fonts must be true or false.")
    roots = []
    entries = data.get("texinputs", [])
    if isinstance(entries, str):
        entries = [entries]
    if not isinstance(entries, list) or not all(isinstance(item, str) for item in entries):
        raise ThemeError(f"{manifest}: texinputs must be a list of directories.")
    for entry in entries:
        path = Path(entry).expanduser()
        path = (path if path.is_absolute() else theme / path).resolve()
        if not path.is_dir():
            raise ThemeError(f"{manifest}: texinputs directory does not exist: {path}")
        roots.append(path)
    mapping = data.get("block_mapping", {})
    if not isinstance(mapping, dict):
        raise ThemeError(f"{manifest}: block_mapping must map block kinds to environments.")
    for kind, environment in mapping.items():
        if kind not in BLOCK_KINDS:
            raise ThemeError(f"{manifest}: unknown block kind in block_mapping: {kind!r}.")
        if not isinstance(environment, str) or not _TEX_NAME.fullmatch(environment):
            raise ThemeError(f"{manifest}: block_mapping[{kind!r}] must be an environment name.")
    files = data.get("files", [])
    if not isinstance(files, list) or not all(isinstance(item, str) for item in files):
        raise ThemeError(f"{manifest}: files must be a list of glob patterns.")
    class_options = data.get("class_options", "")
    if isinstance(class_options, list):
        class_options = ",".join(map(str, class_options))
    if not isinstance(class_options, str):
        raise ThemeError(f"{manifest}: class_options must be a string.")
    return Takeover(
        directory=theme, document_class=document_class, class_options=class_options,
        manage_fonts=manage_fonts, texinputs=tuple(roots),
        preamble=_text(manifest, data, "preamble"), after_meta=_text(manifest, data, "after_meta"),
        title_command=_text(manifest, data, "title_command"),
        section_command=_text(manifest, data, "section_command"),
        subsection_command=_text(manifest, data, "subsection_command"),
        closing_command=_text(manifest, data, "closing_command"),
        block_mapping=tuple(sorted(mapping.items())), files=tuple(files),
    )


def theme_base(theme: str | Path) -> str | None:
    """Built-in slide theme an external theme builds on (theme.json ``base``).

    The base is loaded first and the external theme.tex, components and web
    styles are layered on top of it; takeover themes own their whole document
    class and cannot have one.
    """

    if not isinstance(theme, Path):
        return None
    data = load_theme_manifest(theme)
    if "base" not in data:
        return None
    manifest = theme / "theme.json"
    if "document_class" in data:
        raise ThemeError(f"{manifest}: base and document_class cannot be combined.")
    base = data["base"]
    if base not in SLIDE_THEMES:
        raise ThemeError(f"{manifest}: base must be a built-in slide theme: {', '.join(SLIDE_THEMES)}.")
    return base


def resolve_palette(input_path: Path | str, theme: str | Path) -> str | None:
    """Frontmatter ``palette`` for a theme drawn in several palettes, else its default."""

    source = Path(input_path).expanduser().resolve()
    try:
        value = optional_scalar(load_frontmatter(source), "palette")
    except ConfigurationError as exc:
        raise ThemeError(str(exc)) from exc
    family = theme_base(theme) if isinstance(theme, Path) else theme
    palettes = THEME_PALETTES.get(family or "")
    if value is None:
        return palettes[0] if palettes else None
    if not palettes:
        raise ThemeError(
            f"palette: {value} needs a theme drawn in several palettes ({', '.join(THEME_PALETTES)}).")
    if value not in palettes:
        raise ThemeError(f"palette must be one of: {', '.join(palettes)}.")
    return value


def _resolve_selection(value: str, source: Path, document_type: str | None) -> str | Path:
    if not is_external_theme(value):
        return validate_theme_id(value, document_type)
    if document_type != "beamer":
        raise ThemeError("External theme directories require profile: beamer.")
    return resolve_external_directory(value, source.parent)


def resolve_theme(
    input_path: Path | str,
    override: str | None = None,
    document_type: str | None = None,
) -> str | Path:
    """Resolve a built-in ID or a source-relative external Beamer directory."""

    source = Path(input_path).expanduser().resolve()
    if override is not None:
        return _resolve_selection(override, source, document_type)
    try:
        theme_id = optional_scalar(load_frontmatter(source), "theme")
    except ConfigurationError as exc:
        raise ThemeError(str(exc)) from exc
    if theme_id is None:
        return DEFAULT_SLIDES_THEME if document_type == "beamer" else DEFAULT_THEME
    return _resolve_selection(theme_id, source, document_type)
