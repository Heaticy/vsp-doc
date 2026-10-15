"""Daily-workflow regressions. Run against Desktop Vite on port 4317.

The bridge is simulated for deterministic cancellation/IO races; Electron's
real main-process close behavior is separately covered by the host unit tests.
"""
from pathlib import Path
import re
import subprocess

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "Apps/Desktop/test-results/polish"
URL = "http://127.0.0.1:4317"
BRIDGE = """() => {
  localStorage.clear();
  localStorage.setItem('hypodoc.draft', '# Original\\n\\nOriginal body.\\n');
  window.__writes = [];
  window.__next = {path:'/next.md', name:'next.md', content:'# Next\\n\\nNext body.\\n'};
  window.hypodocDesktop = {
    openDocument: async () => window.__next,
    openWorkspace: async () => ({path:'/', name:'Workspace', documents:[{path:'/next.md', name:'next.md', relativePath:'next.md'}]}),
    readWorkspaceDocument: async () => window.__next,
    saveDocument: async input => {
      window.__writes.push(input);
      if (window.__saveMode === 'cancel') return null;
      if (window.__saveMode === 'fail') throw new Error('Disk is read-only');
      if (window.__saveMode === 'delay') await new Promise(resolve => window.__resolveSave = resolve);
      return {path:input.path || '/saved.md', name:'saved.md'};
    }
  };
}"""


def replace(page, source):
    page.get_by_role("button", name="Split", exact=True).click()
    page.locator(".cm-content").click()
    page.keyboard.press("Control+a")
    page.keyboard.insert_text(source)


