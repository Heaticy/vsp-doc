import pytest
from hypodoc import document_options, sheets, starter
from hypodoc.configuration import ConfigurationError


def test_sheet_profile_and_presentation_settings(tmp_path):
    source = starter.create(tmp_path / "sheet.md", "sheet")
    assert document_options.resolve_document_options(source).layout == "sheet"
    assert sheets.validate(source, "sheet", "plain") == "portrait"
    source.write_text(source.read_text().replace("layout: sheet", "layout: sheet\norientation: landscape"))
    assert sheets.validate(source, "sheet", "plain") == "landscape"
    source.write_text(source.read_text().replace("profile: article", "profile: book"))
    with pytest.raises(document_options.DocumentOptionsError, match="article"):
        document_options.resolve_document_options(source)


@pytest.mark.parametrize("setting", ["orientation: diagonal", "cover: true", "title_layout: cover"])
def test_sheet_rejects_invalid_presentation(tmp_path, setting):
    source = tmp_path / "bad.md"
    source.write_text(f"---\nprofile: article\nlayout: sheet\n{setting}\n---\n")
    with pytest.raises(ConfigurationError): sheets.validate(source, "sheet", "plain")

