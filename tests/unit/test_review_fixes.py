"""Regression tests for the rearch review findings that need no TeX toolchain."""
import json
import os
from pathlib import Path
import threading
import urllib.error
import urllib.request

import pytest

from hypodoc import build, serve, slide_resources, web_slides
from hypodoc.html_render import HtmlRenderError, HtmlRenderer, RenderContext, safe_theme_path


def div(classes, blocks=(), identifier="", **attributes):
    classes = [classes] if isinstance(classes, str) else list(classes)
    return {"t": "Div", "c": [[identifier, classes, list(attributes.items())], list(blocks)]}


def para(text):
    return {"t": "Para", "c": [{"t": "Str", "c": text}]}


def table(caption="", identifier=""):
    cell = [["", [], []], {"t": "AlignDefault"}, 1, 1, [{"t": "Plain", "c": [{"t": "Str", "c": "cell"}]}]]
    caption_blocks = [{"t": "Plain", "c": [{"t": "Str", "c": caption}]}] if caption else []
    return {"t": "Table", "c": [[identifier, [], []], [None, caption_blocks],
                                [[{"t": "AlignDefault"}, {"t": "ColWidthDefault"}]],
                                [["", [], []], []], [[["", [], []], 0, [], [[["", [], []], [cell]]]]],
                                [["", [], []], []]]}


def link(target):
    return {"t": "Para", "c": [{"t": "Link", "c": [["", [], []], [], ["#" + target, ""]]}]}


def render(tmp_path, blocks, **options):
    (tmp_path / "doc.md").write_text("# doc\n")
    context = RenderContext(source=tmp_path / "doc.md", target=tmp_path, **options)
    renderer = HtmlRenderer(context)
    renderer.collect_targets(blocks)
    return renderer.blocks(blocks), context


# ---- P0-1 takeover snapshot ----------------------------------------------------
def _bridge(tmp_path):
    theme = tmp_path / "bridge"
    theme.mkdir()
    (theme / "theme.json").write_text("{}")
    (theme / "logo.png").write_bytes(b"logo")
    return theme


def test_takeover_snapshot_refuses_symlinked_intermediate_directory(tmp_path):
    theme = _bridge(tmp_path)
    outside = tmp_path / "secret"
    outside.mkdir()
    (outside / "key.txt").write_text("SECRET")
    os.symlink(outside, theme / "linked")
    with pytest.raises(ValueError, match="symlink"):
        slide_resources.export(tmp_path, theme, files=("linked/*.txt",))


@pytest.mark.parametrize("pattern", ["../secret/*", "/etc/hostname"])
def test_takeover_snapshot_refuses_patterns_outside_theme(tmp_path, pattern):
    theme = _bridge(tmp_path)
    (tmp_path / "secret").mkdir()
    (tmp_path / "secret/key.txt").write_text("SECRET")
    with pytest.raises(ValueError, match="inside the theme"):
        slide_resources.export(tmp_path, theme, files=(pattern,))


def test_takeover_snapshot_contains_only_declared_files(tmp_path):
    theme = _bridge(tmp_path)
    (theme / "huge-repo-file.sty").write_text("x")
    target = slide_resources.export(tmp_path, theme, files=("*.png",))
    names = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
    assert "theme/logo.png" in names and "theme/theme.json" in names
    assert "theme/huge-repo-file.sty" not in names
    assert slide_resources.export(tmp_path, theme, files=("*.png",)) == target


def test_concurrent_retry_keeps_declared_files(tmp_path, monkeypatch):
    theme = _bridge(tmp_path)
    (theme / "huge-repo-file.sty").write_text("x")
    calls = []
    real_export = slide_resources.export

    def spy(parent, selected, files=None):
        calls.append(files)
        return real_export(parent, selected, files=files)

    real_rename = Path.rename

    def racing_rename(self, target):
        if self.name == "payload" and not Path(target).exists():
            real_rename(self, target)
            raise OSError("raced")
        return real_rename(self, target)

    monkeypatch.setattr(slide_resources, "export", spy)
    monkeypatch.setattr(Path, "rename", racing_rename)
    result = real_export(tmp_path, theme, files=("*.png",))
    assert calls == [("*.png",)]
    assert not (result / "theme/huge-repo-file.sty").exists()


