import type { Diagnostic, HypoDocDocument, HypoDocNode } from "@hypodoc/parser-core";
import { validateHandout } from "./handouts";

/** Number identified notes once, in document order; every reference reuses it. */
export function sheetNoteNumbers(nodes: HypoDocNode[]): ReadonlyMap<string, number> {
  const numbers = new Map<string, number>();
  const visit = (items: HypoDocNode[]) => {
    for (const node of items) {
      if (node.type !== "directive") continue;
      if (node.name === "note" && node.sourceId) numbers.set(node.sourceId, numbers.size + 1);
      visit(node.children);
    }
  };
  visit(nodes);
  return numbers;
}

export function validateSheet(document: HypoDocDocument): Diagnostic[] {
  if (document.metadata.layout !== "sheet") return [];
  // Reuse the native-document guard and the registered block vocabulary.
  const diagnostics = validateHandout({
    ...document, metadata: { ...document.metadata, layout: "handout", theme: "plain" },
  }).map(d => ({ ...d, code: d.code.replace("HANDOUT", "SHEET"), message: d.message.replace(/Handouts|handouts/g, "Sheets") }));
  const range = document.nodes[0]?.position ?? { start: { line: 1, column: 1, offset: 0 }, end: { line: 1, column: 1, offset: 0 } };
  const add = (code: string, message: string, target = range) => diagnostics.push({ code, message, range: target, severity: "error" });
  if (document.metadata.theme !== undefined && document.metadata.theme !== "plain") add("SHEET_THEME_UNSUPPORTED", "Sheets currently support theme: plain.");
  if (document.metadata.orientation !== undefined && !["portrait", "landscape"].includes(String(document.metadata.orientation))) add("SHEET_ORIENTATION_UNSUPPORTED", "orientation must be portrait or landscape.");
  const notes = sheetNoteNumbers(document.nodes);
  for (const id of notes.keys()) if (!/^[A-Za-z0-9][A-Za-z0-9_:.-]*$/.test(id)) add("SHEET_NOTE_ID_INVALID", `Invalid note identifier: ${id}`);
  const visit = (nodes: HypoDocNode[]) => {
    for (const node of nodes) {
      if (node.type === "directive") visit(node.children);
      if (node.type !== "markdown") continue;
      const text = node.value.replace(/(`+)([\s\S]*?)\1/g, "");
      for (const match of text.matchAll(/\[(?:\d+|说明)\]\(#([^\s)]+)\)/g)) {
        if (!notes.has(match[1]!)) add("SHEET_NOTE_REFERENCE_MISSING", `Note reference #${match[1]} does not exist.`, node.position);
      }
    }
  };
  visit(document.nodes);
  return diagnostics;
}
