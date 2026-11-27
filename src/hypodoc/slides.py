"""Slides DSL option resolution and normalization."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
import os
import re
from typing import Any

from hypodoc.configuration import (
    ConfigurationError,
    optional_scalar,
    split_frontmatter as split_yaml_frontmatter,
)


class SlidesError(ValueError):
    """Raised when slide options or slide structure are invalid."""


_OPTION_NAMES = (
    "title_page",
    "section_dividers",
    "subsection_dividers",
    "frame_title_inheritance_limit",
    "continued_title_style",
    "strict_structure",
)
_CONTINUED_TITLE_STYLES = ("subtle", "suffix", "none")
_HEADING_RE = re.compile(r"^(?P<level>#{1,6})\s+(?P<title>.*?)\s*$")
_FENCE_RE = re.compile(r"^\s{0,3}(`{3,}|~{3,})(.*)$")
_DIV_FENCE_RE = re.compile(r"^\s{0,3}(:{3,})\s*(.*)$")
_TRAILING_ATTRS_RE = re.compile(r"^(?P<title>.*?)(?P<attrs>\s*\{[^{}]*\})?\s*$")
_CJK_RE = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")


@dataclass(frozen=True)
class SlideOptions(Mapping[str, object]):
    """Resolved options for the AI-friendly slides Markdown contract."""

    title_page: bool = True
    section_dividers: bool = True
    subsection_dividers: bool = False
    frame_title_inheritance_limit: int = 3
    continued_title_style: str = "subtle"
    strict_structure: bool = True

    def __post_init__(self) -> None:
        if self.frame_title_inheritance_limit < 1:
            raise SlidesError("frame_title_inheritance_limit must be a positive int.")
        if self.continued_title_style not in _CONTINUED_TITLE_STYLES:
            supported = ", ".join(_CONTINUED_TITLE_STYLES)
            raise SlidesError(
                "continued_title_style must be one of: " f"{supported}."
            )

    def __getitem__(self, key: str) -> object:
        if key not in _OPTION_NAMES:
            raise KeyError(key)
        return getattr(self, key)

    def __iter__(self) -> Iterator[str]:
        return iter(_OPTION_NAMES)

    def __len__(self) -> int:
        return len(_OPTION_NAMES)


class NormalizedSlides(str):
    """String result with attribute access for callers that prefer objects."""

    @property
    def markdown(self) -> str:
        return str(self)

    @property
    def normalized_markdown(self) -> str:
        return str(self)


@dataclass
class _Frame:
    title: str
    lines: list[str]
    continuation: int = 1


@dataclass(frozen=True)
class _Heading:
    level: int
    title: str


def resolve_slide_options(input_path: Path | str | os.PathLike[str]) -> SlideOptions:
    """Resolve slide options from flat YAML frontmatter scalar values."""

    text = Path(input_path).expanduser().resolve().read_text(encoding="utf-8")
    frontmatter, _ = _split_frontmatter(text)
    return _options_from_mapping(frontmatter)


def normalize_slides_markdown(
    input_path_or_text: Path | str | os.PathLike[str],
    options: SlideOptions | Mapping[str, Any] | None = None,
) -> NormalizedSlides:
    """Normalize slides Markdown and fail fast on unsafe slide structure."""

    text = _read_input_text(input_path_or_text)
    frontmatter, body = _split_frontmatter(text)
    resolved_options = (
        _coerce_options(options) if options is not None else _options_from_mapping(frontmatter)
    )
    events = _parse_body(body, resolved_options)
    normalized = _render_events(events)
    return NormalizedSlides(normalized)


def _read_input_text(input_path_or_text: Path | str | os.PathLike[str]) -> str:
    if isinstance(input_path_or_text, os.PathLike):
        return Path(input_path_or_text).expanduser().resolve().read_text(encoding="utf-8")

    candidate = Path(input_path_or_text).expanduser()
    if "\n" not in input_path_or_text and candidate.exists():
        return candidate.resolve().read_text(encoding="utf-8")

    return input_path_or_text


def _options_from_mapping(values: Mapping[str, str]) -> SlideOptions:
    kwargs: dict[str, object] = {}
    if "title_page" in values:
        kwargs["title_page"] = _parse_bool("title_page", values["title_page"])
    if "section_dividers" in values:
        kwargs["section_dividers"] = _parse_bool(
            "section_dividers", values["section_dividers"]
        )
    if "subsection_dividers" in values:
        kwargs["subsection_dividers"] = _parse_bool(
            "subsection_dividers", values["subsection_dividers"]
        )
    if "frame_title_inheritance_limit" in values:
        kwargs["frame_title_inheritance_limit"] = _parse_positive_int(
            "frame_title_inheritance_limit", values["frame_title_inheritance_limit"]
        )
    if "continued_title_style" in values:
        kwargs["continued_title_style"] = _parse_choice(
            "continued_title_style",
            values["continued_title_style"],
            _CONTINUED_TITLE_STYLES,
        )
    if "strict_structure" in values:
        kwargs["strict_structure"] = _parse_bool(
            "strict_structure", values["strict_structure"]
        )
    return SlideOptions(**kwargs)


def _coerce_options(options: SlideOptions | Mapping[str, Any]) -> SlideOptions:
    if isinstance(options, SlideOptions):
        return options
    return SlideOptions(
        title_page=bool(options.get("title_page", True)),
        section_dividers=bool(options.get("section_dividers", True)),
        subsection_dividers=bool(options.get("subsection_dividers", False)),
        frame_title_inheritance_limit=int(
            options.get("frame_title_inheritance_limit", 3)
        ),
        continued_title_style=str(options.get("continued_title_style", "subtle")),
        strict_structure=bool(options.get("strict_structure", True)),
    )


def _frame_level(body: str) -> int:
    """3 when the deck uses ### frames; 2 for a # / ## only outline."""

    fence: str | None = None
    has_h3 = has_h2 = False
    for raw_line in body.splitlines():
        match = _FENCE_RE.match(raw_line)
        if match and (fence is None or _closes_fence(raw_line, fence)):
            fence = None if fence is not None else match.group(1)
            continue
        if fence is not None:
            continue
        heading = _HEADING_RE.match(raw_line.rstrip())
        if heading:
            level = len(heading.group("level"))
            has_h3 = has_h3 or level == 3
            has_h2 = has_h2 or level == 2
    return 2 if has_h2 and not has_h3 else 3