# ---- P0-2 --keep-temp --------------------------------------------------------------
def test_keep_temp_never_copies_pdf_or_overwrites_user_files(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "document.pdf").write_bytes(b"UNCHECKED")
    (work / "document.tex").write_text("generated")
    (work / "document.log").write_text("log")
    destination = tmp_path / "out"
    destination.mkdir()
    (destination / "document.tex").write_text("USER")
    target = destination / "layout.pdf"
    kept = build._keep_work_dir(work, destination, exclude_names=frozenset({"document.pdf"}),
                                protected_paths=(tmp_path / "layout.md", target), label="layout")
    assert (destination / "document.tex").read_text() == "USER"
    assert not (destination / "document.pdf").exists() and not target.exists()
    assert kept.parent == destination and kept.name.startswith("layout-debug-")
    assert (kept / "document.tex").read_text() == "generated" and not (kept / "document.pdf").exists()


def test_keep_temp_reuses_its_own_directory(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "main.log").write_text("one")
    keep = tmp_path / "keep"
    assert build._keep_work_dir(work, keep) == keep.resolve()
    (work / "main.log").write_text("two")
    assert build._keep_work_dir(work, keep) == keep.resolve()
    assert (keep / "main.log").read_text() == "two"


# ---- P1-1 / P1-5 / P1-6 / P1-7 html_render -------------------------------------------
@pytest.mark.parametrize("classes", [["answer", "web-only"], ["web-only", "solution"], ["web-only", "answer"]])
def test_student_html_hides_web_only_answers(tmp_path, classes):
    html, _ = render(tmp_path, [div(classes, [para("SECRET")])], answer_mode="student")
    assert "SECRET" not in html
    teacher, _ = render(tmp_path, [div(classes, [para("SECRET")])], answer_mode="teacher")
    assert "SECRET" in teacher


def test_table_numbering_counts_wrapper_once_and_skips_hidden(tmp_path):
    blocks = [
        div("answer", [div("table", [table()], identifier="hidden", caption="Hidden")]),
        div("pdf-only", [table("Print only", "p")]),
        div("table", [table()], identifier="t1", caption="First"),
        div("table", [table()], identifier="t2", caption="Second"),
        link("t2"),
    ]
    html, context = render(tmp_path, blocks, lang="en", answer_mode="student")
    assert "Table 1</span> First" in html and "Table 2</span> Second" in html
    assert '<a class="hypo-ref" href="#t2">Table 2</a>' in html
    assert "Table 3" not in html and not context.diagnostics


def test_answer_before_choices_still_gets_letters(tmp_path):
    choices = div("choices", [div("choice", [para("one")], identifier="c1"),
                              div("choice", [para("two")], identifier="c2")])
    answer = div("answer", [para("because")], choices="c2")
    blocks = [div("qa", [para("Pick"), answer, choices], identifier="q", kind="single-choice")]
    html, _ = render(tmp_path, blocks, lang="en", answer_mode="teacher")
    assert "<p>Answer: B</p>" in html and "?" not in html


def test_answer_with_unknown_choice_fails_like_pdf(tmp_path):
    choices = div("choices", [div("choice", [para("one")], identifier="c1")])
    blocks = [div("qa", [choices, div("answer", [], choices="nope")], identifier="q", kind="single-choice")]
    with pytest.raises(HtmlRenderError, match="unknown selected choice: nope"):
        render(tmp_path, blocks, lang="en", answer_mode="teacher")


def test_note_references_resolve_in_html(tmp_path):
    blocks = [div("note", [para("body")], identifier="n1"), link("n1")]
    html, context = render(tmp_path, blocks, lang="en")
    assert 'id="n1"' in html and '<a class="hypo-ref" href="#n1">Note 1</a>' in html
    assert not context.diagnostics


# ---- P1-4 table kind ---------------------------------------------------------------
def test_table_kind_is_whitelisted_and_escaped(tmp_path):
    payload = 'x" onmouseover="alert(1)'
    html, context = render(tmp_path, [div("table", [table()], caption="C", kind=payload)], lang="en")
    assert "onmouseover" not in html and 'class="hypo-table hypo-table-default hypo-table-density-normal"' in html
    assert [d.code for d in context.diagnostics] == ["IGNORED_ATTRIBUTE"]
    config = {"t": "CodeBlock", "c": [["", ["yaml"], []], "type: '\"><script>alert(1)</script>'"]}
    html, _ = render(tmp_path, [div("table", [config, table()], caption="C")], lang="en")
    assert "<script>" not in html and "hypo-table-default" in html
    html, _ = render(tmp_path, [div("table", [table()], caption="C", kind="rubric")], lang="en")
    assert "hypo-table-rubric" in html


