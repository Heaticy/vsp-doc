"""Golden scenario matrix: the nine end-to-end jobs HypoDoc 2.0 promises.

1 notice + mobile HTML · 2 long book/notes · 3 review in two versions · 4 sheet with a
multi-page detail table · 5 cheatsheet · 6 standard Beamer · 7 vsp-beamer L1/L3 ·
8 L2 HTML with an external theme widget · 9 L3 document .tex with hypodoc-base.sty
"""
import json
from pathlib import Path
import shutil

import pytest

from hypodoc import pdf_evidence

pytestmark = pytest.mark.skipif(
    not all(shutil.which(tool) for tool in ("pandoc", "latexmk", "xelatex", "pdftoppm", "pdfinfo")),
    reason="Pandoc, TeX and Poppler are required")
VSP = Path("/tmp/hypodoc-study/vsp-beamer")


def _json(result):
    return json.loads(result.stdout.strip().splitlines()[-1])


def _init(runner, cli_app, path, template, *extra):
    result = runner.invoke(cli_app, ["init", str(path), "--template", template, *extra])
    assert result.exit_code == 0, result.output
    return path


def _build(runner, cli_app, source, *extra):
    result = runner.invoke(cli_app, ["build", str(source), "--json", *extra])
    assert result.exit_code == 0, result.output
    payload = _json(result)
    assert payload["ok"] is True
    return payload


def _pages(pdf):
    return int(pdf_evidence.read_pdf_info(pdf)["pages"])


def test_01_notice_pdf_and_mobile_html(runner, cli_app, tmp_path):
    source = _init(runner, cli_app, tmp_path / "notice.md", "notice")
    _build(runner, cli_app, source, "--strict")
    assert "活动信息" in pdf_evidence.extract_text(tmp_path / "notice.pdf")
    _build(runner, cli_app, source, "--format", "html")
    html = (tmp_path / "notice.html").read_text(encoding="utf-8")
    assert 'name="viewport"' in html and "@media (max-width: 480px)" in html
    assert "hypo-layout-handout" in html and "活动信息" in html


def test_02_long_notes_book(runner, cli_app, tmp_path):
    source = _init(runner, cli_app, tmp_path / "notes.md", "notes")
    _build(runner, cli_app, source, "--strict")
    pdf = tmp_path / "notes.pdf"
    assert _pages(pdf) >= 3
    assert "从连续问题到数值方法" in pdf_evidence.extract_text(pdf)


def test_03_review_student_and_answer_versions(runner, cli_app, tmp_path):
    source = _init(runner, cli_app, tmp_path / "review.md", "review")
    _build(runner, cli_app, source)
    _build(runner, cli_app, source, "--answer-mode", "review", "-o", str(tmp_path / "answers.pdf"))
    student = pdf_evidence.extract_text(tmp_path / "review.pdf")
    answers = pdf_evidence.extract_text(tmp_path / "answers.pdf")
    assert "x^3" in student.replace(" ", "") or "求函数" in student
    assert "3x" not in student.replace(" ", "") and "幂函数满足" not in student
    assert "幂函数满足" in answers
    _build(runner, cli_app, source, "--format", "html", "-o", str(tmp_path / "student.html"))
    _build(runner, cli_app, source, "--format", "html", "--answer-mode", "review", "-o", str(tmp_path / "teacher.html"))
    assert "幂函数满足" not in (tmp_path / "student.html").read_text(encoding="utf-8")
    assert "幂函数满足" in (tmp_path / "teacher.html").read_text(encoding="utf-8")


def test_04_sheet_with_multi_page_detail_table(runner, cli_app, tmp_path):
    rows = "\n".join(f"| 项目 {i:03d} | 说明文字 {i} | {i * 10} |" for i in range(1, 121))
    source = tmp_path / "sheet.md"
    source.write_text("---\ntitle: 明细\nprofile: article\nlayout: sheet\ntheme: plain\n---\n\n"
                      "本表用于测试跨页明细。\n\n| 项目 | 说明 | 金额 |\n| --- | --- | ---: |\n" + rows + "\n",
                      encoding="utf-8")
    _build(runner, cli_app, source, "--strict")
    pdf = tmp_path / "sheet.pdf"
    text = pdf_evidence.extract_text(pdf)
    assert _pages(pdf) >= 2 and "项目 001" in text and "项目 120" in text


def test_05_cheatsheet(runner, cli_app, tmp_path):
    source = _init(runner, cli_app, tmp_path / "cheat.md", "cheatsheet")
    _build(runner, cli_app, source, "--strict")
    assert "常用操作" in pdf_evidence.extract_text(tmp_path / "cheat.pdf")


def test_06_standard_beamer_pdf_and_audit(runner, cli_app, tmp_path):
    source = _init(runner, cli_app, tmp_path / "talk.md", "slides", "--theme", "simple")
    _build(runner, cli_app, source, "--strict")
    pdf = tmp_path / "talk.pdf"
    info = pdf_evidence.read_pdf_info(pdf)
    width, height = (float(x) for x in info["page_size"].split()[0:3:2])
    assert abs(width / height - 16 / 9) < 0.02
    result = runner.invoke(cli_app, ["audit", str(pdf), "--json"])
    assert result.exit_code == 0, result.output


