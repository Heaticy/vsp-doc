from pathlib import Path

from hypodoc.convert import ConversionError, convert_markdown
from hypodoc.document_options import resolve_document_options


def test_ratio_alias_and_conflict(tmp_path):
    import pytest
    source = tmp_path / "ratio.md"
    source.write_text('---\nprofile: beamer\nsize: 4:3\n---\n### A\nText\n')
    assert resolve_document_options(source).aspectratio == "43"
    source.write_text(source.read_text().replace("size: 4:3", 'size: 4:3\naspectratio: "169"'))
    with pytest.raises(ValueError, match="conflict"):
        resolve_document_options(source)


def test_percentage_width_references_and_number_controls(tmp_path):
    source = tmp_path / "bridge.md"
    source.write_text('''---
profile: beamer
theme: simple
number_headings: true
number_figures: false
---
### Result
::: {.figure label="fig:result" src="chart.png" width="60%" caption="Result"}
:::

::: {.ref target="fig:result"}
:::
''')
    output = source.with_suffix(".tex")
    convert_markdown(source, output)
    tex = output.read_text()
    assert "0.6\\linewidth" in tex
    assert r"\HypoTypedRef{Figure}{fig:result}" in tex
    assert "1. Result" in tex
    assert r"\setbeamertemplate{caption}[default]" in tex


def test_manual_numbers_can_be_controlled_without_changing_old_default(tmp_path):
    import pytest
    source = tmp_path / "manual.md"
    source.write_text('---\nprofile: beamer\ntheme: simple\nnumber_headings: false\n---\n### 1. Existing\nText\n')
    output = source.with_suffix(".tex")
    convert_markdown(source, output)
    assert "1. Existing" in output.read_text()
    # Frames are not auto-numbered by default, so a hand-written number is
    # the author's own and must not be rejected or warned about.
    source.write_text(source.read_text().replace("number_headings: false\n", ""))
    result = convert_markdown(source, output)
    assert "1. Existing" in output.read_text()
    assert not [d for d in result.diagnostics if d.code == "MANUAL_HEADING_NUMBER"]
    source.write_text(source.read_text().replace("theme: simple\n", "theme: simple\nnumber_headings: true\n"))
    result = convert_markdown(source, output)
    assert [d for d in result.diagnostics if d.code == "MANUAL_HEADING_NUMBER"]
