"""Typer command line interface for HypoDoc."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated
from dataclasses import asdict
from importlib.metadata import version as package_version
import json

import typer

from hypodoc import build as build_module
from hypodoc import convert as convert_module
from hypodoc import doctor as doctor_module
from hypodoc import starter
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
    theme: Annotated[str | None, typer.Option(help="Optional compatible theme ID or external theme directory.")] = None,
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
            help="Theme ID or external Beamer directory (relative to the Markdown file). Overrides frontmatter.",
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
            help="Theme ID or external Beamer directory (relative to the Markdown file). Overrides frontmatter.",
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
) -> None:
    """Build a PDF, or an offline Reveal.js presentation with --format html."""

    if format not in {"pdf", "html"}:
        typer.echo("--format must be pdf or html", err=True)
        raise typer.Exit(1)
    if format == "html":
        try:
            result = web_slides.build_html(input_path, output or input_path.parent / "web", theme=theme)
        except (web_slides.WebSlidesError, ValueError, OSError) as exc:
            typer.echo(str(exc), err=True)
            raise typer.Exit(1) from exc
        typer.echo(json.dumps({"ok": True, **asdict(result)}, default=str, ensure_ascii=False) if json_output else f"Generated {result.output_path}")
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
        )
    except (build_module.BuildError, convert_module.ConversionError) as exc:
        if json_output:
            typer.echo(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            typer.echo(str(exc), err=True)
        raise typer.Exit(code=1) from exc
    if json_output:
        typer.echo(json.dumps({"ok": True, **asdict(result)}, default=str, ensure_ascii=False))
    else:
        typer.echo(f"Generated {result.output_path}")
        for diagnostic in result.diagnostics:
            location = f" [{diagnostic.frame_title}]" if diagnostic.frame_title else ""
            typer.echo(f"WARNING {diagnostic.code}{location}: {diagnostic.message}", err=True)
