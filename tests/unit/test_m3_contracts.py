"""M3 contracts: strict diagnostics thresholds, theme.json takeover validation, audit geometry."""
import json

import pytest

from hypodoc import audit, slide_resources, themes
from hypodoc.build_diagnostics import blocking, collect


def test_small_hbox_overflow_is_a_warning_not_a_strict_failure():
    log = ("Overfull \\hbox (1.2pt too wide) in paragraph at lines 3--4\n"
           "Overfull \\hbox (12.5pt too wide) in paragraph at lines 7--8\n"
           "Overfull \\vbox (0.5pt too high) detected at line 9\n")
    tex = "\\section{Intro}\nA\nB\nC\n\\section{Body}\nD\nE\nF\nG\n"
    report = collect(log, tex)
    assert [d.code for d in report] == ["LAYOUT_OVERFLOW_MINOR", "LAYOUT_OVERFLOW", "LAYOUT_OVERFLOW"]
    assert report[0].frame_title == "Intro" and report[1].frame_title == "Body"
    assert [d.code for d in blocking(report)] == ["LAYOUT_OVERFLOW", "LAYOUT_OVERFLOW"]


def test_references_floats_glyphs_and_pages_are_reported():
    log = ("[1] [2]\n"
           "LaTeX Warning: Reference `fig:x' on page 3 undefined on input line 4.\n"
           "LaTeX Warning: Float too large for page by 12.0pt on input line 6.\n"
           "Missing character: There is no 字 in font lmroman10-regular!\n"
           "HYPODOC-FONT-FALLBACK: Noto Serif CJK SC -> FandolSong\n")
    tex = "\\begin{frame}{Results}\nx\ny\nz\nw\nv\n"
    report = collect(log, tex)
    codes = [d.code for d in report]
    assert codes == ["UNDEFINED_REFERENCE", "FLOAT_TOO_LARGE", "MISSING_GLYPH", "FONT_FALLBACK"]
    assert report[0].message == "Reference 'fig:x' is undefined." and report[0].frame_title == "Results"
    assert report[0].page == 3
    assert {d.code for d in blocking(report)} == {"FLOAT_TOO_LARGE", "MISSING_GLYPH"}


def _manifest(tmp_path, data, theme_tex=False):
    directory = tmp_path / "bridge"
    directory.mkdir()
    (directory / "theme.json").write_text(json.dumps(data))
    if theme_tex:
        (directory / "theme.tex").write_text("% extra")
    return directory


def test_takeover_settings_are_validated(tmp_path):
    (tmp_path / "shared").mkdir()
    directory = _manifest(tmp_path, {
        "document_class": "beamer", "manage_fonts": True, "texinputs": ["../shared"],
        "preamble": ["\\usetheme{x}", "\\usepackage{y}"], "title_command": "\\MyTitle",
        "closing_command": "\\MyEnd{#1}", "block_mapping": {"warning": "warnbox"}}, theme_tex=True)
    settings = themes.takeover_settings(directory)
    assert settings.texinputs == ((tmp_path / "shared").resolve(),)
    assert settings.preamble == "\\usetheme{x}\n\\usepackage{y}"
    commands = settings.bridge_commands()
    assert "\\renewcommand{\\HypoTitlePage}{\\MyTitle}" in commands
    assert "\\renewcommand{\\HypoClosingPage}[1]{\\MyEnd{#1}}" in commands
    assert "\\HypoMapBlock{warning}{warnbox}" in commands
    assert commands.endswith("\\input{\\HypoThemeDir/theme.tex}")
    assert themes.takeover_settings("simple") is None


@pytest.mark.parametrize("data, message", [
    ({"document_class": "bea mer"}, "document_class"),
    ({"document_class": "beamer", "block_mapping": {"nonsense": "x"}}, "unknown block kind"),
    ({"document_class": "beamer", "block_mapping": {"note": "a}b"}}, "environment name"),
    ({"document_class": "beamer", "texinputs": ["missing-dir"]}, "texinputs"),
    ({"document_class": "beamer", "manage_fonts": "yes"}, "manage_fonts"),
    ({"web": {}}, "document_class"),
])
def test_invalid_takeover_manifests_fail_closed(tmp_path, data, message):
    with pytest.raises(themes.ThemeError, match=message):
        themes.takeover_settings(_manifest(tmp_path, data))


def test_takeover_snapshot_copies_only_declared_files(tmp_path):
    directory = _manifest(tmp_path, {"document_class": "beamer"})
    (directory / "logo.pdf").write_bytes(b"logo")
    (directory / "huge-repo-file.tex").write_text("not copied")
    out = tmp_path / "out"
    out.mkdir()
    target = slide_resources.export(out, directory, ("*.pdf",))
    copied = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
    assert "theme/theme.json" in copied and "theme/logo.pdf" in copied
    assert "theme/huge-repo-file.tex" not in copied


def test_audit_geometry_helpers():
    page = (0.0, 0.0, 100.0, 100.0)
    assert audit._outside((-10, 10, 50, 50), page, 6.0)
    assert not audit._outside((-3, 10, 50, 50), page, 6.0)
    assert audit._overlap((0, 0, 10, 10), (5, 5, 20, 20)) == 25
    report = audit.AuditReport(pdf="x.pdf", pages=1, engine="poppler")
    assert report.to_dict()["ok"] is True
    report.issues.append(audit.AuditIssue(1, "BLANK_PAGE", "blank"))
    assert report.to_dict()["ok"] is False


def test_audit_rejects_missing_pdf(tmp_path):
    with pytest.raises(audit.AuditError):
        audit.audit_pdf(tmp_path / "missing.pdf")
