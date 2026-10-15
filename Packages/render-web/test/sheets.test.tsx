// @vitest-environment jsdom
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { parseHypoDoc } from "@hypodoc/parser-core";
import { createRenderDocument } from "@hypodoc/render-model";
import { HypoDocRenderer } from "../src";

const front = "---\ntitle: 本次AI记录\nprofile: article\nlayout: sheet\n---\n\n";
const render = (body: string, meta = front) => {
  const host = document.createElement("div");
  host.innerHTML = renderToStaticMarkup(<HypoDocRenderer document={createRenderDocument(parseHypoDoc(meta + body))} />);
  return host;
};

describe("mixed-content sheets", () => {
  it("uses code typography for amounts while keeping dates and labels in the text face", () => {
    const host = render('| 月份 | 实付 | 应补 |\n| --- | ---: | ---: |\n| 2026-09 | 未登记 | **1,200.00** |\n');
    expect(host.querySelectorAll('.hd-sheet-number')).toHaveLength(1);
    expect(host.querySelector('.hd-sheet-number')?.textContent).toBe('1,200.00');
    expect(host.querySelector('.hd-sheet-number strong')).not.toBeNull();
  });
  it("reuses one numbered explanation for repeated table references", () => {
    const rows = Array.from({length:7},(_,i)=>`| ${i+1} | Trae [说明](#note-trae) |`).join("\n");
    const host = render("# 明细\n\n| 月份 | 项目 |\n| --- | --- |\n" + rows + "\n\n# 说明\n\n::: {.note #note-trae}\n本人确认连续七个月订阅。\n:::\n");
    expect(host.querySelectorAll(".hd-note-reference a")).toHaveLength(7);
    expect([...host.querySelectorAll(".hd-note-reference a")].every(a => a.textContent === "[1]" && a.getAttribute("href") === "#note-trae")).toBe(true);
    expect(host.querySelectorAll("#note-trae")).toHaveLength(1);
    expect(host.textContent?.match(/本人确认连续七个月订阅/g)).toHaveLength(1);
    expect(host.querySelector(".hd-sheet-title h1")?.textContent).toBe("本次 AI 记录");
  });
  it("spaces mixed scripts across emphasis while preserving code, maths and URLs", () => {
    const host = render('中文**GPT**内容与Notion费用1200元。\n\n`中文GPT内容`\n\n[中文AI链接](https://example.test/中文GPT)\n\n$中文x$');
    expect(host.textContent).toContain("中文 GPT 内容与 Notion 费用 1200 元。");
    expect(host.querySelector("code")?.textContent).toBe("中文GPT内容");
    expect(decodeURI(host.querySelector('a[href^="https"]')!.getAttribute("href")!)).toBe("https://example.test/中文GPT");
    expect(host.querySelector('annotation[encoding="application/x-tex"]')?.textContent).toBe("中文x");
  });
  it("changes note numbers together when explanations are reordered", () => {
    const host = render('[说明](#note-a)\n\n::: {.note #note-b}\n说明乙。\n:::\n\n::: {.note #note-a}\n说明甲。\n:::\n');
    expect(host.querySelector('.hd-note-reference a')?.textContent).toBe('[2]');
    expect(host.querySelector('#note-a .hd-sheet-note-marker')?.textContent).toBe('[2]');
  });
  it.each(['orientation: diagonal', 'profile: book', 'cover: true', 'theme: ink-paper'])("rejects unsupported settings: %s", setting => {
    const meta = setting.startsWith("profile") ? front.replace('profile: article',setting) : front.replace('layout: sheet',`layout: sheet\n${setting}`);
    expect(render("正文",meta).textContent).toContain("Preview paused");
  });
  it("reports a missing note instead of creating a dead marker", () => {
    expect(render('[说明](#note-missing)').textContent).toContain('SHEET_NOTE_REFERENCE_MISSING');
  });
});
