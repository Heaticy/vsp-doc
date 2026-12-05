"""Markdown-to-LaTeX conversion pipeline for HypoDoc."""

from __future__ import annotations

from dataclasses import dataclass
from importlib import resources
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

from hypodoc import components
from hypodoc import document_options
from hypodoc import diagnostics
from hypodoc import slides
from hypodoc import themes as themes_module
from hypodoc import slide_resources
from hypodoc import typography
from hypodoc import handouts
from hypodoc import sheets
from hypodoc.configuration import ConfigurationError, load_frontmatter
from hypodoc.build_diagnostics import BuildDiagnostic


class ConversionError(RuntimeError):
    """Raised when HypoDoc Markdown cannot be converted to LaTeX."""


@dataclass(frozen=True)
class ConversionResult:
    """Result of a completed conversion."""

    input_path: Path
    output_path: Path
    diagnostics: tuple[BuildDiagnostic, ...] = ()


def filter_diagnostics(stderr: str) -> tuple[BuildDiagnostic, ...]:
    """Structured warnings emitted by the Lua filters (fail-open degradations)."""

    results = []
    for line in (stderr or "").splitlines():
        if line.startswith("HYPODOC-DIAGNOSTIC\t"):
            parts = line.split("\t", 2)
            if len(parts) == 3:
                results.append(BuildDiagnostic(parts[1], parts[2]))
    return tuple(dict.fromkeys(results))


