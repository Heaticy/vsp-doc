"""Every slide theme builds the public showcase deck cleanly (requires TeX)."""
import json
import re
import shutil

import pytest

from hypodoc.pdf_evidence import extract_text, read_pdf_info
from hypodoc.themes import SLIDE_THEMES


@pytest.mark.parametrize("theme", SLIDE_THEMES)
def test_showcase_builds_with_every_slide_theme(runner, cli_app, repo_root, tmp_path, theme):
    example = repo_root / "Examples/slides-showcase"
    shutil.copyfile(example / "pm25-week.pdf", tmp_path / "pm25-week.pdf")
    source = tmp_path / "showcase.md"
    source.write_text((example / "showcase.md").read_text(encoding="utf-8").replace(
        "theme: simple", f"theme: {theme}", 1), encoding="utf-8")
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
    result = runner.invoke(cli_app, ["build", str(source), "--answer-mode", "student", "--theme", "lecture"])
    assert result.exit_code == 0, result.output
    text = extract_text(source.with_suffix(".pdf"))
    assert "提示" in text and "模型外推" not in text
