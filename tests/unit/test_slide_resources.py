import pytest
from hypodoc import slide_resources
from hypodoc.configuration import ConfigurationError


@pytest.mark.parametrize("field,value", [("school_cover", "wrong"), ("font_preset", "wrong")])
def test_invalid_slide_settings_rejected(tmp_path, field, value):
    source = tmp_path / "input.md"
    source.write_text(f"---\n{field}: {value}\n---\n")
    with pytest.raises(ConfigurationError):
        slide_resources.settings(source)


def test_resource_export_is_reused_but_never_overwrites_changes(tmp_path):
    directory = slide_resources.export(tmp_path, "school")
    assert slide_resources.export(tmp_path, "school") == directory
    (directory / "school.tex").write_text("user changes")
    with pytest.raises(ValueError, match="modified"):
        slide_resources.export(tmp_path, "school")
    assert (directory / "school.tex").read_text() == "user changes"


def test_every_slide_theme_has_packaged_resources():
    from hypodoc.themes import SLIDE_THEMES
    assert set(slide_resources.THEME_ASSETS) == set(SLIDE_THEMES)
    for theme, assets in slide_resources.THEME_ASSETS.items():
        assert (slide_resources.ROOT / f"{theme}.tex").is_file()
        assert all((slide_resources.ROOT / name).is_file() for name in assets)
