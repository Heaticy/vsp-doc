"""Exercise the actual VSIX Webview with a simulated VS Code message bridge."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
import argparse
import json

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
HTML = '''<!doctype html><html lang="zh-CN" data-host="vscode"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' data:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'nonce-testnonce' 'self'; connect-src 'none'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'"><link rel="stylesheet" href="/webview.css"></head><body><main id="root"></main><script type="module" nonce="testnonce" src="/webview.js"></script></body></html>'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vsix", type=Path, default=ROOT / "release/hypodoc-vscode-0.3.0-rc.3.vsix")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="hypodoc-preview-test-") as temp:
        with ZipFile(args.vsix) as archive:
            archive.extractall(temp)
        extension = Path(temp) / "extension"
        manifest = json.loads((extension / "package.json").read_text())
        assert "viewsContainers" not in manifest["contributes"]
        title = manifest["contributes"]["menus"]["editor/title"][0]
        assert title["command"] == "hypodoc.openPreviewToSide"
        assert "editorLangId == markdown" in title["when"]
        command = next(c for c in manifest["contributes"]["commands"] if c["command"] == title["command"])
        assert all((extension / p).is_file() for p in command["icon"].values())

        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/":
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.end_headers()
                    self.wfile.write(HTML.encode())
                elif self.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                else:
                    super().do_GET()

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(extension / "dist")))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chromium", headless=True)
                context = browser.new_context(viewport={"width": 1100, "height": 850})
                context.add_init_script("window.__messages=[]; window.__executed=0; window.acquireVsCodeApi=()=>({postMessage:m=>window.__messages.push(m)});")
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.wait_for_load_state("networkidle")
                page.wait_for_function("() => window.__messages.some(m=>m.type==='ready')")

                revision = 0

                def show(source, notice=None):
                    nonlocal revision
                    revision += 1
                    marker = f"preview-revision-{revision}"
                    page.evaluate("m => postMessage(m, '*')", {"type": "document", "source": source + "\n\n" + marker, "resources": {}, "notice": notice})
                    expect(page.locator(".hd-document")).to_contain_text(marker)

                for source in [
                    "---\ntitle: [broken\n---\n# Before\n\n# After\nReadable body.",
                    '# Before\n\n::: {.unknown extra="1"}\nBlock content\n:::\n\n# After\nReadable body.',
                    "# Before\n\n::: {.note}\nBlock content\n\n# After\nReadable body.",
                    "# Before\n\n$\\unknownMacro{x}$\n\n# After\nReadable body.",
                    "# Before\n\n<script>window.__executed=99</script>\n\n# After\nReadable body.",
                ]:
                    show(source)
                    expect(page.locator(".hd-document")).to_contain_text("After")
                    expect(page.locator(".hd-document")).to_contain_text("Readable body.")
                    expect(page.get_by_text("Preview paused", exact=True)).to_have_count(0)
                    assert page.evaluate("window.__executed") == 0
                    assert page.locator("details[open]").count() == 0

                show("# Diagram\n\n```mermaid\nthis is not a diagram {\n```\n\n# After diagram\nStill readable.")
                expect(page.locator(".hd-block-fallback")).to_contain_text("this is not a diagram", timeout=20000)
                expect(page.locator(".hd-document")).to_contain_text("After diagram")
                assert page.locator(".error-icon, .error-text").count() == 0

                show("# Diagram fixed\n\n```mermaid\nflowchart LR\n A-->B\n```\n\n# After diagram\nStill readable.")
                page.locator(".hd-mermaid svg").wait_for(timeout=20000)
                expect(page.locator(".hd-block-fallback")).to_have_count(0)

                # A successful edit replaces the diagnostic view without reopening.
                show("# Corrected\n\nEverything is visible.\n\nMath: $x^2$.\n\n```js\nconst ready = true;\n```")
                expect(page.locator(".hd-document")).to_contain_text("Corrected")
                page.locator(".katex").wait_for()
                page.locator(".hd-code-highlight").wait_for(timeout=20000)
                expect(page.locator(".hd-preview-notice")).to_have_count(0)

                show("# Slides content\n\nBody retained.", "Slides metadata temporarily unsupported.")
                expect(page.locator(".hd-document")).to_contain_text("Body retained.")
                expect(page.locator(".hd-preview-notice")).not_to_have_attribute("open", "")
                output = ROOT / "Extensions/VSCode/test-results"
                output.mkdir(exist_ok=True)
                page.screenshot(path=str(output / "local-recovery.png"))
                assert not errors, errors
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
    print("VSIX preview passed: editor title icon, no sidebar, local recovery, Mermaid recovery, live updates; no runtime errors.")


if __name__ == "__main__":
    main()
