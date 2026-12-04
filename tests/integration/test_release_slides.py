import json
import subprocess

from hypodoc import starter
from hypodoc.pdf_evidence import extract_text, read_pdf_info


def test_unthemed_short_deck_builds_with_tech(runner, cli_app, tmp_path):
    """An unthemed Beamer deck gets the tutorial-tech subtitle footline."""
    source = tmp_path / "short.md"
    source.write_text(
        "---\ntitle: 简短分享\nshort_subtitle: TechFooterMarker\nprofile: beamer\n"
        "font_preset: portable\ntitle_page: false\n---\n\n### 核心观点\n\n- 一个事实。\n"
    )
    result = runner.invoke(cli_app, ["build", str(source), "--strict", "--json"])
    assert result.exit_code == 0, result.output
    output = source.with_suffix(".pdf")
    assert int(read_pdf_info(output)["pages"]) == 1
    text = extract_text(output)
    assert "核心观点" in text and "TechFooterMarker" in text
    assert read_pdf_info(output)["title"] == "简短分享"


def test_public_entrypoint_with_portable_fonts(runner, cli_app, tmp_path):
    source = starter.create(tmp_path / "deck.md", "slides")
    source.write_text(source.read_text().replace("theme:", "font_preset: portable\ntheme:", 1))
    result = runner.invoke(cli_app, ["build", str(source), "--strict", "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert report["ok"]
    output = source.with_suffix(".pdf")
    assert int(read_pdf_info(output)["pages"]) == 6
    assert "核心观点" in extract_text(output)
    fonts = subprocess.check_output(["pdffonts", str(output)], text=True)
    assert "TimesNewRoman" not in fonts
    assert "CascadiaMono" not in fonts


def test_overflow_is_reported_and_strict_preserves_previous_output(runner, cli_app, tmp_path):
    source = tmp_path / "dense.md"
    source.write_text("---\nprofile: beamer\n---\n### Dense\n\n" +
                      "\n".join(f"- Item {i}: A statement that must remain readable." for i in range(30)))
    result = runner.invoke(cli_app, ["build", str(source), "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert any(d["code"] == "LAYOUT_OVERFLOW" for d in report["diagnostics"])
    output = source.with_suffix(".pdf")
    output.write_bytes(b"previous output")
    strict = runner.invoke(cli_app, ["build", str(source), "--strict", "--json"])
    assert strict.exit_code != 0
    assert not json.loads(strict.stdout)["ok"]
    assert output.read_bytes() == b"previous output"


def test_canonical_table_kind_and_id_reach_tex(runner, cli_app, tmp_path):
    source = tmp_path / "table.md"
    source.write_text('---\nprofile: beamer\n---\n### Comparison\n\n::: {.table #choices kind="comparison"}\n| A | B |\n|---|---|\n|one|two|\n:::\n')
    result = runner.invoke(cli_app, ["convert", str(source)])
    assert result.exit_code == 0, result.output
    tex = source.with_suffix(".tex").read_text()
    assert "type=comparison" in tex and "label={choices}" in tex
    assert "width=0.92\\linewidth" in tex
