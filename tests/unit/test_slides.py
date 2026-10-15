"""Slide structure lint and image normalization; no external tools required."""

import re
import textwrap

import pytest

from hypodoc.slides import SlidesError, normalize_slides_markdown


def normalize(tmp_path, markdown: str) -> str:
    path = tmp_path / "deck.md"
    path.write_text(textwrap.dedent(markdown).lstrip(), encoding="utf-8")
    return str(normalize_slides_markdown(path))


def frame_titles(markdown: str) -> list[str]:
    titles, in_fence = [], False
    for line in markdown.splitlines():
        if re.match(r"^\s*(```|~~~)", line):
            in_fence = not in_fence
        elif not in_fence and line.startswith("### "):
            titles.append(line)
    return titles


@pytest.mark.parametrize("markdown,fragments", [
    ("## Orphan\n\n### Frame\n\nBody.\n", ("h2", "h1")),
    ("### First\n\nA.\n\n---\n\n---\n\n### Next\n\nB.\n", ("empty", "frame")),
    ("# Background\n\n### Motivation\n\nA.\n\n# Results\n\n---\n\nNo title.\n", ("frame title", "results")),
    ("---\nprofile: beamer\nframe_title_inheritance_limit: 1\n---\n\n### Topic\n\nA.\n\n---\n\nB.\n\n---\n\nC.\n",
     ("inherit", "limit")),
    ("### Busy\n\n" + "\n".join(f"- Item {i}: " + "long sentence. " * 8 for i in range(80)) + "\n",
     ("overfull", "frame")),
])
def test_structure_errors_name_the_problem(tmp_path, markdown, fragments):
    with pytest.raises(SlidesError) as excinfo:
        normalize(tmp_path, markdown)
    message = str(excinfo.value).lower()
    assert all(fragment in message for fragment in fragments)


def test_separator_continues_previous_frame_title(tmp_path):
    titles = frame_titles(normalize(tmp_path, "# Analysis\n\n### Result\n\nA.\n\n---\n\nB.\n"))
    assert titles[0] == "### Result"
    assert len(titles) == 2 and titles[1].startswith("### Result") and titles[1] != titles[0]


def test_fenced_code_is_not_structure(tmp_path):
    markdown = normalize(tmp_path, """
        # Demo

        ### Code

        ```markdown
        # Not A Section
        ### Not A Frame
        ---
        ![Chart](chart.png){width=50% stretch=true}
        ```

        After.
        """)
    assert frame_titles(markdown) == ["### Code"]
    assert "![Chart](chart.png){width=50% stretch=true}" in markdown
    assert r"\includegraphics" not in markdown


@pytest.mark.parametrize("line,expected", [
    ("![A](a.png){width=50% stretch=true}", r"\includegraphics[width=0.50\textwidth]{a.png}"),
    ("![](a.png){width=62%}", r"\includegraphics[width=0.62\linewidth,height=0.75\textheight,keepaspectratio]{a.png}"),
    ("![](a.png)", r"\includegraphics[width=\linewidth,height=0.75\textheight,keepaspectratio]{a.png}"),
    ("![Chart](a.png){width=50%}", None),
    ("![](a.png){width=5%} inline icon.", None),
])
def test_lone_images_are_fitted_to_the_frame(tmp_path, line, expected):
    markdown = normalize(tmp_path, f"### Image\n\n{line}\n")
    if expected is None:
        assert r"\includegraphics" not in markdown
    else:
        assert expected in markdown
