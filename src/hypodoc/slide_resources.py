"""Validated settings and portable, content-addressed slide resource exports."""

from dataclasses import dataclass
import hashlib
from pathlib import Path
import tempfile

from hypodoc.configuration import ConfigurationError, load_frontmatter, optional_scalar
from hypodoc.themes import theme_base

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
    "tech": [f"tech/{name}" for name in (
        "beamerthemeVSP.sty", "beamerthemetutorial-tech.sty", "ShanghaiTech_Name.pdf", "ShanghaiTech_Name_White.pdf",
        *(f"tech-{palette}-{part}.pdf" for palette in ("dark", "light") for part in ("cover", "edge", "section")),
        "LICENSE.md")],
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
        if not isinstance(pattern, str) or not pattern or Path(pattern).is_absolute() or ".." in Path(pattern).parts:
            raise ValueError(f"External theme file pattern must stay inside the theme: {pattern!r}")
        for path in sorted(directory.glob(pattern)):
            relative = _contained_relative(directory, path)
            if path.is_file():
                files[Path("theme") / relative] = path.read_bytes()
    return files


def _safe_relative(relative: Path) -> Path:
    if relative.is_absolute() or not relative.parts or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError(f"Refusing unsafe resource path: {relative}")
    return relative


def _contained_relative(root: Path, path: Path) -> Path:
    """Relative path of ``path`` inside ``root`` without following symlinks out."""
    relative = _safe_relative(path.relative_to(root))
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Refusing external theme resource symlink: {current}")
    if not path.resolve().is_relative_to(root):
        raise ValueError(f"External theme resource escapes the theme directory: {path}")
    return relative


def export(parent: Path, theme: str | Path, files: tuple[str, ...] | None = None) -> Path:
    """Copy a read-only snapshot; never replace user changes or follow symlinks.

    ``files`` limits an external theme to theme.json, theme.tex and these glob
    patterns (theme.json takeover mode).
    """
    names = list(SHARED_FILES)
    if isinstance(theme, Path):
        payload = _external_files(theme, files)
        packaged = theme_base(theme)
    else:
        payload = {}
        packaged = theme
    if packaged is not None:
        if packaged not in THEME_ASSETS:
            raise ValueError(f"No packaged resources for {packaged}")
        names.extend([f"{packaged}.tex", *THEME_ASSETS[packaged]])
        if packaged == "nature":
            names.append("CC-BY-4.0.txt")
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
        root = ready.resolve()
        for relative, data in payload.items():
            destination = ready / _safe_relative(relative)
            if not destination.resolve().is_relative_to(root):
                raise ValueError(f"Refusing resource path outside the snapshot: {relative}")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
        try:
            ready.rename(target)
        except OSError:
            if target.exists():
                return export(parent, theme, files=files)
            raise
    return target
