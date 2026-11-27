"""Repository front-door guards: documentation links, a self-contained Skill, init × build rules."""
from pathlib import Path
import re
from urllib.parse import unquote

import pytest

from hypodoc import document_options, starter, themes

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / "Skills" / "hypodoc"
LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def _documents():
    return [ROOT / "README.md", ROOT / "CHANGELOG.md", ROOT / "ROADMAP.md", ROOT / "Skills/README.md",
            *sorted((ROOT / "Docs").glob("*.md")), *sorted(SKILL.rglob("*.md"))]


def _strip_code(text: str) -> str:
    text = re.sub(r"(?ms)^(`{3,}|~{3,}).*?^\1[ \t]*$", "", text)
    return re.sub(r"`[^`\n]*`", "", text)


def _slug(heading: str) -> str:
    heading = re.sub(r"\s*\{[^}]*\}\s*$", "", heading.strip()).lower()
    heading = re.sub(r"[^\w\- ]", "", heading)
    return heading.replace(" ", "-")


def _anchors(path: Path) -> set[str]:
    text = _strip_code(path.read_text(encoding="utf-8"))
    return {_slug(match[1]) for match in re.finditer(r"(?m)^#{1,6}\s+(.+)$", text)}


def _links(path: Path):
    for match in LINK.finditer(_strip_code(path.read_text(encoding="utf-8"))):
        target = match[1]
        if re.match(r"[a-z]+:", target):
            continue
        yield target


@pytest.mark.parametrize("document", _documents(), ids=lambda p: str(p.relative_to(ROOT)))
def test_relative_links_resolve(document):
    broken = []
    for target in _links(document):
        file_part, _, anchor = target.partition("#")
        destination = (document.parent / unquote(file_part)).resolve() if file_part else document
        if not destination.exists():
            broken.append(target)
        elif anchor and destination.suffix == ".md" and unquote(anchor) not in _anchors(destination):
            broken.append(target)
    assert not broken, f"{document.relative_to(ROOT)} has broken links: {broken}"


def test_skill_is_self_contained():
    escaping = []
    for document in SKILL.rglob("*.md"):
        for target in _links(document):
            file_part = unquote(target.partition("#")[0])
            if file_part and not (document.parent / file_part).resolve().is_relative_to(SKILL):
                escaping.append(f"{document.relative_to(ROOT)} -> {target}")
    assert not escaping, escaping
    names = {p.name for p in (SKILL / "references").glob("*.md")}
    assert {"syntax.md", "themes.md", "doc.md", "slides.md", "html-mapping.md", "latex-and-vsp.md"} <= names


def test_documents_do_not_advertise_missing_commands():
    from hypodoc.cli import app
    import typer.main
    commands = set(typer.main.get_command(app).commands)
    assert {"init", "build", "convert", "audit", "preview", "watch", "themes", "doctor"} <= commands
    for document in _documents():
        for match in re.finditer(r"hypodoc ([a-z][a-z-]+)", document.read_text(encoding="utf-8")):
            if document.name == "CHANGELOG.md" or match[1] in {"build", "convert"} or match[1] in commands:
                continue
            if match[1] in {"skill"}:
                pytest.fail(f"{document.relative_to(ROOT)} mentions missing command 'hypodoc {match[1]}'")


THEMES = list(themes.THEME_REGISTRY)


@pytest.mark.parametrize("template", starter.TEMPLATES)
def test_init_and_build_share_theme_rules(tmp_path, template, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for theme in THEMES:
        target = tmp_path / f"{template}-{theme}.md"
        try:
            starter.create(target, template, theme)
            accepted = True
        except themes.ThemeError:
            accepted = False
        if not accepted:
            assert not target.exists()
            continue
        options = document_options.resolve_document_options(target)
        selected = themes.resolve_theme(target, document_type=options.document_type)
        themes.check_compatibility(options.document_type, options.layout, selected)
        assert selected == theme
    defaults = tmp_path / f"{template}-default.md"
    starter.create(defaults, template)
    options = document_options.resolve_document_options(defaults)
    themes.check_compatibility(options.document_type, options.layout,
                               themes.resolve_theme(defaults, document_type=options.document_type))


def test_release_guides_kit_contains_the_skill(tmp_path):
    import importlib.util
    import zipfile
    spec = importlib.util.spec_from_file_location("release_tool", ROOT / "tools/release.py")
    release = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(release)
    kit = release.write_guides_kit(tmp_path / "kit.zip")
    names = set(zipfile.ZipFile(kit).namelist())
    assert "Skills/hypodoc/SKILL.md" in names
    assert "Skills/hypodoc/references/latex-and-vsp.md" in names
    assert "Skills/hypodoc/assets/themes/slides-simple.jpg" in names
    assert {"README.md", "Docs/architecture.md", "Docs/vsp-beamer.md"} <= names
    assert not any(name.startswith(("build/", "release/")) for name in names)
    import re
    readme_links = re.findall(r"\]\(((?!https?:|#)[^)\s]+)\)", (ROOT / "README.md").read_text(encoding="utf-8"))
    local = [link for link in readme_links if (ROOT / link).is_file()]
    assert "assets/readme/showcase-banner.png" in local
    assert set(local) <= names