# ---- P1-12 remote URLs in offline single-file HTML --------------------------------
def test_offline_html_rejects_remote_images(tmp_path):
    image = {"t": "Para", "c": [{"t": "Image", "c": [["", [], []], [], ["https://example.com/a.png", ""]]}]}
    with pytest.raises(HtmlRenderError, match="not a remote URL"):
        render(tmp_path, [image], inline_assets=True)
    html, context = render(tmp_path, [image], inline_assets=True, allow_placeholders=True)
    assert "https://example.com" not in html.replace(">https://example.com/a.png<", "")
    assert "<img" not in html and [d.code for d in context.diagnostics] == ["MISSING_ASSET"]
    data = {"t": "Para", "c": [{"t": "Image", "c": [["", [], []], [], ["data:image/png;base64,AA==", ""]]}]}
    assert 'src="data:image/png;base64,AA=="' in render(tmp_path, [data], inline_assets=True)[0]
    deck, _ = render(tmp_path, [image])
    assert 'src="https://example.com/a.png"' in deck


# ---- P1-3 theme path containment ----------------------------------------------------
def test_safe_theme_path_rejects_escapes(tmp_path):
    theme = tmp_path / "theme"
    (theme / "web").mkdir(parents=True)
    (tmp_path / "secret.png").write_bytes(b"secret")
    os.symlink(tmp_path / "secret.png", theme / "logo.png")
    for bad in ("../secret.png", "/etc/hostname", "logo.png"):
        with pytest.raises(HtmlRenderError):
            safe_theme_path(theme, bad)
    (theme / "web/ok.css").write_text("x")
    assert safe_theme_path(theme, "web/ok.css") == theme / "web/ok.css"


def test_theme_logo_and_html_asset_cannot_escape(tmp_path):
    theme = tmp_path / "theme"
    theme.mkdir()
    (tmp_path / "secret.png").write_bytes(b"secret")
    os.symlink(tmp_path / "secret.png", theme / "card.png")
    config = {"components": {"card": {"html_asset": "card.png"}}}
    with pytest.raises(HtmlRenderError):
        render(tmp_path, [div("card", [para("x")])], theme_dir=theme, theme_config=config)
    context = RenderContext(source=tmp_path / "doc.md", target=tmp_path / "out", theme_dir=theme)
    with pytest.raises(HtmlRenderError):
        HtmlRenderer(context).asset("../secret.png", theme_asset=True)


def test_copy_theme_web_refuses_outside_symlinks(tmp_path):
    theme = tmp_path / "theme"
    (theme / "web").mkdir(parents=True)
    (theme / "web/theme.css").write_text("ok")
    (tmp_path / "private.txt").write_text("secret")
    os.symlink(tmp_path / "private.txt", theme / "web/leak.txt")
    with pytest.raises(web_slides.WebSlidesError, match="outside"):
        web_slides._copy_theme_web(theme, tmp_path / "out", [])
    assert not (tmp_path / "out/leak.txt").exists()
    os.unlink(theme / "web/leak.txt")
    os.symlink(tmp_path, theme / "web/dir")
    with pytest.raises(web_slides.WebSlidesError, match="outside"):
        web_slides._copy_theme_web(theme, tmp_path / "out2", [])


# ---- P1-11 web settings types --------------------------------------------------------
@pytest.mark.parametrize("web,field", [
    ({"styles": None}, "styles"), ({"styles": "a.css"}, "styles"), ({"scripts": [1]}, "scripts"),
    ({"exclude_globs": None}, "exclude_globs"), ({"logo": 3}, "logo"), ({"logo_light": []}, "logo_light"),
    ({"palette": None}, "palette"), ({"levels": 1}, "levels"), ({"styles": ["../x.css"]}, "styles"),
])
def test_web_settings_reject_wrong_types(tmp_path, web, field):
    with pytest.raises(web_slides.WebSlidesError, match=field):
        web_slides.web_settings(tmp_path, {"web": web})


def test_web_settings_reject_non_object_sections(tmp_path):
    with pytest.raises(web_slides.WebSlidesError, match="'web'"):
        web_slides.web_settings(tmp_path, {"web": ["x"]})
    (tmp_path / "web").mkdir()
    (tmp_path / "web/theme.json").write_text(json.dumps({"web": None}))
    with pytest.raises(web_slides.WebSlidesError, match="'web'"):
        web_slides.web_settings(tmp_path, {})


