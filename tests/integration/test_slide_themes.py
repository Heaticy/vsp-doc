"""Build the public slide showcase with the bundled tutorial-tech theme."""
import json
import re
import shutil

from hypodoc.pdf_evidence import extract_text, read_pdf_info


def test_showcase_builds_with_tech(runner, cli_app, repo_root, tmp_path):
    example = repo_root / "Examples/slides-showcase"
    shutil.copyfile(example / "pm25-week.pdf", tmp_path / "pm25-week.pdf")
    source = tmp_path / "showcase.md"
    shutil.copyfile(example / "showcase.md", source)
    result = runner.invoke(cli_app, ["build", str(source), "--strict", "--json"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.stdout)
    assert not [d for d in report["diagnostics"] if d["code"] in {"LAYOUT_OVERFLOW", "MISSING_GLYPH"}]
    pdf = source.with_suffix(".pdf")
    # Cover, 3 section pages, 9 content frames and the closing page.
    assert int(read_pdf_info(pdf)["pages"]) == 14
    text = re.sub(r"\s+", "", extract_text(pdf))
    for marker in ["低成本PM2.5传感器的现场校准", "研究背景", "本次汇报的目标", "模型外推", "欢迎讨论"]:
        assert marker in text
    assert "HypoDoc" not in text and "Theme" not in text


def test_student_mode_hides_answers_in_slides(runner, cli_app, repo_root, tmp_path):
    example = repo_root / "Examples/slides-showcase"
    shutil.copyfile(example / "pm25-week.pdf", tmp_path / "pm25-week.pdf")
    source = tmp_path / "showcase.md"
    shutil.copyfile(example / "showcase.md", source)
    result = runner.invoke(cli_app, ["build", str(source), "--answer-mode", "student"])
    assert result.exit_code == 0, result.output
    text = extract_text(source.with_suffix(".pdf"))
    assert "提示" in text and "模型外推" not in text
