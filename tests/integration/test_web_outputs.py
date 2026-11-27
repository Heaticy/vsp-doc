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
    source = _write(tmp_path, "title: 测试\nprofile: beamer\ntheme: simple\naspectratio: 43")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json"])
    assert result.exit_code == 0, result.output
    payload = _json(result)
    assert payload["ok"] is True
    deck = tmp_path / "input-web"
    html = (deck / "index.html").read_text(encoding="utf-8")
    assert '<html lang="zh-CN"' in html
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