# ---- P1-2 publish clears stale managed files -------------------------------------
def test_publish_removes_stale_managed_files_and_keeps_user_files(tmp_path):
    deck = tmp_path / "deck"
    first, second = tmp_path / "s1", tmp_path / "s2"
    for stage, names in ((first, ["index.html", "assets/aaaaaaaaaaaa-answer.png", "vendor/x.js"]),
                         (second, ["index.html", "vendor/x.js"])):
        for name in names:
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
            (stage / name).write_text(stage.name)
    deck.mkdir()
    (deck / "README.txt").write_text("mine")
    web_slides._publish(first, deck, "index.html")
    assert (deck / "assets/aaaaaaaaaaaa-answer.png").is_file()
    web_slides._publish(second, deck, "index.html")
    assert not (deck / "assets").exists()
    assert (deck / "index.html").read_text() == "s2" and (deck / "README.txt").read_text() == "mine"


def test_publish_cleans_legacy_assets_without_manifest(tmp_path):
    deck = tmp_path / "deck"
    (deck / "assets").mkdir(parents=True)
    (deck / "assets/0123456789ab-answer.png").write_text("old")
    (deck / "assets/user-photo.png").write_text("mine")
    stage = tmp_path / "stage"
    stage.mkdir()
    (stage / "index.html").write_text("new")
    web_slides._publish(stage, deck, "index.html")
    assert not (deck / "assets/0123456789ab-answer.png").exists()
    assert (deck / "assets/user-photo.png").is_file()
    manifest = json.loads((deck / web_slides.MANIFEST).read_text())
    assert manifest == {"version": 2, "complete": False, "pages": {"index.html": ["index.html"]}}


# ---- P1-10 watch / P2-1 preview -------------------------------------------------------
def test_watch_tracks_tex_source_itself(tmp_path):
    source = tmp_path / "paper.tex"
    source.write_text("x")
    (tmp_path / "paper.pdf").write_bytes(b"pdf")
    assert source.resolve() in serve.snapshot([source])
    md = tmp_path / "talk.md"
    md.write_text("x")
    (tmp_path / "talk.tex").write_text("generated")
    assert (tmp_path / "talk.tex").resolve() not in serve.snapshot([md])


def _get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, b""


