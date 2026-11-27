#!/usr/bin/env python3
"""Prepare versioned local artifacts. Never commits, tags, pushes or publishes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = ROOT / "pyproject.toml"
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:rc\d+)?$")


def run(command):
    subprocess.run(list(map(str, command)), cwd=ROOT, check=True)


def version():
    return tomllib.loads(PYPROJECT.read_text())["project"]["version"]


def set_version(value):
    if not VERSION_RE.fullmatch(value):
        raise ValueError("Use X.Y.Z or X.Y.ZrcN")
    text = PYPROJECT.read_text()
    PYPROJECT.write_text(re.sub(r'(?m)^version = "[^"]+"', f'version = "{value}"', text, count=1))
    run(["uv", "lock"])
    print(f"Prepared {value}; inspect changes before committing.")


def source_state(allow_dirty=False):
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip())
    if dirty and not allow_dirty:
        raise ValueError("Working tree is not clean. Commit reviewed changes first, or use --allow-dirty for LOCAL previews only.")
    return sha, dirty


def notes(value):
    text = (ROOT / "CHANGELOG.md").read_text()
    match = re.search(r"(?ms)^## " + re.escape(value) + r"\b[^\n]*\n(.*?)(?=^## |\Z)", text)
    if not match:
        raise ValueError(f"CHANGELOG.md has no section for {value}")
    return match[1].strip() + "\n"


def write_guides_kit(kit):
    """Zip README, Docs and the self-contained Skills/hypodoc directory."""
    with zipfile.ZipFile(kit, "w", zipfile.ZIP_DEFLATED) as archive:
        paths = [ROOT / "README.md", ROOT / "LICENSE", ROOT / "CHANGELOG.md"]
        paths += [p for p in (ROOT / "assets" / "readme").glob("*") if p.is_file()]
        # Keep every local README link (images, ROADMAP, notices) working inside the zip.
        for link in re.findall(r"\]\(((?!https?:|#)[^)\s#]+)", (ROOT / "README.md").read_text(encoding="utf-8")):
            linked = (ROOT / link).resolve()
            if linked.is_file() and linked.is_relative_to(ROOT) and linked not in paths:
                paths.append(linked)
        paths += [p for p in (ROOT / "Docs").glob("*.md") if p.name != "security.md"]
        paths += [p for p in (ROOT / "Skills" / "hypodoc").rglob("*") if p.is_file()]
        if (ROOT / "Skills" / "README.md").is_file():
            paths.append(ROOT / "Skills" / "README.md")
        for path in sorted({Path(p).resolve() for p in paths}):
            archive.write(path, path.relative_to(ROOT))
    return kit


def build(output=None, allow_dirty=False):
    value = version()
    sha, dirty = source_state(allow_dirty)
    output = Path(output).resolve() if output else ROOT / "release" / ("v" + value)
    if output.exists() and any(output.iterdir()):
        raise ValueError(f"Use an empty output directory to avoid mixing artifacts: {output}")
    output.mkdir(parents=True, exist_ok=True)
    run(["uv", "build", "--out-dir", output])
    for name in (f"hypodoc-{value}-py3-none-any.whl", f"hypodoc-{value}.tar.gz"):
        if not (output / name).is_file():
            raise ValueError(f"Missing distribution: {name}")
    write_guides_kit(output / f"hypodoc-guides-skills-{value}.zip")
    (output / "RELEASE_NOTES.md").write_text(notes(value))
    files = []
    for path in sorted(output.iterdir()):
        if path.name in {"manifest.json", "CHECKSUMS.txt"} or not path.is_file():
            continue
        files.append({"name": path.name, "bytes": path.stat().st_size,
                      "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    manifest = {"version": value, "source_commit": sha, "dirty": dirty, "prerelease": "rc" in value,
                "github_run_id": os.environ.get("GITHUB_RUN_ID"), "files": files}
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    paths = [output / f["name"] for f in files] + [output / "manifest.json"]
    (output / "CHECKSUMS.txt").write_text("".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n" for p in paths))
    print(json.dumps({"output": str(output), "version": value, "dirty": dirty}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    version_parser = commands.add_parser("version")
    version_parser.add_argument("value", nargs="?")
    build_parser = commands.add_parser("build")
    build_parser.add_argument("--output")
    build_parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "version":
            set_version(args.value) if args.value else print(version())
        else:
            build(args.output, args.allow_dirty)
    except (ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, str(exc) + "\n")
