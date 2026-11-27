"""Geometric and raster PDF audit (``hypodoc audit``).

Checks every page for:

* ``TEXT_OUT_OF_PAGE``   text block bbox outside the page (tolerance 6pt)
* ``IMAGE_OUT_OF_PAGE``  image bbox outside the page (tolerance 1pt)
* ``IMAGE_COVERS_TEXT``  a non-background image (<= 70% of the page) drawn
                         after (on top of) > 65% of a body text block
* ``BLANK_PAGE``         a page with no text, no image and almost no ink

MuPDF (``mutool draw -F stext.json`` / ``-F trace``) is preferred: the trace
keeps glyphs that lie entirely off the page. Without it the audit falls back
to Poppler (``pdftotext -bbox-layout``), which clips text at the page edge, so
it only sees partly visible overflow and checks blank pages. ``pdftoppm`` renders pages for review and for
the ink check.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET


class AuditError(RuntimeError):
    pass


@dataclass(frozen=True)
class AuditIssue:
    page: int
    code: str
    message: str
    bbox: tuple[float, float, float, float] | None = None


@dataclass
class AuditReport:
    pdf: str
    pages: int
    engine: str
    issues: list[AuditIssue] = field(default_factory=list)
    rendered: list[str] = field(default_factory=list)
    checks: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues

    def to_dict(self) -> dict:
        data = asdict(self)
        data["ok"] = self.ok
        return data


Box = tuple[float, float, float, float]


def _area(box: Box) -> float:
    return max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])


def _overlap(a: Box, b: Box) -> float:
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _outside(box: Box, page: Box, tolerance: float) -> bool:
    return (box[0] < page[0] - tolerance or box[1] < page[1] - tolerance
            or box[2] > page[2] + tolerance or box[3] > page[3] + tolerance)


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise AuditError(f"`{' '.join(command[:3])}` failed: {(result.stderr or result.stdout).strip()[:400]}")
    return result


def _mutool_geometry(pdf: Path, work: Path):
    text_json, trace = work / "text.json", work / "trace.xml"
    _run(["mutool", "draw", "-q", "-F", "stext.json", "-o", str(text_json), str(pdf)])
    _run(["mutool", "draw", "-q", "-F", "trace", "-o", str(trace), str(pdf)])
    data = json.loads(text_json.read_text(encoding="utf-8", errors="replace"))
    texts: dict[int, list[Box]] = {}
    for number, page in enumerate(data.get("pages", []), 1):
        for block in page.get("blocks", []):
            box = block.get("bbox", {})
            if block.get("type") == "text" and box.get("w", 0) > 0 and box.get("h", 0) > 0:
                texts.setdefault(number, []).append(
                    (box["x"], box["y"], box["x"] + box["w"], box["y"] + box["h"]))
    pages: list[Box] = []
    images: dict[int, list[Box]] = {}
    glyphs: dict[int, list[Box]] = {}
    # Paint order: images[n] and glyphs[n] share one monotonically increasing
    # sequence so an image is only "on top" of text it is drawn after.
    image_seq: dict[int, list[int]] = {}
    glyph_seq: dict[int, list[int]] = {}
    seq = 0
    text_matrix: tuple[float, ...] | None = None
    size = 0.0
    for line in trace.read_text(encoding="utf-8", errors="replace").splitlines():
        if "<page " in line:
            match = re.search(r'mediabox="([^"]+)"', line)
            pages.append(tuple(float(x) for x in match[1].split()) if match else (0, 0, 0, 0))
        elif "<fill_text" in line or "<stroke_text" in line:
            # stext output is clipped to the page, so glyphs placed outside it
            # are measured from the unclipped drawing trace instead.
            match = re.search(r'transform="([^"]+)"', line)
            text_matrix = tuple(float(x) for x in match[1].split()) if match else None
        elif "</fill_text>" in line or "</stroke_text>" in line:
            text_matrix = None
        elif "<span " in line:
            match = re.search(r'trm="([^"]+)"', line)
            size = abs(float(match[1].split()[0])) if match else 0.0
        elif "<g " in line and text_matrix is not None and pages:
            match = re.search(r'\bx="([^"]+)" y="([^"]+)"(?: adv="([^"]+)")?', line)
            if not match:
                continue
            a, b, c, d, e, f = text_matrix
            x, y = float(match[1]), float(match[2])
            advance = float(match[3] or 0) * size
            x0, y0 = a * x + c * y + e, b * x + d * y + f
            x1, y1 = a * (x + advance) + c * y + e, b * (x + advance) + d * y + f
            seq += 1
            glyphs.setdefault(len(pages), []).append((min(x0, x1), min(y0, y1) - size * 0.7, max(x0, x1), max(y0, y1)))
            glyph_seq.setdefault(len(pages), []).append(seq)
        elif "<fill_image" in line and pages:
            match = re.search(r'transform="([^"]+)"', line)
            if not match:
                continue
            a, b, c, d, e, f = (float(x) for x in match[1].split())
            xs = [e, a + e, c + e, a + c + e]
            ys = [f, b + f, d + f, b + d + f]
            seq += 1
            images.setdefault(len(pages), []).append((min(xs), min(ys), max(xs), max(ys)))
            image_seq.setdefault(len(pages), []).append(seq)
    return pages, texts, images, glyphs, image_seq, glyph_seq


def _text_draw_seq(text: Box, glyphs: list[Box], sequence: list[int], within: Box) -> int | None:
    """First paint step of the glyphs of ``text`` that lie under ``within``."""
    found = None
    for box, step in zip(glyphs, sequence):
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        if (text[0] - 1 <= cx <= text[2] + 1 and text[1] - 1 <= cy <= text[3] + 1
                and within[0] <= cx <= within[2] and within[1] <= cy <= within[3]):
            found = step if found is None else min(found, step)
    return found


def _poppler_geometry(pdf: Path) -> tuple[list[Box], dict[int, list[Box]]]:
    # An oversized crop box keeps text that sits outside the page.
    result = _run(["pdftotext", "-bbox-layout", "-x", "-2000", "-y", "-2000", "-W", "6000", "-H", "6000",
                   str(pdf), "-"])
    tree = ET.fromstring(result.stdout)
    pages: list[Box] = []
    texts: dict[int, list[Box]] = {}
    for element in tree.iter():
        if element.tag.endswith("}page"):
            pages.append((0.0, 0.0, float(element.attrib["width"]), float(element.attrib["height"])))
        elif element.tag.endswith("}block") and pages:
            texts.setdefault(len(pages), []).append(tuple(float(element.attrib[k]) for k in ("xMin", "yMin", "xMax", "yMax")))
    return pages, texts


def _page_count(pdf: Path) -> int:
    result = _run(["pdfinfo", str(pdf)])
    match = re.search(r"^Pages:\s+(\d+)", result.stdout, re.M)
    return int(match[1]) if match else 0


def _ink_ratio(png: Path) -> float | None:
    """Share of non-white pixels in a rendered page (grayscale PGM)."""
    data = png.read_bytes()
    match = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", data)
    if not match:
        return None
    width, height = int(match[1]), int(match[2])
    pixels = data[match.end():match.end() + width * height]
    if not pixels:
        return None
    dark = sum(1 for value in pixels if value < 235)
    return dark / len(pixels)


def audit_pdf(
    pdf_path: Path | str,
    render_dir: Path | str | None = None,
    text_tolerance: float = 6.0,
    image_tolerance: float = 1.0,
    engine: str = "auto",
) -> AuditReport:
    pdf = Path(pdf_path).expanduser().resolve()
    if not pdf.is_file():
        raise AuditError(f"PDF does not exist: {pdf}")
    for tool in ("pdfinfo", "pdftoppm"):
        if shutil.which(tool) is None:
            raise AuditError(f"{tool} was not found on PATH. Install Poppler (poppler-utils).")
    use_mutool = engine in {"auto", "mutool"} and shutil.which("mutool") is not None
    if engine == "mutool" and not use_mutool:
        raise AuditError("mutool was not found on PATH. Install MuPDF tools (mupdf-tools).")
    if not use_mutool and shutil.which("pdftotext") is None:
        raise AuditError("Neither mutool nor pdftotext is available for the audit.")
    report = AuditReport(pdf=str(pdf), pages=_page_count(pdf), engine="mutool" if use_mutool else "poppler")
    with tempfile.TemporaryDirectory(prefix="hypodoc-audit-") as name:
        work = Path(name)
        if use_mutool:
            pages, texts, images, glyphs, image_seq, glyph_seq = _mutool_geometry(pdf, work)
            report.checks = ["text-bounds", "image-bounds", "image-covers-text", "blank-page"]
        else:
            pages, texts = _poppler_geometry(pdf)
            images, glyphs, image_seq, glyph_seq = {}, {}, {}, {}
            report.checks = ["text-bounds", "blank-page"]
        for number, page in enumerate(pages, 1):
            width, height = page[2] - page[0], page[3] - page[1]
            for box in texts.get(number, []):
                if _outside(box, page, text_tolerance):
                    report.issues.append(AuditIssue(number, "TEXT_OUT_OF_PAGE",
                                                    "Text block extends outside the page.", box))
                    break
            else:
                outside = [box for box in glyphs.get(number, []) if _outside(box, page, text_tolerance)]
                if outside:
                    union = (min(b[0] for b in outside), min(b[1] for b in outside),
                             max(b[2] for b in outside), max(b[3] for b in outside))
                    report.issues.append(AuditIssue(number, "TEXT_OUT_OF_PAGE",
                                                    f"{len(outside)} glyph(s) are placed outside the page.", union))
            for box, drawn in zip(images.get(number, []), image_seq.get(number, [])):
                if _outside(box, page, image_tolerance):
                    report.issues.append(AuditIssue(number, "IMAGE_OUT_OF_PAGE",
                                                    "Image extends outside the page.", box))
                if _area(box) > width * height * 0.70:
                    continue  # page background / full-bleed artwork
                for text in texts.get(number, []):
                    if text[1] < 38 or text[3] > height - 20:
                        continue  # header/footer bands may sit on artwork
                    covered = _overlap(text, box)
                    if not (_area(text) > 0 and covered / _area(text) > 0.65):
                        continue
                    text_seq = _text_draw_seq(text, glyphs.get(number, []), glyph_seq.get(number, []), box)
                    if text_seq is None or drawn > text_seq:
                        report.issues.append(AuditIssue(
                            number, "IMAGE_COVERS_TEXT",
                            f"An image covers {100 * covered / _area(text):.0f}% of a body text block.", text))
        # Raster pass: blank pages, and optional PNG evidence.
        raster = work / "gray"
        _run(["pdftoppm", "-r", "24", "-gray", str(pdf), str(raster)])
        for pgm in sorted(work.glob("gray-*.pgm")):
            number = int(re.search(r"-(\d+)\.pgm$", pgm.name)[1])
            ink = _ink_ratio(pgm)
            if ink is not None and ink < 0.001 and not texts.get(number) and not images.get(number) \
                    and not glyphs.get(number):
                report.issues.append(AuditIssue(number, "BLANK_PAGE", "Page has (almost) no ink."))
        if render_dir is not None:
            destination = Path(render_dir).expanduser().resolve()
            destination.mkdir(parents=True, exist_ok=True)
            _run(["pdftoppm", "-r", "80", "-png", str(pdf), str(destination / pdf.stem)])
            report.rendered = sorted(str(p) for p in destination.glob(f"{pdf.stem}-*.png"))
    report.issues.sort(key=lambda issue: (issue.page, issue.code))
    return report
