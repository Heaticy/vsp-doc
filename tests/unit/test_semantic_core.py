"""M1 semantic core: defaults, compatibility, slide preprocessing, escaping."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from hypodoc import components, document_options, starter, themes
from hypodoc.slides import SlidesError, normalize_slides_markdown

ROOT = Path(__file__).resolve().parents[2]
FILTERS = ROOT / "src/hypodoc/resources/filters"
needs_pandoc = pytest.mark.skipif(shutil.which("pandoc") is None, reason="Pandoc required")


def write(tmp_path, text, name="doc.md"):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_default_profile_is_article(tmp_path):
    assert document_options.resolve_document_options(write(tmp_path, "# Hi\n")).document_type == "article"


@pytest.mark.parametrize("profile", ["handout", "sheet", "cheatsheet"])
def test_layout_profiles_normalize_to_article(tmp_path, profile):
    options = document_options.resolve_document_options(write(tmp_path, f"---\nprofile: {profile}\n---\n"))
    assert (options.document_type, options.layout) == ("article", profile)


def test_profile_and_layout_conflict_is_reported(tmp_path):
    with pytest.raises(document_options.DocumentOptionsError, match="conflicts"):
        document_options.resolve_document_options(write(tmp_path, "---\nprofile: handout\nlayout: sheet\n---\n"))


def test_book_starters_are_explicit():
    for name in ("document", "notes"):
        text = (ROOT / f"src/hypodoc/resources/starters/{name}.md").read_text()
        assert "profile: book" in text


def test_notes_starter_shows_its_reference_answer():
    text = (ROOT / "src/hypodoc/resources/starters/notes.md").read_text()
    assert "answer_mode: review" in text


@pytest.mark.parametrize("profile,layout,theme,ok", [
    ("article", "handout", "ink-paper", True),
    ("article", "standard", "ink-paper", False),
    ("article", "sheet", "course-notes", False),
    ("book", "standard", "course-notes", True),
    ("beamer", "standard", "plain", False),
])
def test_one_compatibility_rule(profile, layout, theme, ok):
    if ok:
        themes.check_compatibility(profile, layout, theme)
    else:
        with pytest.raises(themes.ThemeError):
            themes.check_compatibility(profile, layout, theme)


def test_themes_listing_reports_layout_limits(runner, cli_app):
    result = runner.invoke(cli_app, ["themes"])
    assert "ink-paper: article (layout: handout)" in result.output


@pytest.mark.parametrize("template,theme", [("assignment", "plain"), ("notice", "ink-paper"), ("article", "course-notes")])
def test_init_accepts_what_build_accepts(tmp_path, template, theme):
    target = starter.create(tmp_path / "new.md", template, theme)
    options = document_options.resolve_document_options(target)
    themes.check_compatibility(options.document_type, options.layout, themes.resolve_theme(target, None, options.document_type))


def test_init_rejects_what_build_rejects(tmp_path):
    with pytest.raises(themes.ThemeError, match="layout: handout"):
        starter.create(tmp_path / "new.md", "article", "ink-paper")
    with pytest.raises(themes.ThemeError):
        starter.create(tmp_path / "s.md", "sheet", "course-notes")


def test_init_accepts_external_theme_path(tmp_path, monkeypatch):
    theme = tmp_path / "mytheme"
    theme.mkdir()
    (theme / "theme.tex").write_text("% theme")
    monkeypatch.chdir(tmp_path)
    target = starter.create(tmp_path / "deck/slides.md", "slides", "./mytheme")
    assert "theme: ../mytheme" in target.read_text()
    assert themes.resolve_theme(target, None, "beamer") == theme.resolve()


def test_source_date_epoch_is_opt_in(monkeypatch):
    from hypodoc.build import _latex_environment
    monkeypatch.delenv("SOURCE_DATE_EPOCH", raising=False)
    assert "SOURCE_DATE_EPOCH" not in _latex_environment()
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    env = _latex_environment()
    assert env["SOURCE_DATE_EPOCH"] == "1700000000" and env["FORCE_SOURCE_DATE"] == "1"


def test_directive_registry_is_single_source():
    lua = (FILTERS / "hypodoc.lua").read_text()
    assert "local supported = {" not in lua and "supported_list" not in lua
    registry = json.loads((ROOT / "src/hypodoc/resources/documents/directives.json").read_text())["directives"]
    for name in ("note", "qa", "figure", "table", "cols", "col", "grid", "cheatsheet-cell"):
        assert name in registry
    assert "span" not in registry["cheatsheet-cell"]["attributes"]


# ---- Slides preprocessing -------------------------------------------------

def titles(markdown):
    found, fence = [], None
    for line in markdown.splitlines():
        stripped = line.strip()
        if fence is None and stripped[:3] in ("```", "~~~"):
            fence = stripped[: len(stripped) - len(stripped.lstrip(stripped[0]))]
        elif fence is not None and stripped and set(stripped) == {fence[0]} and len(stripped) >= len(fence):
            fence = None
        elif fence is None and line.startswith("### "):
            found.append(line)
    return found


def test_nested_fences_never_split_frames(tmp_path):
    text = "# S\n\n### Code\n\n````markdown\n```\n---\n### fake\n```\n````\n\nAfter\n"
    result = str(normalize_slides_markdown(write(tmp_path, text)))
    assert titles(result) == ["### Code"]
    assert "### fake" in result


def test_separator_inside_div_is_content(tmp_path):
    text = "# S\n\n### Page\n\n::: {.note}\nA\n\n---\n\nB\n:::\n"
    result = str(normalize_slides_markdown(write(tmp_path, text)))
    assert titles(result) == ["### Page"]


def test_two_level_outline_uses_h2_frames(tmp_path):
    text = "# 第一章\n\n## 页面一\n\n内容一\n\n## 页面二\n\n内容二\n"
    result = str(normalize_slides_markdown(write(tmp_path, text)))
    assert titles(result) == ["### 页面一", "### 页面二"]
    assert result.startswith("# 第一章")


def test_body_under_h2_with_h3_frames_has_chinese_guidance(tmp_path):
    text = "# S\n\n## Sub\n\n正文\n\n### Frame\n\nBody\n"
    with pytest.raises(SlidesError, match="### 页标题"):
        normalize_slides_markdown(write(tmp_path, text))


@pytest.mark.parametrize("body,expected", [
    ("### 结果\n\n甲\n\n---\n\n乙\n", ["### 结果", "### 结果 （续 2/2）"]),
    ("### Result\n\nA\n\n---\n\nB\n\n---\n\nC\n", ["### Result", "### Result (continued 2/3)", "### Result (continued 3/3)"]),
    ("### 结果 {.fragile}\n\n甲\n\n---\n\n乙\n", ["### 结果 {.fragile}", "### 结果 （续 2/2） {.fragile}"]),
])
def test_continued_titles_count_actual_frames_and_keep_attributes(tmp_path, body, expected):
    assert titles(str(normalize_slides_markdown(write(tmp_path, body)))) == expected


# ---- components.py -----------------------------------------------------------

def test_inline_code_escapes_every_latex_special():
    rendered = components.LatexRenderer({}).inline([{"t": "Code", "c": [["", [], []], "\\{}#$%&_^~"]}])
    assert rendered == r"\texttt{\textbackslash{}\{\}\#\$\%\&\_\textasciicircum{}\textasciitilde{}}"


def test_display_math_stays_display():
    rendered = components.LatexRenderer({}).inline([{"t": "Math", "c": [{"t": "DisplayMath"}, "x^2"]}])
    assert rendered == r"\[x^2\]"


def test_code_text_does_not_trigger_component_round_trip():
    text = "### Demo\n\n```markdown\n::: {.web widget=x}\n:::\n```\n\nUse `{.pdf-only}` here.\n"
    assert components.prepare_markdown(text, "simple") == text


# ---- Lua filters (pandoc only, no TeX) ----------------------------------------

def run_filters(tmp_path, markdown, *filters, meta=()):
    source = write(tmp_path, markdown)
    command = ["pandoc", str(source), "-t", "latex"]
    command += [f"--metadata={item}" for item in meta]
    command += [f"--lua-filter={FILTERS / name}" for name in filters]
    result = subprocess.run(command, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return result.stdout, result.stderr


@needs_pandoc
@pytest.mark.parametrize("heading", ["1.0.0 发布说明", "2.0 新特性", "3.14 圆周率", "A. Turing 的贡献", "2024 年回顾"])
def test_versions_decimals_and_initials_are_not_manual_numbers(tmp_path, heading):
    _, stderr = run_filters(tmp_path, f"# {heading}\n\nBody\n", "hypodoc.lua")
    assert "MANUAL_HEADING_NUMBER" not in stderr


@needs_pandoc
@pytest.mark.parametrize("heading", ["1. 引言", "1.2 背景", "一、总论", "第一章 绪论", "（一）背景", "(2) Scope"])
def test_real_manual_numbers_warn_without_failing(tmp_path, heading):
    out, stderr = run_filters(tmp_path, f"# {heading}\n\nBody\n", "hypodoc.lua")
    assert "MANUAL_HEADING_NUMBER" in stderr and "Body" in out


@needs_pandoc
def test_number_headings_false_never_flags(tmp_path):
    _, stderr = run_filters(tmp_path, "---\nnumber_headings: false\n---\n# 1. 引言\n", "document.lua", "hypodoc.lua")
    assert "MANUAL_HEADING_NUMBER" not in stderr


@needs_pandoc
def test_explicit_heading_id_is_kept(tmp_path):
    out, _ = run_filters(tmp_path, "# Title {#my-anchor}\n", "hypodoc.lua")
    assert r"\label{my-anchor}" in out


@needs_pandoc
def test_yaml_code_block_outside_table_is_plain_code(tmp_path):
    out, _ = run_filters(tmp_path, "```yaml\ntype: comparison\ncaption: X\n```\n", "hypodoc.lua")
    assert "HypoCodeBlock" in out and "type: comparison" in out


@needs_pandoc
def test_unknown_block_and_attribute_degrade(tmp_path):
    out, stderr = run_filters(tmp_path, '::: {.mystery}\nKeepMe\n:::\n\n::: {.tip colour="red"}\nTipBody\n:::\n', "hypodoc.lua")
    assert "KeepMe" in out and "TipBody" in out
    assert "IGNORED_DIRECTIVE" in stderr and "IGNORED_ATTRIBUTE" in stderr and "colour" in stderr


@needs_pandoc
def test_inline_cross_reference_and_choice_sugar(tmp_path):
    markdown = ('::: {.figure #fig-a src="a.png" caption="A"}\n:::\n\nSee [](#fig-a) and [this](#q1).\n\n'
                '::: {.qa #q1 kind="single-choice"}\nPick one.\n\n- [ ] Wrong\n- [x] Right\n:::\n')
    out, _ = run_filters(tmp_path, markdown, "document.lua", "hypodoc.lua", meta=("answer_mode=review",))
    assert r"\HypoTypedRef{图}{fig-a}" in out and r"\HypoTypedRef{题}{q1}" in out
    assert "参考选项：B" in out and r"\Alph{enumi}" in out


@needs_pandoc
def test_english_documents_get_english_reference_prefixes(tmp_path):
    out, _ = run_filters(tmp_path, '::: {.figure #f src="a.png"}\n:::\n\n[](#f)\n', "document.lua", "hypodoc.lua",
                         meta=("hypo_lang=en",))
    assert r"\HypoTypedRef{Figure}{f}" in out


@needs_pandoc
def test_long_table_without_header_keeps_row_order(tmp_path):
    markdown = '::: {.table}\n```yaml\nlong: true\nheader: false\n```\n| First | 1 |\n|---|---|\n| Second | 2 |\n:::\n'
    out, _ = run_filters(tmp_path, markdown, "hypodoc.lua")
    assert out.index("First") < out.index("Second")
