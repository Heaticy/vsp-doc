"""Small contract checks for external components and browser widget mounting."""
import json
from pathlib import Path
import shutil

import pytest

from hypodoc import components, resource_files, web_slides


def div(name, blocks=(), **attributes):
    return {"t": "Div", "c": [["", [name], list(attributes.items())], list(blocks)]}


def paragraph(text):
    return {"t": "Para", "c": [{"t": "Str", "c": text}]}


def test_semantic_slots_escape_text_and_unwrap_web_for_pdf():
    config = {"components": {"card": {"latex": r"\Card{${title}}",
              "slots": [{"key": "title", "class": "title", "mode": "inline"}]}}}
    content = div("card", [div("title", [paragraph("A&B")])])
    document = {"blocks": [div("web", [content], widget="example"),
                           div("web-only", [paragraph("Browser only")])]}
    output = components.latex_document(document, config)
    text = json.dumps(output)
    assert r"\\Card{A\\&B}" in text
    assert "Browser only" not in text
    assert components.prepare_markdown("### Legacy\n\nUnchanged.\n", "simple") == "### Legacy\n\nUnchanged.\n"


def test_pdf_resources_ignore_web_only_images():
    image = {"t": "Image", "c": [["", [], []], [], ["missing-animation.png", ""]]}
    doc = {"blocks": [div("web-only", [{"t": "Para", "c": [image]}])]}
    assert list(resource_files._resource_references_from_ast(doc)) == []


def _widget_deck(tmp_path, web_manifest=None):
    theme = tmp_path / "theme"
    (theme / "web/widgets").mkdir(parents=True)
    (theme / "theme.tex").write_text("% minimal external theme")
    (theme / "web/theme.css").write_text("body { background: #123; }")
    (theme / "web/widgets/example.js").write_text("customElements.define('si-example',class extends HTMLElement{});")
    if web_manifest is not None:
        (theme / "web/theme.json").write_text(json.dumps(web_manifest))
    (tmp_path / "portrait.png").write_bytes(b"image placeholder")
    source = tmp_path / "slides.md"
    source.write_text('---\nprofile: beamer\ntheme: ./theme\n---\n\n### Example\n\n'
                      '::: {.web widget=example photo=portrait.png step=2}\nOriginal content.\n:::\n\n'
                      '::: {.pdf-only}\nPDF only.\n:::\n')
    output = tmp_path / "output"
    result = web_slides.build_html(source, output)
    return output, result.output_path.read_text()


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="Pandoc is required for the build contract")
def test_browser_widgets_load_external_modules_and_copy_attribute_files(tmp_path):
    output, html = _widget_deck(tmp_path)
    assert '<div class="hypo-widget" data-widget="example" data-photo="portrait.png" data-step="2">' in html
    assert '<div class="hypo-widget-fallback">' in html
    assert "<si-" not in html and "si-example" not in html
    assert "Original content." in html
    assert "PDF only." not in html
    assert '<script type="module" src="theme/widgets/example.js"></script>' in html
    assert '<link rel="stylesheet" href="theme/theme.css">' in html
    assert (output / "portrait.png").read_bytes() == b"image placeholder"
    assert (output / "vendor/reveal/reveal.js").is_file()


@pytest.mark.skipif(shutil.which("pandoc") is None, reason="Pandoc is required for the build contract")
def test_widget_tag_prefix_from_theme_manifest_emits_custom_elements(tmp_path):
    _, html = _widget_deck(tmp_path, {"widget_tag_prefix": "si-"})
    assert '<si-example photo="portrait.png" step="2" hidden></si-example>' in html
    assert '"widgetPrefix": "si-"' in html
