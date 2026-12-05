"""Browser decks in the tech theme: theme switches, base layering, sizes and font subsets."""
import json
import re
import shutil
import subprocess
from html import unescape

import pytest

from hypodoc import web_fonts

pytestmark = pytest.mark.skipif(shutil.which("pandoc") is None, reason="Pandoc is required")

FRONT = ('title: "组合逻辑"\nsubtitle: "从真值表到电路"\nshort_title: "SI100B"\nshort_subtitle: "Tutorial 1"\n'
         'author: "李超凡"\ninstitute: "SIST"\nemail: "a@b.cn"\ndate: "2026"\nprofile: beamer\n'
         'aspectratio: "169"\nsection_dividers: true\nsubsection_dividers: true\nclosing: "有问题欢迎提问"\n')
BODY = "# 第一章\n\n## 小节\n\n### 正文\n\n- 一项 `code`\n\n![图](dot.png){width=50mm}\n"


def _build(runner, cli_app, tmp_path, theme="tech", extra=""):
    (tmp_path / "dot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    source = tmp_path / "deck.md"
    source.write_text("---\n" + FRONT + f"theme: {theme}\n" + extra + "---\n\n" + BODY, encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert result.exit_code == 0, result.output
    return out, (out / "index.html").read_text(encoding="utf-8")


def test_tech_switches_shape_cover_footer_dividers_and_closing(runner, cli_app, tmp_path):
    out, html = _build(runner, cli_app, tmp_path)
    assert re.search(r'<div class="hypo-speaker"><p class="hypo-speaker-label">Speaker</p>'
                     r'<p class="hypo-speaker-name">李超凡</p><p class="hypo-speaker-detail">SIST</p>'
                     r'<p class="hypo-speaker-email">a@b.cn</p><p class="hypo-speaker-date">2026</p></div>', html)
    assert ('<span class="hypo-foot-title">SI100B</span><span class="hypo-foot-sep" aria-hidden="true">|</span>'
            '<span class="hypo-foot-mid">Tutorial 1</span>') in html
    assert '<p class="hypo-divider-number">01</p><h2>第一章</h2>' in html
    assert '<h2>小节</h2><p class="hypo-divider-parent">第一章</p>' in html
    assert re.search(r'data-kind="closing">.*<h2>Thank You</h2><p class="hypo-closing-note">有问题欢迎提问</p>', html)
    # page numbers count content frames only, as the footer and the PDF do
    assert 'data-index="1" data-total="1"' in html and "1 / 1" in html
    assert '<script src="vendor/deck-nav.js"></script>' in html and (out / "vendor/deck-nav.js").is_file()
    assert json.loads(re.search(r"window.HypoDeckConfig = (\{.*?\});", html).group(1))["nav"]["back"] == "../"
    assert (out / "theme/tech.css").is_file() and (out / "theme/crest-dark.svg").is_file()
    assert not (out / "theme/theme.json").exists()
    # 50 mm at 12 px/mm
    assert 'style="width:600px"' in html or "width:600px" in html


def test_frontmatter_back_link_overrides_theme(runner, cli_app, tmp_path):
    _, html = _build(runner, cli_app, tmp_path, extra="web:\n  back: false\n")
    assert json.loads(re.search(r"window.HypoDeckConfig = (\{.*?\});", html).group(1))["nav"]["back"] is None


def test_external_theme_layers_over_tech_base(runner, cli_app, tmp_path):
    theme = tmp_path / "course"
    (theme / "web").mkdir(parents=True)
    (theme / "theme.json").write_text(json.dumps({"base": "tech"}))
    (theme / "theme.tex").write_text("% bridge")
    (theme / "web/course.css").write_text(".x{}")
    (theme / "web/theme.json").write_text(json.dumps({"styles": ["course.css"], "speaker_label": "",
                                                      "nav": {"back": "/courses/"}}))
    _, html = _build(runner, cli_app, tmp_path, theme="./course")
    tech, course = html.index('href="theme/tech.css"'), html.index('href="theme/course.css"')
    assert tech < course
    assert "hypo-speaker-label" not in html and "hypo-speaker-name" in html
    assert json.loads(re.search(r"window.HypoDeckConfig = (\{.*?\});", html).group(1))["nav"]["back"] == "/courses/"


def test_tech_switches_are_off_for_an_external_theme_without_base(runner, cli_app, tmp_path):
    theme = tmp_path / "course"
    theme.mkdir()
    (theme / "theme.tex").write_text("% standalone theme")
    out, html = _build(runner, cli_app, tmp_path, theme="./course")
    for marker in ("hypo-speaker", "hypo-foot-mid", "hypo-divider-number", "deck-nav", "fonts/fonts.css"):
        assert marker not in html
    assert not (out / "fonts").exists()


@pytest.mark.skipif(shutil.which("kpsewhich") is None or shutil.which("fc-match") is None,
                    reason="TeX Live and fontconfig are required")
def test_font_subsets_cover_the_page(tmp_path):
    try:
        web_fonts._load("fc", "Noto Sans CJK SC:style=Regular")
        web_fonts._load("kpse", "lmsans10-regular.otf")
    except web_fonts.WebFontsError:
        pytest.skip("Latin Modern or Noto Sans CJK SC is not installed")
    (tmp_path / "app.js").write_text("label = '跳页 ✗'", encoding="utf-8")
    index = tmp_path / "index.html"
    index.write_text('<html><body><p>组合逻辑 ≥ ⊕ α “引号” … a ⋅ b</p><code>x·y</code>'
                     '<script src="app.js"></script></body></html>', encoding="utf-8")
    assert web_fonts.subset_fonts(index) == set()
    css = (tmp_path / "fonts/fonts.css").read_text(encoding="utf-8")
    for stem in ("lmsans8-regular", "lmsans9-regular", "lmsans10-regular", "lmsans12-regular", "lmsans17-regular",
                 "lmsans10-bold", "lmmono8-regular", "lmmono9-regular", "lmmono10-regular", "lmmono12-regular",
                 "noto-sans-sc-regular", "noto-sans-sc-bold", "symbols"):
        assert (tmp_path / f"fonts/{stem}.woff2").is_file() and f"{stem}.woff2" in css
    # one family per optical size; Bold has a single size, which every size's family uses
    assert css.count("src:url(lmsans10-bold.woff2)") == len(web_fonts.SANS_SIZES)
    assert '--hypo-font-sans-9:"HypoDoc LM Sans 9","HypoDoc Symbols","HypoDoc Noto Sans SC",sans-serif' in css
    assert "--hypo-font-mono:var(--hypo-font-mono-10)" in css
    assert "U+8DF3" in css.upper()  # 跳, from the script
    assert all((tmp_path / "fonts" / name).is_file() for name in web_fonts.LICENSES)


TABLE = ("### 表格\n\n::: {.table}\n```yaml\ncolumns: [{width: 0.2}, {weight: 1}, {weight: 3}]\n```\n\n"
         "| A | B | C |\n| :-- | :-: | :-- |\n| 1 | 2 | 3 |\n:::\n\n"
         "::: {.table width=\"60%\"}\n```yaml\ncolumns: [{width: 0.15}, {width: 0.35}]\n```\n\n"
         "| X | Y |\n| -- | -- |\n| 1 | 2 |\n:::\n\n| P | Q |\n| -- | -- |\n| 1 | 2 |\n")


def test_table_columns_follow_the_yaml_widths_as_in_the_pdf(runner, cli_app, tmp_path):
    source = tmp_path / "deck.md"
    source.write_text("---\nprofile: beamer\ntheme: tech\n---\n\n" + TABLE, encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out)])
    assert result.exit_code == 0, result.output
    html = (out / "index.html").read_text(encoding="utf-8")

    def colgroup(table: int) -> tuple[str, list[str]]:
        found = re.findall(r'<table class="[^"]*" style="width:([^"]+)"><colgroup>(.*?)</colgroup>', html)[table]
        return found[0], re.findall(r'<col style="width:([^"]+)">', found[1])

    colsep = "* var(--hypo-table-colsep)"
    # 0.92 of the line, as the slides filter; a width column is its share plus colsep on both sides (tblr Q[wd]);
    # the weighted ones (X[1], X[3]) split what is left of the line once every column's colseps are taken out
    assert colgroup(0) == (f"calc(92cqw + 0 {colsep})",
                           [f"calc(20cqw + 2 {colsep})", f"calc(18cqw + 0.5 {colsep})", f"calc(54cqw + -2.5 {colsep})"])
    # fixed columns only: the table is as wide as they are, whatever its width
    assert colgroup(1) == (f"calc(50cqw + 4 {colsep})", [f"calc(15cqw + 2 {colsep})", f"calc(35cqw + 2 {colsep})"])
    # a plain Markdown table: equal columns over 0.92 of the line
    assert colgroup(2)[1] == [f"calc(46cqw + 0 {colsep})"] * 2
    assert '<td style="text-align:center">2</td>' in html


