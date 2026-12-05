"""The tech theme renders as VSP-Beamer tutorial-tech does (requires TeX)."""
import json
import re
import subprocess
import xml.etree.ElementTree as ET

import pytest

from hypodoc.pdf_evidence import extract_text

DECK = """---
title: 等宽与列表
short_title: Tech
author: Tester
profile: beamer
theme: tech
{palette}section_dividers: false
---

# 章节

### 行内代码

- 中文后的代码：`中 x`、`ALU_sel[0]`、`a%b{{c}}#d`
- 符号：`A ≥ B`、`x·y`、`"q"`、`a...b -> c`，正文 ≥ ✓ ✗ ⊕ → α
- **加粗** 与 `code` 混排

```text
make list   # 注释 ≥ ✓
```

::: note
提示卡片。
:::

### 嵌套列表

- 第一行
- 第二行
    - 子项
- 第三行

### 嵌套列表（原生）

```{{=latex}}
\\begin{{itemize}}
\\item 第一行
\\item 第二行
  \\begin{{itemize}}
  \\item 子项
  \\end{{itemize}}
\\item 第三行
\\end{{itemize}}
```

### 间隔点

- SI100B · EE 与 x·x xx，代码 `x·x` `xx`

### 代码块

```text
xxxxxxxxxx a,b_c[0].d
```

### 段尾

```{{=latex}}
\\begin{{minipage}}{{14.2em}}
\\raggedright
甲乙丙丁戊己庚辛壬癸甲乙丙丁戊己\\par
\\end{{minipage}}
```

### 原生公式

$$\\mathcal{{L}} = \\sum_{{i=1}}^{{N}} \\bigl\\lVert \\hat{{I}}_i - I_i \\bigr\\rVert_1 + \\lambda\\,\\mathcal{{L}}_{{\\mathrm{{SSIM}}}}$$
"""


