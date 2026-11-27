"""External theme selection and resource export without Pandoc or TeX."""
from pathlib import Path

import pytest

from hypodoc import slide_resources, themes


def make_theme(directory):
    directory.mkdir(parents=True)
    (directory / "theme.tex").write_text("% external theme\n", encoding="utf-8")
    return directory


@pytest.mark.parametrize("selection", ["./主题/电路", "主题/电路", "../主题/电路", "主题\\电路", "absolute"])
@pytest.mark.parametrize("use_override", [False, True])
def test_external_theme_resolves_from_source_not_cwd(tmp_path, monkeypatch, selection, use_override):
    source_dir = tmp_path / "讲义"
    source_dir.mkdir()
    if selection == "absolute":
        selection = str(tmp_path / "主题/电路")
    expected = make_theme(source_dir / Path(selection.replace("\\", "/")))
    source = source_dir / "lecture.md"
    source.write_text("---\nprofile: beamer\ntheme: " + ("simple" if use_override else selection) + "\n---\n")
    monkeypatch.chdir(tmp_path)
    assert themes.resolve_theme(source, override=selection if use_override else None,
                                document_type="beamer") == expected.resolve()


@pytest.mark.parametrize("profile", ["book", "article", None])
def test_external_themes_require_beamer(tmp_path, profile):
    with pytest.raises(themes.ThemeError, match="require profile: beamer"):
        themes.resolve_theme(tmp_path / "source.md", "./theme", profile)


@pytest.mark.parametrize("case,message", [
    ("missing", "does not exist"), ("file", "not a directory"),
    ("empty", "must contain theme.tex"), ("entry-directory", "must contain theme.tex"),
])
@pytest.mark.parametrize("command", ["convert", "build"])
def test_invalid_external_theme_fails_before_tool_lookup(tmp_path, monkeypatch, runner, cli_app, case, message, command):
    directory = tmp_path / "theme"
    if case == "file":
        directory.write_text("file")
    elif case != "missing":
        directory.mkdir()
        if case == "entry-directory":
            (directory / "theme.tex").mkdir()
    source = tmp_path / "source.md"
    source.write_text("---\nprofile: beamer\ntheme: ./theme\n---\n\n### Content\nText\n")
    monkeypatch.setenv("PATH", "")
    result = runner.invoke(cli_app, [command, str(source)])
    assert result.exit_code == 1
    assert message in result.output, result.output
    assert not source.with_suffix(".tex").exists()
    assert not source.with_suffix(".pdf").exists()


def test_external_resource_snapshot_is_portable_and_tracks_every_file(tmp_path):
    directory = make_theme(tmp_path / "主题/电路")
    assets = directory / "素材"
    assets.mkdir()
    (assets / "标记.pdf").write_bytes(b"PDF bytes")
    (assets / "child.tex").write_text("child")
    before = {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}
    target = slide_resources.export(tmp_path, directory)
    for relative, data in before.items():
        assert (target / "theme" / relative).read_bytes() == data
    assert all((target / name).is_file() for name in slide_resources.SHARED_FILES)
    assert slide_resources.export(tmp_path, directory) == target
    assert before == {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}
    (assets / "child.tex").write_text("changed")
    assert slide_resources.export(tmp_path, directory) != target
    assert (target / "theme/素材/child.tex").read_text() == "child"


@pytest.mark.parametrize("kind", ["entry", "file", "directory", "dangling"])
def test_external_theme_symlinks_are_rejected(tmp_path, kind):
    directory = make_theme(tmp_path / "theme")
    outside = make_theme(tmp_path / "outside")
    if kind == "root":
        directory = tmp_path / "link"
        directory.symlink_to(outside, target_is_directory=True)
    elif kind == "entry":
        (directory / "theme.tex").unlink()
        (directory / "theme.tex").symlink_to(outside / "theme.tex")
    else:
        destination = outside if kind == "directory" else outside / ("absent" if kind == "dangling" else "theme.tex")
        (directory / "link").symlink_to(destination)
    with pytest.raises(ValueError, match="symlink"):
        slide_resources.export(tmp_path, directory)


@pytest.mark.parametrize("kind", ["root", "ancestor"])
def test_symlinked_theme_directories_resolve_to_their_target(tmp_path, kind):
    """A symlinked theme directory (or ancestor) is fine; only the target is checked."""
    directory = make_theme(tmp_path / "actual/theme")
    link = tmp_path / "link"
    if kind == "root":
        link.symlink_to(directory)
        selection = link
    else:
        link.symlink_to(directory.parent)
        selection = link / "theme"
    assert themes.resolve_theme(tmp_path / "source.md", str(selection), "beamer") == directory.resolve()
    assert (slide_resources.export(tmp_path, selection) / "theme/theme.tex").is_file()


def test_dangling_theme_entry_is_not_a_theme(tmp_path):
    directory = make_theme(tmp_path / "actual/theme")
    entry = directory / "theme.tex"
    entry.unlink()
    entry.symlink_to(tmp_path / "absent")
    with pytest.raises(themes.ThemeError, match="theme.tex or theme.json"):
        themes.resolve_theme(tmp_path / "source.md", str(directory), "beamer")


@pytest.mark.parametrize("kind", ["root-link", "nested-link", "modified", "extra", "file"])
def test_external_export_preserves_existing_output(tmp_path, kind):
    directory = make_theme(tmp_path / "theme")
    target = slide_resources.export(tmp_path, directory)
    if kind in {"root-link", "file"}:
        original = target.with_name("original-resources")
        target.rename(original)
        if kind == "root-link":
            target.symlink_to(original)
        else:
            target.write_text("user content")
    elif kind == "nested-link":
        (target / "theme/theme.tex").unlink()
        (target / "theme/theme.tex").symlink_to(directory / "theme.tex")
    elif kind == "modified":
        (target / "theme/theme.tex").write_text("user content")
    else:
        (target / "extra.tex").write_text("user content")
    with pytest.raises(ValueError, match="symlink|modified|not a directory"):
        slide_resources.export(tmp_path, directory)
    assert (directory / "theme.tex").read_text() == "% external theme\n"


def test_external_special_files_are_rejected_without_reading(tmp_path):
    import os
    directory = make_theme(tmp_path / "theme")
    os.mkfifo(directory / "pipe")
    with pytest.raises(ValueError, match="not a regular file"):
        slide_resources.export(tmp_path, directory)