def test_preview_single_file_does_not_expose_siblings(tmp_path):
    (tmp_path / "notes.html").write_text("<p>student</p>")
    (tmp_path / "notes.md").write_text("SECRET SOURCE")
    (tmp_path / "notes-teacher.html").write_text("SECRET ANSWERS")
    (tmp_path / "sub").mkdir()
    server, url = serve.make_server(tmp_path / "notes.html", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        root = url.rsplit("/", 1)[0]
        assert _get(url) == (200, b"<p>student</p>")
        assert _get(root + "/")[0] == 200
        for path in ("/notes.md", "/notes-teacher.html", "/sub/", "/../notes.md", "/notes.html/../notes.md"):
            assert _get(root + path)[0] == 404, path
    finally:
        server.shutdown()
        server.server_close()


def test_preview_directory_serves_deck_assets(tmp_path):
    (tmp_path / "index.html").write_text("deck")
    (tmp_path / "vendor").mkdir()
    (tmp_path / "vendor/a.js").write_text("js")
    server, url = serve.make_server(tmp_path, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        assert _get(url + "vendor/a.js") == (200, b"js")
    finally:
        server.shutdown()
        server.server_close()


# ---- P1-11 CLI JSON errors -------------------------------------------------------
def test_build_missing_input_reports_json(runner, cli_app, tmp_path):
    result = runner.invoke(cli_app, ["build", str(tmp_path / "missing.md"), "--json"])
    assert result.exit_code == 1
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload["ok"] is False and "does not exist" in payload["error"]
    result = runner.invoke(cli_app, ["build", str(tmp_path), "--json", "--format", "html"])
    assert result.exit_code == 1 and json.loads(result.stdout.strip())["ok"] is False


def test_build_html_bad_theme_web_settings_report_json(runner, cli_app, tmp_path):
    theme = tmp_path / "mytheme"
    (theme / "web").mkdir(parents=True)
    (theme / "theme.tex").write_text("% theme\n")
    (theme / "web/theme.json").write_text(json.dumps({"styles": None}))
    source = tmp_path / "talk.md"
    source.write_text("---\nprofile: beamer\ntheme: ./mytheme\n---\n\n### Slide\n\nText\n", encoding="utf-8")
    result = runner.invoke(cli_app, ["build", str(source), "--format", "html", "--json",
                                     "-o", str(tmp_path / "deck")])
    assert result.exit_code == 1, result.output
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload["ok"] is False and "styles" in payload["error"]


# ---- recheck P0: --keep-temp ownership is content-bound ---------------------------
def test_keep_temp_does_not_overwrite_user_rewritten_file(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "document.tex").write_text("generated-1")
    keep = tmp_path / "keep"
    assert build._keep_work_dir(work, keep) == keep.resolve()
    manifest = json.loads((keep / build.KEEP_MANIFEST).read_text())
    assert isinstance(manifest, dict) and len(manifest["document.tex"]) == 64
    (keep / "document.tex").write_text("USER EXPORT")
    (work / "document.tex").write_text("generated-2")
    kept = build._keep_work_dir(work, keep, label="doc")
    assert (keep / "document.tex").read_text() == "USER EXPORT"
    assert kept.parent == keep.resolve() and kept.name.startswith(f"doc-debug-{os.getpid()}-")
    assert (kept / "document.tex").read_text() == "generated-2"


def test_keep_temp_legacy_list_manifest_is_not_trusted(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "document.tex").write_text("generated")
    keep = tmp_path / "keep"
    keep.mkdir()
    (keep / "document.tex").write_text("USER")
    (keep / build.KEEP_MANIFEST).write_text(json.dumps(["document.tex"]))
    kept = build._keep_work_dir(work, keep)
    assert (keep / "document.tex").read_text() == "USER" and kept != keep.resolve()


# ---- recheck P1: hidden blocks are pruned before every code path --------------------
def test_student_html_prunes_solution_column(tmp_path):
    blocks = [div("cols", [div("col", [para("VISIBLE")]),
                           div(["col", "solution", "web-only"], [para("SOLUTION-COLUMN")])]),
              div("grid", [div(["answer"], [para("GRID-ANSWER")])])]
    context = RenderContext(source=tmp_path / "doc.md", target=tmp_path, answer_mode="student")
    (tmp_path / "doc.md").write_text("# doc\n")
    renderer = HtmlRenderer(context)
    pruned = renderer.prune_hidden(blocks)
    assert "SOLUTION-COLUMN" not in json.dumps(pruned) and "GRID-ANSWER" not in json.dumps(pruned)
    html, _ = render(tmp_path, blocks, answer_mode="student")
    assert "VISIBLE" in html and "SOLUTION-COLUMN" not in html and "GRID-ANSWER" not in html
    teacher, _ = render(tmp_path, blocks, answer_mode="teacher")
    assert "SOLUTION-COLUMN" in teacher


# ---- recheck P1: math-only table caption is numbered once -------------------------
def test_math_only_caption_table_numbering_matches_references(tmp_path):
    math_table = table()
    math_table["c"][1][1] = [{"t": "Plain", "c": [{"t": "Math", "c": [{"t": "InlineMath"}, "x"]}]}]
    blocks = [math_table, div("table", [table()], identifier="t2", caption="Second"), link("t2")]
    html, context = render(tmp_path, blocks, lang="en")
    assert "Table 1</span> " in html and "Table 2</span> Second" in html
    assert '<a class="hypo-ref" href="#t2">Table 2</a>' in html
    assert "Table 3" not in html and not context.diagnostics


# ---- recheck P1: per-entry manifests ----------------------------------------------
def _stage(root, name, files):
    stage = root / name
    for entry, text in files.items():
        (stage / entry).parent.mkdir(parents=True, exist_ok=True)
        (stage / entry).write_text(text)
    return stage


def test_publish_keeps_sibling_entry_pages(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    web_slides._publish(_stage(tmp_path, "a1", {"a.html": "a", "assets/a-only.png": "a", "vendor/x.js": "x"}),
                        out, "a.html")
    web_slides._publish(_stage(tmp_path, "b1", {"b.html": "b", "assets/b-only.png": "b", "vendor/x.js": "x"}),
                        out, "b.html")
    assert (out / "a.html").read_text() == "a" and (out / "b.html").read_text() == "b"
    assert (out / "assets/a-only.png").is_file() and (out / "assets/b-only.png").is_file()
    web_slides._publish(_stage(tmp_path, "a2", {"a.html": "a2"}), out, "a.html")
    assert not (out / "assets/a-only.png").exists()
    assert (out / "vendor/x.js").is_file() and (out / "assets/b-only.png").is_file()
    assert (out / "b.html").read_text() == "b"
    web_slides._publish(_stage(tmp_path, "b2", {"b.html": "b2"}), out, "b.html")
    assert not (out / "vendor").exists() and not (out / "assets").exists()
    manifests = json.loads((out / web_slides.MANIFEST).read_text())
    assert manifests == {"version": 2, "complete": True, "pages": {"a.html": ["a.html"], "b.html": ["b.html"]}}


def test_publish_migrates_legacy_single_manifest(tmp_path):
    out = tmp_path / "out"
    (out / "assets").mkdir(parents=True)
    (out / "index.html").write_text("old")
    (out / "assets/answer.png").write_text("old")
    (out / web_slides.LEGACY_MANIFEST).write_text(json.dumps(["assets/answer.png", "index.html"]))
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    assert not (out / "assets/answer.png").exists() and not (out / web_slides.LEGACY_MANIFEST).exists()
    assert json.loads((out / web_slides.MANIFEST).read_text()) == {
        "version": 2, "complete": False, "pages": {"index.html": ["index.html"]}}


# ---- recheck P1: student build refuses untrusted old decks --------------------------
def test_student_target_without_manifest_is_refused(tmp_path):
    out = tmp_path / "deck"
    out.mkdir()
    web_slides._check_student_target(out, "index.html")
    (out / "notes.txt").write_text("mine")
    web_slides._check_student_target(out, "index.html")
    (out / "index.html").write_text("old teacher deck")
    (out / "solutions.json").write_text("SECRET")
    with pytest.raises(web_slides.WebSlidesError, match="empty output directory"):
        web_slides._check_student_target(out, "index.html")
    (out / web_slides.MANIFEST).write_text(json.dumps(
        {"version": 2, "complete": True, "pages": {"index.html": ["index.html", "solutions.json"]}}))
    web_slides._check_student_target(out, "index.html")


# ---- recheck P1: manifest provenance ------------------------------------------------
def test_publish_into_clean_directory_writes_complete_v2_manifest(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "README.txt").write_text("mine")
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "x", "vendor/x.js": "x"}), out, "index.html")
    manifest = json.loads((out / web_slides.MANIFEST).read_text())
    assert manifest == {"version": 2, "complete": True, "pages": {"index.html": ["index.html", "vendor/x.js"]}}
    web_slides._check_student_target(out, "index.html")


