"""End-to-end L2 HTML: slide decks and single-file documents through the CLI."""
import json
import re
import shutil

import pytest

pytestmark = pytest.mark.skipif(shutil.which("pandoc") is None, reason="Pandoc is required")

BODY = r"""
# 第一节

### 公式与题目

行内 $a^2+b^2=c^2$，行间：

$$\int_0^1 x\,dx$$

::: {.qa kind=single-choice}
哪个是质数？

- [x] 二
- [ ] 四
:::

::: answer
秘密答案
:::

::: {.table caption="对比"}
```yaml
type: comparison
```
| 甲 | 乙 |
|---|---|
| 1 | 2 |
:::

::: cols
::: col
左栏
:::
::: col
右栏
:::
:::

::: {.figure src=dot.png caption="示意"}
:::
"""


def _write(tmp_path, frontmatter):
    (tmp_path / "dot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    source = tmp_path / "input.md"
    source.write_text("---\n" + frontmatter + "\n---\n" + BODY, encoding="utf-8")
    return source


def _json(result):
    return json.loads(result.stdout.strip().splitlines()[-1])


def test_slides_html_is_clean_semantic_dom(runner, cli_app, tmp_path):
    source = _write(tmp_path, "title: 测试\nprofile: beamer\naspectratio: 43")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json"])
    assert result.exit_code == 0, result.output
    payload = _json(result)
    assert payload["ok"] is True
    deck = tmp_path / "input-web"
    html = (deck / "index.html").read_text(encoding="utf-8")
    assert '<html lang="zh-CN" data-theme="dark">' in html
    assert 'href="theme/tech.css"' in html
    assert re.search(r'<section id="[^"]*" class="hypo-slide" data-section="第一节" data-index="1" data-total="1">', html)
    assert 'data-kind="section"' in html
    for banned in ("<si-", "level-bar", "logo-white", "logo-red", "秘密答案", "type: comparison"):
        assert banned not in html
    assert '"width": 1440, "height": 1080' in html
    assert "hypo-palette-toggle" in html and "◐" in html
    assert '<span class="math inline">' in html and "auto-render.min.js" in html
    assert (deck / "vendor/katex/katex.min.js").is_file()
    assert (deck / "vendor/katex/contrib/auto-render.min.js").is_file()
    assert any((deck / "vendor/katex/fonts").glob("*.woff2"))
    runtime = (deck / "vendor/hypodeck.js").read_text()
    for hook in ("window.HypoDeck", "hypo:enter", "hypo:leave", "hypo:theme", "slideenter", "dataset.fit === 'false'"):
        assert hook in runtime
    css = (deck / "vendor/hypodoc-base.css").read_text()
    assert ':root[data-theme="dark"]' in css
    assert "hypo-cols" in html and "hypo-table-comparison" in html and "hypo-figure" in html


def test_teacher_mode_and_document_html(runner, cli_app, tmp_path):
    source = _write(tmp_path, "title: 讲义\nprofile: article\ntheme: plain")
    out = tmp_path / "doc.html"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert result.exit_code == 0, result.output
    html = out.read_text(encoding="utf-8")
    assert 'name="viewport"' in html and "max-width: 480px" in html
    assert "renderMathInElement" in html and "data:font/woff2;base64," in html
    assert "秘密答案" not in html and "参考选项" not in html
    assert "data:image/png;base64," in html
    assert not (tmp_path / "assets").exists()
    teacher = tmp_path / "teacher.html"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(teacher),
                                     "--answer-mode", "teacher"])
    assert result.exit_code == 0, result.output
    text = teacher.read_text(encoding="utf-8")
    assert "秘密答案" in text and "参考选项：A" in text


@pytest.mark.parametrize("template", ["document", "article", "notes", "review", "sheet", "notice", "cheatsheet"])
def test_document_starters_render_html(runner, cli_app, tmp_path, template):
    source = tmp_path / "start.md"
    assert runner.invoke(cli_app, ["init", str(source), "--template", template]).exit_code == 0
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json", "--allow-placeholders"])
    assert result.exit_code == 0, result.output
    assert _json(result)["ok"] is True
    html = (tmp_path / "start.html").read_text(encoding="utf-8")
    assert "<main class=\"hypo-doc\">" in html and "```" not in html


