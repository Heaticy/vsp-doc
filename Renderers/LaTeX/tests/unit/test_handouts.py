import json
from pathlib import Path

import pytest
from hypolatex import document_options, handouts, starter
from hypolatex.configuration import ConfigurationError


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


def test_bundled_vocabulary_tracks_spec(repo_root):
    spec = json.loads((repo_root / "Spec/registry/features.json").read_text())
    expected = {}
    for feature in spec["features"]:
        if feature.get("syntax", {}).get("kind") != "pandoc_div":
            continue
        constraints = feature["constraints"]
        expected[feature["syntax"]["canonical_class"]] = {
            "attributes": feature["attributes"],
            "requires_id": any(c["kind"] == "required_identifier" for c in constraints),
            "empty": any(c.get("model") == "empty" for c in constraints),
        }
    actual = json.loads((handouts.ROOT / "directives.json").read_text())
    assert actual["spec_version"] == spec["spec_version"]
    assert actual["directives"] == expected


@pytest.mark.parametrize("template", ["handout", "notice", "assignment"])
def test_templates_are_semantic_markdown(tmp_path, template):
    path = starter.create(tmp_path / "doc.md", template)
    text = path.read_text()
    assert "layout: handout" in text
    assert "<span" not in text and "<div" not in text and "<!--" not in text
