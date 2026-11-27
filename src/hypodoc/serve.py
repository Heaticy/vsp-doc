"""Feedback loop helpers: a local static server and a polling file watcher."""
from __future__ import annotations

from functools import partial
import http.server
from pathlib import Path
import socketserver
import threading
import time
import urllib.parse
from typing import Callable, Iterable
import webbrowser

import typer

WATCH_SUFFIXES = {".md", ".tex", ".sty", ".cls", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".pdf",
                  ".css", ".js", ".json", ".yaml", ".yml", ".bib", ".webp", ".mp4"}


class _Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".js": "text/javascript", ".mjs": "text/javascript", ".woff2": "font/woff2",
                      ".svg": "image/svg+xml"}

    def log_message(self, format, *args):  # noqa: A002 - stdlib signature
        pass


class _SingleFileHandler(_QuietHandler):
    """Serves exactly one file (``/`` or ``/<name>``); everything else is 404."""

    page = ""

    def translate_path(self, path):
        requested = urllib.parse.unquote(path.split("?", 1)[0].split("#", 1)[0])
        if requested in {"/", "/" + self.page}:
            return str(Path(self.directory) / self.page)
        return str(Path(self.directory) / ".hypodoc-not-served" / "missing")

    def list_directory(self, path):
        self.send_error(404)
        return None


def make_server(path: Path, port: int = 8000, host: str = "127.0.0.1") -> tuple[_Server, str]:
    """Create (not start) a server for an output directory or one HTML file.

    A directory (browser deck) is served whole; a single HTML file is served
    alone so sibling sources and teacher copies stay private.
    """
    path = Path(path).expanduser().resolve()
    if path.is_dir():
        root, page = path, ""
        handler = partial(_QuietHandler, directory=str(root))
    else:
        root, page = path.parent, path.name
        single = type("_PageHandler", (_SingleFileHandler,), {"page": page})
        handler = partial(single, directory=str(root))
    server = _Server((host, port), handler)
    url = f"http://{host}:{server.server_address[1]}/{page}"
    return server, url


def serve(path: Path, port: int = 8000, open_browser: bool = False, host: str = "127.0.0.1") -> None:
    server, url = make_server(path, port, host)
    typer.echo(f"Serving {url}  (Ctrl-C to stop)")
    if open_browser:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def snapshot(sources: Iterable[Path]) -> dict[Path, float]:
    """Modification times of the sources and resource files beside them.

    Build outputs (``<stem>.pdf``, ``<stem>.html``, ``*-web/`` decks,
    hidden and ``hypodoc-resources-*`` folders) are not watched.
    """
    state: dict[Path, float] = {}
    for source in sources:
        source = Path(source).resolve()
        outputs = {source.with_suffix(".pdf"), source.with_suffix(".html"), source.with_suffix(".tex")}
        for path in [source, *source.parent.rglob("*")]:
            relative = path.relative_to(source.parent).parts
            if len(relative) > 4 or not path.is_file() or (path != source and path in outputs):
                continue
            if any(part.startswith((".", "hypodoc-resources-")) or part.endswith("-web") or part in {"build", "node_modules"}
                   for part in relative[:-1]) or relative[-1].startswith("."):
                continue
            if path != source and path.suffix.lower() not in WATCH_SUFFIXES:
                continue
            try:
                state[path] = path.stat().st_mtime
            except OSError:
                pass
    return state


def watch(sources: list[Path], rebuild: Callable[[Path], None], interval: float = 0.5, once: bool = False) -> None:
    sources = [Path(s).resolve() for s in sources]
    for source in sources:
        rebuild(source)
    if once:
        return
    previous = snapshot(sources)
    typer.echo("Watching for changes (Ctrl-C to stop)...")
    try:
        while True:
            time.sleep(interval)
            current = snapshot(sources)
            changed = {path for path in set(current) | set(previous) if current.get(path) != previous.get(path)}
            previous = current
            if not changed:
                continue
            for source in sources:
                if any(path.is_relative_to(source.parent) for path in changed):
                    typer.echo(f"Change detected; rebuilding {source.name}")
                    rebuild(source)
            previous = snapshot(sources)
    except KeyboardInterrupt:
        pass