def _chromium():
    return next((shutil.which(name) for name in ("chromium", "chromium-browser", "google-chrome") if shutil.which(name)),
                None)


@pytest.mark.skipif(_chromium() is None, reason="Chromium is required")
def test_tech_type_keeps_last_lines_and_short_cells_together():
    from importlib import resources
    from urllib.parse import quote

    script = resources.files("hypodoc").joinpath("resources/web/themes/tech/tech-type.js").read_text(encoding="utf-8")
    # A column 24.5 characters wide: the paragraph's last line would hold "z" alone. A 50 px table column, as the
    # renderer sizes it: "ab cd" would wrap there although the other column has room to give.
    page = ("<!doctype html><html><head><meta charset=utf-8><style>"
            "body{margin:0;font:20px/1.5 monospace}.tech-keep{white-space:nowrap}</style></head><body>"
            "<div class='reveal'><div class='slides'><section class='hypo-slide'><div class='hypo-slide-content'>"
            "<p id=p style='width:24.5ch'>" + "x" * 20 + " " + "y" * 10 + " " + "y" * 12 + " z</p>"
            "<table style='width:300px;border-collapse:collapse'><colgroup><col style='width:50px'>"
            "<col style='width:250px'></colgroup><tr><td id=cell style='padding:0'>ab cd</td><td>" + "w " * 10
            + "</td></tr></table>"
            "</div></section></div></div><script>window.Reveal={isReady:()=>true,on(){}};</script>"
            "<script>" + script + "</script><script>document.fonts.ready.then(()=>setTimeout(()=>{"
            "document.title=JSON.stringify({kept:document.querySelector('#p .tech-keep')?.textContent,"
            "cell:document.getElementById('cell').classList.contains('tech-keep')})},0))</script></body></html>")
    result = subprocess.run([_chromium(), "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000",
                             "--dump-dom", "data:text/html;charset=utf-8," + quote(page)],
                            capture_output=True, text=True, timeout=120)
    state = json.loads(unescape(re.search(r"<title>(.*?)</title>", result.stdout, re.S).group(1)))
    # the last line takes the whole word before "z", so it is long enough; "ab cd" stays on one line
    assert state == {"kept": "y" * 12 + " z", "cell": True}


