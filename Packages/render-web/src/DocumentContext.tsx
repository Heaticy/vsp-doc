import { createContext, type MouseEvent } from "react";
import type { HypoDocNode } from "@hypodoc/parser-core";

export const SourceNavigation = createContext<((line: number) => void) | undefined>(undefined);
export const OpenDocumentLink = createContext<((href: string) => void) | undefined>(undefined);
export const HeadingAnchors = createContext<ReadonlyMap<string, { id: string; text: string }>>(new Map());

export function headingText(text: string): { text: string; explicit?: string } {
  const attrs = /\s+\{((?:#[\w.:-]+|\.[\w-]+)(?:\s+(?:#[\w.:-]+|\.[\w-]+))*)\}\s*$/.exec(text);
  return attrs ? { text: text.slice(0, attrs.index), explicit: /#([\w.:-]+)/.exec(attrs[1]!)?.[1] } : { text };
}

export function headingAnchors(nodes: HypoDocNode[]) {
  const result = new Map<string, { id: string; text: string }>();
  const used = new Set<string>();
  const visit = (items: HypoDocNode[], fn: (node: HypoDocNode) => void) => {
    for (const node of items) { fn(node); if (node.type === "directive") visit(node.children, fn); }
  };
  visit(nodes, node => { used.add(node.id); if (node.type === "directive" && node.sourceId) used.add(node.sourceId); });
  visit(nodes, node => {
    if (node.type !== "heading") return;
    const label = headingText(node.text);
    const base = label.explicit ?? (label.text.toLowerCase().replace(/<[^>]*>/g, "").replace(/[^\p{L}\p{N}\s_-]/gu, "").trim().replace(/\s+/g, "-") || "section");
    let id = base, suffix = 0;
    while (used.has(id)) id = `${base}-${++suffix}`;
    used.add(id); result.set(node.id, { id, text: label.text });
  });
  return result;
}

export function navigateOnDoubleClick(event: MouseEvent, navigate: ((line: number) => void) | undefined, line: number) {
  if (!navigate || (event.target as Element).closest("a,button")) return;
  event.stopPropagation(); navigate(line);
}

export function followDocumentAnchor(event: MouseEvent<HTMLElement>) {
  const link = (event.target as Element).closest<HTMLAnchorElement>("a[href]");
  const href = link?.getAttribute("href");
  if (!href?.startsWith("#") || href.length < 2) return;
  let id = href.slice(1);
  try { id = decodeURIComponent(id); } catch { return; }
  const target = event.currentTarget.ownerDocument.getElementById(id);
  if (!target || !event.currentTarget.contains(target)) return;
  event.preventDefault(); target.scrollIntoView({ block: "start" });
  try { event.currentTarget.ownerDocument.defaultView?.history.replaceState(null, "", href); } catch { /* Scrolling still works for origins without history support. */ }
}
