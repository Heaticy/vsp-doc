import re
import subprocess
import xml.etree.ElementTree as ET

import pytest
from hypodoc import build, convert, starter
from hypodoc.pdf_evidence import extract_text


FRONT = "---\ntitle: 事务文书\nprofile: article\nlayout: sheet\n---\n\n"


@pytest.mark.parametrize("orientation", ["portrait", "landscape"])
def test_native_sheet_build_and_orientation(tmp_path, orientation):
    source = starter.create(tmp_path / "doc.md", "sheet")
    source.write_text(source.read_text().replace("layout: sheet", f"layout: sheet\norientation: {orientation}"))
    result = build.build_pdf(source, tmp_path / "doc.pdf", strict=True)
    assert not result.diagnostics
    text = extract_text(result.output_path)
    assert "事务文书标题" in text and "[1]" in text
    info = subprocess.check_output(["pdfinfo", str(result.output_path)], text=True)
    size = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
    assert size
    width, height = map(float, size.groups())
    assert (width > height) == (orientation == "landscape")


def test_repeated_note_references_and_long_table(tmp_path):
    source = tmp_path / "doc.md"
    rows = "\n".join(f"| 2026-{i:02d} | 连续项目 [说明](#note-recurring) | 699.00 |" for i in range(1, 61))
    source.write_text(FRONT + "# 明细\n\n| 月份 | 项目 | 金额 |\n| --- | --- | ---: |\n" + rows + "\n\n# 说明\n\n::: {.note #note-recurring}\n唯一的共同说明，确认全部连续项目。\n:::\n")
    output = build.build_pdf(source, tmp_path / "doc.pdf", strict=True).output_path
    text = extract_text(output)
    assert text.count("唯一的共同说明") == 1
    assert text.count("[1]") == 61
    assert "2026-60" in text
    bbox = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox", str(output), "-"], text=True))
    pages = [n for n in bbox.iter() if n.tag.endswith("}page")]
    assert len(pages) > 1
    assert text.count("月份") > 1  # Continued table pages repeat their headings.
    for page in pages:
        for word in page.iter():
            if word.tag.endswith("}word"):
                assert 0 <= float(word.attrib["xMin"]) < float(page.attrib["width"])
                assert float(word.attrib["xMax"]) <= float(page.attrib["width"])


def test_missing_note_reference_preserves_existing_output(tmp_path):
    source = tmp_path / "bad.md"
    source.write_text(FRONT + "费用 [说明](#note-missing)\n")
    output = tmp_path / "doc.tex"
    output.write_text("original")
    with pytest.raises(convert.ConversionError, match="note reference"):
        convert.convert_markdown(source, output)
    assert output.read_text() == "original"


def test_identified_notes_remain_referenceable_in_regular_articles(tmp_path):
    source = tmp_path / "article.md"
    source.write_text('---\nprofile: article\n---\n\n::: {.note #note-context}\n共享说明内容。\n:::\n\n::: {.ref target="note-context"}\n:::\n')
    output = build.build_pdf(source, tmp_path / "article.pdf", strict=True).output_path
    text = extract_text(output)
    assert "共享说明内容" in text and "说明 1" in text


@pytest.mark.parametrize("layout", ["standard", "sheet"])
def test_controlled_tables_keep_caption_and_reference_in_both_layouts(tmp_path, layout):
    source = tmp_path / "table.md"
    source.write_text(f'---\nprofile: article\nlayout: {layout}\n---\n\n::: {{.table #tab:amounts caption="金额明细"}}\n| 项目 | 金额 |\n| --- | ---: |\n| 已登记项目 | 1,200.00 |\n:::\n\n::: {{.ref target="tab:amounts"}}\n:::\n')
    output = build.build_pdf(source, tmp_path / "table.pdf", strict=True).output_path
    text = extract_text(output)
    assert "金额明细" in text and "已登记项目" in text and "1,200.00" in text
    assert re.search(r"表\s*1", text)
