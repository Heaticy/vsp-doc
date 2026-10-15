"""Document layout/navigation regressions against an actual packaged Webview."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
import argparse
import base64
import json
from playwright.sync_api import expect, sync_playwright
from playwright_preview import HTML, ROOT

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vsix", type=Path, default=ROOT / "release/hypodoc-vscode-0.3.0-rc.4.vsix")
    parser.add_argument("--inspect-only", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory(prefix="hypodoc-documents-") as temp:
        with ZipFile(args.vsix) as archive:
            archive.extractall(temp)
        dist = Path(temp) / "extension/dist"
        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/":
                    self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(HTML.encode())
                elif self.path == "/favicon.ico":
                    self.send_response(204); self.end_headers()
                else:
                    super().do_GET()
            def log_message(self, *args): pass
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=str(dist)))
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(channel="chromium", headless=True)
                context = browser.new_context(viewport={"width": 375, "height": 812})
                context.add_init_script("window.__messages=[]; window.acquireVsCodeApi=()=>({postMessage:m=>window.__messages.push(m)});")
                page = context.new_page(); errors=[]
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{server.server_port}/")
                page.wait_for_load_state("networkidle")
                page.wait_for_function("() => window.__messages.some(m=>m.type==='ready')")
                image = "data:image/svg+xml;base64," + base64.b64encode(b'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="400"><rect width="1200" height="400" fill="steelblue"/></svg>').decode()
                columns = "| " + " | ".join(f"Column{i}" for i in range(12)) + " |"
                divider = "| " + " | ".join("---" for _ in range(12)) + " |"
                values = "| " + " | ".join("Wide content" for _ in range(12)) + " |"
                source = '\n'.join([
                    '---', 'profile: article', 'title: Metadata document title', 'author: Author', "date: '2026'", '---', '',
                    '# Formatting **bold** and $x^2$', '', '[Jump to details](#details)', '', '[External docs](https://example.test/docs)', '',
                    columns, divider, values, '', '![Wide picture](assets/wide.svg)', '',
                    '::: {.figure src="assets/wide.svg" width="60%" caption="Sized picture"}', ':::', '',
                    '> ```js', '> const nested = true;', '> ```', '',
                    '## Details', '', 'Details body.', '',
                ])
                page.evaluate("m => postMessage(m, '*')", {"type":"document","source":source,"resources":{"assets/wide.svg":image}})
                expect(page.locator(".hd-document")).to_contain_text("Details body.")
                page.locator(".hd-code-highlight").wait_for(timeout=20000)
                page.wait_for_function("() => [...document.querySelectorAll('img')].every(i=>i.complete && i.naturalWidth>0)")
                metrics = page.evaluate("""() => ({
                    metadataTitle: !!document.querySelector('.hd-document-title'),
                    headingStrong: !!document.querySelector('h1 strong'),
                    headingMath: !!document.querySelector('h1 .katex'),
                    anchor: !!document.getElementById('details'),
                    viewport: innerWidth,
                    pageWidth: document.documentElement.scrollWidth,
                    imageWidth: document.querySelector('img').getBoundingClientRect().width,
                    documentWidth: document.querySelector('.hd-document').getBoundingClientRect().width,
                    nestedPre: document.querySelectorAll('pre pre').length,
                    mathBaseDisplay: getComputedStyle(document.querySelector('h1 .katex .base')).display,
                    mathBaseWrap: getComputedStyle(document.querySelector('h1 .katex .base')).whiteSpace,
                })""")
                print(json.dumps(metrics),flush=True)
                out = ROOT / "Extensions/VSCode/test-results"; out.mkdir(exist_ok=True)
                page.screenshot(path=str(out / ("document-before.png" if args.inspect_only else "document-narrow.png")))
                if not args.inspect_only:
                    assert metrics["metadataTitle"] and metrics["headingStrong"] and metrics["headingMath"] and metrics["anchor"]
                    assert metrics["pageWidth"] <= metrics["viewport"]
                    assert metrics["imageWidth"] <= metrics["documentWidth"]
                    assert metrics["nestedPre"] == 0
                    assert metrics["mathBaseDisplay"] == "inline-block" and metrics["mathBaseWrap"] == "nowrap"
                    table = page.locator(".hd-table-scroll")
                    assert table.evaluate("e=>e.scrollWidth > e.clientWidth")
                    page.get_by_role("link",name="Jump to details").click()
                    assert page.evaluate("location.hash") == "#details"
                    page.locator("h2").dblclick()
                    assert page.evaluate("window.__messages.some(m=>m.type==='navigate' && m.line>1)")
                    page.get_by_role("link", name="External docs").click()
                    assert page.evaluate("window.__messages.some(m=>m.type==='link' && m.href==='https://example.test/docs')")
                    page.set_viewport_size({"width":1440,"height":900})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                    page.screenshot(path=str(out / "document-wide.png"))
                    damaged = "![Picture](./assets/a.png)\n\n# After picture\nReadable after image."
                    page.evaluate("m => postMessage(m, '*')", {"type":"document","source":damaged,"resources":{"./assets/a.png":"data:image/png;base64,broken"}})
                    expect(page.locator(".hd-resource-blocked")).to_contain_text("Picture")
                    expect(page.locator(".hd-document")).to_contain_text("Readable after image.")
                    page.evaluate("m => postMessage(m, '*')", {"type":"document","source":damaged,"resources":{"./assets/a.png":image}})
                    page.locator(".hd-document img").wait_for()
                    page.wait_for_function("() => document.querySelector('.hd-document img')?.naturalWidth > 0")
                    expect(page.locator(".hd-resource-blocked")).to_have_count(0)
                    assert not errors,errors
                browser.close()
        finally:
            server.shutdown(); server.server_close()
    if not args.inspect_only: print("VSIX documents passed: metadata, headings, anchors, tables, pictures, code and source navigation.")

if __name__ == "__main__": main()