@pytest.mark.parametrize("trace", ["index.html", "other.HTM", "vendor/old.js", "theme/a.css", "assets/a.png"])
def test_publish_over_unmanifested_deck_traces_is_incomplete(tmp_path, trace):
    out = tmp_path / "out"
    (out / trace).parent.mkdir(parents=True, exist_ok=True)
    (out / trace).write_text("old")
    assert web_slides._has_deck_traces(out, "index.html")
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    assert json.loads((out / web_slides.MANIFEST).read_text())["complete"] is False
    web_slides._publish(_stage(tmp_path, "s2", {"index.html": "newer"}), out, "index.html")
    assert json.loads((out / web_slides.MANIFEST).read_text())["complete"] is False
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")


def test_has_deck_traces_ignores_user_files_and_empty_folders(tmp_path):
    out = tmp_path / "out"
    assert not web_slides._has_deck_traces(out, "index.html")
    (out / "vendor/empty").mkdir(parents=True)
    (out / "notes.txt").write_text("mine")
    assert not web_slides._has_deck_traces(out, "index.html")
    (out / "page.html").symlink_to(out / "missing.html")
    assert web_slides._has_deck_traces(out, "index.html")


def test_migrating_legacy_manifest_is_incomplete_and_removes_it(tmp_path):
    out = tmp_path / "out"
    (out / "vendor").mkdir(parents=True)
    (out / "index.html").write_text("old")
    (out / "vendor/hypodeck.js").write_text("old")
    (out / "solutions.json").write_text("SECRET")
    (out / web_slides.LEGACY_MANIFEST).write_text(json.dumps(["index.html", "vendor/hypodeck.js"]))
    state = web_slides._load_manifest_state(out)
    assert state == web_slides._ManifestState({"index.html": ["index.html", "vendor/hypodeck.js"]}, complete=False)
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    assert not (out / web_slides.LEGACY_MANIFEST).exists() and not (out / "vendor").exists()
    assert json.loads((out / web_slides.MANIFEST).read_text()) == {
        "version": 2, "complete": False, "pages": {"index.html": ["index.html"]}}
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")


@pytest.mark.parametrize("legacy", ["not json", json.dumps({"index.html": ["index.html"]})])
def test_malformed_legacy_manifest_is_incomplete(tmp_path, legacy):
    out = tmp_path / "out"
    out.mkdir()
    (out / web_slides.LEGACY_MANIFEST).write_text(legacy)
    assert web_slides._load_manifest_state(out) == web_slides._ManifestState({}, complete=False)
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")


