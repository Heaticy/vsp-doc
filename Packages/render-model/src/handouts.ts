import type { Diagnostic, HypoDocDocument, HypoDocNode } from "@hypodoc/parser-core";

// A renderer capability check, not a new shared semantic profile or grammar.
export function validateHandout(document: HypoDocDocument): Diagnostic[] {
  if (document.metadata.layout !== "handout" && document.metadata.theme !== "ink-paper") return [];
  const errors: Diagnostic[] = [];
  const range = document.nodes[0]?.position ?? { start: { line: 1, column: 1, offset: 0 }, end: { line: 1, column: 1, offset: 0 } };
  const add = (code: string, message: string, target = range) => errors.push({ code, message, severity: "error", range: target });
  if (document.profile !== "article") add("HANDOUT_PROFILE_REQUIRED", "Handouts require profile: article.");
  if (document.metadata.theme !== undefined && !["plain", "ink-paper"].includes(String(document.metadata.theme))) {
    add("HANDOUT_THEME_UNSUPPORTED", "Handouts currently support theme: plain or ink-paper.");
  }
  if (document.metadata.theme === "ink-paper" && document.metadata.layout !== "handout") {
    add("HANDOUT_LAYOUT_REQUIRED", "ink-paper requires layout: handout.");
  }
  if (document.metadata.title_layout === "cover" || document.metadata.cover === true) {
    add("HANDOUT_INLINE_TITLE_REQUIRED", "Handouts do not use a separate cover.");
  }
  const check = (nodes: HypoDocNode[]) => {
    for (const node of nodes) {
      if (node.type === "directive") check(node.children);
      if (node.type !== "markdown") continue;
      // Ignore inline code literals. Fenced code is a separate, opaque node.
      const text = node.value.replace(/(`+)([\s\S]*?)\1/g, "");
      if (/(?<!\\)<(?:\/?[A-Za-z][\w-]*(?:\s[^<>]*|\/?)>|!--)/.test(text)) {
        add("HANDOUT_RAW_HTML", "Use Markdown, not raw HTML or page comments, in handouts.", node.position);
      }
      if (/\[[^\]]+\]\{[^}]*\}/.test(text)) {
        add("HANDOUT_INLINE_ATTRIBUTES", "Use Markdown bold, not custom inline attributes, in handouts.", node.position);
      }
    }
  };
  check(document.nodes);
  return errors;
}
