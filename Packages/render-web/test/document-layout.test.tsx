// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { HypoDocSourcePreview } from "../src";

function render(source: string) {
  const host = document.createElement("div");
  host.innerHTML = renderToStaticMarkup(<HypoDocSourcePreview source={source} resolveResource={() => "data:image/png;base64,test"} />);
  return host;
}

describe("document content rendering", () => {
  it("displays metadata title/byline without duplicating the same source heading", () => {
    const host = render("---\nprofile: article\ntitle: My title\nauthor: Author\ndate: '2026'\n---\n# My title\n\nBody.");
    expect(host.querySelectorAll("h1")).toHaveLength(1);
    expect(host.querySelector(".hd-document-title")?.textContent).toContain("Author · 2026");
    expect(host.querySelector("#my-title")).not.toBeNull();
    expect(host.querySelector('[id="heading@7:1"]')).not.toBeNull();
  });
  it("renders headings as inline Markdown and maths with stable, unique anchors", () => {
    const host = render('# **Bold** $x^2$\n\n## Repeated\n\n## Repeated\n\n## 自定义 {#custom}\n');
    expect(host.querySelector("h1 strong")?.textContent).toBe("Bold");
    expect(host.querySelector("h1 .katex")).not.toBeNull();
    expect(host.querySelector("#repeated")).not.toBeNull();
    expect(host.querySelector("#repeated-1")).not.toBeNull();
    expect(host.querySelector("#custom")?.textContent).toBe("自定义");
    expect(host.querySelector("h1 p")).toBeNull();
  });
  it("does not interpret a heading's inline text as a nested block heading", () => {
    const host = render("# # Literal\n");
    expect(host.querySelector("h1")?.textContent).toBe("# Literal");
    expect(host.querySelector("h1 h1")).toBeNull();
  });
  it("keeps unlabelled nested code block-level without nested pre elements", () => {
    const host = render('Inline `value`.\n\n> ```\n> literal code\n> ```');
    expect(host.querySelector("p code")?.textContent).toBe("value");
    expect(host.querySelector("blockquote pre")?.textContent).toBe("literal code");
    expect(host.querySelector("pre pre")).toBeNull();
  });
  it("preserves table alignment inside a contained scroll region", () => {
    const host = render('| Label | Value |\n| :--- | ---: |\n| A | 12 |');
    expect(host.querySelector(".hd-table-scroll table")).not.toBeNull();
    expect((host.querySelector("td:last-child") as HTMLElement).style.textAlign).toBe("right");
  });
  it("applies figure width and allows ordinary ./ image paths", () => {
    const host = render('![Image](./assets/a.png)\n\n::: {.figure src="./assets/a.png" width="60%" caption="Picture"}\n:::');
    expect(host.querySelectorAll("img")).toHaveLength(2);
    expect((host.querySelector(".hd-figure") as HTMLElement).style.width).toBe("60%");
    expect(host.querySelector(".hd-preview-notice")).toBeNull();
  });
  it("applies the registered table width and density hints", () => {
    const host = render('::: {.table width="50%" density="compact"}\n| A | B |\n| --- | --- |\n| 1 | 2 |\n:::');
    const table = host.querySelector(".hd-controlled-table") as HTMLElement;
    expect(table.style.width).toBe("50%");
    expect(table.dataset.density).toBe("compact");
  });
});
