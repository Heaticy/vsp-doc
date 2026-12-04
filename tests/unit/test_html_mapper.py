"""L2 HTML mapper contracts that need no external tools."""
import json
import threading
import urllib.request

import pytest

from hypodoc import serve, web_slides
from hypodoc.html_render import HtmlRenderError, HtmlRenderer, RenderContext


def div(name, blocks=(), identifier="", **attributes):
    return {"t": "Div", "c": [[identifier, [name], list(attributes.items())], list(blocks)]}


def para(text):
    return {"t": "Para", "c": [{"t": "Str", "c": text}]}


def task(state, text):
    return [{"t": "Plain", "c": [{"t": "Str", "c": "\u2612" if state else "\u2610"}, {"t": "Space"},
                                 {"t": "Str", "c": text}]}]


def render(tmp_path, blocks, **options):
    (tmp_path / "doc.md").write_text("# doc\n")
    context = RenderContext(source=tmp_path / "doc.md", target=tmp_path, **options)
    renderer = HtmlRenderer(context)
    renderer.collect_targets(blocks)
    return renderer.blocks(blocks), context


def test_student_mode_drops_answers_and_solutions(tmp_path):
    blocks = [div("question", [para("Q?")]), div("answer", [para("SECRET-A")]), div("solution", [para("SECRET-S")])]
    student, _ = render(tmp_path, blocks, answer_mode="student")
    teacher, _ = render(tmp_path, blocks, answer_mode="teacher")
    assert "SECRET" not in student and "Q?" in student
    assert "SECRET-A" in teacher and "SECRET-S" in teacher


def test_checkbox_choice_question_maps_to_letters(tmp_path):
    choices = {"t": "BulletList", "c": [task(True, "two"), task(False, "four")]}
    blocks = [div("qa", [para("Prime?"), choices], identifier="q1", kind="single-choice")]
    student, _ = render(tmp_path, blocks, answer_mode="student", lang="en")
    teacher, _ = render(tmp_path, blocks, answer_mode="teacher", lang="en")
    assert '<ol class="hypo-choices" type="A"><li>two</li><li>four</li></ol>' in student
    assert "Answer" not in student and "\u2612" not in student
    assert "<p>Answer: A</p>" in teacher


def test_controlled_table_hides_yaml_config(tmp_path):
    table = {"t": "Table", "c": [["", [], []], [None, []], [[{"t": "AlignDefault"}, {"t": "ColWidthDefault"}]],
                                 [["", [], []], []], [[["", [], []], 0, [], [[["", [], []], [
                                     [["", [], []], {"t": "AlignDefault"}, 1, 1, [{"t": "Plain", "c": [{"t": "Str", "c": "cell"}]}]]]]]]],
                                 [["", [], []], []]]}
    config = {"t": "CodeBlock", "c": [["", ["yaml"], []], "type: comparison\ncaption: Hidden"]}
    html, _ = render(tmp_path, [div("table", [config, table], caption="Visible")], lang="en")
    assert "type: comparison" not in html and "yaml" not in html
    assert "hypo-table-comparison" in html and "Table 1</span> Visible" in html and "<td>cell</td>" in html


def test_unknown_blocks_unwrap_with_warning_and_math_is_marked(tmp_path):
    math = {"t": "Para", "c": [{"t": "Math", "c": [{"t": "InlineMath"}, "a^2"]}, {"t": "Space"},
                               {"t": "Math", "c": [{"t": "DisplayMath"}, "b"]}]}
    html, context = render(tmp_path, [div("mystery", [para("kept")]), math])
    assert "kept" in html and "mystery" not in html
    assert any(d.code == "IGNORED_DIRECTIVE" for d in context.diagnostics)
    assert '<span class="math inline">\\(a^2\\)</span>' in html
    assert '<span class="math display">\\[b\\]</span>' in html


def test_generic_widget_host_and_optional_prefix(tmp_path):
    widget = div("web", [para("fallback")], widget="clock", step="2")
    plain, _ = render(tmp_path, [widget])
    prefixed, _ = render(tmp_path, [widget], widget_prefix="si-")
    assert plain == ('<div class="hypo-widget" data-widget="clock" data-step="2">'
                     '<div class="hypo-widget-fallback"><p>fallback</p></div></div>')
    assert '<si-clock step="2" hidden></si-clock>' in prefixed
    with pytest.raises(HtmlRenderError):
        render(tmp_path, [div("web", [], widget="Bad Name")])


def test_theme_component_template_fills_variant_defaults(tmp_path):
    # The LaTeX template already falls back to the variant defaults; the HTML one must too.
    components = {"box": {"variants": {"default": {"defaults": {"pad": "3mm"},
                                                   "html_template": '<i style="--pad:${pad}">${content}</i>'}}}}
    plain, _ = render(tmp_path, [div("box", [para("x")])], theme_config={"components": components})
    padded, _ = render(tmp_path, [div("box", [para("x")], pad="1.5mm")], theme_config={"components": components})
    assert '<i style="--pad:3mm"><p>x</p></i>' in plain
    assert '<i style="--pad:1.5mm"><p>x</p></i>' in padded


def test_missing_asset_fails_closed_unless_placeholders_allowed(tmp_path):
    figure = div("figure", src="missing.png", caption="cap")
    with pytest.raises(HtmlRenderError):
        render(tmp_path, [figure])
    html, context = render(tmp_path, [figure], allow_placeholders=True)
    assert "hypo-placeholder" in html
    assert [d.code for d in context.diagnostics] == ["MISSING_ASSET"]


def test_web_settings_merge_and_validate(tmp_path):
    (tmp_path / "web").mkdir()
    (tmp_path / "web/theme.json").write_text(json.dumps({"widget_tag_prefix": "si-", "scripts": ["a.js"]}))
    settings = web_slides.web_settings(tmp_path, {"web": {"styles": ["x.css"], "scripts": ["old.js"]}})
    assert settings == {"styles": ["x.css"], "scripts": ["a.js"], "widget_tag_prefix": "si-"}
    (tmp_path / "web/theme.json").write_text(json.dumps({"widget_tag_prefix": "<script>"}))
    with pytest.raises(web_slides.WebSlidesError):
        web_slides.web_settings(tmp_path, {})
    assert web_slides.web_settings("simple", {}) == {}


def test_preview_server_serves_html(tmp_path):
    (tmp_path / "index.html").write_text("<p>hello preview</p>")
    server, url = serve.make_server(tmp_path / "index.html", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert url.endswith("/index.html")
        with urllib.request.urlopen(url, timeout=5) as response:
            assert b"hello preview" in response.read()
    finally:
        server.shutdown()
        server.server_close()


def test_watch_snapshot_tracks_resources_but_not_outputs(tmp_path):
    source = tmp_path / "talk.md"
    source.write_text("# x")
    (tmp_path / "figure.png").write_bytes(b"png")
    (tmp_path / "talk.pdf").write_bytes(b"pdf")
    (tmp_path / "talk-web").mkdir()
    (tmp_path / "talk-web/index.html").write_text("x")
    (tmp_path / "notes.txt").write_text("ignored")
    assert set(serve.snapshot([source])) == {source.resolve(), (tmp_path / "figure.png").resolve()}
    calls = []
    serve.watch([source], calls.append, once=True)
    assert calls == [source.resolve()]
