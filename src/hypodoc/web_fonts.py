"""Web font subsets for a browser deck (``hypodoc web-fonts DIR``; also the ``fonts`` theme web switch).

The characters come from the final page: ``index.html`` (text, attributes,
inline scripts and styles, character references) and every local script and
stylesheet it loads, except KaTeX, which draws with its own fonts. Each face
keeps the characters of the page it has, as WOFF2:

- Latin Modern Sans Regular in each optical size, 8, 9, 10, 12 and 17, with
  Bold 10, the only Bold (XeTeX sets Bold text of any size in it), and Latin
  Modern Mono Regular 8, 9, 10 and 12 (the PDF's code face; it has no Bold, so
  one file serves both weights and the browser never fakes a bold), plus
  printable ASCII for text typed later. The tech deck's tech-type.js gives
  each element the size the PDF would set it in;
- Noto Sans CJK SC Regular and Bold, plus all CJK and full-width punctuation;
- HypoDoc Symbols: ✗ (U+2717), which none of them has, drawn as the PDF draws it.

``fonts/fonts.css`` declares each face with the ``unicode-range`` of its subset,
one family per optical size (``HypoDoc LM Sans 9``), the stacks
``--hypo-font-sans-N`` and ``--hypo-font-mono-N`` of each size and
``--hypo-font-sans`` and ``--hypo-font-mono``, those of size 10. As the tech PDF
does, the sans stack takes the middle dot · from Noto Sans CJK SC and quotes,
dashes and the ellipsis from Latin Modern Sans; the mono stack keeps Latin
Modern Mono's. The licence texts are copied alongside.
Running it again (say after adding a page element) rewrites every file.
"""
from __future__ import annotations

from html import unescape
from importlib import resources
import math
from pathlib import Path
import re
import shutil
import subprocess

STYLESHEET = "fonts/fonts.css"
ASCII = frozenset(range(0x20, 0x7F))
# Characters the tech PDF sets in the CJK face although Latin Modern Sans has them (xeCJK's middle dot), and
# the dot operator, which the PDF prints as that middle dot.
CJK_PUNCTUATION = frozenset((0xB7, 0x22C5))
# Characters none of the faces has, drawn with another character's glyph, as the PDF does (\cdot → ·).
ALIASES = {0x22C5: 0xB7}
CJK_EXTRA = frozenset((*range(0x3000, 0x3040), *range(0xFF00, 0xFFF0)))
BALLOT_X = 0x2717
SANS_SIZES = (8, 9, 10, 12, 17)
MONO_SIZES = (8, 9, 10, 12)
LICENSES = ("LICENSE-LatinModern-GUST.txt", "LICENSE-NotoSansCJK-OFL.txt")
_SKIP_SOURCES = ("vendor/katex/",)


class WebFontsError(RuntimeError):
    pass


# (family, CSS weight, output stem, how to find the source: TeX file name or fontconfig pattern); a file
# several families share (Bold 10) is written once.
FACES = (
    *((f"HypoDoc LM Sans {size}", weight, stem, ("kpse", stem + ".otf")) for size in SANS_SIZES
      for weight, stem in (("400", f"lmsans{size}-regular"), ("700", "lmsans10-bold"))),
    *((f"HypoDoc LM Mono {size}", "400 700", f"lmmono{size}-regular", ("kpse", f"lmmono{size}-regular.otf"))
      for size in MONO_SIZES),
    ("HypoDoc Noto Sans SC", "400", "noto-sans-sc-regular", ("fc", "Noto Sans CJK SC:style=Regular")),
    ("HypoDoc Noto Sans SC", "700", "noto-sans-sc-bold", ("fc", "Noto Sans CJK SC:style=Bold")),
)


def _stack(family: str) -> str:
    return f'"{family}","HypoDoc Symbols","HypoDoc Noto Sans SC"'

_EXPECTED_NAMES = {"kpse": None, "fc": "Noto Sans CJK SC"}