def test_html_json_errors_and_placeholders(runner, cli_app, tmp_path):
    source = tmp_path / "s.md"
    source.write_text("---\nprofile: beamer\n---\n\n### A\n\n![x](missing.png)\n", encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json"])
    assert result.exit_code == 1
    payload = _json(result)
    assert payload["ok"] is False and "missing.png" in payload["error"]
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json", "--allow-placeholders"])
    assert result.exit_code == 0
    assert [d["code"] for d in _json(result)["diagnostics"]] == ["MISSING_ASSET"]
    result = runner.invoke(cli_app, ["build", str(source), "--format", "epub", "--json"])
    assert result.exit_code == 1 and _json(result)["ok"] is False


def test_external_theme_scripts_logo_and_si_prefix(runner, cli_app, tmp_path):
    theme = tmp_path / "course"
    (theme / "web/widgets").mkdir(parents=True)
    (theme / "web/private").mkdir()
    (theme / "theme.tex").write_text("% bridge")
    (theme / "logo.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (theme / "web/course.css").write_text(".hypo-slide{}")
    (theme / "web/runtime.js").write_text("window.ok=1")
    (theme / "web/private/secret.txt").write_text("no")
    (theme / "web/widgets/ladder.js").write_text("customElements.define('si-ladder',class extends HTMLElement{})")
    (theme / "web/theme.json").write_text(json.dumps({
        "widget_tag_prefix": "si-", "styles": ["course.css"], "scripts": ["runtime.js"],
        "exclude_globs": ["private/*"], "logo": "logo.svg", "palette": "dark"}))
    source = tmp_path / "deck.md"
    source.write_text("---\nprofile: beamer\ntheme: ./course\nlang: en\n---\n\n### Ladder\n\n"
                      "::: {.web widget=ladder level=3}\nStatic ladder.\n:::\n", encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert result.exit_code == 0, result.output
    html = (out / "index.html").read_text()
    assert '<html lang="en" data-theme="dark">' in html
    assert '<si-ladder level="3" hidden></si-ladder>' in html
    assert '<link rel="stylesheet" href="theme/course.css">' in html
    assert 'src="theme/runtime.js"' in html and 'src="theme/widgets/ladder.js"' in html
    assert "hypo-slide-logo" in html and 'data-logo-dark="assets/' in html
    assert not (out / "theme/private/secret.txt").exists()
    assert "level-bar" not in html


INCREMENTAL = ("### Steps\n\n::: incremental\n- STEP-A\n- STEP-B\n\n::: nonincremental\n- AT-ONCE\n:::\n:::\n\n"
               "- PLAIN\n")


def _incremental_deck(runner, cli_app, tmp_path, frontmatter, theme_web=None):
    theme = tmp_path / "course"
    (theme / "web").mkdir(parents=True)
    (theme / "theme.tex").write_text("% bridge")
    (theme / "web/theme.json").write_text(json.dumps(theme_web or {}))
    source = tmp_path / "deck.md"
    source.write_text("---\nprofile: beamer\ntheme: ./course\n" + frontmatter + "---\n\n" + INCREMENTAL, encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    return result, (out / "index.html").read_text() if result.exit_code == 0 else ""


@pytest.mark.parametrize("frontmatter,theme_web,fragments", [
    ("", None, False),
    ("web:\n  incremental: true\n", None, True),
    ("", {"incremental": True}, True),
    ("web:\n  incremental: false\n", {"incremental": True}, False),
])
def test_incremental_lists_become_fragments_only_when_enabled(runner, cli_app, tmp_path, frontmatter, theme_web,
                                                              fragments):
    result, html = _incremental_deck(runner, cli_app, tmp_path, frontmatter, theme_web)
    assert result.exit_code == 0, result.output
    stepped = re.findall(r'<li class="fragment">(\w+-?\w*)', html)
    assert stepped == (["STEP-A", "STEP-B"] if fragments else [])
    assert "<li>AT-ONCE" in html and "<li>PLAIN" in html


def test_incremental_setting_must_be_boolean(runner, cli_app, tmp_path):
    result, _ = _incremental_deck(runner, cli_app, tmp_path, "web:\n  incremental: yes please\n")
    assert result.exit_code != 0
    assert "web.incremental" in result.output


COLUMN_SOLUTION = ("::: cols\n::: col\nVISIBLE-COLUMN\n:::\n::: {.col .solution .web-only}\nSOLUTION-COLUMN\n:::\n:::\n")


@pytest.mark.parametrize("profile", ["article", "beamer"])
def test_student_html_drops_solution_column(runner, cli_app, tmp_path, profile):
    source = tmp_path / "cols.md"
    body = COLUMN_SOLUTION if profile == "article" else "### Frame\n\n" + COLUMN_SOLUTION
    source.write_text(f"---\ntitle: Cols\nprofile: {profile}\nlang: en\n---\n\n" + body, encoding="utf-8")
    out = tmp_path / ("cols.html" if profile == "article" else "deck")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert result.exit_code == 0, result.output
    html = (out if profile == "article" else out / "index.html").read_text(encoding="utf-8")
    assert "VISIBLE-COLUMN" in html and "SOLUTION-COLUMN" not in html


WIDGET_DECK = ("---\ntitle: W\nprofile: beamer\nlang: en\n---\n\n### Frame\n\nIntro.\n\n"
               "::: solution\n::: {.web widget=answers data=solutions.json}\nFallback.\n:::\n:::\n")


def _widget_source(tmp_path):
    (tmp_path / "solutions.json").write_text('{"secret": 1}')
    source = tmp_path / "w.md"
    source.write_text(WIDGET_DECK, encoding="utf-8")
    return source


def test_student_build_refuses_unmanifested_teacher_deck(runner, cli_app, tmp_path):
    source = _widget_source(tmp_path)
    out = tmp_path / "deck"
    teacher = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out),
                                      "--answer-mode", "teacher"])
    assert teacher.exit_code == 0, teacher.output
    assert (out / "solutions.json").is_file()
    (out / ".hypodoc-web-manifests.json").unlink()
    student = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out), "--json"])
    assert student.exit_code == 1, student.output
    assert "empty output directory" in _json(student)["error"]


