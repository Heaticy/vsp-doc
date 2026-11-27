"""Theme preset resolution and (profile, layout, theme) compatibility rules."""

from __future__ import annotations

import json
from pathlib import Path

from hypodoc.configuration import ConfigurationError, load_frontmatter, optional_scalar


class ThemeError(ValueError):
    """Raised when a document or CLI option selects an unsupported theme."""


DEFAULT_THEME = "plain"
DEFAULT_SLIDES_THEME = "simple"
SLIDE_THEMES = ("school", "academic", "lecture", "pitch", "simple", "nature", "ink", "dark")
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
