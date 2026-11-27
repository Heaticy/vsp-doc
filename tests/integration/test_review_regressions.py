"""Toolchain-backed regressions for the rearch review findings."""
import json
import shutil

import pytest

TEX = shutil.which("latexmk") and shutil.which("xelatex")
needs_tex = pytest.mark.skipif(not (TEX and shutil.which("pandoc") and shutil.which("pdftotext")),
                               reason="latexmk, xelatex, pandoc and pdftotext are required")
needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="Pandoc is required")
OVERFLOW = "\\noindent\\hbox{\\vrule width 30cm height 1pt}\\par"


def _json(result):
    return json.loads(result.stdout.strip().splitlines()[-1])


@needs_tex
def test_keep_temp_in_target_dir_does_not_leak_unchecked_tex_pdf(runner, cli_app, tmp_path):
    source = tmp_path / "layout.tex"
    source.write_text("\\documentclass{article}\n\\begin{document}\nBody.\\par\n" + OVERFLOW + "\n\\end{document}\n")
    target = tmp_path / "layout.pdf"
    result = runner.invoke(cli_app, ["build", str(source), "-o", str(target), "--strict",
                                     "--keep-temp", str(tmp_path), "--json"])
    assert result.exit_code == 1, result.output
    assert "existing output was not replaced" in _json(result)["error"]
    assert not target.exists()
    assert not list(tmp_path.rglob("layout.pdf"))
    assert source.read_text().endswith("\\end{document}\n")
    assert (tmp_path / "layout.log").is_file()


@needs_tex
def test_keep_temp_strict_failure_keeps_previous_pdf_and_user_tex(runner, cli_app, tmp_path):
    source = tmp_path / "layout.md"
    source.write_text("---\ntitle: Layout\n---\n\nBody.\n\n```{=latex}\n" + OVERFLOW + "\n```\n", encoding="utf-8")
    target = tmp_path / "layout.pdf"
    target.write_bytes(b"PREVIOUS-PDF")
    (tmp_path / "document.tex").write_text("USER-TEX")
    (tmp_path / "document.pdf").write_bytes(b"USER-PDF")
    result = runner.invoke(cli_app, ["build", str(source), "-o", str(target), "--strict",
                                     "--keep-temp", str(tmp_path), "--json"])
    assert result.exit_code == 1, result.output
    assert target.read_bytes() == b"PREVIOUS-PDF"
    assert (tmp_path / "document.tex").read_text() == "USER-TEX"
    assert (tmp_path / "document.pdf").read_bytes() == b"USER-PDF"
    debug = [p for p in tmp_path.glob("layout-debug-*") if p.is_dir()]
    assert len(debug) == 1 and (debug[0] / "document.tex").is_file()
    assert not list(debug[0].rglob("*.pdf"))


NOTE = "::: {.note #n1}\nNOTEBODY\n:::\n\nSee [](#n1).\n"


@needs_tex
@pytest.mark.parametrize("frontmatter", ["profile: article\nlang: en", "profile: beamer\nlang: en\ntheme: simple"])
def test_note_reference_builds_in_pdf(runner, cli_app, tmp_path, frontmatter):
    source = tmp_path / "note.md"
    body = NOTE if "beamer" not in frontmatter else "### Frame\n\n" + NOTE
    source.write_text("---\ntitle: Notes\n" + frontmatter + "\n---\n\n" + body, encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--json"])
    assert result.exit_code == 0, result.output
    assert not [d for d in _json(result)["diagnostics"] if d["code"] == "UNDEFINED_REFERENCE"]
    from hypodoc import pdf_evidence
    text = " ".join(pdf_evidence.extract_text(tmp_path / "note.pdf").split())
    assert "NOTEBODY" in text and "See Note 1" in text


@needs_tex
def test_note_reference_builds_in_takeover_bridge(runner, cli_app, tmp_path):
    bridge = tmp_path / "bridge"
    bridge.mkdir()
    (bridge / "theme.json").write_text(json.dumps({"document_class": "beamer", "preamble": ""}))
    source = tmp_path / "deck.md"
    source.write_text("---\ntitle: Deck\nprofile: beamer\nlang: en\ntheme: ./bridge\n---\n\n### Frame\n\n" + NOTE,
                      encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--json"])
    assert result.exit_code == 0, result.output
    from hypodoc import pdf_evidence
    assert "Note 1" in " ".join(pdf_evidence.extract_text(tmp_path / "deck.pdf").split())


@needs_pandoc
def test_note_reference_resolves_in_document_html(runner, cli_app, tmp_path):
    source = tmp_path / "note.md"
    source.write_text("---\ntitle: Notes\nprofile: article\nlang: en\n---\n\n" + NOTE, encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json"])
    assert result.exit_code == 0, result.output
    assert not _json(result)["diagnostics"]
    assert '<a class="hypo-ref" href="#n1">Note 1</a>' in (tmp_path / "note.html").read_text(encoding="utf-8")


@needs_pandoc
def test_student_deck_after_teacher_deck_drops_answer_assets(runner, cli_app, tmp_path):
    (tmp_path / "secret-answer.png").write_bytes(b"\x89PNG\r\n\x1a\nANSWER")
    source = tmp_path / "deck.md"
    source.write_text("---\nprofile: beamer\nlang: en\n---\n\n### Q\n\nQuestion.\n\n"
                      "::: answer\n![](secret-answer.png)\n:::\n\n"
                      "::: {.answer .web-only}\nWEBSECRET\n:::\n", encoding="utf-8")
    out = tmp_path / "deck-out"
    out.mkdir()
    (out / "notes.txt").write_text("user file")
    teacher = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out),
                                      "--answer-mode", "teacher"])
    assert teacher.exit_code == 0, teacher.output
    assert any(p.name.endswith("secret-answer.png") for p in out.rglob("*"))
    student = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert student.exit_code == 0, student.output
    assert not any(p.name.endswith("secret-answer.png") for p in out.rglob("*"))
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "WEBSECRET" not in html and "secret-answer" not in html
    assert (out / "notes.txt").read_text() == "user file"
    assert (out / "vendor/reveal/reveal.js").is_file()
    assert not [p for p in out.iterdir() if p.name.startswith(".hypodoc-web-") and p.is_dir()]


@needs_pandoc
def test_offline_document_html_rejects_remote_images(runner, cli_app, tmp_path):
    source = tmp_path / "doc.md"
    source.write_text("---\nprofile: article\n---\n\n![remote](https://example.com/x.png)\n", encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json"])
    assert result.exit_code == 1
    assert "not a remote URL" in _json(result)["error"]
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json", "--allow-placeholders"])
    assert result.exit_code == 0, result.output
    assert [d["code"] for d in _json(result)["diagnostics"]] == ["MISSING_ASSET"]
    assert 'src="https://example.com' not in (tmp_path / "doc.html").read_text(encoding="utf-8")