def page_characters(index: Path) -> set[int]:
    """Code points of ``index`` and of the local scripts and stylesheets it loads."""
    page = index.read_text(encoding="utf-8")
    used = set(page) | set(unescape(page))
    links = re.findall(r'<script\b[^>]*\bsrc="([^"]+)"', page)
    links += [href for tag in re.findall(r"<link\b[^>]*>", page) if re.search(r'\brel="?stylesheet', tag)
              for href in re.findall(r'\bhref="([^"]+)"', tag)]
    root = index.parent.resolve()
    for link in links:
        link = unescape(link).split("#")[0].split("?")[0]
        if "://" in link or link.startswith(("/", "data:")) or link == STYLESHEET or link.startswith(_SKIP_SOURCES):
            continue
        path = (index.parent / link).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        used |= set(text)
        if path.suffix == ".css":
            used |= {chr(int(code, 16)) for code in re.findall(r"\\([0-9a-fA-F]{1,6})\s?", text)
                     if int(code, 16) <= 0x10FFFF}
    return {ord(char) for char in used if char.isprintable() and not char.isspace() or char == " "}


def _locate(kind: str, name: str) -> tuple[Path, int]:
    if kind == "kpse":
        found = shutil.which("kpsewhich") and subprocess.run(
            ["kpsewhich", name], capture_output=True, text=True).stdout.strip()
        if found:
            return Path(found), 0
        listing = subprocess.run(["fc-list", "-f", "%{file}\n"], capture_output=True, text=True).stdout \
            if shutil.which("fc-list") else ""
        for line in listing.splitlines():
            if Path(line).name == name:
                return Path(line), 0
        raise WebFontsError(f"Font {name} not found (TeX Live's lm package or fontconfig).")
    if shutil.which("fc-match"):
        found = subprocess.run(["fc-match", "-f", "%{file}\t%{index}", name], capture_output=True, text=True).stdout
        file, _, number = found.partition("\t")
        if file and Path(file).is_file():
            return Path(file), int(number or 0)
    raise WebFontsError(f"Font {name} not found through fontconfig.")


def _load(kind: str, name: str):
    from fontTools.ttLib import TTFont

    path, number = _locate(kind, name)
    font = TTFont(path, fontNumber=number) if path.suffix.lower() in {".ttc", ".otc"} else TTFont(path)
    expected = _EXPECTED_NAMES[kind]
    if expected and expected not in str(font["name"].getDebugName(1)):
        raise WebFontsError(f"fontconfig gave {path} for {name}, not {expected}.")
    return font


def _subset(font, codepoints: set[int], output: Path) -> set[int]:
    from fontTools import subset

    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["*"]
    options.hinting = False
    options.desubroutinize = True
    options.notdef_outline = True
    for alias, target in ALIASES.items():
        if alias not in codepoints:
            continue
        for table in font["cmap"].tables:
            if table.isUnicode() and target in table.cmap and alias not in table.cmap and (
                    alias <= 0xFFFF or table.format in (12, 13)):
                table.cmap[alias] = table.cmap[target]
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=codepoints)
    subsetter.subset(font)
    font.flavor = "woff2"
    font.save(output)
    return set(font.getBestCmap())


def _stroke(pen, start: tuple[float, float], end: tuple[float, float], radius: float) -> None:
    """A round-capped stroke as one clockwise outline."""
    (x0, y0), (x1, y1) = start, end
    angle = math.atan2(y1 - y0, x1 - x0)
    points = []
    for centre, base in ((end, angle - math.pi / 2), (start, angle + math.pi / 2)):
        for step in range(9):
            turn = base + math.pi * step / 8
            points.append((round(centre[0] + radius * math.cos(turn)), round(centre[1] + radius * math.sin(turn))))
    if sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1])) > 0:
        points.reverse()
    pen.moveTo(points[0])
    for point in points[1:]:
        pen.lineTo(point)
    pen.closePath()


