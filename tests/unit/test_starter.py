import pytest
from hypodoc import starter


@pytest.mark.parametrize("template", starter.TEMPLATES)
def test_installed_templates_need_no_external_tools(tmp_path, monkeypatch, template):
    monkeypatch.setenv("PATH", "")
    target = starter.create(tmp_path / "new.md", template)
    assert "profile:" in target.read_text()


def test_existing_source_is_never_overwritten(tmp_path):
    path = tmp_path / "existing.md"
    path.write_text("my content")
    with pytest.raises(FileExistsError):
        starter.create(path)
    assert path.read_text() == "my content"


def test_theme_must_match_template_profile(tmp_path):
    with pytest.raises(ValueError, match="school"):
        starter.create(tmp_path / "no.md", "document", "school")
    with pytest.raises(ValueError, match="Choose a template"):
        starter.create(tmp_path / "no.md", "report")


def test_init_cli_defaults_and_build_help(runner, cli_app, tmp_path):
    target = tmp_path / "deck.md"
    result = runner.invoke(cli_app, ["init", str(target), "--template", "slides", "--theme", "school"])
    assert result.exit_code == 0, result.output
    assert "theme: school" in target.read_text()
    assert runner.invoke(cli_app, ["build", "--help"]).exit_code == 0
