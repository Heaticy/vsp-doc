import { describe, expect, it } from "vitest";
import { renderSlides } from "../src";

const image = { resolveImage: () => "data:image/png;base64,AA==" };
describe("non-breaking AI Slides bridge", () => {
  it.each([1, 2])("renders %i standalone content pages while retaining document metadata", (count) => {
    const source = '---\nprofile: beamer\ntitle: Short report\ntheme: simple\ntitle_page: false\nsection_dividers: false\nsubsection_dividers: false\n---\n'
      + Array.from({length: count}, (_, i) => `### Page ${i + 1}\nContent ${i + 1}\n`).join('\n');
    const deck = renderSlides(source);
    expect(deck.html).toHaveLength(count);
    expect(deck.pages?.map(p => p.kind)).toEqual(Array(count).fill("content"));
    expect(deck.html[0]).toContain("Page 1");
    expect(renderSlides(source.replace('title_page: false', 'title_page: true')).html).toHaveLength(count + 1);
  });
  it("generates cover, section/subsection and inherited frames", () => {
    const deck=renderSlides('---\nprofile: beamer\ntitle: Report\nauthor: Writer\nsection_dividers: true\nsubsection_dividers: true\n---\n# Part\n## Section\n### First\nOne\n\n---\n\nTwo\n\n### Third\nThree');
    expect(deck.pages?.map(p=>p.kind)).toEqual(["title","section-divider","subsection-divider","content","content","content"]);
    expect(deck.html).toHaveLength(6);
    expect(deck.html[0]).toContain("Report");
    expect(deck.html[4]).toContain("First (continued 2/3)");
    expect(deck.html[3]).not.toContain('class="hd-heading-number"');
    expect(deck.pages?.[3]?.section).toBe("Part");
    expect(deck.pages?.[3]?.subsection).toBe("Section");
  });
  it("honors divider options and rejects ambiguous continuation", () => {
    const deck=renderSlides('---\nprofile: beamer\nsection_dividers: false\n---\n# Part\n### A\nText');
    expect(deck.html).toHaveLength(1);
    expect(()=>renderSlides('---\nprofile: beamer\n---\n# Part\nNo frame')).toThrow(/三级/);
    expect(()=>renderSlides('---\nprofile: beamer\nframe_title_inheritance_limit: 1\n---\n### A\nText\n\n---\nMore')).toThrow(/limit/);
  });
  it("keeps fenced code and nested headers opaque", () => {
    const deck=renderSlides('---\nprofile: beamer\n---\n### A\n```md\n# Not a section\n---\n```');
    expect(deck.html).toHaveLength(1);
    expect(deck.html[0]).toContain("Not a section");
  });
  it("removes answers before generating HTML and does not leak nested QA source", () => {
    const body='### Test\n:::: {.qa #quiz kind="open"}\n::: {.question}\nQuestion\n:::\n::: {.answer}\nSECRET_ANSWER\n:::\n::: {.solution}\nSECRET_SOLUTION\n:::\n::::';
    const student=renderSlides('---\nprofile: beamer\nanswer_mode: student\n---\n'+body);
    expect(JSON.stringify(student)).not.toContain("SECRET_");
    const teacher=renderSlides('---\nprofile: beamer\nanswer_mode: teacher\n---\n'+body);
    expect(teacher.html[0]).toContain("SECRET_ANSWER");
    expect(teacher.html[0]).toContain("SECRET_SOLUTION");
  });
  it("resolves forward AI references without requiring refs in handwritten documents", () => {
    const source='---\nprofile: beamer\n---\n### Results\n::: {.ref target="fig:result"}\n:::\n\n::: {.figure label="fig:result" src="chart.png" width="0.6" caption="Result"}\n:::';
    const deck=renderSlides(source,image);
    expect(deck.html[0]).toContain('href="#fig%3Aresult">1</a>');
    expect(deck.html[0]).toContain('id="fig:result"');
    expect(deck.html[0]).toContain('data-width="60%"');
    expect(()=>renderSlides('::: {.ref target="missing"}\n:::')).toThrow(/不存在/);
  });
  it("retains old AI implicit image captions, while Marp alt stays invisible", () => {
    const ai=renderSlides('---\nprofile: beamer\n---\n### Image\n![Old caption](chart.png){width="60%"}',image);
    expect(ai.html[0]).toContain("<figcaption>");
    expect(ai.html[0]).toContain("Old caption");
    expect(ai.html[0]).not.toContain('{width=');
    expect(renderSlides('![Alt text](chart.png)',image).html[0]).not.toContain("<figcaption>");
  });
  it("preserves manual and unnumbered heading controls", () => {
    expect(()=>renderSlides('## 1. Existing')).toThrow(/number_headings/);
    expect(renderSlides('---\nnumber_headings: false\n---\n## 1. Existing').html[0]).not.toContain('hd-heading-number');
    const manual=renderSlides('## 1. Existing {.manual-number}');
    expect(manual.html[0]).not.toContain('hd-heading-number');
    expect(manual.html[0]).not.toContain('{.manual-number}');
  });
  it("maps table width, caption, kind and density", () => {
    const deck=renderSlides('::: {.table #tab:results width="0.6" caption="Results" kind="comparison" density="compact"}\n| A | B |\n|---|---|\n|x|y|\n:::\n\n::: {.ref target="tab:results"}\n:::');
    expect(deck.html[0]).toContain('data-density="compact" style="width:60%"');
    expect(deck.html[0]).toContain('data-table-kind="comparison"');
    expect(deck.html[0]).toContain('href="#tab%3Aresults">1</a>');
  });
  it("accepts ratio aliases and rejects disagreement", () => {
    expect(renderSlides('---\naspectratio: "43"\n---\n# A').width).toBe(960);
    const wide=renderSlides('---\nsize: 16:10\naspectratio: "1610"\n---\n# A');
    expect(wide.width).toBe(1152);
    expect(wide.html[0]).toContain('viewBox="0 0 1152 720"');
    expect(()=>renderSlides('---\nsize: 16:9\naspectratio: "43"\n---\n# A')).toThrow(/不一致/);
  });
  it("fails closed for hidden references and duplicate targets", () => {
    const source='::: {.answer}\n::: {.figure label="hidden" src="x.png" caption="Hidden"}\n:::\n:::\n\n::: {.ref target="hidden"}\n:::';
    expect(()=>renderSlides(source,image)).toThrow(/不存在/);
    const twice='::: {.figure label="same" src="x.png" caption="A"}\n:::\n\n::: {.figure label="same" src="x.png" caption="B"}\n:::';
    expect(()=>renderSlides(twice,image)).toThrow(/重复标识/);
  });
  it("does not render advanced table configuration as ordinary code", () => {
    const source='::: {.table #table}\n```yaml {.table-config}\nwidth: 0.8\n```\n| A | B |\n|---|---|\n|x|y|\n:::';
    expect(()=>renderSlides(source)).toThrow(/table-config/);
  });
});