def _ballot_font(output: Path) -> None:
    """✗ as the PDF draws it: two 0.085 em round-capped strokes in a 0.84 em advance."""
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder([".notdef", "uni2717"])
    builder.setupCharacterMap({BALLOT_X: "uni2717"})
    pen = TTGlyphPen(None)
    _stroke(pen, (170, 20), (670, 620), 42.5)
    _stroke(pen, (170, 620), (670, 20), 42.5)
    builder.setupGlyf({".notdef": TTGlyphPen(None).glyph(), "uni2717": pen.glyph()})
    builder.setupHorizontalMetrics({".notdef": (500, 0), "uni2717": (840, 128)})
    builder.setupHorizontalHeader(ascent=880, descent=-120)
    builder.setupNameTable({"familyName": "HypoDoc Symbols", "styleName": "Regular"})
    builder.setupOS2(sTypoAscender=880, sTypoDescender=-120, usWinAscent=880, usWinDescent=120)
    builder.setupPost()
    builder.font.flavor = "woff2"
    builder.save(output)


def unicode_range(codepoints: set[int]) -> str:
    """CSS ``unicode-range`` of ``codepoints``, consecutive points as ranges."""
    parts, ordered = [], sorted(codepoints)
    start = previous = None
    for point in [*ordered, None]:
        if point is not None and previous is not None and point == previous + 1:
            previous = point
            continue
        if start is not None:
            parts.append(f"U+{start:X}" if start == previous else f"U+{start:X}-{previous:X}")
        start = previous = point
    return ",".join(parts)


def subset_fonts(index: Path | str) -> set[int]:
    """Write ``fonts/`` next to ``index`` for its characters; return the characters no face has."""
    index = Path(index)
    if not index.is_file():
        raise WebFontsError(f"No page at {index}.")
    used = page_characters(index)
    directory = index.parent / "fonts"
    directory.mkdir(parents=True, exist_ok=True)
    rules, covered, written = [], set(), {}
    for family, weight, stem, (kind, name) in FACES:
        if stem not in written:
            if family == "HypoDoc Noto Sans SC":
                wanted = (used - ASCII) | CJK_EXTRA
            elif family.startswith("HypoDoc LM Sans"):
                wanted = (used | ASCII) - CJK_PUNCTUATION
            else:
                wanted = used | ASCII
            written[stem] = _subset(_load(kind, name), wanted, directory / f"{stem}.woff2")
            covered |= written[stem]
        rules.append((family, weight, stem, written[stem]))
    if BALLOT_X in used and BALLOT_X not in covered:
        _ballot_font(directory / "symbols.woff2")
        rules.insert(0, ("HypoDoc Symbols", "100 900", "symbols", {BALLOT_X}))
        covered.add(BALLOT_X)
    else:
        (directory / "symbols.woff2").unlink(missing_ok=True)
    css = ["/* Web font subsets for the characters of this deck: index.html and the scripts and stylesheets it",
           "   loads (hypodoc web-fonts; run it again after changing the page). Latin Modern: GUST Font License,",
           "   LICENSE-LatinModern-GUST.txt; Noto Sans CJK SC: SIL Open Font License 1.1,",
           "   LICENSE-NotoSansCJK-OFL.txt. Regular and Bold only: italics are slanted, bold is never faked. */"]
    for family, weight, stem, kept in rules:
        if kept:
            css.append(f'@font-face{{font-family:"{family}";src:url({stem}.woff2) format("woff2");'
                       f"font-weight:{weight};font-style:normal;font-display:block;"
                       f"unicode-range:{unicode_range(kept)}}}")
    stacks = [f"--hypo-font-sans-{size}:{_stack(f'HypoDoc LM Sans {size}')},sans-serif" for size in SANS_SIZES]
    stacks += [f"--hypo-font-mono-{size}:{_stack(f'HypoDoc LM Mono {size}')},monospace" for size in MONO_SIZES]
    stacks += ["--hypo-font-sans:var(--hypo-font-sans-10)", "--hypo-font-mono:var(--hypo-font-mono-10)"]
    css.append(":root{" + ";".join(stacks) + "}")
    (directory / "fonts.css").write_text("\n".join(css) + "\n", encoding="utf-8")
    licenses = Path(str(resources.files("hypodoc").joinpath("resources/web/fonts")))
    for name in LICENSES:
        shutil.copyfile(licenses / name, directory / name)
    return {point for point in used - covered if point > 0x7F}
