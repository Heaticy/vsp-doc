import type { ComponentPropsWithoutRef, ReactNode } from "react";
import { isValidElement, useContext, type MouseEvent } from "react";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import rehypeSanitize from "rehype-sanitize";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";

import { AsyncCode } from "./AsyncCode";
import { MermaidBlock } from "./MermaidBlock";
import { SheetNotes, SheetTypography } from "./SheetContext";
import { rehypeCjkSpacing } from "./cjk-spacing";
import { WorkspaceImage } from "./WorkspaceImage";
import { OpenDocumentLink, SourceNavigation, navigateOnDoubleClick } from "./DocumentContext";

// Keep unrenderable HTML readable as escaped text, including its inner content.
// No raw HTML is interpreted or executed by the preview.
function rawHtmlAsText() {
  return (tree: any) => {
    const visit = (node: any) => {
      if (node.type === "raw") node.type = "text";
      if (Array.isArray(node.children)) node.children.forEach(visit);
    };
    visit(tree);
  };
}

function stripInlinePrefix() {
  return (tree: any) => {
    let removed = false;
    const visit = (node: any) => {
      if (!removed && node.type === "text" && typeof node.value === "string" && node.value.startsWith("\u200b")) {
        node.value = node.value.slice(1); removed = true;
      }
      node.children?.forEach(visit);
    };
    visit(tree);
  };
}

function markCodeBlocks() {
  return (tree: any) => {
    const visit = (node: any) => {
      if (node.tagName === "pre") for (const child of node.children ?? []) {
        if (child.tagName === "code") child.properties = { ...child.properties, "data-hd-block": "true" };
      }
      node.children?.forEach(visit);
    };
    visit(tree);
  };
}

function textOf(children: ReactNode): string {
  if (Array.isArray(children)) return children.map(textOf).join("");
  if (isValidElement<{children?: ReactNode}>(children)) return textOf(children.props.children);
  return String(children ?? "");
}

function NumericCell({ children, node: _node, ...props }: ComponentPropsWithoutRef<"td"> & { node?: unknown }) {
  const sheet = useContext(SheetTypography);
  const numeric = sheet && /^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$/.test(textOf(children).trim());
  return <td {...props}>{numeric ? <span className="hd-sheet-number">{children}</span> : children}</td>;
}

function Code({ className, children, node: _node, sourceLine, "data-hd-block": block, ...props }: ComponentPropsWithoutRef<"code"> & { node?: unknown; sourceLine?: number; "data-hd-block"?: string }) {
  const language = /language-([\w-]+)/.exec(className ?? "")?.[1] ?? "";
  const value = textOf(children).replace(/\n$/, "");
  if (!className && !block) return <code {...props}>{children}</code>;
  if (language === "mermaid") return <MermaidBlock code={value} />;
  return <AsyncCode code={value} language={language || "text"} sourceLine={sourceLine} />;
}

function SafeLink({ href, children, node: _node, ...props }: ComponentPropsWithoutRef<"a"> & { node?: unknown }) {
  const openLink = useContext(OpenDocumentLink);
  const notes = useContext(SheetNotes);
  const number = href?.startsWith("#") ? notes.get(href.slice(1)) : undefined;
  if (number !== undefined) return <sup className="hd-note-reference"><a {...props} href={href} aria-label={`说明 ${number}`}>[{number}]</a></sup>;
  const external = typeof href === "string" && /^[a-z][a-z0-9+.-]*:/i.test(href);
  return (
    <a
      {...props}
      href={href}
      rel={external ? "noreferrer noopener" : undefined}
      target={external ? "_blank" : undefined}
      onClick={external ? (event) => {
        event.preventDefault();
        if (href && /^https?:\/\//i.test(href)) openLink?.(href);
      } : undefined}
      title={external ? openLink ? "在浏览器中打开" : "External navigation is disabled in offline preview" : undefined}
    >
      {children}
    </a>
  );
}

export function Markdown({ value, resolveResource, inline = false, sourceLine = 1 }: { value: string; inline?: boolean; sourceLine?: number; resolveResource?: (source: string) => string | null }) {
  const navigate = useContext(SourceNavigation);
  const sourceProps = (node: any) => ({
    "data-source-line": sourceLine + (node?.position?.start.line ?? 1) - 1,
    onDoubleClick: (event: MouseEvent) => navigateOnDoubleClick(event, navigate, sourceLine + (node?.position?.start.line ?? 1) - 1),
  });
  return (
    <ReactMarkdown
      skipHtml
      remarkPlugins={[remarkGfm, remarkMath]}
      rehypePlugins={[...(inline ? [stripInlinePrefix] : []), rawHtmlAsText, rehypeCjkSpacing, rehypeSanitize, [rehypeKatex, { throwOnError: false, strict: "ignore" }], markCodeBlocks]}
      components={{
        code: props => <Code {...props} sourceLine={sourceLine + (props.node?.position?.start.line ?? 1) - 1} />,
        pre: ({ children }) => <>{children}</>,
        p: ({ children, node, ...props }) => inline ? <>{children}</> : <p {...props} {...sourceProps(node)}>{children}</p>,
        table: ({ node, ...props }) => <div className="hd-table-scroll" role="region" aria-label="表格横向滚动" tabIndex={0}><table {...props} {...sourceProps(node)} /></div>,
        img: ({ node: _node, ...props }) => <WorkspaceImage {...props} resolveResource={resolveResource} />,
        a: SafeLink,
        td: NumericCell,
      }}
    >
      {inline ? "\u200b" + value.replace(/\r?\n/g, " ") : value}
    </ReactMarkdown>
  );
}
