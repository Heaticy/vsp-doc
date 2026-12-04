import pytest
from hypodoc import slide_resources
from hypodoc.configuration import ConfigurationError


def test_invalid_slide_font_preset_is_rejected(tmp_path):
    source = tmp_path / "input.md"
    source.write_text("---\nfont_preset: wrong\n---\n")
    with pytest.raises(ConfigurationError):
        slide_resources.font_preset(source)


def test_resource_export_is_reused_but_never_overwrites_changes(tmp_path):
    directory = slide_resources.export(tmp_path, "tech")
    assert slide_resources.export(tmp_path, "tech") == directory
    (directory / "tech.tex").write_text("user changes")
    with pytest.raises(ValueError, match="modified"):
        slide_resources.export(tmp_path, "tech")
    assert (directory / "tech.tex").read_text() == "user changes"