def test_unversioned_manifest_loads_as_incomplete(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / web_slides.MANIFEST).write_text(json.dumps({"index.html": ["index.html", "solutions.json"]}))
    state = web_slides._load_manifest_state(out)
    assert state == web_slides._ManifestState({"index.html": ["index.html", "solutions.json"]}, complete=False)
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    assert json.loads((out / web_slides.MANIFEST).read_text())["complete"] is False


@pytest.mark.parametrize("payload", [
    "not json",
    json.dumps(["index.html"]),
    json.dumps({"version": 99, "complete": True, "pages": {"index.html": ["index.html"]}}),
    json.dumps({"version": 2, "complete": "yes", "pages": {"index.html": ["index.html"]}}),
    json.dumps({"version": 2, "complete": True, "pages": ["index.html"]}),
    json.dumps({"version": 2, "pages": {"index.html": ["index.html"]}}),
    json.dumps({"version": None, "complete": ["x"], "pages": ["y"]}),
])
def test_malformed_versioned_manifest_is_incomplete(tmp_path, payload):
    out = tmp_path / "out"
    out.mkdir()
    (out / web_slides.MANIFEST).write_text(payload)
    assert web_slides._load_manifest_state(out) == web_slides._ManifestState({}, complete=False)
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    manifest = json.loads((out / web_slides.MANIFEST).read_text())
    assert manifest == {"version": 2, "complete": False, "pages": {"index.html": ["index.html"]}}


def test_complete_manifest_with_legacy_manifest_present_is_incomplete(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / web_slides.MANIFEST).write_text(json.dumps(
        {"version": 2, "complete": True, "pages": {"index.html": ["index.html"]}}))
    web_slides._check_student_target(out, "index.html")
    (out / web_slides.LEGACY_MANIFEST).symlink_to(out / "elsewhere.json")
    assert web_slides._load_manifest_state(out).complete is False
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")
    (out / web_slides.LEGACY_MANIFEST).unlink()
    (out / web_slides.LEGACY_MANIFEST).write_text(json.dumps(["index.html"]))
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")


def test_symlinked_manifest_is_incomplete_and_not_replaced(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    target = tmp_path / "outside.json"
    target.write_text(json.dumps({"version": 2, "complete": True, "pages": {}}))
    (out / web_slides.MANIFEST).symlink_to(target)
    assert web_slides._load_manifest_state(out) == web_slides._ManifestState({}, complete=False)
    with pytest.raises(web_slides.WebSlidesError, match="non-file output path"):
        web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    assert json.loads(target.read_text())["complete"] is True


# ---- recheck P1: published files keep normal permissions ----------------------------
def test_publish_files_are_world_readable_under_umask_022(tmp_path):
    previous = os.umask(0o022)
    try:
        out = tmp_path / "out"
        out.mkdir()
        web_slides._publish(_stage(tmp_path, "s1", {"index.html": "one", "vendor/x.js": "x"}), out, "index.html")
        assert (out / "index.html").stat().st_mode & 0o777 == 0o644
        assert (out / "vendor/x.js").stat().st_mode & 0o777 == 0o644
        os.chmod(out / "index.html", 0o664)
        web_slides._publish(_stage(tmp_path, "s2", {"index.html": "two"}), out, "index.html")
        assert (out / "index.html").stat().st_mode & 0o777 == 0o664
    finally:
        os.umask(previous)


# ---- recheck P1: strict v2 manifest entries -----------------------------------------
@pytest.mark.parametrize("manifest", [
    {"version": 2, "complete": True, "pages": {"index.html": None}},
    {"version": 2, "complete": True, "pages": {"index.html": ["index.html", 123]}},
    {"version": 2, "complete": True, "pages": {"index.html": ["index.html", "../secret.json"]}},
    {"version": 2, "complete": True, "pages": {"index.html": []}},
    {"version": 2, "complete": True, "pages": {}},
    {"version": 2, "complete": True, "pages": {"../bad.html": ["../bad.html"]}},
    {"version": 2, "complete": True, "pages": {"index.html": ["index.html"]}, "extra": 1},
    {"version": True, "complete": True, "pages": {"index.html": ["index.html"]}},
    {"version": 2.0, "complete": True, "pages": {"index.html": ["index.html"]}},
])
def test_invalid_v2_manifest_entries_are_incomplete(tmp_path, manifest):
    out = tmp_path / "out"
    out.mkdir()
    (out / "index.html").write_text("old")
    (out / web_slides.MANIFEST).write_text(json.dumps(manifest))
    assert web_slides._load_manifest_state(out).complete is False
    with pytest.raises(web_slides.WebSlidesError, match="empty output directory") as caught:
        web_slides._check_student_target(out, "index.html")
    assert "cannot be proven absent" in str(caught.value)


@pytest.mark.parametrize("kind", ["file", "symlink"])
def test_student_target_refuses_untracked_existing_index(tmp_path, kind):
    out = tmp_path / "out"
    out.mkdir()
    (out / web_slides.MANIFEST).write_text(json.dumps(
        {"version": 2, "complete": True, "pages": {"other.html": ["other.html"]}}))
    assert web_slides._load_manifest_state(out).complete is True
    web_slides._check_student_target(out, "index.html")
    if kind == "file":
        (out / "index.html").write_text("old teacher deck")
    else:
        (out / "index.html").symlink_to(out / "missing.html")
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "index.html")
    with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent"):
        web_slides._check_student_target(out, "other.html")


