/** Visible text only: never rewrite source, URLs, code, or mathematics. */
export function spaceCjkText(value: string): string {
  return value.replace(/(\p{Script=Han})([A-Za-z0-9])/gu, "$1 $2")
    .replace(/([A-Za-z0-9])(\p{Script=Han})/gu, "$1 $2");
}

interface Node { type: string; value?: string; tagName?: string; properties?: Record<string, unknown>; children?: Node[] }
const blocks = new Set(["p", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "div", "section", "figure", "figcaption"]);
const opaque = new Set(["code", "pre", "math", "svg", "script", "style"]);
const boundary = (a: string, b: string) => /\p{Script=Han}/u.test(a) && /[A-Za-z0-9]/.test(b) || /[A-Za-z0-9]/.test(a) && /\p{Script=Han}/u.test(b);

export function rehypeCjkSpacing() {
  return (tree: unknown) => {
    const walk = (parent: Node) => {
      let previous: Node | undefined;
      const inline = (node: Node) => {
        if (opaque.has(node.tagName ?? "") || String(node.properties?.className ?? "").includes("math")) { previous = undefined; return; }
        if (node.type === "text" && node.value !== undefined) {
          node.value = spaceCjkText(node.value);
          if (previous?.value && node.value && boundary(previous.value.slice(-1), node.value[0]!)) node.value = " " + node.value;
          if (node.value) previous = node;
        } else if (blocks.has(node.tagName ?? "")) {
          walk(node); previous = undefined;
        } else if (node.tagName === "br" || node.tagName === "img") {
          previous = undefined;
        } else {
          node.children?.forEach(inline);
        }
      };
      parent.children?.forEach(inline);
    };
    walk(tree as Node);
  };
}
