"""L3 .tex builds, theme.json takeover bridges, vsp-beamer compatibility and PDF audit."""
import json
from pathlib import Path
import shutil

import pytest

TEX = shutil.which("latexmk") and shutil.which("xelatex")
POPPLER = shutil.which("pdftoppm") and shutil.which("pdfinfo")
pytestmark = pytest.mark.skipif(not (TEX and POPPLER and shutil.which("pandoc")),
                                reason="latexmk, xelatex, pandoc and Poppler are required")
VSP = Path("/tmp/hypodoc-study/vsp-beamer")
needs_vsp = pytest.mark.skipif(not (VSP / "themes/beamerthemeVSP.sty").is_file(),
                               reason="vsp-beamer checkout not available")


def _json(result):
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_tex_build_keeps_source_context_and_hypodoc_base(runner, cli_app, tmp_path):
    project = tmp_path / "paper"
    (project / "sections").mkdir(parents=True)
    (project / "figures").mkdir()
    (project / "sections/intro.tex").write_text("\\section{引言}\nSECTION-FROM-INPUT 中文正文。\n", encoding="utf-8")
    shutil.copy(Path(__file__).parents[2] / "src/hypodoc/resources/documents/ink-paper.png",
                project / "figures/paper.png")
    (project / "main.tex").write_text(
        "\\documentclass{article}\n\\usepackage{hypodoc-base}\n\\graphicspath{{figures/}}\n"
        "\\begin{document}\n\\input{sections/intro}\n"
        "\\includegraphics[width=3cm]{paper}\n\\end{document}\n", encoding="utf-8")
    out, keep = tmp_path / "out/main.pdf", tmp_path / "keep"
    result = runner.invoke(cli_app, ["build", str(project / "main.tex"), "-o", str(out),
                                     "--keep-temp", str(keep), "--json"])
    assert result.exit_code == 0, result.output
    assert _json(result)["ok"] is True and out.is_file()
    assert (keep / "main.log").is_file()
    assert not (project / "main.aux").exists() and not (project / "main.log").exists()
    from hypodoc import pdf_evidence
    assert "SECTION-FROM-INPUT" in pdf_evidence.extract_text(out)
    result = runner.invoke(cli_app, ["audit", str(out), "--json"])
    assert result.exit_code == 0, result.output
    assert _json(result)["ok"] is True


def test_tex_build_failure_and_html_rejection(runner, cli_app, tmp_path):
    broken = tmp_path / "broken.tex"
    broken.write_text("\\documentclass{article}\n\\begin{document}\n\\undefinedmacro\n\\end{document}\n")
    result = runner.invoke(cli_app, ["build", str(broken), "--json"])
    assert result.exit_code == 1 and _json(result)["ok"] is False
    assert "Undefined control sequence" in _json(result)["error"]
    result = runner.invoke(cli_app, ["build", str(broken), "--format", "html", "--json"])
    assert result.exit_code == 1 and "PDF only" in _json(result)["error"]


def test_audit_flags_text_outside_page_and_blank_pages(runner, cli_app, tmp_path):
    source = tmp_path / "bad.tex"
    source.write_text("\\documentclass{article}\n\\usepackage[paperwidth=10cm,paperheight=10cm,margin=1cm]{geometry}\n"
                      "\\pagestyle{empty}\n\\begin{document}\nInside.\\par\\noindent"
                      "\\makebox[0pt][l]{\\hspace{8cm}OUTSIDEWORD}\\newpage\\null\\end{document}\n")
    pdf = tmp_path / "bad.pdf"
    assert runner.invoke(cli_app, ["build", str(source), "-o", str(pdf)]).exit_code == 0
    render = tmp_path / "pages"
    result = runner.invoke(cli_app, ["audit", str(pdf), "--json", "--render-dir", str(render)])
    assert result.exit_code == 1
    report = _json(result)
    codes = {(issue["page"], issue["code"]) for issue in report["issues"]}
    assert len(list(render.glob("*.png"))) == 2
    if report["engine"] == "mutool":
        # Only the unclipped MuPDF trace sees text placed entirely off the page.
        assert (1, "TEXT_OUT_OF_PAGE") in codes and (2, "BLANK_PAGE") in codes
    else:
        assert report["engine"] == "poppler"
        assert report["checks"] == ["text-bounds", "blank-page"] and (2, "BLANK_PAGE") in codes
    from hypodoc import audit
    fallback = audit.audit_pdf(pdf, engine="poppler")
    assert fallback.engine == "poppler" and fallback.checks == ["text-bounds", "blank-page"]
    assert (2, "BLANK_PAGE") in {(i.page, i.code) for i in fallback.issues}


