"""Theme preset resolution for HypoDoc documents."""

from __future__ import annotations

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


def valid_theme_ids(document_type: str | None = None) -> tuple[str, ...]:
    """Return supported theme IDs in registry order."""

    return tuple(
        theme_id
        for theme_id, profiles in THEME_REGISTRY.items()
        if document_type is None or document_type in profiles
    )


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


def is_external_theme(value: str) -> bool:
    """Distinguish a directory path from a registered theme ID."""
    return "/" in value or "\\" in value


def _resolve_selection(value: str, source: Path, document_type: str | None) -> str | Path:
    if not is_external_theme(value):
        return validate_theme_id(value, document_type)
    if document_type != "beamer":
        raise ThemeError("External theme directories require profile: beamer.")
    directory = Path(value.strip().replace("\\", "/"))
    if not directory.is_absolute():
        directory = source.parent / directory
    if any(part.is_symlink() for part in (directory, *directory.parents)):
        raise ThemeError(f"Refusing external theme directory symlink: {directory}")
    directory = directory.resolve()
    if not directory.exists():
        raise ThemeError(f"External theme directory does not exist: {directory}")
    if not directory.is_dir():
        raise ThemeError(f"External theme path is not a directory: {directory}")
    entry = directory / "theme.tex"
    if entry.is_symlink():
        raise ThemeError(f"Refusing external theme file symlink: {entry}")
    if not entry.is_file():
        raise ThemeError(f"External theme directory must contain theme.tex: {directory}")
    return directory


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