def _closes_fence(line: str, fence: str) -> bool:
    stripped = line.strip()
    return (
        len(stripped) >= len(fence)
        and set(stripped) == {fence[0]}
    )


def _parse_body(body: str, options: SlideOptions) -> list[_Frame | _Heading]:
    events: list[_Frame | _Heading] = []
    current_frame: _Frame | None = None
    section: str | None = None
    last_title: str | None = None
    title_run_count = 0
    context_changed = False
    pending_new_frame = False
    fence: str | None = None
    div_depth = 0
    frame_level = _frame_level(body)
    english = not _CJK_RE.search(body)

    def finish_current_frame() -> None:
        nonlocal current_frame
        if current_frame is None:
            return
        _validate_frame(current_frame)
        events.append(current_frame)
        current_frame = None

    def open_continuation() -> None:
        nonlocal current_frame, title_run_count, pending_new_frame
        if last_title is None or context_changed:
            _raise_missing_frame_title(section, frame_level)
        title_run_count += 1
        if title_run_count > options.frame_title_inheritance_limit:
            raise SlidesError(
                f"Cannot inherit frame title {last_title!r} beyond "
                f"limit {options.frame_title_inheritance_limit}."
            )
        current_frame = _Frame(title=last_title, lines=[], continuation=title_run_count)
        pending_new_frame = False

    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        fence_match = _FENCE_RE.match(line)
        if fence is not None:
            if _closes_fence(line, fence):
                fence = None
            current_frame.lines.append(line)
            continue
        if fence_match is not None:
            if current_frame is None:
                open_continuation()
            fence = fence_match.group(1)
            current_frame.lines.append(line)
            continue

        div_match = _DIV_FENCE_RE.match(line)
        if div_match is None and div_depth == 0:
            heading_match = _HEADING_RE.match(line)
            if heading_match is not None:
                level = len(heading_match.group("level"))
                title = heading_match.group("title").strip()
                if level == 1:
                    finish_current_frame()
                    section = title
                    last_title = None
                    title_run_count = 0
                    context_changed = True
                    pending_new_frame = False
                    events.append(_Heading(level=1, title=title))
                    continue
                if level == 2 and frame_level == 3:
                    if section is None and options.strict_structure:
                        raise SlidesError(
                            f"H2 subsection {title!r} requires a preceding H1 section."
                        )
                    finish_current_frame()
                    last_title = None
                    title_run_count = 0
                    context_changed = True
                    pending_new_frame = False
                    events.append(_Heading(level=2, title=title))
                    continue
                if level == frame_level:
                    finish_current_frame()
                    current_frame = _Frame(title=title, lines=[])
                    last_title = title
                    title_run_count = 1
                    context_changed = False
                    pending_new_frame = False
                    continue

            if line.strip() == "---":
                if pending_new_frame and current_frame is None:
                    raise SlidesError(
                        f"Empty frame after separator near title {last_title!r}."
                    )
                finish_current_frame()
                pending_new_frame = True
                continue

        if div_match is not None:
            rest = div_match.group(2).strip()
            if rest:
                div_depth += 1
            elif div_depth > 0:
                div_depth -= 1

        if not line.strip() and current_frame is None:
            continue

        if current_frame is None:
            open_continuation()

        current_frame.lines.append(line)

    if pending_new_frame and current_frame is None:
        open_continuation()

    finish_current_frame()
    _apply_continued_titles(events, options, english)
    return events


