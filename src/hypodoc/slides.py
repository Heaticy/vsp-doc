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
_FENCE_RE = re.compile(r"^\s*(```+|~~~+)")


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


def _parse_body(body: str, options: SlideOptions) -> list[_Frame | _Heading]:
    events: list[_Frame | _Heading] = []
    current_frame: _Frame | None = None
    section: str | None = None
    last_title: str | None = None
    title_run_count = 0
    context_changed = False
    pending_new_frame = False
    in_fence = False

    def finish_current_frame() -> None:
        nonlocal current_frame
        if current_frame is None:
            return
        _validate_frame(current_frame)
        events.append(current_frame)
        current_frame = None

    for raw_line in body.splitlines():
        line = raw_line.rstrip()
        fence_match = _FENCE_RE.match(line)
        if fence_match is not None:
            if current_frame is None and line.strip():
                if last_title is None or context_changed:
                    _raise_missing_frame_title(section)
                current_frame = _inherit_frame(
                    last_title, title_run_count, options
                )
                title_run_count += 1
                pending_new_frame = False
            if current_frame is not None:
                current_frame.lines.append(line)
            in_fence = not in_fence
            continue

        if not in_fence:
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
                if level == 2:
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
                if level == 3:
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

        if not line.strip() and current_frame is None:
            continue

        if current_frame is None:
            if last_title is None or context_changed:
                _raise_missing_frame_title(section)
            current_frame = _inherit_frame(last_title, title_run_count, options)
            title_run_count += 1
            pending_new_frame = False

        current_frame.lines.append(line)

    if pending_new_frame and current_frame is None:
        if last_title is None or context_changed:
            _raise_missing_frame_title(section)
        current_frame = _inherit_frame(last_title, title_run_count, options)

    finish_current_frame()
    return events


def _inherit_frame(
    title: str,
    title_run_count: int,
    options: SlideOptions,
) -> _Frame:
    next_count = title_run_count + 1
    if next_count > options.frame_title_inheritance_limit:
        raise SlidesError(
            f"Cannot inherit frame title {title!r} beyond "
            f"limit {options.frame_title_inheritance_limit}."
        )
    return _Frame(
        title=_continued_title(title, next_count, options),
        lines=[],
    )


def _continued_title(title: str, count: int, options: SlideOptions) -> str:
    if options.continued_title_style == "suffix":
        return f"{title} {count}/{options.frame_title_inheritance_limit}"
    if options.continued_title_style == "none":
        return title
    return f"{title} (continued {count}/{options.frame_title_inheritance_limit})"


def _validate_frame(frame: _Frame) -> None:
    if not any(line.strip() for line in frame.lines):
        raise SlidesError(f"Empty frame {frame.title!r} is not allowed.")


def _raise_missing_frame_title(section: str | None) -> None:
    if section is None:
        raise SlidesError("Missing non-inferable frame title before frame content.")
    raise SlidesError(
        f"Missing non-inferable frame title after section {section!r} context change."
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
