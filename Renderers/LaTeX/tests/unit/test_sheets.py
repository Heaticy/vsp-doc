import pytest
from hypolatex import document_options, sheets, starter
from hypolatex.configuration import ConfigurationError


def test_sheet_profile_and_presentation_settings(tmp_path):
    source = starter.create(tmp_path / "sheet.md", "sheet")
    assert document_options.resolve_document_options(source).layout == "sheet"
    assert sheets.validate(source, "sheet", "plain") == "portrait"
    source.write_text(source.read_text().replace("orientation: portrait", "orientation: landscape"))
    assert sheets.validate(source, "sheet", "plain") == "landscape"
    source.write_text(source.read_text().replace("profile: article", "profile: book"))
    with pytest.raises(document_options.DocumentOptionsError, match="article"):
        document_options.resolve_document_options(source)


@pytest.mark.parametrize("setting", ["orientation: diagonal", "cover: true", "title_layout: cover"])
def test_sheet_rejects_invalid_presentation(tmp_path, setting):
    source = tmp_path / "bad.md"
    source.write_text(f"---\nprofile: article\nlayout: sheet\n{setting}\n---\n")
    with pytest.raises(ConfigurationError): sheets.validate(source, "sheet", "plain")


def test_handout_and_assignment_are_distinct_starters(tmp_path):
    generic = starter.create(tmp_path / "handout.md", "handout").read_text()
    assignment = starter.create(tmp_path / "assignment.md", "assignment").read_text()
    assert "layout: handout" in generic and "layout: handout" in assignment
    assert "提交方式" in assignment and "提交方式" not in generic
