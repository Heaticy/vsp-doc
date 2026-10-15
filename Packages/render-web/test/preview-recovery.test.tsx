// @vitest-environment jsdom
import { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { parseHypoDoc } from "@hypodoc/parser-core";
import { createRenderDocument } from "@hypodoc/render-model";
import { HypoDocRenderer, HypoDocSourcePreview } from "../src";

function preview(source: string) {
  return renderToStaticMarkup(<HypoDocSourcePreview source={source} />);
}

describe("local recovery in HTML preview", () => {
  it.each([
    '# Before\n\n::: {.unregistered strange="value"}\nBlock content\n:::\n\n# After\nStill visible.',
    '# Before\n\n::: {.note unknown="value"}\nBlock content\n:::\n\n# After\nStill visible.',
    '# Before\n\n::: {.note}\nBlock content\n\n# After\nStill visible.',
    '# Before\n\n::: {.figure src="missing.png"}\nBlock content\n\n# After\nStill visible.',
    '# Before\n\n::: {.ref target="missing"}\nBlock content\n\n# After\nStill visible.',
    '---\ntitle: [broken\n---\n# Before\n\n# After\nStill visible.',
  ])("renders neighbouring content despite malformed input (%#)", source => {
    expect(parseHypoDoc(source).valid).toBe(false);
    const html = preview(source);
    expect(html).toContain("Before");
    expect(html).toContain("After");
    expect(html).toContain("Still visible.");
    expect(html).not.toContain("Preview paused");
    expect(html).toContain("hd-preview-notice");
    expect(html).not.toContain("<details open");
  });
  it("renders unfinished code as code while retaining its surrounding content", () => {
    const html = preview('# Before\n\n```js\nunfinished();');
    expect(html).toContain("Before");
    expect(html).toContain("unfinished();");
    expect(html).not.toContain("Preview paused");
  });
  it("keeps normal text visible around unsafe HTML without running it", () => {
    const html = preview('# Before\n\n<script>alert(1)</script>\n\n# After\nReadable.');
    expect(html).toContain("Before");
    expect(html).toContain("After");
    expect(html).toContain("Readable.");
    expect(html).not.toContain("<script");
    expect(html).not.toContain("Preview paused");
  });
  it("keeps content inside unsupported HTML as escaped, readable text", () => {
    const html = preview('# Before\n\n<div><strong>Inner content</strong></div>\n\n# After');
    expect(html).toContain("Inner content");
    expect(html).toContain("After");
    expect(html).not.toContain("<div><strong>");
  });
  it("rejects only the unsafe resource without invoking its resolver", () => {
    const resolveResource = vi.fn(() => "file:///private/secret.png");
    const doc = createRenderDocument(parseHypoDoc('# Before\n\n::: {.figure src="../../secret.png"}\n:::\n\n# After'));
    const html = renderToStaticMarkup(<HypoDocRenderer document={doc} mode="preview" resolveResource={resolveResource} />);
    expect(resolveResource).not.toHaveBeenCalled();
    expect(html).toContain("Before"); expect(html).toContain("After");
    expect(html).not.toContain("file:///private");
  });
  it("keeps text after an unsupported math macro", () => {
    const html = preview('# Math\n\n$\\unknownMacro{x}$\n\n## After\nStill readable.');
    expect(html).toContain("After");
    expect(html).toContain("Still readable.");
    expect(html).not.toContain("Preview paused");
  });
  it("isolates a runtime renderer failure and recovers that block after correction", async () => {
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const host = document.createElement("div");
    document.body.append(host);
    const root = createRoot(host);
    try {
      const broken = createRenderDocument(parseHypoDoc('# Before\n\n::: {.figure src="figure.png"}\n:::\n\n# After'));
      await act(async () => root.render(<HypoDocRenderer mode="preview" document={broken} resolveResource={() => { throw new Error("Broken block adapter"); }} />));
      expect(host.textContent).toContain("Before"); expect(host.textContent).toContain("After");
      expect(host.querySelector(".hd-block-fallback")).not.toBeNull();
      const corrected = createRenderDocument(parseHypoDoc('# Before\n\n::: {.figure src="figure.png" caption="Fixed figure"}\n:::\n\n# After'));
      await act(async () => root.render(<HypoDocRenderer mode="preview" document={corrected} resolveResource={() => "data:image/png;base64,test"} />));
      expect(host.querySelector(".hd-block-fallback")).toBeNull();
      expect(host.querySelector("img")?.alt).toBe("Fixed figure");
    } finally {
      await act(async () => root.unmount()); host.remove(); consoleError.mockRestore();
    }
  });
});
