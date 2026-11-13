"""Real CLI builds and portable exports for external Beamer themes."""
import re
import shutil
import subprocess

import pytest

from hypodoc.pdf_evidence import extract_text, read_pdf_info


@pytest.fixture
def external_deck(repo_root, tmp_path):
    project = tmp_path / "课程仓库"
    directory = project / "主题 含空格/电路"
    shutil.copytree(repo_root / "Examples/external-theme/主题/minimal", directory)
    (directory / "parts").mkdir()
    (directory / "素材").mkdir()
    shutil.copyfile(repo_root / "Examples/slides-showcase/pm25-week.pdf", directory / "素材/曲线.pdf")
    (directory / "parts/header.tex").write_text(
        r"\setbeamertemplate{headline}{\hfill ThemeAssetMarker\quad"
        r"\includegraphics[height=5mm]{\HypoThemeDir/素材/曲线.pdf}\hspace{3mm}}" + "\n")
    with (directory / "theme.tex").open("a") as handle:
        handle.write(r"\input{\HypoThemeDir/parts/header.tex}" + "\n")
    source = project / "讲义/第一讲/slides.md"
    source.parent.mkdir(parents=True)
    source.write_text((repo_root / "Examples/external-theme/slides.md").read_text().replace(
        "./主题/minimal", "../../主题 含空格/电路"))
    return source, directory


@pytest.mark.parametrize("override", [False, True])
def test_external_build_from_another_cwd(external_deck, tmp_path, monkeypatch, runner, cli_app, override):
    source, directory = external_deck
    before = {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}
    arguments = ["build", str(source), "--strict"]
    if override:
        source.write_text(source.read_text().replace("../../主题 含空格/电路", "simple"))
        arguments += ["--theme", "../../主题 含空格/电路"]
    monkeypatch.chdir(tmp_path)
    result = runner.invoke(cli_app, arguments)
    assert result.exit_code == 0, result.output
    pdf = source.with_suffix(".pdf")
    assert int(read_pdf_info(pdf)["pages"]) == 5
    text = re.sub(r"\s+", "", extract_text(pdf))
    for marker in ["ThemeAssetMarker", "外部主题最小示例", "signal_a&signal_b", "欢迎讨论"]:
        assert marker in text
    assert before == {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def test_convert_export_compiles_after_moving_away_from_source(external_deck, tmp_path, runner, cli_app):
    source, directory = external_deck
    output = tmp_path / "export"
    target = output / "deck.tex"
    result = runner.invoke(cli_app, ["convert", str(source), "-o", str(target)])
    assert result.exit_code == 0, result.output
    resources, = output.glob("hypodoc-resources-*")
    assert (resources / "theme/素材/曲线.pdf").read_bytes() == (directory / "素材/曲线.pdf").read_bytes()
    tex = target.read_text()
    assert str(directory) not in tex
    assert r"\passthrough{" in tex
    assert r"\providecommand{\passthrough}[1]{#1}" in tex
    relocated = tmp_path / "relocated"
    shutil.move(output, relocated)
    # Remove the original lookup location without deleting its files.
    source.parents[2].rename(tmp_path / "archived-course")
    compilation = subprocess.run([
        "latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error", "deck.tex"
    ], cwd=relocated, capture_output=True, text=True)
    assert compilation.returncode == 0, compilation.stdout + compilation.stderr
    text = re.sub(r"\s+", "", extract_text(relocated / "deck.pdf"))
    assert "ThemeAssetMarker" in text and "signal_a&signal_b" in text


def test_public_external_theme_example(runner, cli_app, repo_root, tmp_path):
    result = runner.invoke(cli_app, ["build", str(repo_root / "Examples/external-theme/slides.md"),
                                   "--strict", "-o", str(tmp_path / "example.pdf")])
    assert result.exit_code == 0, result.output
    assert int(read_pdf_info(tmp_path / "example.pdf")["pages"]) == 5
