import { Component, type ReactNode } from "react";
import type { HypoDocNode } from "@hypodoc/parser-core";

function plainText(node: HypoDocNode): string {
  if (node.type === "markdown" || node.type === "code") return node.value;
  if (node.type === "heading") return node.text;
  if (node.type === "directive") {
    if (node.name === "figure") return `![${String(node.attributes.caption ?? "")}](${String(node.attributes.src ?? "")})\n\n${node.children.map(plainText).join("\n\n")}`;
    return node.children.map(plainText).join("\n\n");
  }
  return "---";
}

/** A broken block must not unmount the neighbouring document content. */
export class RecoverableBlock extends Component<{ node: HypoDocNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  componentDidUpdate(previous: Readonly<{ node: HypoDocNode; children: ReactNode }>) {
    if (this.state.failed && previous.node !== this.props.node) this.setState({ failed: false });
  }
  render() {
    return this.state.failed ? <div className="hd-block-fallback">
      <small>此块暂按原文显示</small>
      <pre>{plainText(this.props.node)}</pre>
    </div> : this.props.children;
  }
}
