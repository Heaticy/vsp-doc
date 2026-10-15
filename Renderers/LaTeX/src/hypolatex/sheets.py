"""Presentation settings for mixed-content transaction documents."""
from pathlib import Path

from hypolatex.configuration import ConfigurationError, load_frontmatter, optional_scalar


def validate(source: Path, layout: str, theme: str) -> str:
    if layout != "sheet":
        return "portrait"
    meta = load_frontmatter(source)
    if theme != "plain":
        raise ConfigurationError("Sheets currently support theme: plain.")
    if meta.get("cover") is True or meta.get("title_layout") == "cover":
        raise ConfigurationError("Sheets use an inline title, not a separate cover.")
    orientation = optional_scalar(meta, "orientation") or "portrait"
    if orientation not in {"portrait", "landscape"}:
        raise ConfigurationError("orientation must be portrait or landscape.")
    return orientation