@pytest.mark.skipif(_chromium() is None or shutil.which("fc-match") is None, reason="Chromium and fontconfig are required")
def test_tech_sets_adjacent_chinese_punctuation_full_width_as_xecjk():
    from importlib import resources
    from urllib.parse import quote

    if "NotoSansCJK" not in subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans CJK SC"],
                                            capture_output=True, text=True).stdout:
        pytest.skip("Noto Sans CJK SC is not installed")
    css = resources.files("hypodoc").joinpath("resources/web/themes/tech/tech.css").read_text(encoding="utf-8")
    # six full ems, as in the PDF; Chromium's default spacing would halve the "）" before "。" (550 px)
    page = ("<!doctype html><html><head><meta charset=utf-8><style>" + css
            + ":root{--hypo-font-sans:'Noto Sans CJK SC'}span{font-size:100px;white-space:nowrap}</style></head>"
            "<body><div class='reveal'><span id=a>（箭头）。卡</span></div><script>document.fonts.ready.then(()=>"
            "{document.title=String(document.getElementById('a').getBoundingClientRect().width)})</script></body></html>")
    result = subprocess.run([_chromium(), "--headless=new", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=3000",
                             "--dump-dom", "data:text/html;charset=utf-8," + quote(page)],
                            capture_output=True, text=True, timeout=120)
    assert float(re.search(r"<title>(.*?)</title>", result.stdout).group(1)) == pytest.approx(600, abs=1)


@pytest.mark.skipif(shutil.which("xelatex") is None or shutil.which("pdftocairo") is None,
                    reason="xelatex and pdftocairo are required")
def test_external_diagram_preamble_extends_the_tech_one(runner, cli_app, tmp_path):
    theme = tmp_path / "course"
    (theme / "web").mkdir(parents=True)
    (theme / "theme.json").write_text(json.dumps({"base": "tech"}))
    (theme / "theme.tex").write_text("% bridge")
    # TechInk comes from the tech preamble; the theme only adds an alias for it
    (theme / "web/diagram-preamble.tex").write_text("\\colorlet{CourseInk}{TechInk}\n")
    source = tmp_path / "deck.md"
    source.write_text("---\nprofile: beamer\ntheme: ./course\n---\n\n### Diagram\n\n```{=latex}\n"
                      "\\begin{tikzpicture}\\draw[CourseInk] (0,0) -- (1,1);\\end{tikzpicture}\n```\n",
                      encoding="utf-8")
    out = tmp_path / "out"
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "-o", str(out), "--json"])
    assert result.exit_code == 0, result.output
    html = (out / "index.html").read_text(encoding="utf-8")
    assert '<img class="hypo-tikz"' in html and "hypo-tikz-source" not in html