def test_poppler_fallback_flags_partly_visible_overflow(runner, cli_app, tmp_path):
    if shutil.which("pdftotext") is None:
        pytest.skip("pdftotext is required")
    source = tmp_path / "partial.tex"
    source.write_text("\\documentclass{article}\n\\usepackage[paperwidth=10cm,paperheight=10cm,margin=1cm]{geometry}\n"
                      "\\usepackage{graphicx}\n\\pagestyle{empty}\n\\begin{document}\nInside.\\par\\noindent"
                      "\\makebox[0pt][l]{\\hspace{8.4cm}\\scalebox{4}{W}}\\par\n\\newpage\\null\\end{document}\n")
    pdf = tmp_path / "partial.pdf"
    assert runner.invoke(cli_app, ["build", str(source), "-o", str(pdf)]).exit_code == 0
    from hypodoc import audit
    report = audit.audit_pdf(pdf, engine="poppler")
    assert report.engine == "poppler" and report.checks == ["text-bounds", "blank-page"]
    assert {(i.page, i.code) for i in report.issues} == {(1, "TEXT_OUT_OF_PAGE"), (2, "BLANK_PAGE")}


@pytest.mark.skipif(shutil.which("mutool") is None, reason="mutool is required for paint order")
def test_image_covers_text_respects_paint_order(runner, cli_app, tmp_path):
    shutil.copy(Path(__file__).parents[2] / "src/hypodoc/resources/documents/ink-paper.png", tmp_path / "img.png")
    source = tmp_path / "order.tex"
    image = "\\raisebox{-0.5cm}{\\includegraphics[width=6cm,height=2cm]{img}}"
    source.write_text(
        "\\documentclass{article}\n\\usepackage[paperwidth=10cm,paperheight=10cm,margin=1cm]{geometry}\n"
        "\\usepackage{graphicx}\n\\pagestyle{empty}\n\\begin{document}\n"
        "\\vspace*{2cm}\\noindent\\makebox[0pt][l]{" + image + "}UNDERWORDS here\\par\n\\newpage\n"
        "\\vspace*{2cm}\\noindent\\makebox[0pt][l]{UNDERWORDS here}" + image + "\\par\n\\end{document}\n")
    pdf = tmp_path / "order.pdf"
    assert runner.invoke(cli_app, ["build", str(source), "-o", str(pdf)]).exit_code == 0
    from hypodoc import audit
    report = audit.audit_pdf(pdf, engine="mutool")
    covers = [(i.page, i.code) for i in report.issues if i.code == "IMAGE_COVERS_TEXT"]
    assert covers == [(2, "IMAGE_COVERS_TEXT")]


def _mock_bridge(directory: Path) -> Path:
    bridge = directory / "bridge"
    (bridge / "assets").mkdir(parents=True)
    (directory / "shared").mkdir()
    (directory / "shared/beamerthememock.sty").write_text(
        "\\mode<presentation>\n\\newenvironment{mockwarn}[1]{\\par\\textbf{MOCKWARN #1}\\par}{\\par}\n"
        "\\newcommand{\\MockTitle}{\\begin{frame}[plain]MOCKTITLE \\inserttitle\\end{frame}}\n\\mode<all>\n")
    (bridge / "theme.json").write_text(json.dumps({
        "document_class": "beamer", "manage_fonts": True, "texinputs": ["../shared"],
        "preamble": "\\usetheme{mock}",
        "title_command": "\\MockTitle",
        "section_command": "\\begin{frame}[plain]MOCKSECTION \\insertsection\\end{frame}",
        "closing_command": "\\begin{frame}[plain]MOCKEND #1\\end{frame}",
        "block_mapping": {"warning": "mockwarn"}}))
    return bridge


