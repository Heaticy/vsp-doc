import pytest
from hypodoc import document_options, handouts, starter
from hypodoc.configuration import ConfigurationError


def test_article_only_and_cover_guard(tmp_path):
    path = tmp_path / "doc.md"
    path.write_text("---\nprofile: book\nlayout: handout\n---\n")
    with pytest.raises(document_options.DocumentOptionsError, match="article"):
        document_options.resolve_document_options(path)
    path.write_text("---\nprofile: article\ncover: true\n---\n")
    with pytest.raises(ConfigurationError, match="cover"):
        handouts.validate(path, "handout", "plain")
    with pytest.raises(ConfigurationError, match="handout"):
        handouts.validate(path, "standard", "ink-paper")


def test_background_export_preserves_foreign_content(tmp_path):
    name = handouts.export_background(tmp_path)
    assert handouts.export_background(tmp_path) == name
    (tmp_path / name).write_bytes(b"user content")
    with pytest.raises(ConfigurationError, match="modified"):
        handouts.export_background(tmp_path)
    assert (tmp_path / name).read_bytes() == b"user content"


@pytest.mark.parametrize("template", ["handout", "notice", "assignment"])
def test_templates_are_semantic_markdown(tmp_path, template):
    path = starter.create(tmp_path / "doc.md", template)
    text = path.read_text()
    assert "layout: handout" in text
    assert "<span" not in text and "<div" not in text and "<!--" not in text
