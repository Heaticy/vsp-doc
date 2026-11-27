"""Validated settings and portable, content-addressed slide resource exports."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import tempfile

from hypodoc.configuration import ConfigurationError, load_frontmatter, optional_scalar

ROOT = Path(__file__).resolve().parent / "resources" / "slides"
THEME_ASSETS = {
    "school": ["FZU_Beamer.sty", "assets/logo-red.pdf", "assets/logo-white.pdf"],
    "academic": [],
    "lecture": [],
    "pitch": [],
    "simple": [],
    "nature": ["assets/nature-cover.jpg", "assets/nature-geometric.pdf"],
    "ink": ["assets/ink-hills.jpg", "assets/ink-branch.jpg"],
    "dark": [],
}
SHARED_FILES = ("fonts.tex", "semantics.tex", "hypodoc-pandoc.sty", "NOTICE.md")


@dataclass(frozen=True)
class SlideSettings:
    school_cover: str = "standard"
    font_preset: str = "preferred"


def settings(source: Path) -> SlideSettings:
    metadata = load_frontmatter(source)
    cover = optional_scalar(metadata, "school_cover") or "standard"
    fonts = optional_scalar(metadata, "font_preset") or "preferred"
    if cover not in {"standard", "diagonal"}:
        raise ConfigurationError("school_cover must be standard or diagonal.")
    if fonts not in {"preferred", "portable"}:
        raise ConfigurationError("font_preset must be preferred or portable.")
    return SlideSettings(cover, fonts)


def _external_files(directory: Path, patterns: tuple[str, ...] | None = None) -> dict[Path, bytes]:
    # The selected directory may be reached through a symlink; files inside
    # the snapshot must still be regular files so the export stays portable.
    directory = directory.resolve()
    if not directory.exists():
        raise ValueError(f"External theme directory does not exist: {directory}")
    if not directory.is_dir():
        raise ValueError(f"External theme path is not a directory: {directory}")
    if not any((directory / name).is_file() for name in ("theme.tex", "theme.json")):
        raise ValueError(f"External theme directory must contain theme.tex or theme.json: {directory}")
    files = {}

    def collect(folder: Path) -> None:
        for path in sorted(folder.iterdir()):
            if path.is_symlink():
                raise ValueError(f"Refusing external theme resource symlink: {path}")
            if path.is_dir():
                collect(path)
            elif path.is_file():
                files[Path("theme") / path.relative_to(directory)] = path.read_bytes()
            else:
                raise ValueError(f"External theme resource is not a regular file: {path}")

    if patterns is None:
        collect(directory)
        return files
    # Takeover bridges usually sit beside a whole theme repository that is
    # reached through TEXINPUTS; only the bridge and its declared files are copied.
    for pattern in ("theme.json", "theme.tex", *patterns):
        for path in sorted(directory.glob(pattern)):
            if path.is_symlink():
                raise ValueError(f"Refusing external theme resource symlink: {path}")
            if path.is_file():
                files[Path("theme") / path.relative_to(directory)] = path.read_bytes()
    return files


def export(parent: Path, theme: str | Path, files: tuple[str, ...] | None = None) -> Path:
    """Copy a read-only snapshot; never replace user changes or follow symlinks.

    ``files`` limits an external theme to theme.json, theme.tex and these glob
    patterns (theme.json takeover mode).
    """
    names = list(SHARED_FILES)
    if isinstance(theme, Path):
        payload = _external_files(theme, files)
    else:
        if theme not in THEME_ASSETS:
            raise ValueError(f"No packaged resources for {theme}")
        names.extend([f"{theme}.tex", *THEME_ASSETS[theme]])
        if theme == "nature":
            names.append("CC-BY-4.0.txt")
        payload = {}
    payload.update({Path(name): (ROOT / name).read_bytes() for name in names})
    digest = hashlib.sha256()
    for relative, data in sorted(payload.items()):
        digest.update(relative.as_posix().encode() + b"\0")
        digest.update(data)
    target = parent / ("hypodoc-resources-" + digest.hexdigest()[:16])
    if target.is_symlink():
        raise ValueError(f"Refusing resource directory symlink: {target}")
    if target.exists():
        if not target.is_dir():
            raise ValueError(f"Resource path is not a directory: {target}")
        entries = list(target.rglob("*"))
        for existing in entries:
            if existing.is_symlink():
                raise ValueError(f"Refusing modified resource path symlink: {existing}")
        actual = {p.relative_to(target) for p in entries if p.is_file()}
        if actual != set(payload):
            raise ValueError(f"Resource directory was modified: {target}")
        for relative, data in payload.items():
            existing = target / relative
            if not existing.is_file() or existing.read_bytes() != data:
                raise ValueError(f"Resource directory was modified; move it aside before retrying: {target}")
        return target
    with tempfile.TemporaryDirectory(prefix=".hypodoc-resources-", dir=parent) as staging:
        ready = Path(staging) / "payload"
        ready.mkdir()
        for relative, data in payload.items():
            destination = ready / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        try:
            ready.rename(target)
        except OSError:
            if target.exists():
                return export(parent, theme)
            raise
    return target
