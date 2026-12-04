"""Typer command line interface for HypoDoc."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from dataclasses import asdict
from importlib.metadata import version as package_version
import json
import os

import typer

from hypodoc import build as build_module
from hypodoc import convert as convert_module
from hypodoc import doctor as doctor_module
from hypodoc import starter
from hypodoc import audit as audit_module
from hypodoc import document_options as document_options_module
from hypodoc import web_document
from hypodoc import web_slides
from hypodoc import themes as themes_module


app = typer.Typer(
    help="HypoDoc command line tools for conversion, builds, and diagnostics.",
    no_args_is_help=True,
)


@app.callback(invoke_without_command=True)
def main(version: Annotated[bool, typer.Option("--version", is_eager=True)] = False):
    if version:
        typer.echo(package_version("hypodoc"))
        raise typer.Exit()


@app.command("init")
def init_document(
    output: Annotated[Path, typer.Argument(help="New Markdown file; existing files are never overwritten.")],
    template: Annotated[str, typer.Option(help=", ".join(starter.TEMPLATES))] = "document",
    theme: Annotated[str | None, typer.Option(help="Compatible theme ID (slides: tech) or external Beamer directory.")] = None,
) -> None:
    """Create a ready-to-edit source file from an installed template."""
    try:
        target = starter.create(output, template, theme)
    except (OSError, ValueError, themes_module.ThemeError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc
    typer.echo(f"Created {target}")


@app.command("themes")
def list_themes() -> None:
    """List themes and supported document profiles."""
    for name in themes_module.THEME_REGISTRY:
        typer.echo(f"{name}: {themes_module.describe_theme(name)}")


@app.command("doctor")
def doctor(
    target: Annotated[str, typer.Option(help="Operation to check: convert, build, evidence.")] = "build",
    json_output: Annotated[bool, typer.Option("--json", help="Machine-readable diagnostics.")] = False,
) -> None:
    """Check dependencies for an operation; optional tools do not block builds."""

    doctor_module.run(target, json_output)


@app.command("convert")
def convert(
    input_path: Annotated[
        Path,
        typer.Argument(
            exists=True,
            file_okay=True,
            dir_okay=False,
            readable=True,
            help="HypoDoc Markdown input file.",
        ),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            file_okay=True,
            dir_okay=False,
            writable=True,
            help="LaTeX output file.",
        ),
    ] = None,
    theme: Annotated[
        str | None,
        typer.Option(
            "--theme",
            help="Override frontmatter with a theme ID (slides default: tech) or a source-relative Beamer directory.",
        ),
    ] = None,
    answer_mode: Annotated[
        str | None,
        typer.Option(
            "--answer-mode",
            help=(
                "Answer visibility mode: student, review, or teacher. "
                "Overrides the Markdown frontmatter answer_mode."
            ),
        ),
    ] = None,
) -> None:
    """Convert HypoDoc Markdown to a standalone LaTeX document."""

    try:
        convert_module.convert_markdown(
            input_path, output or input_path.with_suffix(".tex"), theme=theme, answer_mode=answer_mode,
        )
    except convert_module.ConversionError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Generated {output or input_path.with_suffix('.tex')}")


@app.command("build")
def build(
    input_path: Annotated[
        Path,
        typer.Argument(help="HypoDoc Markdown file, or a .tex file to compile directly (L3)."),
    ],
    output: Annotated[
        Path | None,
        typer.Option(
            "--output",
            "-o",
            file_okay=True,
            dir_okay=True,
            writable=True,
            help="PDF file, or directory for --format html.",
        ),
    ] = None,
    paper: Annotated[
        str | None,
        typer.Option(
            "--paper",
            help="Paper size for the generated PDF: a4paper or letterpaper.",
        ),
    ] = None,
    theme: Annotated[
        str | None,
        typer.Option(
            "--theme",
            help="Override frontmatter with a theme ID (slides default: tech) or a source-relative Beamer directory.",
        ),
    ] = None,
    answer_mode: Annotated[
        str | None,
        typer.Option(
            "--answer-mode",
            help=(
                "Answer visibility mode: student, review, or teacher. "
                "Overrides the Markdown frontmatter answer_mode."
            ),
        ),
    ] = None,
    allow_placeholders: Annotated[
        bool,
        typer.Option(
            "--allow-placeholders",
            help="Allow missing local assets to render as explicit PDF placeholders.",
        ),
    ] = False,
    format: Annotated[str, typer.Option("--format", help="Output target: pdf or html.")] = "pdf",
    strict: Annotated[bool, typer.Option(help="Fail on overflow or missing glyphs; preserve existing output.")] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Machine-readable result and warnings.")] = False,
    tex_root: Annotated[list[Path], typer.Option("--tex-root", help="Extra TEXINPUTS root for .tex input (repeatable).")] = [],
    keep_temp: Annotated[Path | None, typer.Option("--keep-temp", help="Copy the LaTeX work directory here for debugging.")] = None,
) -> None:
    """Build a PDF, or offline HTML with --format html (slides: Reveal deck; documents: one file)."""

    def fail(message: str) -> None:
        if json_output:
            typer.echo(json.dumps({"ok": False, "error": message}, ensure_ascii=False))
        else:
            typer.echo(message, err=True)
        raise typer.Exit(code=1)

    if not input_path.exists():
        fail(f"Input file does not exist: {input_path}")
    if not input_path.is_file():
        fail(f"Input path is not a file: {input_path}")
    if not os.access(input_path, os.R_OK):
        fail(f"Input file is not readable: {input_path}")
    if format not in {"pdf", "html"}:
        fail("--format must be pdf or html")
    if input_path.suffix.lower() == ".tex":
        if format != "pdf":
            fail(".tex input builds PDF only.")
        try:
            result = build_module.build_tex(
                input_path, output or input_path.with_suffix(".pdf"), tex_roots=tuple(tex_root),
                strict=strict, keep_temp=keep_temp,
            )
        except build_module.BuildError as exc:
            fail(str(exc))
        _report(result, json_output)
        return
    if format == "html":
        try:
            profile = document_options_module.resolve_document_options(input_path).document_type
        except document_options_module.DocumentOptionsError as exc:
            fail(str(exc))
        try:
            if profile == "beamer":
                result = web_slides.build_html(
                    input_path, output or input_path.parent / f"{input_path.stem}-web", theme=theme,
                    answer_mode=answer_mode, allow_placeholders=allow_placeholders,
                )
            else:
                result = web_document.build_document_html(
                    input_path, output or input_path.with_suffix(".html"), theme=theme,
                    answer_mode=answer_mode, allow_placeholders=allow_placeholders,
                )
        except (web_slides.WebSlidesError, web_document.WebDocumentError, ValueError, OSError) as exc:
            fail(str(exc))
        _report(result, json_output)
        return
    try:
        result = build_module.build_pdf(
            input_path,
            output or input_path.with_suffix(".pdf"),
            paper=paper,
            theme=theme,
            answer_mode=answer_mode,
            allow_placeholders=allow_placeholders,
            strict=strict,
            keep_temp=keep_temp,
        )
    except (build_module.BuildError, convert_module.ConversionError) as exc:
        fail(str(exc))
    _report(result, json_output)


def _report(result, json_output: bool) -> None:
    if json_output:
        typer.echo(json.dumps({"ok": True, **asdict(result)}, default=str, ensure_ascii=False))
        return
    typer.echo(f"Generated {result.output_path}")
    for diagnostic in getattr(result, "diagnostics", ()):
        location = f" [{diagnostic.frame_title}]" if diagnostic.frame_title else ""
        typer.echo(f"WARNING {diagnostic.code}{location}: {diagnostic.message}", err=True)


@app.command("audit")
def audit(
    pdf: Annotated[Path, typer.Argument(exists=True, dir_okay=False, readable=True, help="PDF to audit.")],
    render_dir: Annotated[Path | None, typer.Option("--render-dir", help="Write one PNG per page here.")] = None,
    json_output: Annotated[bool, typer.Option("--json", help="Machine-readable report.")] = False,
    tolerance: Annotated[float, typer.Option(help="Text bbox tolerance in pt.")] = 6.0,
) -> None:
    """Check a PDF for out-of-page text/images, images covering text and blank pages."""
    try:
        report = audit_module.audit_pdf(pdf, render_dir=render_dir, text_tolerance=tolerance)
    except audit_module.AuditError as exc:
        if json_output:
            typer.echo(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=2) from exc
    if json_output:
        typer.echo(json.dumps(report.to_dict(), ensure_ascii=False))
    else:
        typer.echo(f"{pdf}: {report.pages} pages, engine={report.engine}, "
                   f"{len(report.issues)} issue(s)")
        for issue in report.issues:
            typer.echo(f"  page {issue.page}: {issue.code}: {issue.message}")
        if report.rendered:
            typer.echo(f"Rendered {len(report.rendered)} page(s) to {render_dir}")
    if not report.ok:
        raise typer.Exit(code=1)


@app.command("web-fonts")
def web_fonts_command(
    path: Annotated[Path, typer.Argument(exists=True, help="Browser deck directory or its HTML page.")],
) -> None:
    """Subset the web fonts of a browser deck to the characters its page now uses (writes fonts/)."""
    from hypodoc import web_fonts

    index = path / "index.html" if path.is_dir() else path
    try:
        missing = web_fonts.subset_fonts(index)
    except (web_fonts.WebFontsError, OSError) as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"Generated {index.parent / web_fonts.STYLESHEET}")
    if missing:
        typer.echo("WARNING MISSING_GLYPH: No web font has these characters: "
                   + " ".join(chr(point) for point in sorted(missing)), err=True)


@app.command("preview")
def preview(
    path: Annotated[Path, typer.Argument(exists=True, help="HTML file or output directory to serve.")],
    port: Annotated[int, typer.Option(help="Port to listen on (0 = any free port).")] = 8000,
    open_browser: Annotated[bool, typer.Option("--open", help="Open the page in a browser.")] = False,
    host: Annotated[str, typer.Option(help="Interface to bind.")] = "127.0.0.1",
) -> None:
    """Serve HTML output locally (needed for module scripts and fonts)."""
    from hypodoc import serve
    serve.serve(path, port=port, open_browser=open_browser, host=host)


@app.command("watch")
def watch(
    inputs: Annotated[list[Path], typer.Argument(exists=True, dir_okay=False, help="Source files to rebuild.")],
    format: Annotated[str, typer.Option("--format", help="pdf or html.")] = "pdf",
    interval: Annotated[float, typer.Option(help="Polling interval in seconds.")] = 0.5,
    once: Annotated[bool, typer.Option(hidden=True)] = False,
) -> None:
    """Rebuild when a source file or a sibling resource changes (Ctrl-C to stop)."""
    from hypodoc import serve

    def rebuild(source: Path) -> None:
        arguments = ["build", str(source), "--format", format]
        try:
            app(arguments, standalone_mode=False)
        except SystemExit:
            pass
        except Exception as exc:  # keep watching after a failed build
            typer.echo(f"Build failed: {exc}", err=True)

    serve.watch(inputs, rebuild, interval=interval, once=once)
