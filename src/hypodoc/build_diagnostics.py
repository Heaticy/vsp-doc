"""Keep compiler warnings observable even when latexmk exits successfully.

``collect(log, tex)`` keeps its historical signature (used by external CI
scripts). Diagnostics carry a code, the raw message, the TeX line and the
nearest frame or section title so authors can find the source.
"""
from dataclasses import dataclass
import re


@dataclass(frozen=True)
class BuildDiagnostic:
    code: str
    message: str
    tex_line: int | None = None
    frame_title: str | None = None
    page: int | None = None


# Overfull \hbox below this many points is typographic noise; strict builds
# only fail on larger horizontal overflow. Vertical overflow always fails.
HBOX_STRICT_THRESHOLD_PT = 2.0
ALWAYS_BLOCKING = {"MISSING_GLYPH", "LAYOUT_OVERFLOW", "FLOAT_TOO_LARGE"}

_LOCATION = [
    (re.compile(r"\\begin\{frame\}(?:\[[^]]*\])?\{(.+?)\}\s*$"), 0),
    (re.compile(r"\\(?:chapter|section|subsection|subsubsection)\*?\{(.+?)\}"), 0),
]
_OVERFULL = re.compile(r"^Overfull \\([hv])box \(([\d.]+)pt too (?:wide|high)\)")


def _locations(tex: str) -> list[tuple[int, str]]:
    found = []
    for line, text in enumerate(tex.splitlines(), 1):
        for pattern, _ in _LOCATION:
            match = pattern.search(text)
            if match:
                found.append((line, re.sub(r"\\label\{[^}]*\}", "", match[1]).strip("{} ")))
                break
    return found


def _nearest(locations: list[tuple[int, str]], line: int | None) -> str | None:
    if not line:
        return None
    return next((title for start, title in reversed(locations) if start <= line), None)


def _page_tracker(log: str) -> list[int]:
    """Approximate output page for every log line from ``[n]`` shipout marks."""
    pages, current = [], 1
    for raw in log.splitlines():
        pages.append(current)
        for match in re.finditer(r"\[(\d+)(?:[\s\]<{])", raw + " "):
            current = int(match[1]) + 1
    return pages


def collect(log: str, tex: str) -> tuple[BuildDiagnostic, ...]:
    locations = _locations(tex)
    pages = _page_tracker(log)
    lines = log.splitlines()
    results = []
    for index, raw in enumerate(lines):
        page = pages[index] if index < len(pages) else None
        overfull = _OVERFULL.match(raw)
        if overfull:
            location = re.search(r"(?:at lines? |line )(\d+)", raw)
            line = int(location[1]) if location else None
            amount = float(overfull[2])
            # vbox overflow and hbox overflow above the threshold keep the
            # historical LAYOUT_OVERFLOW code (external CI filters on it).
            minor = overfull[1] == "h" and amount <= HBOX_STRICT_THRESHOLD_PT
            code = "LAYOUT_OVERFLOW_MINOR" if minor else "LAYOUT_OVERFLOW"
            results.append(BuildDiagnostic(code, raw, line, _nearest(locations, line), page))
        elif raw.startswith("Missing character:"):
            results.append(BuildDiagnostic("MISSING_GLYPH", raw, page=page))
        elif raw.startswith("HYPODOC-FONT-FALLBACK:"):
            results.append(BuildDiagnostic("FONT_FALLBACK", raw.split(":", 1)[1].strip()))
        elif raw.startswith("LaTeX Font Warning:"):
            results.append(BuildDiagnostic("FONT_WARNING", raw))
        elif "Reference `" in raw and "undefined" in raw or re.search(r"Reference '[^']*' .*undefined", raw):
            match = re.search(r"Reference [`']([^'`]+)'", raw)
            line = re.search(r"input line (\d+)", raw)
            tex_line = int(line[1]) if line else None
            results.append(BuildDiagnostic("UNDEFINED_REFERENCE",
                                           f"Reference '{match[1] if match else '?'}' is undefined.",
                                           tex_line, _nearest(locations, tex_line), page))
        elif "Float too large for page" in raw:
            line = re.search(r"input line (\d+)", raw)
            tex_line = int(line[1]) if line else None
            results.append(BuildDiagnostic("FLOAT_TOO_LARGE", raw.strip(), tex_line, _nearest(locations, tex_line), page))
    return tuple(dict.fromkeys(results))


def blocking(report: tuple[BuildDiagnostic, ...]) -> list[BuildDiagnostic]:
    """Diagnostics that make ``--strict`` fail."""
    return [d for d in report if d.code in ALWAYS_BLOCKING]
