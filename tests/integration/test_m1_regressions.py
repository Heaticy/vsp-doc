"""M1 regressions checked against real PDFs."""
import re
import shutil
import struct
import subprocess
import zlib

import pytest

from hypodoc import build, convert
from hypodoc.pdf_evidence import extract_text


def png(path, width, height):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    raw = b"".join(b"\x00" + b"\x80\x80\x80" * width for _ in range(height))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return path


def text(pdf):
    return re.sub(r"\s+", "", extract_text(pdf))


def bbox_words(pdf):
    import xml.etree.ElementTree as ET
    tree = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox", str(pdf), "-"], text=True))
    return [(w.text or "", float(w.attrib["xMin"])) for w in tree.iter() if w.tag.endswith("}word")]


def test_slides_support_qa_choices_refs_and_columns(tmp_path):
    png(tmp_path / "a.png", 40, 30)
    source = tmp_path / "deck.md"
    source.write_text('''---
title: Deck
profile: beamer
theme: simple
answer_mode: review
---
# 章节

### 选择题

::: {.qa #q1 kind="single-choice"}
哪个正确？

- [ ] 错误选项
- [x] 正确选项
:::

### 分栏

::: {.cols}
::: {.col width="50%"}
LeftColumnMarker
:::
::: {.col}
::: {.figure #fig-a src="a.png" caption="示意"}
:::
:::
:::

如 [](#fig-a) 所示。

### 图库

::: {.grid columns="2"}
- CardOne
- CardTwo
:::
''', encoding="utf-8")
    result = build.build_pdf(source, tmp_path / "deck.pdf")
    rendered = text(result.output_path)
    for marker in ["正确选项", "参考选项：B", "LeftColumnMarker", "CardOne", "CardTwo", "如图"]:
        assert marker in rendered


def test_sheet_keeps_its_18mm_margin(tmp_path):
    source = tmp_path / "sheet.md"
    source.write_text("---\ntitle: 表\nprofile: article\nlayout: sheet\ntheme: plain\n---\n\nMarginMarker 正文。\n", encoding="utf-8")
    pdf = build.build_pdf(source, tmp_path / "sheet.pdf").output_path
    x = min(x for word, x in bbox_words(pdf) if word.startswith("MarginMarker"))
    assert x == pytest.approx(18 * 72 / 25.4, abs=3)


def test_handout_respects_figure_width_and_line_stretch(tmp_path):
    png(tmp_path / "wide.png", 400, 100)
    source = tmp_path / "doc.md"
    body = "---\ntitle: 通知\nprofile: article\nlayout: handout\ntheme: plain\nline_stretch: 1.5\n---\n\n"
    body += '::: {.figure src="wide.png" width="30%" caption="小图" density="x"}\n:::\n\n正文。\n'
    source.write_text(body, encoding="utf-8")
    tex = tmp_path / "doc.tex"
    result = convert.convert_markdown(source, tex)
    content = tex.read_text()
    assert r"\def\HypoUserLineStretch{1.5}" in content
    assert "0.3\\linewidth" in content
    assert any(d.code == "IGNORED_ATTRIBUTE" for d in result.diagnostics)
    build.build_pdf(source, tmp_path / "doc.pdf", strict=True)


def test_tall_figure_stays_on_the_page(tmp_path):
    png(tmp_path / "tall.png", 40, 800)
    source = tmp_path / "doc.md"
    source.write_text('---\ntitle: T\n---\n\n::: {.figure src="tall.png" width="100%" caption="TallFigure"}\n:::\n', encoding="utf-8")
    result = build.build_pdf(source, tmp_path / "doc.pdf", strict=True)
    assert "TallFigure" in text(result.output_path)
    assert not [d for d in result.diagnostics if d.code == "LAYOUT_OVERFLOW"]


def test_english_documents_use_english_labels_and_chinese_use_chinese(tmp_path):
    english = tmp_path / "en.md"
    english.write_text("---\ntitle: Doc\nlang: en\n---\n\n::: {.warning}\nBody\n:::\n\n::: {.tip}\nBody\n:::\n")
    rendered = text(build.build_pdf(english, tmp_path / "en.pdf").output_path)
    assert "Warning" in rendered and "Tip" in rendered and "警告" not in rendered
    chinese = tmp_path / "zh.md"
    chinese.write_text("---\ntitle: 文档\n---\n\n::: {.warning}\n正文\n:::\n\n::: {.summary}\n正文\n:::\n", encoding="utf-8")
    rendered = text(build.build_pdf(chinese, tmp_path / "zh.pdf").output_path)
    assert "警告" in rendered and "总结" in rendered and "Warning" not in rendered


def test_cover_label_comes_from_frontmatter(tmp_path):
    source = tmp_path / "book.md"
    source.write_text("---\ntitle: 笔记\nprofile: book\ntheme: course-notes\ncover_label: MyCoverLabel\n---\n\n# 章\n\n正文\n", encoding="utf-8")
    rendered = text(build.build_pdf(source, tmp_path / "book.pdf").output_path)
    assert "MyCoverLabel" in rendered and "COURSENOTES" not in rendered


def test_plain_tables_wrap_in_cheatsheet_and_article(tmp_path):
    row = "| 很长的说明文字需要自动折行而不是冲出页面边界 " * 1 + "| " + "LongCellText " * 12 + "|\n"
    table = "| A | B |\n|---|---|\n" + row
    for layout in ("standard", "cheatsheet"):
        source = tmp_path / f"{layout}.md"
        source.write_text(f"---\ntitle: T\nlayout: {layout}\ntheme: tech-minimal\n---\n\n# Section\n\n{table}", encoding="utf-8")
        result = build.build_pdf(source, tmp_path / f"{layout}.pdf", strict=True)
        assert "LongCellText" in extract_text(result.output_path)


def test_real_build_time_unless_epoch_is_set(tmp_path, monkeypatch):
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    source = tmp_path / "d.md"
    source.write_text("---\ntitle: T\n---\n\nBody\n")
    pdf = build.build_pdf(source, tmp_path / "d.pdf").output_path
    info = subprocess.check_output(["pdfinfo", str(pdf)], text=True)
    assert "2000" not in re.search(r"CreationDate:\s*(.*)", info)[1]
