import subprocess
import xml.etree.ElementTree as ET

import pytest
from hypodoc import build, convert, starter
from hypodoc.pdf_evidence import extract_text


@pytest.mark.parametrize("template", ["notice", "assignment"])
def test_native_handout_build(tmp_path, template):
    source = starter.create(tmp_path / "doc.md", template)
    result = build.build_pdf(source, tmp_path / "doc.pdf", strict=True)
    assert not result.diagnostics
    text = extract_text(result.output_path)
    assert {"notice": "活动安排", "assignment": "提交要求"}[template] in text


@pytest.mark.parametrize("body,code", [
    ('<span class="important">bad</span>', "IGNORED_DIRECTIVE"), ('<div>bad</div>', "IGNORED_DIRECTIVE"),
    ('<!-- page -->', "IGNORED_DIRECTIVE"), ('<div class="info">bad</div>', "IGNORED_DIRECTIVE"),
    ('<b>bad</b>', "IGNORED_DIRECTIVE"), ('::: {.facts}\nkept\n:::', "IGNORED_DIRECTIVE"),
    ('::: {.screenshot .portrait}\nkept\n:::', "IGNORED_DIRECTIVE"),
    ('::: {.note color="red"}\nkept\n:::', "IGNORED_ATTRIBUTE"), ('::: {.figure}\n:::', "IGNORED_DIRECTIVE"),
])
def test_handout_degrades_gracefully_with_diagnostics(tmp_path, body, code):
    """Private HTML/blocks never crash a handout: dropped or unwrapped, and reported."""
    source = tmp_path / "doc.md"
    source.write_text("---\nprofile: article\nlayout: handout\n---\n\n" + body)
    target = tmp_path / "doc.tex"
    result = convert.convert_markdown(source, target)
    assert code in {d.code for d in result.diagnostics}
    tex = target.read_text()
    assert "<span" not in tex and "<div" not in tex
    if "kept" in body:
        assert "kept" in tex


def test_code_is_not_reinterpreted_as_layout(tmp_path):
    source = tmp_path / "doc.md"
    source.write_text('---\nprofile: article\nlayout: handout\n---\n\n```text\n<span>literal</span>\n<!-- page -->\n```\n')
    convert.convert_markdown(source, tmp_path / "doc.tex")


def test_bold_is_accented_without_new_inline_syntax(tmp_path):
    source = starter.create(tmp_path / "doc.md", "notice")
    source.write_text(source.read_text() + "\nNormalMarker **BoldMarker**\n")
    target = tmp_path / "doc.tex"
    convert.convert_markdown(source, target)
    assert r"\textbf{BoldMarker}" in target.read_text()
    assert r"\HypoUseHandoutLayout" in target.read_text()
    assert "NormalMarker" in extract_text(build.build_pdf(source, tmp_path / "doc.pdf", strict=True).output_path)


def test_long_handout_keeps_body_above_artwork(tmp_path):
    source = starter.create(tmp_path / "doc.md", "assignment")
    source.write_text(source.read_text() + "\n\n" + "\n\n".join(
        f"BodyMarker{i:02d} 正文必须留在山水图画上方，不能用裁切背景或白色遮罩来掩盖碰撞。" * 3
        for i in range(35)
    ))
    output = build.build_pdf(source, tmp_path / "doc.pdf", strict=True).output_path
    bbox = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox", str(output), "-"], text=True))
    pages = [n for n in bbox.iter() if n.tag.endswith("}page")]
    assert len(pages) > 1
    markers = 0
    for page in pages:
        height = float(page.attrib["height"])
        for word in page.iter():
            if word.tag.endswith("}word") and (word.text or "").startswith("BodyMarker"):
                markers += 1
                assert float(word.attrib["yMax"]) < height * 0.80 - 8
    assert markers >= 35
