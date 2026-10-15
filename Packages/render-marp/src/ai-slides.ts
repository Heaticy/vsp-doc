import { parseHypoDoc, type HypoDocNode } from "@hypodoc/parser-core";
import { createRenderDocument, createSlideDeck, expandDenseHeadings } from "@hypodoc/render-model";

export interface PreparedPage {
  kind: "content" | "title" | "section-divider" | "subsection-divider";
  title: string;
  section: string | null;
  subsection: string | null;
  sourceLine: number;
}

/** Adapt the existing AI hierarchy; never reinterpret H1/H2 as content pages. */
export function prepareAiSlides(source: string) {
  const expanded=expandDenseHeadings(source);source=expanded.text;
  const originalLine=(line:number)=>expanded.lineMap[line-1]??line;
  const parsed = parseHypoDoc(source);
  if (parsed.metadata.section_dividers === undefined && ["school","simple","nature"].includes(String(parsed.metadata.theme)))
    parsed.metadata.section_dividers = false;
  const sourceLines = source.replaceAll("\r\n", "\n").split("\n");
  // Renderer-specific attributes are validated by the backend. Structural and
  // security errors from the shared parser are not suppressed.
  parsed.diagnostics = parsed.diagnostics.filter(d => !["UNKNOWN_ATTRIBUTE", "UNRESOLVED_REFERENCE"].includes(d.code));
  parsed.valid = !parsed.diagnostics.some(d => d.severity === "error");
  const mode = parsed.metadata.answer_mode ?? "student";
  if (!["student", "review", "teacher"].includes(String(mode))) throw new Error("answer_mode 必须为 student、review 或 teacher。");
  let sectionSeen = false;
  for (const node of parsed.nodes) {
    if (node.type === "heading" && node.depth === 1) sectionSeen = true;
    if (node.type === "heading" && node.depth === 2 && !sectionSeen && parsed.metadata.strict_structure !== false)
      throw new Error(`第 ${originalLine(node.position.start.line)} 行：子章节需要前置的一级章节标题。`);
  }
  // Mask hidden ranges in the source too. Extracting a parent QA's raw slice
  // must not reintroduce answers removed from its projected children.
  const hide = (nodes: HypoDocNode[]) => nodes.forEach(node => {
    if (node.type !== "directive") return;
    if (mode === "student" && ["answer", "solution"].includes(node.name)) {
      for (let n=node.position.start.line-1;n<node.position.end.line;n++) sourceLines[n]="";
    } else hide(node.children);
  });
  hide(parsed.nodes);
  // Preserve Pandoc's existing standalone-image caption semantics in AI mode.
  // Code nodes are opaque; this transformation never edits a code example.
  const images = (nodes: HypoDocNode[]) => nodes.forEach(node => {
    if (node.type === "directive") { images(node.children); return; }
    if (node.type !== "markdown") return;
    for (let n=node.position.start.line-1;n<node.position.end.line;n++) {
      const match = /^\s*!\[([^\]]*)\]\(([^\s()]+)\)(?:\{([^}]*)\})?\s*$/.exec(sourceLines[n] ?? "");
      if (!match) continue;
      const attrs = match[3] ?? "";
      sourceLines[n] = `::: {.figure ${attrs} src=${JSON.stringify(match[2])} caption=${JSON.stringify(match[1])}}\n:::`;
    }
  });
  images(parsed.nodes);
  // Build structure before hiding answers, preserving the frame count even for
  // an answer-only continuation. The source ranges above control visibility.
  const model = createRenderDocument(parsed, { answerMode: "review" });
  const deck = createSlideDeck(model);
  if (!deck.valid) throw new Error(deck.diagnostics.map(d => `第 ${originalLine(d.range.start.line)} 行：${d.message}`).join("\n"));
  if (deck.preambleNodes.length) throw new Error(`第 ${deck.preambleNodes[0]!.position.start.line} 行：AI Slides 内容必须位于三级页面标题下。`);
  const output: string[] = [], lineMap: number[] = [], pages: PreparedPage[] = [];
  const add = (text: string, line: number) => {
    for (const row of text.split("\n")) { output.push(row); lineMap.push(originalLine(line)); }
  };
  const text = (value: unknown) => Array.isArray(value) ? value.map(String).join(" · ") : value == null ? "" : String(value).replaceAll("\n", " ");
  const limit = Number(parsed.metadata.frame_title_inheritance_limit ?? 3);
  const continued = parsed.metadata.continued_title_style ?? "subtle";
  if (!Number.isInteger(limit) || limit < 1) throw new Error("frame_title_inheritance_limit 必须为正整数。");
  if (!["subtle", "suffix", "none"].includes(String(continued))) throw new Error("continued_title_style 无效。");
  for (const frame of deck.frames) {
    const line = frame.kind === "title" ? 1 : frame.position.start.line;
    if (output.length) add("\n---\n", line);
    let title = frame.title;
    if (frame.continuation > 1) {
      const suffix = continued === "suffix" ? ` ${frame.continuation}/${limit}` : continued === "none" ? "" : ` (continued ${frame.continuation}/${limit})`;
      // Keep Pandoc heading attributes at the end of the continued heading.
      title = title.replace(/(\s*\{[^}]*\})?$/, (_, attrs = "") => suffix + attrs);
    }
    pages.push({ kind: frame.kind, title, section: frame.part?.title ?? null, subsection: frame.section?.title ?? null, sourceLine: originalLine(line) });
    if (frame.kind === "title") {
      add('<!-- _class: hd-title-page -->\n<!-- _paginate: false -->',line);
      add(`# ${title}\n`,line);
      for (const value of [frame.subtitle, frame.byline, parsed.metadata.institute, parsed.metadata.date]) {
        if (text(value)) add(text(value)+"\n",line);
      }
    } else if (frame.kind !== "content") {
      add(`<!-- _class: hd-section-page -->\n# ${title}\n`,line);
    } else {
      add(`### ${title}\n`,line);
      for (const node of frame.nodes) {
        for (let n=node.position.start.line-1;n<node.position.end.line;n++) add(sourceLines[n] ?? "",n+1);
        add("",node.position.end.line);
      }
    }
  }
  return { body:output.join("\n"), lineMap, pages };
}