def settings(page):
    page.get_by_role("button", name="More document actions").click()
    page.get_by_role("menuitem", name="Settings", exact=True).click()
    return page.get_by_role("dialog", name="Settings")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chromium", headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        context.add_init_script(f"({BRIDGE})()")
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(URL)
        page.wait_for_load_state("networkidle")
        expect(page.locator(".save-status")).to_have_text("Unsaved changes")
        page.keyboard.press("Control+s")
        expect(page.locator(".save-status")).to_have_text("No unsaved changes")
        assert page.evaluate("window.__writes[0].path") is None

        # Same editor DOM, selection and undo history across view/theme/gutter changes.
        page.locator(".cm-content").click()
        page.keyboard.press("Control+End")
        page.keyboard.insert_text("POLISH_MARKER")
        page.evaluate("window.__editor = document.querySelector('.cm-editor')")
        page.get_by_role("button", name="Read", exact=True).click()
        expect(page.locator(".editor-pane")).to_be_hidden()
        page.get_by_role("button", name="Split", exact=True).click()
        dialog = settings(page)
        dialog.get_by_role("button", name="Dark", exact=True).click()
        dialog.get_by_role("checkbox", name="Show line numbers").check()
        page.keyboard.press("Escape")
        assert page.evaluate("window.__editor === document.querySelector('.cm-editor')")
        page.locator(".cm-content").click()
        page.keyboard.press("Control+z")
        expect(page.locator(".cm-content")).not_to_contain_text("POLISH_MARKER")
        expect(page.locator(".save-status")).to_have_text("No unsaved changes")
        print("PASS editor state survives mode, theme and line-number changes", flush=True)

        # A cancelled Save As never marks the document saved.
        replace(page, "# Changed\n\nKeep this content.\n")
        page.evaluate("window.__saveMode = 'cancel'")
        page.keyboard.press("Control+Shift+s")
        expect(page.locator(".save-status")).to_have_text("Unsaved changes")
        assert page.evaluate("window.__writes.at(-1).path") is None
        page.keyboard.press("Control+o")
        question = page.get_by_role("dialog", name="Save changes?")
        question.wait_for()
        page.keyboard.press("Shift+Tab")
        expect(question.get_by_role("button", name="Save changes", exact=True)).to_be_focused()
        page.keyboard.press("Escape")
        expect(page.locator(".cm-content")).to_contain_text("Keep this content")

        # Failed save blocks switching; the IO error remains actionable.
        page.evaluate("window.__saveMode = 'fail'")
        page.keyboard.press("Control+o")
        question.get_by_role("button", name="Save changes", exact=True).click()
        expect(page.get_by_role("alert")).to_contain_text("Disk is read-only")
        expect(page.locator(".cm-content")).to_contain_text("Keep this content")
        page.get_by_role("button", name="Dismiss error").click()

        # Save captures a revision: edits made while IO is pending remain dirty.
        page.evaluate("window.__saveMode = 'delay'")
        page.keyboard.press("Control+s")
        expect(page.locator(".save-status")).to_have_text("Saving…")
        page.locator(".cm-content").click()
        page.keyboard.press("Control+End")
        page.keyboard.insert_text("NEWER_EDIT")
        page.evaluate("window.__resolveSave()")
        expect(page.locator(".save-status")).to_have_text("Unsaved changes")
        assert "NEWER_EDIT" not in page.evaluate("window.__writes.at(-1).content")
        print("PASS save cancellation, save failure and in-flight edit protection", flush=True)

        page.keyboard.press("Control+o")
        question.get_by_role("button", name="Discard changes", exact=True).click()
        expect(page.locator(".cm-content")).to_contain_text("Next body")
        expect(page.locator(".save-status")).to_have_text("No unsaved changes")
        page.locator(".cm-content").click()
        page.keyboard.press("Control+z")
        expect(page.locator(".cm-content")).not_to_contain_text("NEWER_EDIT")

        # Incomplete syntax no longer replaces or freezes the whole preview.
        replace(page, "# Stable preview\n\nVisible body.\n")
        expect(page.locator(".hd-document")).to_contain_text("Visible body")
        page.keyboard.press("Control+End")
        page.keyboard.insert_text("\n```python\nx = 1")
        expect(page.locator(".hd-preview-notice")).to_be_visible()
        expect(page.locator(".hd-preview-notice")).not_to_have_attribute("open", "")
        expect(page.locator(".hd-document")).to_contain_text("Visible body")
        expect(page.locator(".hd-document")).to_contain_text("x = 1")
        page.keyboard.press("Control+p")
        expect(page.get_by_role("alert")).to_contain_text("source is still incomplete or invalid")
        assert page.locator(".print-surface").count() == 0
        page.get_by_role("button", name="Dismiss error").click()
        page.get_by_role("button", name="Close diagnostics").click()
        page.locator(".cm-content").click()
        page.keyboard.press("Control+End")
        page.keyboard.insert_text("\n```\n")
        expect(page.locator(".hd-preview-notice")).to_have_count(0)
        replace(page, "# Unsafe\n\n<script>alert(1)</script>\n")
        expect(page.locator(".hd-document")).to_contain_text("Unsafe")
        expect(page.get_by_text("Preview paused", exact=True)).to_have_count(0)
        assert page.locator("script").filter(has_text="alert(1)").count() == 0
        print("PASS incomplete-input rendering, strict export and non-executing HTML", flush=True)

        # Switching into an incomplete document shows its actual content.
        page.evaluate("window.__next.content = '```python\\nunfinished'")
        page.keyboard.press("Control+o")
        question.get_by_role("button", name="Discard changes", exact=True).click()
        expect(page.locator(".hd-document")).to_contain_text("unfinished")
        expect(page.get_by_text("Preview paused", exact=True)).to_have_count(0)

        deck = (ROOT / "research/fixtures/canonical-slides.md").read_text()
        replace(page, deck)
        page.locator(".preview-pane [data-slide-frame]").first.wait_for()
        frames = page.locator(".preview-pane [data-slide-frame]").count()
        page.get_by_role("button", name="Present", exact=True).click()
        expect(page.locator(".editor-pane")).to_be_hidden()
        page.get_by_role("button", name="Next slide", exact=True).focus()
        page.keyboard.press("Space")
        expect(page.locator(".presentation-controls > span")).to_have_text(f"2 / {frames}")
        page.get_by_role("button", name="Exit presentation", exact=True).click()
        expect(page.get_by_role("button", name="Split", exact=True)).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("complementary", name="Document navigation")).to_be_visible()
        page.get_by_role("button", name="Present", exact=True).click()
        page.keyboard.press("Escape")
        expect(page.get_by_role("button", name="Split", exact=True)).to_have_attribute("aria-pressed", "true")

        # Printing must not mutate the editing view or print only the active slide.
        page.evaluate("window.__printed = false; window.print = () => window.__printed = true")
        page.keyboard.press("Control+p")
        page.wait_for_function("() => window.__printed === true")
        expect(page.get_by_role("button", name="Split", exact=True)).to_have_attribute("aria-pressed", "true")
        assert page.locator(".print-surface [data-slide-frame]").count() == frames
        assert page.locator(".print-surface .hd-slide-deck").evaluate("el => getComputedStyle(el).getPropertyValue('--hd-accent').trim()") == "#b91c1c"
        page.pdf(path=str(OUT / "slides.pdf"), prefer_css_page_size=True, print_background=True)
        info = subprocess.check_output(["pdfinfo", str(OUT / "slides.pdf")], text=True)
        assert int(re.search(r"Pages:\s+(\d+)", info)[1]) == frames, info
        size = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", info)
        # Chromium quantizes physical page sizes to its print device units.
        assert abs(float(size[1]) - 720) < 0.2 and abs(float(size[2]) - 405) < 0.2, info
        pdf_text = subprocess.check_output(["pdftotext", str(OUT / "slides.pdf"), "-"], text=True)
        assert "Skip to document workspace" not in pdf_text
        assert "Preparing print" not in pdf_text
        page.evaluate("window.dispatchEvent(new Event('afterprint'))")
        expect(page.locator(".print-surface")).to_have_count(0)
        page.screenshot(path=str(OUT / "desktop-slides-dark.png"))
        print(f"PASS Slides controls, restored workspace and {frames}-page 16:9 PDF", flush=True)

        # Responsive layout and modal focus remain usable on a narrow viewport.
        page.set_viewport_size({"width": 375, "height": 812})
        page.get_by_role("button", name="Read", exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(OUT / "mobile-slides-dark.png"))
        page.keyboard.press("Control+n")
        question.get_by_role("button", name="Cancel", exact=True).click()
        expect(page.locator(".document-identity")).to_contain_text("next.md")
        page.keyboard.press("Control+n")
        question.get_by_role("button", name="Discard changes", exact=True).click()
        expect(page.locator(".document-identity")).to_contain_text("Untitled.md")
        expect(page.locator(".save-status")).to_have_text("No unsaved changes")
        page.set_viewport_size({"width": 1440, "height": 900})
        replace(page, "# Printable document\n\n" + "Document paragraph.\n\n" * 60)
        page.evaluate("window.__printed = false")
        page.keyboard.press("Control+p")
        page.wait_for_function("() => window.__printed === true")
        page.pdf(path=str(OUT / "document.pdf"), prefer_css_page_size=True)
        text = subprocess.check_output(["pdftotext", str(OUT / "document.pdf"), "-"], text=True)
        assert text.count("Document paragraph.") == 60
        assert "Skip to document workspace" not in text
        page.evaluate("window.dispatchEvent(new Event('afterprint'))")
        print("PASS new-document protection and complete long-document PDF", flush=True)
        replace(page, '# Missing image\n\n::: {.figure #missing src="missing.png"}\n:::\n')
        page.locator(".hd-resource-blocked").wait_for()
        page.evaluate("window.__printed = false")
        page.keyboard.press("Control+p")
        expect(page.get_by_role("alert")).to_contain_text("diagram or image could not be rendered")
        expect(page.locator(".print-surface")).to_have_count(0)
        assert not page.evaluate("window.__printed")
        print("PASS missing-image export fails explicitly instead of printing a placeholder", flush=True)
        assert not errors, errors
        context.close()
        browser.close()
    print("playwright-polish: all daily-workflow regressions passed")


if __name__ == "__main__":
    main()