def convert_markdown(
    input_path: Path | str,
    output_path: Path | str,
    theme: str | None = None,
    answer_mode: str | None = None,
    paper: str | None = None,
) -> ConversionResult:
    """Convert a HypoDoc Markdown document to LaTeX using Pandoc."""

    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if source == target:
        raise ConversionError("Output must not replace the Markdown source.")

    if not source.is_file():
        raise ConversionError(f"Input Markdown file does not exist: {source}")
    if target.exists() and target.is_dir():
        raise ConversionError(f"Output path is a directory: {target}")

    try:
        options = document_options.resolve_document_options(
            source, answer_mode=answer_mode
        )
    except document_options.DocumentOptionsError as exc:
        raise ConversionError(str(exc)) from exc

    try:
        effective_theme = themes_module.resolve_theme(
            source, override=theme, document_type=options.document_type
        )
    except themes_module.ThemeError as exc:
        raise ConversionError(str(exc)) from exc

    slides_deck = options.document_type == "beamer"
    try:
        themes_module.check_compatibility(options.document_type, options.layout, effective_theme)
    except themes_module.ThemeError as exc:
        raise ConversionError(str(exc)) from exc
    try:
        handouts.validate(source, options.layout, effective_theme)
        sheet_orientation = sheets.validate(source, options.layout, effective_theme)
        document_style = None if slides_deck else typography.resolve(source, paper, options.document_type)
        font_preset = slide_resources.font_preset(source) if slides_deck else None
        slide_options = slides.resolve_slide_options(source) if slides_deck else None
        takeover = themes_module.takeover_settings(effective_theme) if slides_deck else None
        base_theme = themes_module.theme_base(effective_theme) if slides_deck else None
        if slides_deck:
            themes_module.resolve_palette(source, effective_theme)
    except (ConfigurationError, slides.SlidesError, themes_module.ThemeError) as exc:
        raise ConversionError(str(exc)) from exc

    pandoc = shutil.which("pandoc")
    if pandoc is None:
        raise ConversionError(
            "Pandoc executable was not found on PATH. Install Pandoc and retry "
            "`hypodoc convert`."
        )
    pandoc_check = diagnostics.check_pandoc(pandoc)
    if not pandoc_check.ok:
        raise ConversionError(pandoc_check.detail + "\n" + pandoc_check.remediation)

    target_parent = target.parent if target.parent != Path("") else Path(".")
    target_parent.mkdir(parents=True, exist_ok=True)

    temp_path = _make_temp_output(target_parent, target.name)
    normalized_source: Path | None = None
    try:
        pandoc_source = source
        if slides_deck:
            try:
                normalized_markdown = slides.normalize_slides_markdown(source)
                normalized_markdown = components.prepare_markdown(str(normalized_markdown), effective_theme)
            except (slides.SlidesError, components.ComponentError) as exc:
                raise ConversionError(str(exc)) from exc

            normalized_source = _make_temp_markdown(target_parent, source.name)
            normalized_source.write_text(
                _prepend_frontmatter(source, str(normalized_markdown)),
                encoding="utf-8",
            )
            pandoc_source = normalized_source
        else:
            original = source.read_text(encoding="utf-8")
            frontmatter = _frontmatter_block(original)
            body = original[len(frontmatter):]
            try:
                prepared = components.prepare_markdown(body, effective_theme)
            except components.ComponentError as exc:
                raise ConversionError(str(exc)) from exc
            if prepared != body:
                normalized_source = _make_temp_markdown(target_parent, source.name)
                normalized_source.write_text(_prepend_frontmatter(source, prepared), encoding="utf-8")
                pandoc_source = normalized_source

        with (
            resources.as_file(
                resources.files("hypodoc").joinpath(
                    "resources", "filters", "slides.lua" if slides_deck else "hypodoc.lua"
                )
            ) as lua_filter,
            resources.as_file(
                resources.files("hypodoc").joinpath(
                    "resources",
                    "templates",
                    ("hypodoc-slides-takeover.tex" if takeover else "hypodoc-slides.tex")
                    if slides_deck else "hypodoc.tex",
                )
            ) as template,
        ):
            language = document_language(source)
            command = [
                pandoc,
                str(pandoc_source),
                "--from=markdown+yaml_metadata_block+fenced_divs+header_attributes"
                + ("-blank_before_header" if slides_deck else "")
                + ("-native_divs-native_spans" if options.layout in {"handout", "sheet"} else ""),
                f"--to={'beamer' if slides_deck else 'latex'}",
                "--standalone",
                "--wrap=none",
                f"--template={template}",
                f"--lua-filter={lua_filter}",
                f"--metadata=documentclass:{options.document_type}",
                f"--metadata=layout:{options.layout}",
                f"--metadata=hypo_lang:{language}",
                f"--output={temp_path}",
            ]
            document_filter = resources.files("hypodoc").joinpath("resources", "filters", "document.lua")
            if slides_deck:
                command.insert(command.index(f"--lua-filter={lua_filter}"), f"--lua-filter={document_filter}")
                try:
                    asset_dir = slide_resources.export(
                        target_parent, effective_theme, takeover.files if takeover else None)
                except (OSError, ValueError) as exc:
                    raise ConversionError(str(exc)) from exc
                theme_dir = "theme" if isinstance(effective_theme, Path) else "."
                theme_file = "theme/theme.tex" if isinstance(effective_theme, Path) else f"{effective_theme}.tex"
                command.extend([
                    "--slide-level=3", "--listings",
                    f"--metadata=aspectratio:{options.aspectratio}",
                    f"--metadata=theme_file:{theme_file}",
                    f"--metadata=theme_dir:{theme_dir}",
                    f"--metadata=resources_dir:{asset_dir.name}",
                    f"--metadata=font_preset:{font_preset}",
                    f"--metadata=answer_mode:{options.answer_mode}",
                    "--metadata=hypo_slides:true",
                    f"--metadata=title_page:{str(slide_options.title_page).lower()}",
                    f"--metadata=section_dividers:{str(slide_options.section_dividers).lower()}",
                    f"--metadata=subsection_dividers:{str(slide_options.subsection_dividers).lower()}",
                ])
                if base_theme:
                    command.append(f"--metadata=base_theme_file:{base_theme}.tex")
                if effective_theme == "tech" or base_theme == "tech":
                    command.append("--metadata=hypo_native_layout:true")
                if takeover:
                    command.append(f"--metadata=document_class:{takeover.document_class}")
                    if takeover.class_options:
                        command.append(f"--metadata=class_options:{takeover.class_options}")
                    if takeover.manage_fonts:
                        command.append("--metadata=manage_fonts:true")
            else:
                # Installed wheels are unpacked; keep both filters in package resources.
                command.insert(command.index(f"--lua-filter={lua_filter}"), f"--lua-filter={document_filter}")
                if options.layout in {"handout", "sheet"}:
                    handout_filter = resources.files("hypodoc").joinpath("resources", "filters", "handout.lua")
                    command.insert(command.index(f"--lua-filter={document_filter}"), f"--lua-filter={handout_filter}")
                if options.layout == "sheet":
                    sheet_filter = resources.files("hypodoc").joinpath("resources", "filters", "sheet.lua")
                    command.insert(command.index(f"--lua-filter={document_filter}"), f"--lua-filter={sheet_filter}")
                command.extend([
                    "--no-highlight",
                    f"--metadata=fontsize:{document_style.fontsize}",
                    f"--metadata=answer_mode:{options.answer_mode}",
                ])
                if options.document_type == "book":
                    command.append("--metadata=document_book:true")
                command.append(
                    f"--top-level-division={_top_level_division(options.document_type)}"
                )

            result = subprocess.run(
                command,
                capture_output=True,
                check=False,
                text=True,
            )

        if result.returncode != 0:
            detail = _pandoc_error_detail(result)
            raise ConversionError(f"HypoDoc Markdown conversion failed.\n{detail}")
        filter_warnings = filter_diagnostics(result.stderr)
        if takeover:
            _apply_takeover(temp_path, takeover)

        if not slides_deck:
            preamble_commands = [f"\\HypoSetAnswerMode{{{options.answer_mode}}}",
                                 f"\\HypoSetLanguage{{{language}}}"]
            if _should_emit_theme_selection(effective_theme, theme):
                preamble_commands.append(f"\\HypoUseTheme{{{effective_theme}}}")
            if document_style is not None:
                preamble_commands.extend(document_style.commands)
            if options.layout == "handout":
                preamble_commands.append("\\HypoUseHandoutLayout")
                if effective_theme == "ink-paper":
                    try:
                        background = handouts.export_background(target_parent)
                    except (OSError, ConfigurationError) as exc:
                        raise ConversionError(str(exc)) from exc
                    preamble_commands.append(f"\\HypoSetHandoutBackground{{{background}}}")
            if options.layout == "sheet":
                preamble_commands.append(f"\\HypoUseSheetLayout{{{sheet_orientation}}}")
            _insert_preamble_commands(temp_path, preamble_commands)
            if document_style is not None:
                text = temp_path.read_text(encoding="utf-8")
                temp_path.write_text(f"\\providecommand{{\\HypoPaperSize}}{{{document_style.paper}}}\n" + text, encoding="utf-8")

        os.replace(temp_path, target)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise
    finally:
        if normalized_source is not None:
            normalized_source.unlink(missing_ok=True)

    return ConversionResult(input_path=source, output_path=target, diagnostics=filter_warnings)


