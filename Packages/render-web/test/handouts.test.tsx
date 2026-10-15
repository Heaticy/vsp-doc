// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { parseHypoDoc } from "@hypodoc/parser-core";
import { createRenderDocument } from "@hypodoc/render-model";
import { HypoDocRenderer } from "../src";

const front = "---\nprofile: article\nlayout: handout\ntheme: ink-paper\ntitle: 文告标题\nsubtitle: 正文副标题\ncourse: 课程名称\ndate: '2026'\n---\n\n";
const render = (body: string, meta = front) => renderToStaticMarkup(<HypoDocRenderer document={createRenderDocument(parseHypoDoc(meta + body))} resolveResource={() => "data:image/png;base64,AA=="} />);
describe("registered handout presentation", () => {
  it("uses document metadata, native strong, and registered semantic blocks", () => {
    const html = render('::: {.info title="提交信息"}\n**截止时间**：明天。\n:::\n');
    expect(html).toContain("hd-handout hd-ink-paper");
    expect(html).toContain("文告标题"); expect(html).toContain("2026");
    expect(html).toContain("<strong>截止时间</strong>"); expect(html).toContain("hd-info");
  });
  it.each(["<span>Bad</span>", "<!-- page -->", "[Bad]{.important}", "::: {.facts}\nBad\n:::", "::: {.screenshot .portrait}\nBad\n:::"])("rejects authoring hacks: %s", body => {
    expect(render(body)).toContain("Preview paused");
  });
  it("keeps fenced and inline code opaque", () => {
    expect(render('`<span>literal</span>`\n\n```text\n<!-- page -->\n```')).not.toContain("Preview paused");
  });
  it("resolves both ordinary images and semantic figures", () => {
    const html = render('![图一](assets/a.png)\n\n::: {.figure src="assets/b.png" caption="图二"}\n:::\n');
    expect(html.match(/src="data:image\/png/g)).toHaveLength(2);
  });
  it("does not change ordinary document rendering", () => {
    expect(render("# 普通文档\n正文", "")).not.toContain("hd-handout");
  });
  it.each([
    front.replace("profile: article", "profile: book"),
    front.replace("theme: ink-paper", "theme: invented"),
    front.replace("layout: handout", "layout: standard"),
    front.replace("profile: article", "profile: article\ncover: true"),
  ])("rejects unsupported handout settings", meta => expect(render("Body", meta)).toContain("Preview paused"));
  it("reserves a blank zone above complete matching artwork", () => {
    const css = readFileSync(resolve(import.meta.dirname, "../src/handouts.css"), "utf8");
    expect(css).toContain(".hd-handout strong");
    expect(css).not.toContain("opacity:");
    expect(readFileSync(resolve(import.meta.dirname, "../src/assets/ink-paper.png"))).toEqual(readFileSync(resolve(import.meta.dirname, "../../../Renderers/LaTeX/src/hypolatex/resources/documents/ink-paper.png")));
  });
});