def test_student_rebuild_over_managed_teacher_deck_cleans_teacher_files(runner, cli_app, tmp_path):
    source = _widget_source(tmp_path)
    out = tmp_path / "deck"
    assert runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out),
                                   "--answer-mode", "teacher"]).exit_code == 0
    assert (out / "solutions.json").is_file()
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert not (out / "solutions.json").exists() and "Fallback." not in (out / "index.html").read_text()


def test_named_entry_pages_share_one_directory(runner, cli_app, tmp_path):
    source = tmp_path / "talk.md"
    source.write_text("---\ntitle: T\nprofile: beamer\nlang: en\n---\n\n### Frame\n\nBody.\n", encoding="utf-8")
    out = tmp_path / "out"
    for name in ("a.html", "b.html"):
        result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out / name)])
        assert result.exit_code == 0, result.output
    assert (out / "a.html").is_file() and (out / "b.html").is_file()
    assert (out / "vendor/hypodeck.js").is_file()
    manifest = json.loads((out / ".hypodoc-web-manifests.json").read_text())
    assert manifest["version"] == 2 and manifest["complete"] is True
    assert set(manifest["pages"]) == {"a.html", "b.html"}


def _build(runner, cli_app, source, out, *extra):
    return runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out), "--json", *extra])


def _manifest(out):
    return json.loads((out / ".hypodoc-web-manifests.json").read_text())


def test_renamed_widget_data_over_unmanifested_teacher_deck_stays_refused(runner, cli_app, tmp_path):
    source = _widget_source(tmp_path)
    out = tmp_path / "deck"
    assert _build(runner, cli_app, source, out, "--answer-mode", "teacher").exit_code == 0
    (out / ".hypodoc-web-manifests.json").unlink()
    (tmp_path / "revised-solutions.json").write_text('{"secret": 2}')
    source.write_text(WIDGET_DECK.replace("data=solutions.json", "data=revised-solutions.json"), encoding="utf-8")
    teacher = _build(runner, cli_app, source, out, "--answer-mode", "teacher")
    assert teacher.exit_code == 0, teacher.output
    assert (out / "solutions.json").is_file() and (out / "revised-solutions.json").is_file()
    assert _manifest(out)["complete"] is False
    before = (out / "index.html").read_text()
    student = _build(runner, cli_app, source, out)
    assert student.exit_code == 1, student.output
    assert "empty output directory" in _json(student)["error"]
    assert (out / "index.html").read_text() == before

    clean = tmp_path / "clean"
    student = _build(runner, cli_app, source, clean)
    assert student.exit_code == 0, student.output
    assert not (clean / "solutions.json").exists() and not (clean / "revised-solutions.json").exists()
    assert _manifest(clean)["complete"] is True
    assert _build(runner, cli_app, source, clean, "--answer-mode", "teacher").exit_code == 0
    assert (clean / "revised-solutions.json").is_file()
    student = _build(runner, cli_app, source, clean)
    assert student.exit_code == 0, student.output
    assert not (clean / "revised-solutions.json").exists() and _manifest(clean)["complete"] is True


def test_legacy_manifest_omitting_widget_data_stays_refused(runner, cli_app, tmp_path):
    source = _widget_source(tmp_path)
    out = tmp_path / "deck"
    assert _build(runner, cli_app, source, out, "--answer-mode", "teacher").exit_code == 0
    (out / ".hypodoc-web-manifests.json").unlink()
    (out / ".hypodoc-web-manifest.json").write_text(json.dumps(["index.html", "vendor/hypodeck.js"]))
    before = (out / "index.html").read_text()
    student = _build(runner, cli_app, source, out)
    assert student.exit_code == 1, student.output
    assert "empty output directory" in _json(student)["error"]
    assert (out / "index.html").read_text() == before

    teacher = _build(runner, cli_app, source, out, "--answer-mode", "teacher")
    assert teacher.exit_code == 0, teacher.output
    assert not (out / ".hypodoc-web-manifest.json").exists()
    assert _manifest(out)["version"] == 2 and _manifest(out)["complete"] is False
    before = (out / "index.html").read_text()
    student = _build(runner, cli_app, source, out)
    assert student.exit_code == 1, student.output
    assert "empty output directory" in _json(student)["error"]
    assert (out / "index.html").read_text() == before and (out / "solutions.json").is_file()