@pytest.mark.skipif(not (VSP / "themes/beamerthemeVSP.sty").is_file(), reason="vsp-beamer checkout not available")
def test_07_vsp_beamer_l3_and_l1(runner, cli_app, tmp_path):
    l3 = tmp_path / "l3.pdf"
    _build(runner, cli_app, VSP / "templates/tutorial-red-shtu.tex", "--tex-root", str(VSP), "-o", str(l3))
    assert runner.invoke(cli_app, ["audit", str(l3)]).exit_code == 0
    bridge = tmp_path / "vsp"
    bridge.mkdir()
    (bridge / "theme.json").write_text(json.dumps({
        "document_class": "beamer", "texinputs": [str(VSP / "themes"), str(VSP / "shared-assets")],
        "preamble": ["\\usepackage[UTF8,fontset=none]{ctex}", "\\usetheme{tutorial-red-shtu}"],
        "title_command": "\\VSPtitleframe", "closing_command": "\\VSPendframe{#1}",
        "block_mapping": {"note": "vspquote"}}))
    source = tmp_path / "talk.md"
    source.write_text("---\ntitle: VSP Golden\nprofile: beamer\ntheme: ./vsp\nclosing: Bye\n---\n\n"
                      "### 页面\n\n::: note\n映射到 vspquote。\n:::\n", encoding="utf-8")
    _build(runner, cli_app, source)
    assert "Thank You" in pdf_evidence.extract_text(tmp_path / "talk.pdf")
    assert runner.invoke(cli_app, ["audit", str(tmp_path / "talk.pdf")]).exit_code == 0


def test_07b_takeover_mock_always_runs(runner, cli_app, tmp_path):
    bridge = tmp_path / "bridge"
    bridge.mkdir()
    (bridge / "theme.json").write_text(json.dumps({
        "document_class": "beamer", "manage_fonts": True,
        "preamble": "\\newenvironment{goldbox}[1]{\\par GOLDBOX #1\\par}{\\par}",
        "block_mapping": {"tip": "goldbox"}}))
    source = tmp_path / "deck.md"
    source.write_text("---\ntitle: Mock\nprofile: beamer\ntheme: ./bridge\n---\n\n### A\n\n"
                      "::: {.tip title=\"Hint\"}\nBody.\n:::\n", encoding="utf-8")
    _build(runner, cli_app, source, "--strict")
    assert "GOLDBOX Hint" in pdf_evidence.extract_text(tmp_path / "deck.pdf")


def test_08_l2_html_with_external_theme_widget(runner, cli_app, tmp_path):
    theme = tmp_path / "course"
    (theme / "web/widgets").mkdir(parents=True)
    (theme / "theme.tex").write_text("% course theme")
    (theme / "web/theme.json").write_text(json.dumps({"widget_tag_prefix": "si-", "scripts": ["nav.js"]}))
    (theme / "web/nav.js").write_text("window.nav = true;")
    (theme / "web/widgets/clock.js").write_text("customElements.define('si-clock', class extends HTMLElement {});")
    source = tmp_path / "deck.md"
    source.write_text("---\ntitle: 控件\nprofile: beamer\ntheme: ./course\n---\n\n# 章\n\n### 时钟\n\n"
                      "::: {.web widget=clock hour=3}\n静态时钟图。\n:::\n\n行内公式 $e^{i\\pi}+1=0$。\n",
                      encoding="utf-8")
    _build(runner, cli_app, source, "--format", "html")
    html = (tmp_path / "deck-web/index.html").read_text(encoding="utf-8")
    assert '<div class="hypo-widget" data-widget="clock" data-hour="3">' in html
    assert '<si-clock hour="3" hidden></si-clock>' in html and "静态时钟图" in html
    assert 'src="theme/nav.js"' in html and 'src="theme/widgets/clock.js"' in html
    assert '<span class="math inline">' in html and "level-bar" not in html
    _build(runner, cli_app, source, "--strict")


def test_09_l3_document_tex_with_hypodoc_base(runner, cli_app, tmp_path):
    source = tmp_path / "memo.tex"
    source.write_text("\\documentclass{article}\n\\usepackage{hypodoc-base}\n\\begin{document}\n"
                      "\\section{概述}\nGolden L3 中英文混排 $E=mc^2$。\n\\end{document}\n", encoding="utf-8")
    payload = _build(runner, cli_app, source, "--strict")
    assert not [d for d in payload["diagnostics"] if d["code"] == "MISSING_GLYPH"]
    assert "Golden L3" in pdf_evidence.extract_text(tmp_path / "memo.pdf")
    result = runner.invoke(cli_app, ["audit", str(tmp_path / "memo.pdf"), "--json"])
    assert result.exit_code == 0 and _json(result)["ok"] is True