def _apply_takeover(tex_path: Path, takeover: themes_module.Takeover) -> None:
    """Insert raw theme.json TeX after Pandoc so it is never escaped."""

    text = tex_path.read_text(encoding="utf-8")
    for marker, value in (("%HYPODOC-BRIDGE-PREAMBLE", takeover.preamble),
                          ("%HYPODOC-BRIDGE-COMMANDS", takeover.bridge_commands()),
                          ("%HYPODOC-BRIDGE-AFTER-META", takeover.after_meta)):
        if marker not in text:
            raise ConversionError(f"Takeover template is missing {marker}.")
        text = text.replace(marker, value, 1)
    tex_path.write_text(text, encoding="utf-8")


def document_language(source: Path) -> str:
    """``lang: en`` (or en-US, ...) switches default labels to English."""

    try:
        value = str(load_frontmatter(source).get("lang") or "").strip().lower()
    except ConfigurationError:
        value = ""
    if value:
        return "en" if value.startswith("en") else "zh"
    # Without an explicit lang, a document with no CJK text is English.
    text = source.read_text(encoding="utf-8")
    return "zh" if re.search(r"[\u3400-\u9fff\uf900-\ufaff]", text) else "en"


def _make_temp_output(parent: Path, output_name: str) -> Path:
    suffix = ".tmp.tex"
    prefix = f".{output_name}."
    descriptor, name = tempfile.mkstemp(prefix=prefix, suffix=suffix, dir=parent)
    os.close(descriptor)
    return Path(name)


def _make_temp_markdown(parent: Path, input_name: str) -> Path:
    prefix = f".{input_name}."
    descriptor, name = tempfile.mkstemp(prefix=prefix, suffix=".tmp.md", dir=parent)
    os.close(descriptor)
    return Path(name)


def _should_emit_theme_selection(effective_theme: str, override: str | None) -> bool:
    return override is not None or effective_theme != themes_module.DEFAULT_THEME


def _top_level_division(document_type: str) -> str:
    if document_type == "article":
        return "section"
    return "chapter"


def _insert_preamble_commands(tex_path: Path, commands: list[str]) -> None:
    text = tex_path.read_text(encoding="utf-8")
    needle = "\\usepackage{hypodoc}"
    if needle not in text:
        raise ConversionError(
            "Generated LaTeX did not load hypodoc, so document options "
            "could not be applied."
        )

    replacement = "\n".join([needle, *commands])
    tex_path.write_text(text.replace(needle, replacement, 1), encoding="utf-8")


def _prepend_frontmatter(source: Path, body: str) -> str:
    frontmatter = _frontmatter_block(source.read_text(encoding="utf-8"))
    if not frontmatter:
        return body
    return f"{frontmatter.rstrip()}\n\n{body.lstrip()}"


def _frontmatter_block(text: str) -> str:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return ""

    for index, line in enumerate(lines[1:], start=1):
        if line.strip() in {"---", "..."}:
            return "".join(lines[: index + 1])
    return ""


def _pandoc_error_detail(result: subprocess.CompletedProcess[str]) -> str:
    stderr = result.stderr.strip()
    stdout = result.stdout.strip()
    lua_error = re.search(r"\.lua:\d+: (.+)", stderr)
    if lua_error:
        return lua_error[1]
    stderr = "\n".join(line for line in stderr.splitlines() if not line.startswith("HYPODOC-DIAGNOSTIC\t"))
    if stderr and stdout:
        return f"{stderr}\n{stdout}"
    return stderr or stdout or f"pandoc exited with code {result.returncode}"
