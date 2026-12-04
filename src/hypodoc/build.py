"""PDF build orchestration for HypoDoc."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from hypodoc import convert as convert_module
from hypodoc import document_options
from hypodoc import resource_files
from hypodoc import themes as themes_module
from hypodoc.build_diagnostics import BuildDiagnostic, blocking, collect


class BuildError(RuntimeError):
    """Raised when a converted LaTeX document cannot be built into a PDF."""


SUPPORTED_PAPERS = frozenset({"a4paper", "letterpaper"})
TECH_THEME = "tech"
TECH_DIR = Path(__file__).resolve().parent / "resources" / "slides" / "tech"


@dataclass(frozen=True)
class BuildResult:
    """Result of a completed PDF build."""

    input_path: Path
    output_path: Path
    diagnostics: tuple[BuildDiagnostic, ...] = ()


def build_pdf(
    input_path: Path | str,
    output_path: Path | str,
    paper: str | None = None,
    theme: str | None = None,
    answer_mode: str | None = None,
    allow_placeholders: bool = False,
    strict: bool = False,
    keep_temp: Path | str | None = None,
) -> BuildResult:
    """Convert a HypoDoc Markdown file and compile it with latexmk/XeLaTeX."""

    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if source == target:
        raise BuildError("Output must not replace the Markdown source.")
    if paper is not None:
        paper = _normalize_paper(paper)

    if not source.is_file():
        raise BuildError(f"Input Markdown file does not exist: {source}")
    if source.suffix.lower() == ".tex":
        return build_tex(source, target, strict=strict, keep_temp=keep_temp)
    if target.exists() and target.is_dir():
        raise BuildError(f"Output path is a directory: {target}")

    try:
        options = document_options.resolve_document_options(
            source, answer_mode=answer_mode
        )
    except document_options.DocumentOptionsError as exc:
        raise BuildError(str(exc)) from exc
    if paper is not None and options.document_type == "beamer":
        raise BuildError("--paper applies to documents; slides use aspectratio.")

    try:
        selected_theme = themes_module.resolve_theme(
            source, override=theme, document_type=options.document_type
        )
        tex_roots: tuple[Path, ...] = ()
        if options.document_type == "beamer":
            takeover = themes_module.takeover_settings(selected_theme)
            if takeover:
                tex_roots = takeover.texinputs
            if TECH_THEME in (selected_theme, themes_module.theme_base(selected_theme)):
                # The vendored VSP-Beamer files must win over a VSP-Beamer
                # installed in the user's texmf tree (another version).
                tex_roots = (TECH_DIR,)
            themes_module.resolve_palette(source, selected_theme)
    except themes_module.ThemeError as exc:
        raise BuildError(str(exc)) from exc

    latexmk = shutil.which("latexmk")
    if latexmk is None:
        raise BuildError(
            "latexmk executable was not found on PATH. Install latexmk and retry "
            "`hypodoc build`."
        )

    xelatex = shutil.which("xelatex")
    if xelatex is None:
        raise BuildError(
            "xelatex executable was not found on PATH. Install XeLaTeX and retry "
            "`hypodoc build`."
        )

    target_parent = target.parent if target.parent != Path("") else Path(".")
    target_parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="hypodoc-build-") as work_name:
        work_dir = Path(work_name)
        tex_path = work_dir / "document.tex"
        pdf_path = work_dir / "document.pdf"

        conversion = convert_module.convert_markdown(
            source, tex_path, theme=theme, answer_mode=options.answer_mode,
            paper=paper,
        )
        try:
            resource_files.prepare_markdown_resources(
                source, work_dir, allow_missing=allow_placeholders
            )
        except resource_files.ResourceError as exc:
            raise BuildError(f"Resource preparation failed.\n{exc}") from exc

        result = subprocess.run(
            [
                latexmk,
                "-xelatex",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "-file-line-error",
                "-outdir=.",
                tex_path.name,
            ],
            cwd=work_dir,
            env=_latex_environment(extra_roots=tex_roots),
            capture_output=True,
            check=False,
            text=True,
        )

        _keep_work_dir(work_dir, keep_temp, exclude_names=frozenset({pdf_path.name}),
                       protected_paths=(source, target), label=source.stem)
        if result.returncode != 0:
            raise BuildError(_latexmk_failure_detail(result, work_dir))

        if not pdf_path.is_file():
            raise BuildError(
                "latexmk finished without creating document.pdf. Re-run with the "
                "same input and inspect latexmk output for missing TeX diagnostics."
            )

        log_path = work_dir / "document.log"
        report = conversion.diagnostics + collect(log_path.read_text(errors="replace") if log_path.exists() else "", tex_path.read_text())
        _enforce_strict(report, strict)
        _replace_pdf(pdf_path, target)

    return BuildResult(input_path=source, output_path=target, diagnostics=report)


def build_tex(
    input_path: Path | str,
    output_path: Path | str,
    tex_roots: tuple[Path | str, ...] = (),
    strict: bool = False,
    keep_temp: Path | str | None = None,
) -> BuildResult:
    """L3: compile a hand-written .tex file as-is (no Pandoc).

    The source directory stays the working directory so ``\\input`` and
    ``\\graphicspath`` keep working; auxiliary files go to an isolated
    ``-outdir``. ``tex_roots`` are added to TEXINPUTS recursively (``root//``),
    e.g. a vsp-beamer checkout providing ``themes/`` and ``shared-assets/``.
    """
    source = Path(input_path).expanduser().resolve()
    target = Path(output_path).expanduser().resolve()
    if not source.is_file():
        raise BuildError(f"Input TeX file does not exist: {source}")
    if source == target:
        raise BuildError("Output must not replace the TeX source.")
    if target.exists() and target.is_dir():
        raise BuildError(f"Output path is a directory: {target}")
    roots = []
    for root in tex_roots:
        path = Path(root).expanduser().resolve()
        if not path.is_dir():
            raise BuildError(f"--tex-root is not a directory: {path}")
        roots.append(path)
    latexmk = shutil.which("latexmk")
    if latexmk is None or shutil.which("xelatex") is None:
        raise BuildError("latexmk and xelatex are required to build .tex files.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="hypodoc-tex-") as work_name:
        work_dir = Path(work_name)
        env = _latex_environment(extra_roots=tuple(roots))
        result = subprocess.run(
            [latexmk, "-xelatex", "-interaction=nonstopmode", "-halt-on-error", "-file-line-error",
             f"-outdir={work_dir}", f"-auxdir={work_dir}", source.name],
            cwd=source.parent, env=env, capture_output=True, check=False, text=True,
        )
        log_path = work_dir / (source.stem + ".log")
        pdf_path = work_dir / (source.stem + ".pdf")
        _keep_work_dir(work_dir, keep_temp, exclude_names=frozenset({pdf_path.name}),
                       protected_paths=(source, target), label=source.stem)
        if result.returncode != 0:
            detail = _latexmk_failure_detail(result, work_dir, log_path)
            raise BuildError(detail)
        if not pdf_path.is_file():
            raise BuildError("latexmk finished without creating a PDF.")
        report = collect(log_path.read_text(errors="replace") if log_path.exists() else "",
                         _flatten_tex(source))
        _enforce_strict(report, strict)
        _replace_pdf(pdf_path, target)
    return BuildResult(input_path=source, output_path=target, diagnostics=report)


def _flatten_tex(source: Path) -> str:
    try:
        return source.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _enforce_strict(report: tuple[BuildDiagnostic, ...], strict: bool) -> None:
    failures = blocking(report)
    if strict and failures:
        raise BuildError("Strict output check failed; existing output was not replaced.\n" +
                         "\n".join(r.message for r in failures))


KEEP_MANIFEST = ".hypodoc-keep-temp.json"


def _keep_work_dir(
    work_dir: Path,
    keep_temp: Path | str | None,
    *,
    exclude_names: frozenset[str] = frozenset(),
    protected_paths: tuple[Path, ...] = (),
    label: str = "build",
) -> Path | None:
    """Copy LaTeX work files for debugging without touching real outputs.

    The compiled PDF is never copied: the target PDF is written only by
    ``_replace_pdf`` after the strict check. Files the user owns (anything
    not written by an earlier ``--keep-temp`` copy, the source and the
    target, plus any earlier copy whose content no longer matches the digest
    recorded in the manifest) are never overwritten; on a clash the copy goes to a fresh
    ``<label>-debug-*`` subdirectory instead.
    """
    if keep_temp is None:
        return None
    destination = Path(keep_temp).expanduser().resolve()
    destination.mkdir(parents=True, exist_ok=True)
    files = sorted(
        path.relative_to(work_dir) for path in work_dir.rglob("*")
        if path.is_file() and not path.is_symlink()
        and path.relative_to(work_dir).parts[0] not in exclude_names
    )
    protected = {Path(path).resolve() for path in protected_paths}
    manifest_path = destination / KEEP_MANIFEST
    owned = _read_keep_manifest(manifest_path)

    def clashes(root: Path, known: dict[str, str]) -> bool:
        for relative in files:
            candidate = root / relative
            if candidate.resolve() in protected or candidate.is_symlink():
                return True
            if not candidate.exists():
                continue
            digest = known.get(relative.as_posix())
            if digest is None or not candidate.is_file() or _sha256(candidate) != digest:
                return True
        return False

    if clashes(destination, owned):
        destination = Path(tempfile.mkdtemp(prefix=f"{label}-debug-{os.getpid()}-", dir=destination))
        manifest_path, owned = destination / KEEP_MANIFEST, {}
    for relative in files:
        copy = destination / relative
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work_dir / relative, copy)
        owned[relative.as_posix()] = _sha256(copy)
    manifest_path.write_text(json.dumps(dict(sorted(owned.items())), indent=2), encoding="utf-8")
    return destination


def _read_keep_manifest(path: Path) -> dict[str, str]:
    """Return ``{relative_posix: sha256}`` for files an earlier copy wrote.

    The legacy list format carries no digests, so none of its entries can be
    proven unchanged and none are treated as owned.
    """
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: value for key, value in data.items() if isinstance(key, str) and isinstance(value, str)}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalize_paper(paper: str) -> str:
    normalized = paper.strip().lower()
    aliases = {
        "a4": "a4paper",
        "letter": "letterpaper",
    }
    normalized = aliases.get(normalized, normalized)
    if normalized not in SUPPORTED_PAPERS:
        supported = ", ".join(sorted(SUPPORTED_PAPERS))
        raise BuildError(
            f"Unsupported paper size: {paper!r}. Use one of: {supported}."
        )
    return normalized


def _replace_pdf(source: Path, target: Path) -> None:
    descriptor, temp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=target.parent
    )
    os.close(descriptor)
    temp_path = Path(temp_name)
    try:
        shutil.copy2(source, temp_path)
        os.replace(temp_path, target)
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


def _latex_environment(extra_roots: tuple[Path, ...] = ()) -> dict[str, str]:
    env = os.environ.copy()
    # Reproducible timestamps are opt-in: CI/release builds export
    # SOURCE_DATE_EPOCH; everyday builds carry the real build time.
    if env.get("SOURCE_DATE_EPOCH"):
        env.setdefault("FORCE_SOURCE_DATE", "1")
        env.setdefault("TZ", "UTC")
    texinputs = [f"{path}//" for path in (*extra_roots, *_texinputs_paths())]
    existing_texinputs = env.get("TEXINPUTS")
    texinputs.append(existing_texinputs if existing_texinputs is not None else "")
    env["TEXINPUTS"] = os.pathsep.join(texinputs)
    return env


def _texinputs_paths() -> tuple[Path, ...]:
    package_root = Path(__file__).resolve().parent
    project_root = package_root.parents[1]

    candidates = (
        project_root / "tex" / "latex" / "hypodoc",
        package_root / "tex" / "latex" / "hypodoc",
    )
    return tuple(path for path in candidates if path.is_dir())


def _latexmk_failure_detail(
    result: subprocess.CompletedProcess[str], work_dir: Path, log_path: Path | None = None
) -> str:
    parts = [
        "LaTeX build failed while running `latexmk -xelatex`.",
        "Action: inspect the diagnostics below, fix the Markdown/configuration or "
        "install the missing TeX package, then retry `hypodoc build`.",
    ]

    log_summary = _log_summary(log_path or work_dir / "document.log")
    if log_summary:
        parts.extend(("", "document.log summary:", log_summary))

    stdout = _tail_text(result.stdout)
    if stdout:
        parts.extend(("", "latexmk stdout:", stdout))

    stderr = _tail_text(result.stderr)
    if stderr:
        parts.extend(("", "latexmk stderr:", stderr))

    if not stdout and not stderr and not log_summary:
        parts.append(f"latexmk exited with code {result.returncode}.")

    return "\n".join(parts)


def _log_summary(log_path: Path) -> str:
    if not log_path.is_file():
        return ""

    lines = log_path.read_text(errors="replace").splitlines()
    interesting: list[str] = []
    for index, line in enumerate(lines):
        normalized = line.lower()
        is_error = (
            line.startswith("!")
            or "latex error" in normalized
            or "package " in normalized
            and " error" in normalized
            or "fatal error" in normalized
            or "undefined control sequence" in normalized
        )
        if is_error:
            start = max(0, index - 2)
            end = min(len(lines), index + 8)
            interesting.extend(lines[start:end])

    if interesting:
        return _tail_lines(interesting, max_lines=80)

    return _tail_lines(lines, max_lines=60)


def _tail_text(text: str, max_lines: int = 80) -> str:
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    return _tail_lines(lines, max_lines=max_lines)


def _tail_lines(lines: list[str], max_lines: int) -> str:
    if not lines:
        return ""
    if len(lines) <= max_lines:
        return "\n".join(lines)
    return "\n".join(
        [f"... showing last {max_lines} of {len(lines)} lines", *lines[-max_lines:]]
    )
