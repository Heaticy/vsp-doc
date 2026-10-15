// @vitest-environment node
import { mkdtempSync, readFileSync, writeFileSync, symlinkSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { exportHandout } from "../tools/export-handout";

const roots: string[] = [];
const temp = () => { const root = mkdtempSync(join(tmpdir(), "hypodoc-handout-")); roots.push(root); return root; };
afterEach(() => roots.splice(0).forEach(root => rmSync(root, { recursive: true, force: true })));
const front = "---\ntitle: Handout\nprofile: article\nlayout: handout\ntheme: ink-paper\n---\n\n";
describe("official handout HTML export", () => {
  it("renders semantic source, embeds local images and forbids scripts", async () => {
    const root = temp();
    writeFileSync(join(root, "a.png"), Buffer.from("iVBORw0KGgo=", "base64"));
    writeFileSync(join(root, "doc.md"), front + "**Important**\n\n![Image](a.png)\n");
    await exportHandout(join(root, "doc.md"), join(root, "doc.html"));
    const html = readFileSync(join(root, "doc.html"), "utf8");
    expect(html).toContain("<strong>Important</strong>");
    expect(html).toContain('src="data:image/png;base64,');
    expect(html).toContain("default-src 'none'");
    expect(html).not.toContain("<script");
  });
  it.each(['<span class="important">Bad</span>', '::: {.facts}\nBad\n:::'])('refuses invalid input without replacing output', async body => {
    const root = temp(); writeFileSync(join(root, "doc.md"), front + body); writeFileSync(join(root, "doc.html"), "keep");
    await expect(exportHandout(join(root, "doc.md"), join(root, "doc.html"))).rejects.toThrow();
    expect(readFileSync(join(root, "doc.html"), "utf8")).toBe("keep");
  });
  it("does not read an image symlink outside the document directory", async () => {
    const root = temp(), outside = temp();
    writeFileSync(join(outside, "secret.png"), "private"); symlinkSync(join(outside, "secret.png"), join(root, "a.png"));
    writeFileSync(join(root, "doc.md"), front + "![Image](a.png)\n");
    await expect(exportHandout(join(root, "doc.md"), join(root, "doc.html"))).rejects.toThrow("escapes");
  });
});
