"""Renderer-owned handout settings and packaged, opaque artwork."""
import hashlib
from pathlib import Path

from hypolatex.configuration import ConfigurationError, load_frontmatter

ROOT = Path(__file__).resolve().parent / "resources" / "documents"


def validate(source: Path, layout: str, theme: str) -> None:
    if theme == "ink-paper" and layout != "handout":
        raise ConfigurationError("theme: ink-paper requires layout: handout.")
    if layout != "handout":
        return
    if theme not in {"plain", "ink-paper"}:
        raise ConfigurationError("Handouts currently support theme: plain or ink-paper.")
    meta = load_frontmatter(source)
    if meta.get("title_layout") == "cover" or meta.get("cover") is True:
        raise ConfigurationError("Handouts use an inline title, not a separate cover.")


def export_background(parent: Path) -> str:
    """Portable TeX sidecar; never overwrite a user's file or follow a symlink."""
    data = (ROOT / "ink-paper.png").read_bytes()
    name = "hypodoc-ink-" + hashlib.sha256(data).hexdigest()[:16] + ".png"
    target = parent / name
    if target.is_symlink():
        raise ConfigurationError(f"Refusing artwork symlink: {target}")
    if target.exists():
        if not target.is_file() or target.read_bytes() != data:
            raise ConfigurationError(f"Packaged artwork was modified: {target}")
    else:
        with target.open("xb") as handle:
            handle.write(data)
    return name