def test_self_contained_takeover_bridge(runner, cli_app, tmp_path):
    _mock_bridge(tmp_path)
    source = tmp_path / "deck.md"
    source.write_text("---\ntitle: Bridge Deck\nprofile: beamer\ntheme: ./bridge\nclosing: Bye\n---\n\n"
                      "# Intro\n\n### Frame\n\n::: {.warning title=\"Careful\"}\nBody.\n:::\n\n"
                      "::: note\nPlain note.\n:::\n\n::: answer\nHIDDEN\n:::\n", encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--json"])
    assert result.exit_code == 0, result.output
    from hypodoc import pdf_evidence
    text = pdf_evidence.extract_text(tmp_path / "deck.pdf")
    for marker in ("MOCKTITLE Bridge Deck", "MOCKSECTION Intro", "MOCKWARN Careful", "Plain note.", "MOCKEND Bye"):
        assert marker in text
    assert "HIDDEN" not in text
    tex = tmp_path / "deck.tex"
    assert runner.invoke(cli_app, ["convert", str(source), "-o", str(tex)]).exit_code == 0
    generated = tex.read_text()
    assert "\\documentclass[aspectratio=169,t]{beamer}" in generated
    assert "\\usetheme{mock}" in generated and "%HYPODOC-BRIDGE" not in generated


@needs_vsp
def test_vsp_beamer_l3_direct_build_and_audit(runner, cli_app, tmp_path):
    pdf = tmp_path / "tutorial.pdf"
    result = runner.invoke(cli_app, ["build", str(VSP / "templates/tutorial-red-shtu.tex"),
                                     "--tex-root", str(VSP), "-o", str(pdf), "--json"])
    assert result.exit_code == 0, result.output
    assert not [d for d in _json(result)["diagnostics"] if d["code"] in {"LAYOUT_OVERFLOW", "MISSING_GLYPH"}]
    result = runner.invoke(cli_app, ["audit", str(pdf), "--json"])
    assert result.exit_code == 0, result.output
    assert _json(result)["pages"] > 10


@needs_vsp
def test_vsp_beamer_l1_bridge_from_markdown(runner, cli_app, tmp_path):
    bridge = tmp_path / "vsp"
    bridge.mkdir()
    (bridge / "theme.json").write_text(json.dumps({
        "document_class": "beamer", "class_options": "10pt",
        "texinputs": [str(VSP / "themes"), str(VSP / "shared-assets")],
        "preamble": ["\\usepackage[UTF8,fontset=none]{ctex}", "\\usetheme{tutorial-red-shtu}"],
        "title_command": "\\VSPtitleframe",
        "section_command": "\\begin{frame}[plain,noframenumbering]\\sectionpage\\end{frame}",
        "closing_command": "\\VSPendframe{#1}",
        "block_mapping": {"note": "vspquote", "warning": "vspquotered", "tip": "vspquotegreen"}}))
    source = tmp_path / "talk.md"
    source.write_text("---\ntitle: HypoDoc on VSP\nauthor: Tester\nprofile: beamer\ntheme: ./vsp\n"
                      "closing: Questions?\n---\n\n# 第一部分\n\n### 语义块\n\n"
                      "::: {.warning title=\"注意\"}\n警告映射为 vspquotered。\n:::\n\n- 列表\n", encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--json"])
    assert result.exit_code == 0, result.output
    from hypodoc import pdf_evidence
    text = pdf_evidence.extract_text(tmp_path / "talk.pdf")
    assert "Thank You" in text and "警告映射为" in text and "第一部分" in text
    result = runner.invoke(cli_app, ["audit", str(tmp_path / "talk.pdf"), "--json"])
    assert result.exit_code == 0, result.output
    assert not any(tmp_path.rglob("*.png")), "vsp-beamer artwork must not be copied into the project"
