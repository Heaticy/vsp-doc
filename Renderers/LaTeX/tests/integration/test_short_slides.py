import pytest

from hypolatex.convert import ConversionError, convert_markdown


@pytest.mark.parametrize("theme", ["plain", "simple"])
@pytest.mark.parametrize("setting,has_cover", [("", True), ("title_page: true\n", True), ("title_page: false\n", False)])
def test_cover_switch_preserves_default_and_document_title(tmp_path, theme, setting, has_cover):
    source = tmp_path / "short.md"
    source.write_text(f"---\nprofile: beamer\ntheme: {theme}\ntitle: Short report\n{setting}---\n### Result\nEvidence.\n")
    output = source.with_suffix(".tex")
    convert_markdown(source, output)
    tex = output.read_text()
    body = tex.split(r"\begin{document}", 1)[1]
    cover = r"\ExperimentTitle" if theme == "simple" else r"\frame[plain]{\titlepage}"
    assert (cover in body) == has_cover
    assert "Short report" in tex
    assert "Evidence." in body


def test_invalid_cover_switch_is_rejected(tmp_path):
    source = tmp_path / "invalid.md"
    source.write_text("---\nprofile: beamer\ntitle_page: maybe\n---\n### Result\nEvidence.\n")
    with pytest.raises(ConversionError, match="title_page must be a bool"):
        convert_markdown(source, source.with_suffix(".tex"))