def _apply_continued_titles(events: list[_Frame | _Heading], options: SlideOptions, english: bool) -> None:
    """Number continued frames against the actual run length: (续 2/3)."""

    runs: list[list[_Frame]] = []
    for event in events:
        if not isinstance(event, _Frame):
            continue
        if event.continuation > 1 and runs and runs[-1][0].title == event.title:
            runs[-1].append(event)
        else:
            runs.append([event])
    for run in runs:
        if len(run) == 1:
            continue
        for index, frame in enumerate(run[1:], start=2):
            frame.title = _continued_title(frame.title, index, len(run), options, english)


def _continued_title(title: str, count: int, total: int, options: SlideOptions, english: bool = False) -> str:
    match = _TRAILING_ATTRS_RE.match(title)
    base, attrs = match.group("title").rstrip(), match.group("attrs") or ""
    if options.continued_title_style == "none":
        return title
    if options.continued_title_style == "suffix":
        return f"{base} {count}/{total}{attrs}"
    marker = f"(continued {count}/{total})" if english else f"（续 {count}/{total}）"
    return f"{base} {marker}{attrs}"


def _validate_frame(frame: _Frame) -> None:
    if not any(line.strip() for line in frame.lines):
        raise SlidesError(f"Empty frame {frame.title!r} is not allowed.")


def _raise_missing_frame_title(section: str | None, frame_level: int = 3) -> None:
    marker = "#" * frame_level
    if section is None:
        raise SlidesError(
            "Missing non-inferable frame title before frame content. "
            f"每页幻灯片需要一个 `{marker} 页标题`；请在正文前加上页标题。"
        )
    hint = (
        f"正文不能直接写在 `#`/`##` 章节标题下；请在 `{section}` 之后加一行 `### 页标题`。"
        if frame_level == 3 else
        f"请在 `{section}` 之后加一行 `## 页标题` 再写正文。"
    )
    raise SlidesError(
        f"Missing non-inferable frame title after section {section!r} context change. {hint}"
    )


def _render_events(events: list[_Frame | _Heading]) -> str:
    output: list[str] = []
    seen_frame = False

    for event in events:
        if isinstance(event, _Heading):
            _append_block(output, f"{'#' * event.level} {event.title}")
            continue

        if seen_frame:
            _append_block(output, "---")
        _append_block(output, f"### {event.title}")
        _append_block(output, "\n".join(_trim_blank_lines(event.lines)))
        seen_frame = True

    if not output:
        return ""
    return "\n".join(output).strip() + "\n"


def _append_block(output: list[str], block: str) -> None:
    block = block.strip("\n")
    if not block:
        return
    if output and output[-1] != "":
        output.append("")
    output.extend(block.splitlines())


def _trim_blank_lines(lines: list[str]) -> list[str]:
    start = 0
    end = len(lines)
    while start < end and not lines[start].strip():
        start += 1
    while end > start and not lines[end - 1].strip():
        end -= 1
    return lines[start:end]


def _split_frontmatter(text: str) -> tuple[dict[str, str], str]:
    try:
        metadata, body = split_yaml_frontmatter(text)
        values = {
            key: value
            for key in _OPTION_NAMES
            if (value := optional_scalar(metadata, key)) is not None
        }
        return values, body
    except ConfigurationError as exc:
        raise SlidesError(str(exc)) from exc


def _parse_bool(name: str, value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"true", "yes", "on", "1"}:
        return True
    if normalized in {"false", "no", "off", "0"}:
        return False
    raise SlidesError(f"{name} must be a bool scalar.")


def _parse_positive_int(name: str, value: str) -> int:
    try:
        parsed = int(value.strip())
    except ValueError as exc:
        raise SlidesError(f"{name} must be a positive int.") from exc
    if parsed < 1:
        raise SlidesError(f"{name} must be a positive int.")
    return parsed


def _parse_choice(name: str, value: str, choices: tuple[str, ...]) -> str:
    normalized = value.strip().lower()
    if normalized in choices:
        return normalized
    supported = ", ".join(choices)
    raise SlidesError(f"{name} must be one of: {supported}.")