def build(runner, cli_app, tmp_path, palette=None):
    source = tmp_path / f"deck-{palette or 'default'}.md"
    source.write_text(DECK.format(palette=f"palette: {palette}\n" if palette else ""), encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--strict", "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert not [d for d in report["diagnostics"] if d["code"] in {"LAYOUT_OVERFLOW", "MISSING_GLYPH"}], report
    return source.with_suffix(".pdf")


def page_words(pdf):
    tree = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox", str(pdf), "-"], text=True))
    pages = [n for n in tree.iter() if n.tag.endswith("}page")]
    return [[(w.text, (float(w.get("xMin")), float(w.get("yMax")))) for w in page.iter() if w.tag.endswith("}word")]
            for page in pages]


def page_boxes(pdf):
    tree = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox", str(pdf), "-"], text=True))
    pages = [n for n in tree.iter() if n.tag.endswith("}page")]
    return [[(w.text, float(w.get("xMax")) - float(w.get("xMin"))) for w in page.iter() if w.tag.endswith("}word")]
            for page in pages]


def background(pdf, page):
    """Mean grey level (0-255) of a page corner, read from pdftoppm's PGM."""
    pgm = subprocess.check_output(["pdftoppm", "-f", str(page), "-l", str(page), "-gray", "-scale-to", "64", str(pdf)])
    header = re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\s", pgm)
    width = int(header[1])
    pixels = pgm[header.end():]
    return sum(pixels[row * width + col] for row in range(20, 30) for col in range(2, 6)) / 40


def test_tech_uses_only_its_three_faces_and_keeps_code_spacing(runner, cli_app, tmp_path):
    pdf = build(runner, cli_app, tmp_path)
    fonts = subprocess.check_output(["pdffonts", str(pdf)], text=True).splitlines()[2:]
    names = {line.split()[0].split("+", 1)[-1].removesuffix("-Identity-H") for line in fonts}
    # Debian's Noto TTC exposes the SC face with the shared JP CFF name in PDFs.
    text_faces = re.compile(r"LMSans\d+-[A-Za-z]+|LMMono(?:Lt)?\d+-[A-Za-z]+|NotoSansCJK(?:sc|jp)-(Regular|Bold)")
    # Native Beamer math in the VSP-Beamer tutorial-tech template.
    math_faces = re.compile(r"(?:LMRoman|LMMathItalic|LMMathSymbols|LMMathExtension)\d+-Regular")
    assert all(text_faces.fullmatch(name) or math_faces.fullmatch(name) for name in names), names
    assert names & {"NotoSansCJKsc-Bold", "NotoSansCJKjp-Bold"}
    assert any(math_faces.fullmatch(name) for name in names), names
    text = re.sub(r"[ \t]+", " ", extract_text(pdf))
    # xeCJK used to drop the space after a Chinese character in inline code.
    assert "中 x" in text
    assert "ALU_sel[0]" in text and "a%b{c}#d" in text


def test_middle_dot_is_latin_modern_in_text_and_code(runner, cli_app, tmp_path):
    # "SI100B · EE", "01 · Overview": U+00B7 is Latin Modern's dot with its spaces kept, as in the
    # browser deck. xeCJK used to set it as the full-width katakana dot U+30FB and eat the space after.
    pdf = build(runner, cli_app, tmp_path)
    text = re.sub(r"[ \t]+", " ", extract_text(pdf))
    assert "・" not in text
    assert "SI100B · EE" in text
    widths = {}
    for word, width in (w for page in page_boxes(pdf) for w in page):
        widths.setdefault(word, []).append(width)
    # Code: Latin Modern Mono, one column per character (the body's "x·x" comes first).
    assert widths["x·x"][-1] == pytest.approx(1.5 * widths["xx"][-1], abs=0.05)
    # Code blocks: one advance per character whatever the character, as in VSP-Beamer.
    assert widths["a,b_c[0].d"][-1] == pytest.approx(widths["xxxxxxxxxx"][-1], abs=0.05)


def test_pandoc_nested_list_placed_like_tech_source(runner, cli_app, tmp_path):
    # Spacing: the item line before a nested list once sat 1 pt low; indent: it once lost the
    # list's indent and started at the text margin.
    pages = page_words(build(runner, cli_app, tmp_path))

    def positions(words):
        return [xy for word, xy in words if word in {"第一行", "第二行", "子项", "第三行"}]

    pandoc = next(positions(p) for p in pages if any(w == "嵌套列表" for w, _ in p))
    native = next(positions(p) for p in pages if any("原生" in w for w, _ in p))
    assert len(pandoc) == 4
    assert [c for xy in pandoc for c in xy] == pytest.approx([c for xy in native for c in xy], abs=0.05)
    (first, _), (second, _), _, (third, _) = pandoc
    assert first == pytest.approx(second, abs=0.05) and second == pytest.approx(third, abs=0.05)


def test_ragged_paragraph_avoids_a_two_character_last_line(runner, cli_app, tmp_path):
    pdf = build(runner, cli_app, tmp_path)
    tree = ET.fromstring(subprocess.check_output(["pdftotext", "-bbox-layout", str(pdf), "-"], text=True))
    page = next(p for p in tree.findall(".//{*}page") if any(w.text == "段尾" for w in p.findall(".//{*}word")))
    lines = ["".join(line.itertext()).strip() for line in page.findall(".//{*}line")]
    paragraph = [re.sub(r"\s+", "", line) for line in lines if re.fullmatch(r"[甲乙丙丁戊己庚辛壬癸\s]+", line)]
    assert len(paragraph) == 2
    assert "".join(paragraph) == "甲乙丙丁戊己庚辛壬癸甲乙丙丁戊己"
    assert len(paragraph[-1]) > 2


def test_palette_switches_the_canvas(runner, cli_app, tmp_path):
    dark = build(runner, cli_app, tmp_path)
    light = build(runner, cli_app, tmp_path, "light")
    assert background(dark, 2) < 40
    assert background(light, 2) > 200


def test_vendored_vsp_beamer_wins_over_an_installed_one(runner, cli_app, tmp_path, monkeypatch):
    # A VSP-Beamer of another version in the user's texmf tree must not be picked up.
    installed = tmp_path / "texmf" / "tex" / "latex" / "vsp-beamer"
    installed.mkdir(parents=True)
    (installed / "beamerthemeVSP.sty").write_text(
        "\\ProvidesPackage{beamerthemeVSP}\\PackageError{beamerthemeVSP}{installed copy loaded}{}\n",
        encoding="utf-8")
    monkeypatch.setenv("TEXMFHOME", str(tmp_path / "texmf"))
    build(runner, cli_app, tmp_path)
