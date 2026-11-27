"""Start a document without requiring a clone, Pandoc or a TeX installation."""
from importlib import resources
import os
from pathlib import Path

import yaml

from hypodoc import themes
from hypodoc.configuration import split_frontmatter

TEMPLATES = ("document", "notes", "article", "review", "cheatsheet",
             "notice", "assignment", "sheet", "slides")


def create(output: Path, template: str = "document", theme: str | None = None) -> Path:
    if template not in TEMPLATES:
        raise ValueError("Choose a template: " + ", ".join(TEMPLATES))
    text = resources.files("hypodoc").joinpath("resources", "starters", template + ".md").read_text(encoding="utf-8")
    metadata, body = split_frontmatter(text)
    target = output.expanduser()
    if theme is not None:
        profile = metadata["profile"]
        layout = metadata.get("layout", "standard")
        if themes.is_external_theme(theme):
            directory = themes.resolve_external_directory(theme, Path.cwd())
            themes.check_compatibility(profile, layout, directory)
            metadata["theme"] = Path(os.path.relpath(directory, target.resolve().parent)).as_posix()
            if not metadata["theme"].startswith((".", "/")):
                metadata["theme"] = "./" + metadata["theme"]
        else:
            themes.check_compatibility(profile, layout, theme.strip())
            metadata["theme"] = theme.strip()
    target.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects both existing files and symlinks.
    with target.open("x", encoding="utf-8") as handle:
        handle.write("---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False) + "---\n" + body)
    return target.resolve()