def test_publish_over_untracked_existing_index_is_incomplete(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "other.html").write_text("other")
    (out / "index.html").write_text("old teacher deck")
    (out / "solutions.json").write_text("SECRET")
    (out / web_slides.MANIFEST).write_text(json.dumps(
        {"version": 2, "complete": True, "pages": {"other.html": ["other.html"]}}))
    web_slides._publish(_stage(tmp_path, "s", {"index.html": "new"}), out, "index.html")
    manifest = json.loads((out / web_slides.MANIFEST).read_text())
    assert manifest == {"version": 2, "complete": False,
                        "pages": {"index.html": ["index.html"], "other.html": ["other.html"]}}
    for name in ("index.html", "other.html"):
        with pytest.raises(web_slides.WebSlidesError, match="cannot be proven absent") as caught:
            web_slides._check_student_target(out, name)
        assert "empty output directory" in str(caught.value)


def test_publish_new_named_page_beside_tracked_page_stays_complete(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "a.html").write_text("a")
    (out / "notes.txt").write_text("mine")
    (out / web_slides.MANIFEST).write_text(json.dumps(
        {"version": 2, "complete": True, "pages": {"a.html": ["a.html"]}}))
    web_slides._publish(_stage(tmp_path, "s", {"b.html": "b"}), out, "b.html")
    manifest = json.loads((out / web_slides.MANIFEST).read_text())
    assert manifest == {"version": 2, "complete": True, "pages": {"a.html": ["a.html"], "b.html": ["b.html"]}}
    web_slides._check_student_target(out, "a.html")
    web_slides._check_student_target(out, "b.html")


# ---- recheck P1: publish pre-flights every target before mutating -------------------
def _published_deck(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    web_slides._publish(_stage(tmp_path, "s0", {"index.html": "old", "assets/x.png": "old-x",
                                                "assets/stale.png": "stale"}), out, "index.html")
    return out


def _snapshot(out):
    return {path.relative_to(out).as_posix(): path.read_bytes()
            for path in sorted(out.rglob("*")) if path.is_file() and not path.is_symlink()}


@pytest.mark.parametrize("kind", ["dir", "symlink"])
def test_publish_refuses_bad_manifest_path_before_mutation(tmp_path, kind):
    out = _published_deck(tmp_path)
    (out / web_slides.MANIFEST).unlink()
    if kind == "dir":
        (out / web_slides.MANIFEST).mkdir()
    else:
        (out / web_slides.MANIFEST).symlink_to(tmp_path / "elsewhere.json")
    before = _snapshot(out)
    with pytest.raises(web_slides.WebSlidesError, match="non-file output path"):
        web_slides._publish(_stage(tmp_path, "s1", {"index.html": "new", "assets/x.png": "new-x"}),
                            out, "index.html")
    assert _snapshot(out) == before
    assert (out / "index.html").read_bytes() == b"old" and (out / "assets/x.png").read_bytes() == b"old-x"


@pytest.mark.parametrize("entry", ["assets/x.png", "index.html"])
@pytest.mark.parametrize("kind", ["dir", "symlink"])
def test_publish_refuses_bad_target_before_mutation(tmp_path, entry, kind):
    out = _published_deck(tmp_path)
    target = out / entry
    target.unlink()
    if kind == "dir":
        target.mkdir()
        (target / "keep.txt").write_text("keep")
    else:
        target.symlink_to(tmp_path / "outside.txt")
    before = _snapshot(out)
    with pytest.raises(web_slides.WebSlidesError, match="non-file output path"):
        web_slides._publish(_stage(tmp_path, "s1", {"index.html": "new", "assets/x.png": "new-x"}),
                            out, "index.html")
    assert _snapshot(out) == before
    assert (out / "assets/stale.png").read_bytes() == b"stale"
    assert not (tmp_path / "outside.txt").exists()
