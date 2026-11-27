"""L2 single-file HTML for documents (article/book, handout, sheet, notes...).

The output is one self-contained HTML file: inline CSS, inline offline KaTeX
(fonts embedded as data URLs) and inline images, sized for phones (480px)
as well as desktops and print.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
from html import escape
from importlib import resources
from pathlib import Path
import re

from hypodoc import components, convert, document_options, themes
from hypodoc.build_diagnostics import BuildDiagnostic
from hypodoc.configuration import ConfigurationError, load_frontmatter, split_frontmatter
from hypodoc.html_render import HtmlRenderError, HtmlRenderer, RenderContext, has_math


class WebDocumentError(RuntimeError):
    pass


@dataclass(frozen=True)
class WebDocumentResult:
    input_path: Path
    output_path: Path
    diagnostics: tuple[BuildDiagnostic, ...] = field(default=())


_WEB = Path(str(resources.files("hypodoc").joinpath("resources/web")))
_ACCENTS = {"course-notes": "#286759", "professional-doc": "#285879", "warm-handbook": "#9a5b13",
            "tech-minimal": "#1f5f99", "classic-readable": "#7a3b2e", "ink-paper": "#922e25", "plain": "#245b8f"}


def _katex_inline() -> tuple[str, str]:
    css = (_WEB / "katex/katex.min.css").read_text(encoding="utf-8")

    def embed(match: re.Match) -> str:
        font = _WEB / "katex" / match[1]
        if not font.is_file():
            return "url()"
        return "url(data:font/woff2;base64," + base64.b64encode(font.read_bytes()).decode() + ")"

    css = re.sub(r"url\((fonts/[^)]+\.woff2)\)", embed, css)
    # Drop the woff/ttf fallbacks that are not vendored.
    css = re.sub(r",\s*url\(fonts/[^)]+\.(?:woff|ttf)\)\s*format\(\"(?:woff|truetype)\"\)", "", css)
    js = (_WEB / "katex/katex.min.js").read_text(encoding="utf-8") + "\n" + (
        _WEB / "katex/contrib/auto-render.min.js").read_text(encoding="utf-8")
    return css, js


def _meta_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value)


def build_document_html(
    input_path: Path | str,
    output_path: Path | str,
    theme: str | None = None,
    answer_mode: str | None = None,
    allow_placeholders: bool = False,
) -> WebDocumentResult:
    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if target.is_dir() or target.suffix.lower() not in {".html", ".htm"}:
        target = (target if target.is_dir() or not target.suffix else target.parent) / (source.stem + ".html")
    if target == source:
        raise WebDocumentError("Output must not replace the Markdown source.")
    try:
        opts = document_options.resolve_document_options(source, answer_mode=answer_mode)
        if opts.document_type == "beamer":
            raise WebDocumentError("Slides use the browser deck; this path is for documents.")
        selected = themes.resolve_theme(source, override=theme, document_type=opts.document_type)
        themes.check_compatibility(opts.document_type, opts.layout, selected)
        metadata, body = split_frontmatter(source.read_text(encoding="utf-8"))
    except (document_options.DocumentOptionsError, themes.ThemeError, ConfigurationError) as exc:
        raise WebDocumentError(str(exc)) from exc
    lang = convert.document_language(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    context = RenderContext(source=source, target=target.parent, lang=lang, answer_mode=opts.answer_mode,
                            allow_placeholders=allow_placeholders, inline_assets=True)
    renderer = HtmlRenderer(context)
    try:
        document = components.pandoc_json(body)
        document["blocks"] = renderer.prune_hidden(document["blocks"])
        renderer.collect_targets(document["blocks"])
        content = renderer.blocks(document["blocks"])
    except (components.ComponentError, HtmlRenderError) as exc:
        raise WebDocumentError(str(exc)) from exc

    title = escape(_meta_text(metadata.get("title")) or source.stem)
    header = ['<header class="hypo-doc-header">', f"<h1>{title}</h1>"]
    if metadata.get("subtitle"):
        header.append('<p class="hypo-doc-subtitle">' + escape(_meta_text(metadata["subtitle"])) + "</p>")
    meta_line = " · ".join(escape(_meta_text(metadata.get(key))) for key in ("author", "course", "organization", "date")
                           if metadata.get(key))
    if meta_line:
        header.append('<p class="hypo-doc-meta">' + meta_line + "</p>")
    if metadata.get("abstract"):
        header.append('<div class="hypo-doc-abstract">' + escape(_meta_text(metadata["abstract"])) + "</div>")
    header.append("</header>")

    css = (_WEB / "hypodoc-base.css").read_text(encoding="utf-8") + "\n" + (_WEB / "document.css").read_text(encoding="utf-8")
    accent = str(metadata.get("accent") or _ACCENTS.get(str(selected), "#245b8f"))
    if re.fullmatch(r"#?[0-9a-fA-F]{6}", accent):
        css += "\n:root{--hypo-accent:#" + accent.lstrip("#") + "}"
    math_assets = ""
    if has_math(document):
        katex_css, katex_js = _katex_inline()
        math_assets = (
            "<style>" + katex_css + "</style>\n<script>" + katex_js + "</script>\n"
            "<script>document.addEventListener('DOMContentLoaded',function(){renderMathInElement(document.body,"
            "{delimiters:[{left:'\\\\[',right:'\\\\]',display:true},{left:'\\\\(',right:'\\\\)',display:false}],throwOnError:false});});</script>\n"
        )
    toggle_script = ("<script>(function(){var b=document.querySelector('.hypo-toggle');var r=document.documentElement;"
                     "b.addEventListener('click',function(){r.dataset.theme=r.dataset.theme==='dark'?'light':'dark';});})();</script>")
    html_lang = "en" if lang == "en" else "zh-CN"
    layout_class = f"hypo-layout-{opts.layout} hypo-profile-{opts.document_type} hypo-theme-{escape(str(selected))}"
    page = (
        f'<!doctype html>\n<html lang="{html_lang}" data-theme="light"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title}</title>\n<style>{css}</style>\n{math_assets}</head>\n"
        f'<body class="{layout_class}">\n<button class="hypo-toggle" type="button" aria-label="Toggle light/dark">◐</button>\n'
        + "\n".join(header) + '\n<main class="hypo-doc">\n' + content + "\n</main>\n" + toggle_script + "\n</body></html>\n"
    )
    target.write_text(page, encoding="utf-8")
    return WebDocumentResult(source, target, tuple(context.diagnostics))