@pytest.mark.parametrize("corrupt", ["null-page", "invalid-item"])
def test_student_build_refuses_corrupt_v2_page_entries(runner, cli_app, tmp_path, corrupt):
    source = _widget_source(tmp_path)
    out = tmp_path / "deck"
    assert _build(runner, cli_app, source, out, "--answer-mode", "teacher").exit_code == 0
    manifest = _manifest(out)
    assert manifest["complete"] is True and "solutions.json" in manifest["pages"]["index.html"]
    if corrupt == "null-page":
        manifest["pages"]["index.html"] = None
    else:
        manifest["pages"]["index.html"].append(123)
    (out / ".hypodoc-web-manifests.json").write_text(json.dumps(manifest))
    before = (out / "index.html").read_bytes()
    secret = (out / "solutions.json").read_bytes()
    student = _build(runner, cli_app, source, out)
    assert student.exit_code == 1, student.output
    assert _json(student)["ok"] is False
    assert "empty output directory" in _json(student)["error"]
    assert (out / "index.html").read_bytes() == before
    assert (out / "solutions.json").read_bytes() == secret


@pytest.mark.parametrize("kind", ["dir", "symlink"])
def test_teacher_build_refuses_non_file_manifest_before_publishing(runner, cli_app, tmp_path, kind):
    source = tmp_path / "s.md"
    deck = "---\ntitle: S\nprofile: beamer\nlang: en\n---\n\n### Frame\n\n{}\n"
    source.write_text(deck.format("Student."), encoding="utf-8")
    out = tmp_path / "deck"
    assert _build(runner, cli_app, source, out).exit_code == 0
    manifest = out / ".hypodoc-web-manifests.json"
    manifest.unlink()
    if kind == "dir":
        manifest.mkdir()
    else:
        manifest.symlink_to(tmp_path / "elsewhere.json")
    index = (out / "index.html").read_bytes()
    runtime = (out / "vendor/hypodeck.js").read_bytes()
    assert b"Student." in index
    source.write_text(deck.format("Teacher."), encoding="utf-8")
    teacher = _build(runner, cli_app, source, out, "--answer-mode", "teacher")
    assert teacher.exit_code == 1, teacher.output
    assert _json(teacher)["ok"] is False
    assert (out / "index.html").read_bytes() == index and b"Teacher." not in index
    assert (out / "vendor/hypodeck.js").read_bytes() == runtime
    assert not (tmp_path / "elsewhere.json").exists()


def test_teacher_rebuild_over_untracked_entry_page_stays_refused_for_students(runner, cli_app, tmp_path):
    source = _widget_source(tmp_path)
    out = tmp_path / "out"
    assert _build(runner, cli_app, source, out / "index.html", "--answer-mode", "teacher").exit_code == 0
    assert _build(runner, cli_app, source, out / "other.html").exit_code == 0
    manifest = _manifest(out)
    assert manifest["complete"] is True and set(manifest["pages"]) == {"index.html", "other.html"}
    del manifest["pages"]["index.html"]
    (out / ".hypodoc-web-manifests.json").write_text(json.dumps(manifest))
    before = (out / "index.html").read_bytes()
    student = _build(runner, cli_app, source, out / "index.html")
    assert student.exit_code == 1, student.output
    assert _json(student)["ok"] is False
    assert (out / "index.html").read_bytes() == before

    (tmp_path / "revised-solutions.json").write_text('{"secret": 2}')
    source.write_text(WIDGET_DECK.replace("data=solutions.json", "data=revised-solutions.json"), encoding="utf-8")
    teacher = _build(runner, cli_app, source, out / "index.html", "--answer-mode", "teacher")
    assert teacher.exit_code == 0, teacher.output
    assert _manifest(out)["complete"] is False
    assert (out / "solutions.json").is_file()
    before = (out / "index.html").read_bytes()
    student = _build(runner, cli_app, source, out / "index.html")
    assert student.exit_code == 1, student.output
    assert _json(student)["ok"] is False
    assert "empty output directory" in _json(student)["error"]
    assert (out / "index.html").read_bytes() == before

    clean = tmp_path / "clean"
    student = _build(runner, cli_app, source, clean / "index.html")
    assert student.exit_code == 0, student.output
    assert _manifest(clean)["complete"] is True
    assert not (clean / "solutions.json").exists() and not (clean / "revised-solutions.json").exists()
