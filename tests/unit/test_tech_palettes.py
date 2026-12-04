"""The tech theme's palettes and themes built on it, without Pandoc or TeX."""
import json

import pytest

from hypodoc import slide_resources, themes


def write_source(directory, frontmatter):
    source = directory / "deck.md"
    source.write_text("---\nprofile: beamer\n" + frontmatter + "---\n\n### A\nText\n", encoding="utf-8")
    return source


def make_shell(directory, manifest):
    directory.mkdir()
    (directory / "theme.json").write_text(json.dumps(manifest), encoding="utf-8")
    (directory / "theme.tex").write_text("% shell\n", encoding="utf-8")
    return directory


@pytest.mark.parametrize("frontmatter,expected", [
    ("theme: tech\n", "dark"),
    ("theme: tech\npalette: light\n", "light"),
    ("theme: tech\npalette: dark\n", "dark"),
])
def test_tech_palette_defaults_to_dark(tmp_path, frontmatter, expected):
    assert themes.resolve_palette(write_source(tmp_path, frontmatter), "tech") == expected


def test_unsupported_palette_is_rejected(tmp_path):
    with pytest.raises(themes.ThemeError, match="palette must be one of: dark, light"):
        themes.resolve_palette(write_source(tmp_path, "palette: sepia\n"), "tech")


def test_standalone_external_theme_does_not_inherit_palettes(tmp_path):
    shell = make_shell(tmp_path / "shell", {})
    assert themes.resolve_palette(write_source(tmp_path, ""), shell) is None
    with pytest.raises(themes.ThemeError, match="needs a theme drawn in several palettes"):
        themes.resolve_palette(write_source(tmp_path, "palette: light\n"), shell)


def test_shell_on_tech_inherits_its_palettes_and_resources(tmp_path):
    shell = make_shell(tmp_path / "shell", {"base": "tech"})
    assert themes.theme_base(shell) == "tech"
    assert themes.resolve_palette(write_source(tmp_path, "palette: light\n"), shell) == "light"
    exported = slide_resources.export(tmp_path, shell)
    assert (exported / "tech.tex").is_file()
    assert (exported / "tech/beamerthemetutorial-tech.sty").is_file()
    assert (exported / "tech/tech-light-cover.pdf").is_file()
    assert (exported / "theme/theme.tex").read_text(encoding="utf-8") == "% shell\n"


@pytest.mark.parametrize("manifest,message", [
    ({"base": "nonexistent"}, "base must be a built-in slide theme"),
    ({"base": "tech", "document_class": "beamer"}, "base and document_class cannot be combined"),
])
def test_invalid_base_is_rejected(tmp_path, manifest, message):
    shell = make_shell(tmp_path / "shell", manifest)
    with pytest.raises(themes.ThemeError, match=message):
        themes.theme_base(shell)


def test_bad_palette_fails_before_tool_lookup(tmp_path, monkeypatch, runner, cli_app):
    source = write_source(tmp_path, "theme: tech\npalette: sepia\n")
    monkeypatch.setenv("PATH", "")
    result = runner.invoke(cli_app, ["build", str(source)])
    assert result.exit_code == 1
    assert "palette must be one of" in result.output, result.output
    assert not source.with_suffix(".pdf").exists()
