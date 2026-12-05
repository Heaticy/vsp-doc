"""Pure HTML mapping of HypoDoc Markdown (L2).

One renderer serves browser slide decks and single-file documents. It maps
the Pandoc AST 1:1 onto clean semantic HTML: no course- or theme-specific
markup lives here. Themes attach through CSS, scripts and ``data-*`` hooks.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
import hashlib
from html import escape
import json
from importlib import resources
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from string import Template

import yaml

from hypodoc import components, resource_files
from hypodoc.build_diagnostics import BuildDiagnostic


class HtmlRenderError(RuntimeError):
    pass


_REGISTRY = json.loads(
    resources.files("hypodoc").joinpath("resources", "documents", "directives.json").read_text(encoding="utf-8")
)["directives"]
_ALIASES = {alias: name for name, spec in _REGISTRY.items() for alias in spec.get("aliases", [])}
SEMANTIC_BLOCKS = {name for name, spec in _REGISTRY.items() if spec.get("environment") and name != "qa"}
PREFIXES = {
    "zh": {"figure": "图", "table": "表", "question": "题", "qa": "题", "note": "说明"},
    "en": {"figure": "Figure", "table": "Table", "question": "Question", "qa": "Question", "note": "Note"},
}
CHECKED, UNCHECKED = "\u2612", "\u2610"
_WIDGET_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
_DEFAULT_TIKZ_PREAMBLE = (
    "\\usepackage{tikz}\n\\usetikzlibrary{arrows.meta,positioning,calc,shapes,fit}\n"
    "\\usepackage{amsmath,amssymb}\n\\usepackage{xeCJK}\n"
    "\\IfFontExistsTF{Noto Sans CJK SC}{\\setCJKmainfont{Noto Sans CJK SC}}{}\n"
)


TABLE_KINDS = frozenset({"default", "comparison", "checklist", "rubric", "cheatsheet", "compact", "long"})
_TABLE_KIND_ALIASES = {"cheatsheet/compact": "cheatsheet", "compact_table": "compact"}
_COLUMN_ALIGNS = {"left": "AlignLeft", "center": "AlignCenter", "right": "AlignRight"}


def _line_fraction(value, fallback: float | None) -> float | None:
    """A table or column width as a share of the line, read as hypodoc.lua reads it: ``0.3``, ``30%``,
    ``0.3\\linewidth`` (or ``\\textwidth``, ``\\columnwidth``); anything else gives ``fallback``."""
    text = str(value if value is not None else "").strip()
    match = re.fullmatch(r"(\d*\.?\d+)\s*(%|\\(?:linewidth|textwidth|columnwidth))?|\\(?:linewidth|textwidth|columnwidth)",
                         text)
    if not match:
        return fallback
    if match[1] is None:
        return 1.0
    number = float(match[1])
    share = number / 100 if match[2] == "%" else number
    return share if share > 0 else fallback


# Millimetres per unit for sizes in physical units (``px`` as the PDF filters read it: 0.75 bp).
_MM_PER_UNIT = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72.27, "bp": 25.4 / 72, "px": 0.75 * 25.4 / 72}


def canonical(name: str) -> str:
    return _ALIASES.get(name, name)


def safe_theme_path(theme_dir: Path, relative: str | Path) -> Path:
    """``theme_dir/relative`` without escaping the theme through ``..`` or symlinks."""
    root = Path(theme_dir).resolve()
    candidate_relative = Path(str(relative))
    if (not str(relative) or candidate_relative.is_absolute()
            or any(part in {"", ".."} for part in candidate_relative.parts)):
        raise HtmlRenderError(f"Theme resource must be a relative path inside the theme: {relative}")
    current = Path(theme_dir)
    for part in candidate_relative.parts:
        current = current / part
        if current.is_symlink() and not current.resolve().is_relative_to(root):
            raise HtmlRenderError(f"Theme resource symlink points outside the theme: {relative}")
    if not current.resolve().is_relative_to(root):
        raise HtmlRenderError(f"Theme resource escapes the theme directory: {relative}")
    return current


def label(name: str, lang: str) -> str:
    spec = _REGISTRY.get(canonical(name), {})
    labels = spec.get("label") or {}
    return labels.get(lang) or labels.get("zh") or name


@dataclass
class RenderContext:
    source: Path
    target: Path
    lang: str = "zh"
    answer_mode: str = "student"
    allow_placeholders: bool = False
    inline_assets: bool = False
    theme_dir: Path | None = None
    theme_config: dict = field(default_factory=dict)
    widget_prefix: str = ""
    # Browser decks only: list items inside ::: incremental become Reveal fragments (theme or
    # frontmatter `web.incremental`); off by default so existing decks render unchanged.
    incremental: bool = False
    # Browser decks with a built-in web pack (web_slides.theme_pack): its directory, for the diagram preamble.
    pack_dir: Path | None = None
    # CSS pixels per millimetre: sizes in physical units and TikZ diagrams as on the PDF page (None: legacy 3.78).
    px_per_mm: float | None = None
    # Palettes a diagram is drawn in (deck's first palette first); each gets its own SVG when they differ.
    palettes: tuple[str, ...] = ()
    diagnostics: list[BuildDiagnostic] = field(default_factory=list)

    def warn(self, code: str, message: str) -> None:
        diagnostic = BuildDiagnostic(code, message)
        if diagnostic not in self.diagnostics:
            self.diagnostics.append(diagnostic)


def _attrs(node: dict) -> tuple[str, list[str], dict[str, str]]:
    identifier, classes, pairs = node["c"][0]
    return identifier, list(classes), dict(pairs)


def _task_state(item: list) -> bool | None:
    if not item or item[0].get("t") not in {"Plain", "Para"}:
        return None
    content = item[0]["c"]
    if not content or content[0].get("t") != "Str":
        return None
    return {CHECKED: True, UNCHECKED: False}.get(content[0]["c"])


def _strip_task(item: list) -> list:
    first = dict(item[0])
    content = list(first["c"][1:])
    if content and content[0].get("t") == "Space":
        content = content[1:]
    first["c"] = content
    return [first, *item[1:]]


class HtmlRenderer:
    """Pandoc JSON AST → semantic HTML."""

    def __init__(self, context: RenderContext):
        self.ctx = context
        self.roots = resource_files._resource_roots(context.source, ())
        self.copied: dict[str, str] = {}
        self.numbers: dict[str, tuple[str, int]] = {}
        self.widgets: set[str] = set()
        self.components = context.theme_config.get("components", {})
        self.photo_styles: list[dict] = []
        self.photo_index = 0
        self._table_numbers: dict[int, int] = {}
        self._incremental = False

    # ---- numbering and references -------------------------------------
    def hidden(self, classes: list[str]) -> bool:
        """Blocks that never reach this HTML: PDF-only and, for students, answers."""
        if "pdf-only" in classes:
            return True
        return self.ctx.answer_mode == "student" and any(canonical(c) in {"answer", "solution"} for c in classes)

    def prune_hidden(self, value):
        """Return a copy of the AST without any ``Div`` that ``hidden`` rejects.

        Run before ``collect_targets`` and rendering so that no code path
        (columns, grids, theme slots, slide splitting) can reach hidden content.
        """
        if isinstance(value, list):
            return [self.prune_hidden(item) for item in value
                    if not (isinstance(item, dict) and item.get("t") == "Div" and self.hidden(_attrs(item)[1]))]
        if isinstance(value, dict):
            return {key: self.prune_hidden(item) for key, item in value.items()}
        return value

    def collect_targets(self, blocks: list) -> None:
        """Pre-number reference targets in the order ``blocks`` renders them.

        Table numbers are assigned only here and looked up by ``table`` so the
        caption label and every reference share one source.
        """
        counters = {"figure": 0, "table": 0, "question": 0, "note": 0}
        self._table_numbers = {}

        def register(identifier: str, kind: str, number: int) -> None:
            if identifier:
                self.numbers[identifier] = (kind, number)

        def caption_text(table: dict) -> bool:
            return _has_caption_content(table["c"][1][1])

        def number_table(table: dict, *identifiers: str) -> None:
            counters["table"] += 1
            self._table_numbers[id(table)] = counters["table"]
            for identifier in identifiers:
                register(identifier, "table", counters["table"])

        def walk(value, inside_qa=False):
            if isinstance(value, list):
                for child in value:
                    walk(child, inside_qa)
                return
            if not isinstance(value, dict):
                return
            if value.get("t") == "Div":
                identifier, classes, attrs = _attrs(value)
                if self.hidden(classes):
                    return
                name = "table" if "table" in classes else (canonical(classes[0]) if classes else "")
                identifier = identifier or attrs.get("label", "")
                children = value["c"][1]
                if name == "table":
                    tables = [c for c in children if c.get("t") == "Table"]
                    if tables:
                        inner = tables[0]
                        caption = attrs.get("caption") or caption_text(inner)
                        if (not caption and children and children[0].get("t") == "CodeBlock"
                                and "yaml" in children[0]["c"][0][1]):
                            try:
                                loaded = yaml.safe_load(children[0]["c"][1]) or {}
                            except yaml.YAMLError:
                                loaded = {}
                            caption = str(loaded.get("caption") or "") if isinstance(loaded, dict) else ""
                        inner_id = inner["c"][0][0]
                        if caption or identifier or inner_id:
                            number_table(inner, identifier, inner_id)
                        for child in children:
                            if child is not inner:
                                walk(child, inside_qa)
                        return
                elif name == "figure":
                    if attrs.get("src"):
                        counters["figure"] += 1
                        register(identifier, "figure", counters["figure"])
                elif name == "qa":
                    counters["question"] += 1
                    register(identifier, "qa", counters["question"])
                    walk(children, True)
                    return
                elif name == "question":
                    if attrs.get("numbered") != "false" and not inside_qa:
                        counters["question"] += 1
                        register(identifier, "question", counters["question"])
                elif name == "note" and identifier:
                    counters["note"] += 1
                    register(identifier, "note", counters["note"])
                walk(children, inside_qa)
                return
            if value.get("t") == "Table":
                identifier = value["c"][0][0]
                if identifier or caption_text(value):
                    number_table(value, identifier)
            for child in value.values():
                walk(child, inside_qa)

        walk(blocks)
        self._counters = counters
        self._next = {"figure": 0, "table": 0, "question": 0, "note": 0}

    def number_text(self, kind: str, number: int) -> str:
        prefix = PREFIXES[self.ctx.lang][kind]
        return f"{prefix} {number}" if self.ctx.lang == "en" else f"{prefix} {number}"

    def reference(self, target: str, text: str = "") -> str:
        found = self.numbers.get(target)
        if found is None:
            self.ctx.warn("UNRESOLVED_REFERENCE", f"Reference target '{target}' does not exist.")
            return '<a class="hypo-ref" href="#' + escape(target, quote=True) + '">' + (text or "??") + "</a>"
        kind, number = found
        kind = "question" if kind == "qa" else kind
        return ('<a class="hypo-ref" href="#' + escape(target, quote=True) + '">'
                + (text or escape(self.number_text(kind, number))) + "</a>")

    def next_number(self, kind: str) -> int:
        self._next[kind] += 1
        return self._next[kind]

    # ---- assets ---------------------------------------------------------
    def asset(self, reference: str, theme_asset: bool = False) -> str:
        if not reference:
            return ""
        if reference.startswith("data:"):
            return reference
        if reference.startswith(("https://", "http://")):
            if not self.ctx.inline_assets:
                return reference
            if not self.ctx.allow_placeholders:
                raise HtmlRenderError(
                    f"Offline single-file HTML requires a local resource, not a remote URL: {reference}")
            self.ctx.warn("MISSING_ASSET", f"Remote resource omitted in offline single-file HTML: {reference}")
            return ""
        key = ("theme:" if theme_asset else "") + reference
        if key in self.copied:
            return self.copied[key]
        if theme_asset and self.ctx.theme_dir is not None:
            origin = safe_theme_path(self.ctx.theme_dir, reference)
            origin = origin if origin.is_file() else None
        else:
            origin = resource_files._resolve_resource(reference, self.roots)
        if origin is None or not origin.is_file():
            if theme_asset:
                return ""
            if not self.ctx.allow_placeholders:
                raise HtmlRenderError(f"Local resource is missing or outside the allowed roots: {reference}")
            self.ctx.warn("MISSING_ASSET", f"Missing resource rendered as a placeholder: {reference}")
            return ""
        suffix = origin.suffix.lower()
        with tempfile.TemporaryDirectory(prefix="hypodoc-asset-") as scratch:
            data_path = origin
            mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                    ".svg": "image/svg+xml", ".webp": "image/webp", ".mp4": "video/mp4", ".webm": "video/webm"}.get(suffix, "application/octet-stream")
            if suffix == ".pdf":
                data_path = Path(scratch) / (origin.stem + ".svg")
                result = subprocess.run(["pdftocairo", "-svg", "-f", "1", "-l", "1", str(origin), str(data_path)],
                                        capture_output=True, text=True)
                if result.returncode:
                    raise HtmlRenderError(f"PDF to SVG failed: {origin}\n{result.stderr}")
                mime = "image/svg+xml"
            if self.ctx.inline_assets:
                path = f"data:{mime};base64," + base64.b64encode(data_path.read_bytes()).decode()
            else:
                name = hashlib.sha256(key.encode()).hexdigest()[:12] + "-" + data_path.name
                destination = self.ctx.target / "assets" / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(data_path, destination)
                path = destination.relative_to(self.ctx.target).as_posix()
        self.copied[key] = path
        return path

    # ---- inlines ----------------------------------------------------------
    def inlines(self, nodes: list) -> str:
        out = []
        for node in nodes:
            t, c = node["t"], node.get("c")
            if t == "Str":
                out.append(escape(c))
            elif t in {"Space", "SoftBreak"}:
                out.append(" ")
            elif t == "LineBreak":
                out.append("<br>")
            elif t in {"Strong", "Emph", "Underline", "Strikeout", "Superscript", "Subscript", "SmallCaps"}:
                tag = {"Strong": "strong", "Emph": "em", "Underline": "u", "Strikeout": "s",
                       "Superscript": "sup", "Subscript": "sub", "SmallCaps": "span"}[t]
                out.append(f"<{tag}>" + self.inlines(c) + f"</{tag}>")
            elif t == "Code":
                out.append("<code>" + escape(c[1]) + "</code>")
            elif t == "Math":
                if c[0]["t"] == "DisplayMath":
                    out.append('<span class="math display">\\[' + escape(c[1]) + "\\]</span>")
                else:
                    out.append('<span class="math inline">\\(' + escape(c[1]) + "\\)</span>")
            elif t == "Link":
                target = c[2][0]
                if target.startswith("#") and target[1:] in self.numbers:
                    text = self.inlines(c[1])
                    out.append(self.reference(target[1:], text if components.plain(c[1]).strip() and not re_ref(c[1]) else ""))
                else:
                    out.append('<a href="' + escape(target, quote=True) + '"' + self.html_attrs(c[0]) + ">" + self.inlines(c[1]) + "</a>")
            elif t == "Image":
                out.append(self.image(c))
            elif t == "Span":
                out.append("<span" + self.html_attrs(c[0]) + ">" + self.inlines(c[1]) + "</span>")
            elif t == "Quoted":
                left, right = ("“", "”") if c[0]["t"] == "DoubleQuote" else ("‘", "’")
                out.append(left + self.inlines(c[1]) + right)
            elif t == "Cite":
                out.append(self.inlines(c[1]))
            elif t == "Note":
                out.append('<span class="hypo-footnote">' + self.blocks(c) + "</span>")
            elif t == "RawInline":
                if c[0] in {"html", "html5"}:
                    out.append(c[1])
                else:
                    self.ctx.warn("IGNORED_RAW", f"Raw {c[0]} inline is not shown in HTML.")
        return "".join(out)

    def image(self, c: list) -> str:
        attrs = dict(c[0][2])
        url = self.asset(c[2][0])
        styles = []
        if self.ctx.px_per_mm:
            # As the PDF slides filter: width 80% and height 46% of the text height unless given, aspect kept.
            styles = ["width:" + self.dimension(attrs.get("width", "80%")),
                      "max-height:" + self.text_height(attrs.get("height", "46%"))]
        else:
            for key in ("width", "height"):
                if key in attrs:
                    styles.append(key + ":" + self.dimension(attrs[key]))
        alt = escape(components.plain(c[1]), quote=True)
        if not url:
            return f'<span class="hypo-placeholder" role="img" aria-label="{alt}">{escape(c[2][0])}</span>'
        style = ' style="' + escape(";".join(styles), quote=True) + '"' if styles else ""
        return ('<img src="' + escape(url, quote=True) + '" alt="' + alt + '"' + style
                + self.html_attrs(c[0], exclude={"width", "height"}) + ">")

    def dimension(self, value: str) -> str:
        if self.ctx.px_per_mm:
            match = re.fullmatch(r"\s*(\d*\.?\d+)\s*(mm|cm|in|pt|bp|px)\s*", value)
            if match:
                return f"{round(float(match[1]) * _MM_PER_UNIT[match[2]] * self.ctx.px_per_mm, 2):g}px"
            match = re.fullmatch(r"\s*(\d*\.?\d+)\s*\\(?:linewidth|textwidth|columnwidth)\s*", value)
            if match:
                return f"{float(match[1]) * 100:g}%"
        match = re.fullmatch(r"([\d.]+)mm", value)
        if match:
            return f"{float(match[1]) * 3.78:g}px"
        if re.fullmatch(r"[\d.]+", value):
            number = float(value)
            return f"{number * 100:g}%" if number <= 1 else f"{number:g}px"
        return value

    def text_height(self, value: str) -> str:
        """A height where a percentage (or a bare fraction) is of the slide text height, ``--hypo-text-height``."""
        match = re.fullmatch(r"\s*(\d*\.?\d+)\s*(%?)\s*", value)
        if match and (match[2] or float(match[1]) <= 1):
            fraction = float(match[1]) / (100 if match[2] else 1)
            return f"calc(var(--hypo-text-height) * {fraction:g})"
        return self.dimension(value)

    @staticmethod
    def html_attrs(attr, exclude=()) -> str:
        identifier, classes, values = attr
        out = []
        if identifier:
            out.append('id="' + escape(identifier, quote=True) + '"')
        if classes:
            out.append('class="' + escape(" ".join(classes), quote=True) + '"')
        for key, value in values:
            if key in exclude or key.startswith("_"):
                continue
            name = key if key.startswith("data-") or key in {"title", "lang", "dir", "style", "role"} else "data-" + key
            out.append(escape(name, quote=True) + '="' + escape(value, quote=True) + '"')
        return (" " + " ".join(out)) if out else ""

    # ---- blocks -------------------------------------------------------------
    def blocks(self, nodes: list) -> str:
        out = []
        for node in nodes:
            t, c = node["t"], node.get("c")
            if t == "Para":
                out.append("<p>" + self.inlines(c) + "</p>")
            elif t == "Plain":
                out.append(self.inlines(c))
            elif t == "Div":
                out.append(self.div(node))
            elif t == "BulletList":
                tasks = all(_task_state(item) is not None for item in c)
                if tasks:
                    out.append('<ul class="hypo-tasks">' + "".join(
                        self._li() + '<input type="checkbox" disabled' + (" checked" if _task_state(item) else "") + "> "
                        + self.blocks(_strip_task(item)) + "</li>" for item in c) + "</ul>")
                else:
                    out.append("<ul>" + "".join(self._li() + self.blocks(item) + "</li>" for item in c) + "</ul>")
            elif t == "OrderedList":
                start, style, _ = c[0]
                kind = {"UpperAlpha": "A", "LowerAlpha": "a", "UpperRoman": "I", "LowerRoman": "i"}.get(style["t"], "")
                attrs = (f' start="{start}"' if start != 1 else "") + (f' type="{kind}"' if kind else "")
                out.append(f"<ol{attrs}>" + "".join(self._li() + self.blocks(item) + "</li>" for item in c[1]) + "</ol>")
            elif t == "DefinitionList":
                out.append("<dl>" + "".join("<dt>" + self.inlines(term) + "</dt>" + "".join(
                    "<dd>" + self.blocks(d) + "</dd>" for d in defs) for term, defs in c) + "</dl>")
            elif t == "CodeBlock":
                classes = c[0][1]
                if "tikz" in classes or ("latex" in classes and "\\begin{tikzpicture}" in c[1]):
                    out.append(self.diagram(c[1]))
                else:
                    language = next((x for x in classes if x not in {"numberLines"}), "")
                    cls = f' class="language-{escape(language, quote=True)}"' if language else ""
                    out.append("<pre" + self.html_attrs(["", [], c[0][2]]) + "><code" + cls + ">" + escape(c[1]) + "</code></pre>")
            elif t == "RawBlock":
                if c[0] in {"html", "html5"}:
                    out.append(c[1])
                elif c[0] in {"latex", "tex"} and "\\begin{tikzpicture}" in c[1]:
                    out.append(self.diagram(c[1]))
                else:
                    self.ctx.warn("IGNORED_RAW", f"Raw {c[0]} block is not shown in HTML.")
            elif t == "BlockQuote":
                out.append("<blockquote>" + self.blocks(c) + "</blockquote>")
            elif t == "Header":
                level, attr, content = c
                out.append(f"<h{level}" + self.html_attrs(attr) + ">" + self.inlines(content) + f"</h{level}>")
            elif t == "HorizontalRule":
                out.append("<hr>")
            elif t == "Table":
                out.append(self.table(node))
            elif t == "LineBlock":
                out.append('<p class="hypo-lines">' + "<br>".join(self.inlines(line) for line in c) + "</p>")
            elif t == "Figure":
                attr, caption, content = c
                out.append("<figure" + self.html_attrs(attr) + ">" + self.blocks(content)
                           + "<figcaption>" + self.blocks(caption[1]) + "</figcaption></figure>")
        return "\n".join(part for part in out if part)

    def _li(self) -> str:
        """List item opener: a Reveal fragment inside an enabled ::: incremental block."""
        return '<li class="fragment">' if self._incremental else "<li>"

    # ---- tables -------------------------------------------------------------
    def table(self, node: dict, caption: str = "", identifier: str = "", extra_classes=(), config: dict | None = None) -> str:
        attr, table_caption, colspecs, head, bodies, foot = node["c"]
        identifier = identifier or attr[0]
        caption = caption or self.blocks(table_caption[1]).replace("<p>", "").replace("</p>", "")
        config = config or {}
        columns = config.get("columns") if isinstance(config.get("columns"), list) else []
        aligns = [spec[0]["t"] for spec in colspecs]
        for index, column in enumerate(columns[:len(aligns)]):
            align = _COLUMN_ALIGNS.get(str(column.get("align", "")).strip().lower()) if isinstance(column, dict) else None
            if align:
                aligns[index] = align

        def row(cells, tag):
            parts = []
            for index, cell in enumerate(cells[1]):
                _, align, rowspan, colspan, content = cell
                align = align["t"] if align["t"] != "AlignDefault" else (aligns[index] if index < len(aligns) else "AlignDefault")
                style = {"AlignCenter": ' style="text-align:center"', "AlignRight": ' style="text-align:right"'}.get(align, "")
                span = (f' rowspan="{rowspan}"' if rowspan > 1 else "") + (f' colspan="{colspan}"' if colspan > 1 else "")
                parts.append(f"<{tag}{span}{style}>" + self.blocks(content) + f"</{tag}>")
            return "<tr>" + "".join(parts) + "</tr>"

        table_style, cols = self.table_layout(len(colspecs), config)
        html = ['<div class="hypo-table-wrap"><table class="' + escape(" ".join(["hypo-table", *extra_classes]), quote=True)
                + '"' + table_style + ">"]
        number = self._table_numbers.get(id(node), 0)
        if caption or number:
            label_text = escape(self.number_text("table", number)) if number else ""
            html.append('<caption><span class="hypo-label">' + label_text + "</span> " + caption + "</caption>")
        html.append(cols)
        if head[1]:
            html.append("<thead>" + "".join(row(r, "th") for r in head[1]) + "</thead>")
        html.append("<tbody>")
        for body in bodies:
            for r in body[2] + body[3]:
                html.append(row(r, "td"))
        html.append("</tbody>")
        if foot[1]:
            html.append("<tfoot>" + "".join(row(r, "td") for r in foot[1]) + "</tfoot>")
        html.append("</table></div>")
        result = "".join(html)
        if identifier:
            result = '<div class="hypo-table-block" id="' + escape(identifier, quote=True) + '">' + result + "</div>"
        return result

    def table_layout(self, count: int, config: dict) -> tuple[str, str]:
        """Table width and column widths as the PDF's tblr lays them out (hypodoc.lua: table_columns, tblr_colspec).

        The table is ``width`` of the line (slides: 0.92 unless given); a column with a ``width`` is that share of
        the line plus its colsep on both sides (tblr Q[wd]); the others split the rest by ``weight`` (X[weight]),
        their colsep included. Lengths are in ``cqw`` of the table's wrapper, which spans the line, and in
        ``--hypo-table-colsep``, the cell's side padding. A table of fixed columns only is as wide as they are.
        """
        if count < 1:
            return "", ""
        sources = config.get("columns") if isinstance(config.get("columns"), list) else []
        line = _line_fraction(config.get("width"), 0.92 if self.ctx.px_per_mm else 1.0)
        fixed: dict[int, float] = {}
        weights: dict[int, float] = {}
        for index in range(count):
            source = sources[index] if index < len(sources) and isinstance(sources[index], dict) else {}
            width = _line_fraction(source.get("width"), None)
            if width is not None:
                fixed[index] = width
                continue
            try:
                weight = float(str(source.get("weight", "")).strip() or 1)
            except ValueError:
                weight = 1.0
            weights[index] = weight if weight > 0 else 1.0

        def length(share: float, colseps: float) -> str:
            return f"calc({round(share * 100, 4):g}cqw + {round(colseps, 4):g} * var(--hypo-table-colsep))"

        total = sum(weights.values())
        rest = max(line - sum(fixed.values()), 0.0)
        widths = []
        for index in range(count):
            if index in fixed:
                widths.append(length(fixed[index], 2))
            else:
                part = weights[index] / total
                widths.append(length(rest * part, 2 - 2 * count * part))
        table_width = length(line, 0) if weights else length(sum(fixed.values()), 2 * count)
        style = ' style="width:' + table_width + '"'
        return style, "<colgroup>" + "".join(f'<col style="width:{width}">' for width in widths) + "</colgroup>"

    def controlled_table(self, node: dict) -> str:
        identifier, classes, attrs = _attrs(node)
        children = node["c"][1]
        config = {}
        if children and children[0].get("t") == "CodeBlock" and "yaml" in children[0]["c"][0][1]:
            try:
                loaded = yaml.safe_load(children[0]["c"][1]) or {}
                config = loaded if isinstance(loaded, dict) else {}
            except yaml.YAMLError:
                self.ctx.warn("IGNORED_ATTRIBUTE", "Ignored invalid .table yaml config.")
            children = children[1:]
        caption = escape(str(attrs.get("caption") or config.get("caption") or ""))
        raw_kind = str(attrs.get("kind") or attrs.get("type") or config.get("type") or "default").strip().lower()
        kind = _TABLE_KIND_ALIASES.get(raw_kind, raw_kind)
        if kind not in TABLE_KINDS:
            self.ctx.warn("IGNORED_ATTRIBUTE", f"Ignored unsupported table type '{raw_kind}'. Supported table types: "
                          + ", ".join(sorted(TABLE_KINDS - {"default"})) + ".")
            kind = "default"
        tables = [child for child in children if child.get("t") == "Table"]
        rest = [child for child in children if child.get("t") != "Table"]
        if not tables:
            self.ctx.warn("IGNORED_DIRECTIVE", ".table without a Markdown table was unwrapped.")
            return self.blocks(rest)
        # row spacing as the PDF's tblr rowsep (hypodoc.lua: normalize_density, table_rowsep)
        density = str(attrs.get("density") or config.get("density") or "").strip().lower()
        density = {"dense": "compact", "relaxed": "comfortable"}.get(density, density)
        if density not in {"compact", "normal", "comfortable"}:
            density = "compact" if kind in {"comparison", "checklist", "cheatsheet", "compact"} else "normal"
        return self.table(tables[0], caption, identifier or attrs.get("label", ""),
                          (f"hypo-table-{kind}", f"hypo-table-density-{density}"),
                          {**config, **{key: value for key, value in attrs.items() if key == "width"}}) + self.blocks(rest)

    # ---- divs -----------------------------------------------------------------
    def div(self, node: dict) -> str:
        identifier, classes, attrs = _attrs(node)
        children = node["c"][1]
        name = canonical(classes[0]) if classes else ""
        if "table" in classes:
            name = "table"
        if self.hidden(classes):
            return ""
        if "web-only" in classes:
            return self.blocks(children)
        if "web" in classes and "widget" in attrs:
            return self.widget(attrs, children)
        if "motion" in classes:
            return self.motion(attrs)
        theme_component = next((x for x in classes if x in self.components), None)
        if theme_component:
            return self.theme_component(node, theme_component)
        if name in SEMANTIC_BLOCKS:
            return self.semantic(name, identifier, attrs, children)
        if name == "qa":
            return self.qa(identifier, attrs, children)
        if name == "figure":
            return self.figure(identifier, attrs, children)
        if name == "table":
            return self.controlled_table(node)
        if name == "ref":
            return "<p>" + self.reference(attrs.get("target", "")) + "</p>"
        if name == "cols":
            return self.columns(children)
        if name == "col":
            return self.blocks(children)
        if name == "grid":
            return self.grid(attrs, children)
        if name in {"cheatsheet-grid"}:
            return self.grid({"columns": attrs.get("columns", "2")}, children)
        if name == "cheatsheet-cell":
            return self.semantic("note", identifier, attrs, children, kind="cheatsheet-cell")
        if name in {"choices", "choice"}:
            return self.blocks(children)
        if name in {"incremental", "nonincremental", "notes", "web"}:
            if name == "notes":
                return '<aside class="notes">' + self.blocks(children) + "</aside>"
            if name == "web" or not self.ctx.incremental:
                return "<div" + self.html_attrs(node["c"][0]) + ">" + self.blocks(children) + "</div>"
            outer, self._incremental = self._incremental, name == "incremental"
            inner = self.blocks(children)
            self._incremental = outer
            return "<div" + self.html_attrs(node["c"][0]) + ">" + inner + "</div>"
        if classes and name not in _REGISTRY:
            self.ctx.warn("IGNORED_DIRECTIVE", f"Unknown block '.{classes[0]}' was unwrapped; its content is kept.")
            return self.blocks(children)
        return "<div" + self.html_attrs(node["c"][0]) + ">" + self.blocks(children) + "</div>"

    def semantic(self, name, identifier, attrs, children, kind=None) -> str:
        title = attrs.get("title") or label(name, self.ctx.lang)
        heading = escape(title)
        if name == "question" and attrs.get("numbered") != "false" and not getattr(self, "_in_qa", False):
            number = self.next_number("question")
            default = self.number_text("question", number)
            heading = escape(attrs["title"]) if attrs.get("title") else escape(default)
        anchor = ' id="' + escape(identifier or attrs.get("label", ""), quote=True) + '"' if (identifier or attrs.get("label")) else ""
        return (f'<aside class="hypo-block hypo-{escape(kind or name)}" data-kind="{escape(kind or name)}"{anchor}>'
                f'<div class="hypo-block-title">{heading}</div><div class="hypo-block-body">'
                + self.blocks(children) + "</div></aside>")

    def qa(self, identifier, attrs, children) -> str:
        kind = attrs.get("kind", "")
        children = list(children)
        if kind in {"single-choice", "multiple-choice"} and not any(
                c.get("t") == "Div" and _attrs(c)[1][:1] == ["choices"] for c in children):
            for index, child in enumerate(children):
                if child.get("t") == "BulletList" and all(_task_state(item) is not None for item in child["c"]):
                    choice_id = identifier or "qa"
                    items, selected = [], []
                    for position, item in enumerate(child["c"], 1):
                        cid = f"{choice_id}-{chr(96 + position)}"
                        if _task_state(item):
                            selected.append(cid)
                        items.append({"t": "Div", "c": [[cid, ["choice"], []], _strip_task(item)]})
                    children[index] = {"t": "Div", "c": [["", ["choices"], []], items]}
                    if selected and not any(c.get("t") == "Div" and _attrs(c)[1][:1] == ["answer"] for c in children):
                        children.append({"t": "Div", "c": [["", ["answer"], [["choices", ",".join(selected)]]], []]})
                    elif selected:
                        for c in children:
                            if c.get("t") == "Div" and _attrs(c)[1][:1] == ["answer"] and not _attrs(c)[2].get("choices"):
                                c["c"][0][2].append(["choices", ",".join(selected)])
                    break
        letters = {}
        for child in children:
            if child.get("t") == "Div" and _attrs(child)[1][:1] == ["choices"]:
                for position, choice in enumerate((c for c in child["c"][1] if c.get("t") == "Div"), 1):
                    letters[_attrs(choice)[0]] = chr(64 + position)
        parts, stem = [], []
        number = self.next_number("question")
        self._in_qa = True
        try:
            for child in children:
                cls = _attrs(child)[1] if child.get("t") == "Div" else []
                if cls[:1] == ["choices"]:
                    items = []
                    for choice in child["c"][1]:
                        if choice.get("t") == "Div":
                            items.append("<li>" + self.blocks(choice["c"][1]) + "</li>")
                    parts.append('<ol class="hypo-choices" type="A">' + "".join(items) + "</ol>")
                elif cls[:1] == ["answer"]:
                    if self.ctx.answer_mode == "student":
                        continue
                    selected = [x.strip() for x in re.split(r"[,\s]+", _attrs(child)[2].get("choices", "")) if x.strip()]
                    unknown = [x for x in selected if x not in letters]
                    if unknown and kind:
                        raise HtmlRenderError("unknown selected choice: " + ", ".join(unknown))
                    if unknown:
                        self.ctx.warn("IGNORED_ATTRIBUTE", "Unknown selected choice: " + ", ".join(unknown))
                    chosen = [letters.get(x, "?") for x in selected]
                    prefix = ""
                    if chosen:
                        prefix = ("<p>Answer: " + ", ".join(chosen) + "</p>") if self.ctx.lang == "en" else ("<p>参考选项：" + "、".join(chosen) + "</p>")
                    rendered = self.semantic("answer", "", _attrs(child)[2], child["c"][1])
                    parts.append(rendered.replace('<div class="hypo-block-body">', '<div class="hypo-block-body">' + prefix, 1))
                elif cls[:1] in (["question"], ["hint"], ["solution"]):
                    parts.append(self.div(child))
                else:
                    stem.append(child)
        finally:
            self._in_qa = False
        title = attrs.get("title") or self.number_text("question", number)
        body = (self.blocks(stem) if stem else "") + "".join(parts)
        anchor = ' id="' + escape(identifier, quote=True) + '"' if identifier else ""
        return (f'<section class="hypo-qa" data-kind="{escape(kind or "group")}"{anchor}>'
                f'<div class="hypo-qa-title">{escape(title)}</div>{body}</section>')

    def figure(self, identifier, attrs, children) -> str:
        identifier = identifier or attrs.get("label", "")
        source = attrs.get("src", "")
        if not source:
            self.ctx.warn("IGNORED_DIRECTIVE", "Figure without src was skipped.")
            return self.blocks(children)
        url = self.asset(source)
        width = attrs.get("width", "")
        style = ' style="width:' + escape(self.dimension(width), quote=True) + '"' if width else ""
        if self.ctx.px_per_mm:
            # \HypoFigureEx: width 0.86\linewidth unless given, at most 0.55\textheight high.
            style = (' style="' + escape("width:" + self.dimension(width or "0.86") + ";max-height:"
                                         + self.text_height("0.55"), quote=True) + '"')
        number = self.next_number("figure")
        caption = escape(attrs.get("caption", ""))
        label_text = escape(self.number_text("figure", number))
        anchor = ' id="' + escape(identifier, quote=True) + '"' if identifier else ""
        image = (f'<img src="{escape(url, quote=True)}" alt="{caption}"{style}>' if url
                 else f'<div class="hypo-placeholder">{escape(source)}</div>')
        return (f'<figure class="hypo-figure"{anchor}>{image}<figcaption><span class="hypo-label">{label_text}</span> '
                f"{caption}</figcaption></figure>")

    def columns(self, children) -> str:
        columns = []
        for child in children:
            if child.get("t") == "Div" and self.hidden(_attrs(child)[1]):
                continue
            if child.get("t") == "Div" and canonical((_attrs(child)[1] or [""])[0]) == "col":
                width = _attrs(child)[2].get("width", "")
                style = ' style="flex:0 0 ' + escape(self.dimension(width) if not width.endswith("%") else width, quote=True) + '"' if width else ""
                columns.append(f'<div class="hypo-col"{style}>' + self.blocks(child["c"][1]) + "</div>")
            else:
                columns.append('<div class="hypo-col">' + self.blocks([child]) + "</div>")
        return '<div class="hypo-cols">' + "".join(columns) + "</div>"

    def grid(self, attrs, children) -> str:
        cells = []
        for child in children:
            if child.get("t") in {"BulletList", "OrderedList"}:
                items = child["c"] if child["t"] == "BulletList" else child["c"][1]
                cells.extend(self.blocks(item) for item in items)
            elif child.get("t") == "Para" and child["c"] and all(x["t"] in {"Image", "Space", "SoftBreak"} for x in child["c"]):
                cells.extend(self.image(x["c"]) for x in child["c"] if x["t"] == "Image")
            elif child.get("t") == "Div":
                if self.hidden(_attrs(child)[1]):
                    continue
                cells.append(self.blocks(child["c"][1]) if not _attrs(child)[1] else self.div(child))
            else:
                cells.append(self.blocks([child]))
        columns = attrs.get("columns", "2")
        if not columns.isdigit():
            self.ctx.warn("IGNORED_ATTRIBUTE", f"Ignored invalid grid columns '{columns}'.")
            columns = "2"
        return (f'<div class="hypo-grid" style="--hypo-columns:{columns}">'
                + "".join(f'<div class="hypo-cell">{cell}</div>' for cell in cells) + "</div>")

    def widget(self, attrs, children) -> str:
        name = attrs["widget"]
        if not _WIDGET_RE.fullmatch(name):
            raise HtmlRenderError("Invalid widget name: " + name)
        self.widgets.add(name)
        for value in attrs.values():
            origin = resource_files._resolve_resource(value, self.roots)
            destination = resource_files._destination_path(self.ctx.target, value)
            if origin and destination and not self.ctx.inline_assets:
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, destination)
        passthrough = {k: v for k, v in attrs.items() if k != "widget"}
        data = "".join(f' data-{escape(k, quote=True)}="{escape(v, quote=True)}"' for k, v in passthrough.items())
        element = ""
        if self.ctx.widget_prefix:
            tag = self.ctx.widget_prefix + name
            plain = " ".join(escape(k, quote=True) + '="' + escape(v, quote=True) + '"' for k, v in passthrough.items())
            element = f"<{tag} {plain} hidden></{tag}>".replace(f"<{tag}  hidden>", f"<{tag} hidden>")
        return (f'<div class="hypo-widget" data-widget="{escape(name, quote=True)}"{data}>{element}'
                f'<div class="hypo-widget-fallback">' + self.blocks(children) + "</div></div>")

    def motion(self, attrs) -> str:
        poster = self.asset(attrs.get("poster", ""))
        video = self.asset(attrs.get("src", ""))
        image = '<img src="' + escape(poster, quote=True) + '" alt="' + escape(attrs.get("alt", ""), quote=True) + '">'
        if not video:
            return '<div class="hypo-motion">' + image + "</div>"
        return ('<div class="hypo-motion"><video autoplay loop muted playsinline poster="' + escape(poster, quote=True)
                + '"><source src="' + escape(video, quote=True) + '"></video></div>')

    def theme_component(self, node: dict, name: str) -> str:
        """Declarative external-theme components (components.json)."""
        _, classes, a = _attrs(node)
        children = node["c"][1]
        spec = self.components.get(name, {})
        if "variants" in spec:
            layout = a.get("layout", a.get("kind", "default"))
            if layout not in spec["variants"]:
                self.ctx.warn("IGNORED_ATTRIBUTE", f"Unknown {name} layout: {layout}")
            else:
                spec = {**spec, **spec["variants"][layout]}
        saved_styles, saved_index = self.photo_styles, self.photo_index
        if "photos" in spec:
            self.photo_styles, self.photo_index = spec["photos"], 0
        if spec.get("image_container"):
            style = self.photo_styles[self.photo_index] if self.photo_index < len(self.photo_styles) else {"viewport": spec.get("viewport", {})}
            self.photo_index += 1
            viewport = ";".join(k + ":" + self.dimension(str(v)) for k, v in style.get("viewport", {}).items())
            content = self.blocks(children)
            if viewport:
                content = '<div class="photo-viewport" style="' + escape(viewport, quote=True) + '">' + content + "</div>"
            caption = "<figcaption>" + escape(a["caption"]) + "</figcaption>" if a.get("caption") else ""
            return ("<figure" + self.html_attrs(node["c"][0]) + (' style="' + escape(style.get("style", ""), quote=True) + '"' if style.get("style") else "")
                    + ">" + content + caption + "</figure>")
        content = self.blocks(children)
        if spec.get("html_asset"):
            asset = self.asset(Template(spec["html_asset"]).safe_substitute({**spec.get("defaults", {}), **a}), theme_asset=True)
            content = '<figure class="theme-figure"><img src="' + escape(asset, quote=True) + '"></figure>' + content
        self.photo_styles, self.photo_index = saved_styles, saved_index
        tag = spec.get("html", "div")
        if spec.get("html_template"):
            values = {key: escape(str(value), quote=True) for key, value in {**spec.get("defaults", {}), **a}.items()}
            values["content"] = content
            self.photo_styles, self.photo_index = spec.get("photos", []), 0
            for slot in spec.get("slots", []):
                matches = [x for x in children if x.get("t") == "Div" and slot["class"] in _attrs(x)[1]]
                selected = matches[slot.get("index", 0)] if len(matches) > slot.get("index", 0) else None
                if selected:
                    mode = slot.get("mode")
                    if mode == "attribute":
                        values[slot["key"]] = escape(_attrs(selected)[2].get(slot.get("field", ""), ""))
                    elif mode == "image":
                        values[slot["key"]] = self.div(selected)
                    elif mode == "inline":
                        values[slot["key"]] = " ".join(self.inlines(b["c"]) for b in selected["c"][1] if b.get("t") in {"Para", "Plain"})
                    else:
                        values[slot["key"]] = self.blocks(selected["c"][1])
                else:
                    values[slot["key"]] = ""
            content = Template(spec["html_template"]).safe_substitute(values)
            self.photo_styles, self.photo_index = saved_styles, saved_index
        return "<" + tag + self.html_attrs(node["c"][0]) + ">" + content + "</" + tag + ">"

    # ---- TikZ → SVG -----------------------------------------------------------
    def diagram(self, code: str) -> str:
        # A theme's web/diagram-preamble.tex replaces the default preamble; over a built-in web pack it is
        # appended to the pack's, as the theme's other web files layer over the pack.
        theme_preamble = safe_theme_path(self.ctx.theme_dir, "web/diagram-preamble.tex") if self.ctx.theme_dir else None
        pack_preamble = self.ctx.pack_dir / "diagram-preamble.tex" if self.ctx.pack_dir else None
        preamble = (pack_preamble.read_text(encoding="utf-8")
                    if pack_preamble is not None and pack_preamble.is_file() else _DEFAULT_TIKZ_PREAMBLE)
        if theme_preamble is not None and theme_preamble.is_file():
            extra = theme_preamble.read_text(encoding="utf-8")
            preamble = preamble + "\n" + extra if pack_preamble is not None and pack_preamble.is_file() else extra
        if shutil.which("xelatex") is None or shutil.which("pdftocairo") is None:
            self.ctx.warn("TIKZ_UNAVAILABLE", "xelatex/pdftocairo not found; TikZ shown as source.")
            return '<pre class="hypo-tikz-source"><code>' + escape(code) + "</code></pre>"
        if "\\begin{tikzpicture}" not in code:
            code = "\\begin{tikzpicture}\n" + code + "\n\\end{tikzpicture}"
        # One drawing per palette (the preamble reads \HypoPalette), one image when they come out the same.
        drawings = []
        for palette in self.ctx.palettes or (None,):
            head = (f"\\def\\HypoPalette{{{palette}}}\n" if palette else "") + preamble
            svg = self._tikz_svg(code, head)
            if svg is None:
                self.ctx.warn("TIKZ_FAILED", "TikZ compilation failed; diagram shown as source.")
                return '<pre class="hypo-tikz-source"><code>' + escape(code) + "</code></pre>"
            drawings.append((palette, svg))
        urls = {palette: self._svg_url(name, data) for palette, (name, data) in drawings
                if palette is None or data != drawings[0][1][1] or palette == drawings[0][0]}
        url = urls[drawings[0][0]]
        attributes = ""
        if set(urls) == {"dark", "light"}:
            attributes = (' data-logo-dark="' + escape(urls["dark"], quote=True) + '" data-logo-light="'
                          + escape(urls["light"], quote=True) + '"')
        if self.ctx.px_per_mm:
            # pdftocairo sizes the SVG in big points: the diagram's size on the PDF page.
            size = re.search(rb'<svg[^>]*\swidth="([\d.]+)(?:pt)?"', drawings[0][1][1])
            if size:
                width = float(size[1]) * 25.4 / 72 * self.ctx.px_per_mm
                attributes += f' style="width:{round(width, 2):g}px"'
        return '<img class="hypo-tikz" src="' + escape(url, quote=True) + '" alt="Diagram"' + attributes + ">"

    def _tikz_svg(self, code: str, preamble: str) -> tuple[str, bytes] | None:
        """``(file name, SVG bytes)`` of a standalone TikZ picture, or ``None`` when it does not compile."""
        digest = hashlib.sha256((code + preamble).encode()).hexdigest()[:16]
        with tempfile.TemporaryDirectory(prefix="hypodoc-tikz-") as directory:
            work = Path(directory)
            if self.ctx.theme_dir is not None:
                shutil.copytree(self.ctx.theme_dir, work / "theme")
            tex = ("\\documentclass[tikz,border=2pt]{standalone}\n" + preamble
                   + "\n\\begin{document}\n" + code + "\n\\end{document}\n")
            (work / "diagram.tex").write_text(tex, encoding="utf-8")
            result = subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "diagram.tex"],
                                    cwd=work, capture_output=True, text=True)
            if result.returncode:
                return None
            svg = work / f"tikz-{digest}.svg"
            subprocess.run(["pdftocairo", "-svg", str(work / "diagram.pdf"), str(svg)], check=True, capture_output=True)
            return svg.name, svg.read_bytes()

    def _svg_url(self, name: str, data: bytes) -> str:
        if self.ctx.inline_assets:
            return "data:image/svg+xml;base64," + base64.b64encode(data).decode()
        destination = self.ctx.target / "assets" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        return destination.relative_to(self.ctx.target).as_posix()


_VISIBLE_INLINES = frozenset({"Math", "Image", "Code", "RawInline", "Cite", "Note"})


def _has_caption_content(value) -> bool:
    """Whether a caption renders anything visible, including math, images or code."""
    if isinstance(value, list):
        return any(_has_caption_content(item) for item in value)
    if not isinstance(value, dict):
        return False
    kind = value.get("t")
    if kind == "Str":
        return bool(str(value.get("c", "")).strip())
    if kind in _VISIBLE_INLINES:
        return True
    return _has_caption_content(value.get("c"))


def re_ref(inlines: list) -> bool:
    """Link text that is only "ref" means: use the automatic label."""
    return components.plain(inlines).strip().lower() in {"ref", ""}


def has_math(document: dict) -> bool:
    return '"t": "Math"' in json.dumps(document) or '"t":"Math"' in json.dumps(document)
