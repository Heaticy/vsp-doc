import { describe, expect, it } from "vitest";
import { exportHtml, isSlideSource, renderSlides } from "../src";

describe("Marp adapter behavior", () => {
  it("keeps other slides rendered when a local reference or table setting is broken", () => {
    const source = '---\nmarp: true\ntheme: not-installed\n---\n# Before\n\n---\n\n## Broken block\n::: {.ref target="missing"}\n:::\n\n::: {.table width="bad" density="bad"}\n| A | B |\n| --- | --- |\n| Keep | content |\n:::\n\n---\n\n## After\nReadable body.';
    expect(() => renderSlides(source)).toThrow();
    const deck = renderSlides(source, { preview: true });
    expect(deck.html).toHaveLength(3);
    expect(deck.html[0]).toContain("Before");
    expect(deck.html[1]).toContain("Keep");
    expect(deck.html[1]).toContain("missing");
    expect(deck.html[2]).toContain("Readable body.");
    expect(deck.warnings.length).toBeGreaterThan(0);
  });
  it("has a built-in default and lets Markdown override the project default", () => {
    expect(renderSlides("# Plain").theme).toBe("simple");
    const themes = { school: '/* @theme campus */ section{color:maroon}' };
    const inherited = renderSlides("# Plain", { themes, defaultTheme: "school" });
    expect(inherited.theme).toBe("school");
    expect(inherited.html[0]).toContain('data-theme="campus"');
    const explicit = renderSlides("---\ntheme: simple\n---\n# Plain", { themes, defaultTheme: "school" });
    expect(explicit.theme).toBe("simple");
    expect(explicit.html[0]).toContain('data-theme="default"');
    expect(() => renderSlides("---\ntheme: typo\n---\n# Plain")).toThrow(/未知/);
  });
  it("retains block kinds and identifiers rather than flattening them", () => {
    const deck = renderSlides('::: {.warning #risk title="Problem"}\nText\n:::\n\n::: {.task title="Challenge"}\nText\n:::');
    expect(deck.html[0]).toContain('data-hypodoc-kind="warning" id="risk"');
    expect(deck.html[0]).toContain('data-hypodoc-kind="task"');
  });
  it("numbers content headings, not the cover, with an explicit opt-out", () => {
    const deck = renderSlides("# Cover\n\n---\n\n## First\n\n---\n\n## Second");
    expect(deck.html[0]).not.toContain("hd-heading-number");
    expect(deck.html[1]).toContain('class="hd-heading-number">1.</span>');
    expect(deck.html[2]).toContain('class="hd-heading-number">2.</span>');
    expect(renderSlides("---\nnumber_headings: false\n---\n## Plain").html[0]).not.toContain("hd-heading-number");
  });
  it("only numbers figures with captions when requested", () => {
    const source='::: {.figure src="chart.png" width="60%" caption="Result"}\n:::';
    const options={resolveImage:()=>"data:image/png;base64,AA=="};
    expect(renderSlides(source,options).html[0]).not.toContain("data-figure-number");
    expect(renderSlides('---\nnumber_figures: true\n---\n'+source,options).html[0]).toContain('data-figure-number="1"');
  });
  it("detects opt-in, renders pages with actual Marp SVGs and source positions", () => {
    expect(isSlideSource("# Note")).toBe(false);
    expect(isSlideSource("---\nmarp: true\n---\n# Title")).toBe(true);
    const deck = renderSlides("---\nmarp: true\n---\n# One\n\n---\n\n## Two\n");
    expect(deck.html).toHaveLength(2);
    expect(deck.html[0]).toContain("data-marpit-svg");
    expect(deck.html[1]).toContain("Two");
    expect(deck.lines).toEqual([4, 7]);
  });
  it("maps Beamer H3 frames without splitting fenced code", () => {
    const deck = renderSlides("---\nprofile: beamer\n---\n### One\nA\n\n### Two\n```md\n### Not a frame\n---\n```\n");
    expect(deck.html).toHaveLength(2);
    expect(deck.lines).toEqual([4, 7]);
  });
  it("renders content blocks and preserves comment/code examples", () => {
    const deck = renderSlides('::: {.warning title="Problem"}\nText\n\n```md\n::: \n<!-- style: p {color:red} -->\n```\n:::\n');
    expect(deck.html.join("")).toContain('<strong>Problem</strong>');
    expect(deck.html.join("")).toContain("style:");
    expect(deck.warnings).toEqual([]);
  });
  it("renders figures with caption, sizing and an explicitly resolved image", () => {
    const deck = renderSlides('::: {.figure src="chart.png" caption="A & B" width="60%"}\n:::', { resolveImage: () => "data:image/png;base64,AA==" });
    expect(deck.html.join("")).toContain('width:60%');
    expect(deck.html.join("")).toContain('<figcaption>A &amp; B</figcaption>');
    expect(deck.warnings).toEqual([]);
  });
  it("preserves image width and resolves background images before Marp transforms them", () => {
    const deck = renderSlides('![w:320px #c](ok.png)\n\n---\n\n![bg](../../private.png)', { resolveImage: () => "data:image/png;base64,AA==" });
    expect(deck.html[0]).toContain('width:320px');
    expect(deck.html[1]).not.toContain("private.png");
    expect(deck.warnings.some(w => w.message.includes("阻止"))).toBe(true);
  });
  it("applies percentage widths and separates inline declarations correctly", () => {
    const deck=renderSlides("![w:75% #c](chart.svg)",{resolveImage:()=>"data:image/svg+xml;base64,AA=="});
    expect(deck.html[0]).toContain("margin-right:auto;width:75%;max-width:100%");
    const defaults=renderSlides("![Chart](chart.svg)",{resolveImage:()=>"data:image/svg+xml;base64,AA=="});
    expect(defaults.html[0]).toContain("width:80%;");
  });
  it("rejects raw active HTML, remote images, command links and style directives", () => {
    const deck = renderSlides('<script>alert(1)</script>\n\n[run](command:evil)\n\n![bg](https://evil.test/a.png)\n\n<!-- style: section {background:url(https://evil.test/b)} -->');
    const html = deck.html.join("");
    expect(html).not.toMatch(/<script\b|href="command:/);
    expect(html).not.toContain('src="https://evil.test');
    expect(deck.css).not.toContain("evil.test");
    expect(html).not.toContain('url(https://evil.test');
    expect(deck.warnings.length).toBeGreaterThan(0);
  });
  it("loads a Marp CSS theme instead of implementing a second slide layout engine", () => {
    const deck = renderSlides('# Hello', { themeCss: '/* @theme chosen */\nsection {width:1280px;height:720px;color:purple;}' });
    expect(deck.css).toContain("purple");
    expect(deck.html[0]).toContain('data-theme="chosen"');
  });
  it("exports standalone HTML without executable scripts", () => {
    const html = exportHtml(renderSlides("# Hello\n\n$E=mc^2$"));
    expect(html).toContain("Content-Security-Policy");
    expect(html).toContain("Hello");
    expect(html).not.toMatch(/<script\b/i);
    expect(html).not.toContain("cdn.jsdelivr.net");
    expect(html).toContain("data:font/woff2;base64,");
    expect(html).toContain("size:1280px 720px");
  });
  it("fails closed for oversized input and malformed YAML", () => {
    expect(() => renderSlides("a".repeat(2 * 1024 * 1024 + 1))).toThrow(/2 MB/);
    expect(() => renderSlides("---\na: [\n---\n# Hello")).toThrow();
  });
});
