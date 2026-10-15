import {
  AlertCircle,
  BookOpenCheck,
  CheckCircle2,
  CircleHelp,
  ClipboardCheck,
  FileCheck2,
  Info,
  Lightbulb,
  ListChecks,
  MessageCircleQuestion,
  NotebookPen,
  Quote,
  ShieldAlert,
  Sparkles,
  Target,
  TriangleAlert,
} from "lucide-react";
import { useContext, useEffect, useRef, useState, type ComponentType, type ReactNode } from "react";

import type { DirectiveNode, HeadingNode, HypoDocNode } from "@hypodoc/parser-core";
import type { HypoDocRenderDocument, HypoDocSlideDeck, SlideFrame } from "@hypodoc/render-model";
import { sheetNoteNumbers } from "@hypodoc/render-model";

import { AsyncCode } from "./AsyncCode";
import { DenseLayout } from "./DenseLayout";
import { normalizeDense } from "@hypodoc/render-model";
import { Markdown } from "./Markdown";
import { MermaidBlock } from "./MermaidBlock";
import { SheetNotes, SheetTypography } from "./SheetContext";
import { spaceCjkText } from "./cjk-spacing";
import { RecoverableBlock } from "./RecoverableBlock";
import { PreviewDiagnostics } from "./PreviewDiagnostics";
import { WorkspaceImage, figureWidth } from "./WorkspaceImage";
import { HeadingAnchors, OpenDocumentLink, SourceNavigation, headingAnchors, headingText, navigateOnDoubleClick, followDocumentAnchor } from "./DocumentContext";

export interface HypoDocRendererProps {
  document: HypoDocRenderDocument;
  mode?: "strict" | "preview";
  resolveResource?: (relativePath: string) => string | null;
  onNavigateSource?: (line: number) => void;
  onOpenLink?: (href: string) => void;
}

export interface HypoDocSlideDeckRendererProps {
  deck: HypoDocSlideDeck;
  mode: "waterfall" | "presentation";
  activeFrame?: number;
  scaleMode?: "fit" | "readable";
  resolveResource?: HypoDocRendererProps["resolveResource"];
  onNavigateSource?: HypoDocRendererProps["onNavigateSource"];
}

const icons: Record<string, ComponentType<{ size?: number; "aria-hidden"?: boolean }>> = {
  note: NotebookPen,
  tip: Lightbulb,
  warning: TriangleAlert,
  summary: BookOpenCheck,
  objective: Target,
  info: Info,
  task: CheckCircle2,
  requirement: ShieldAlert,
  deliverable: FileCheck2,
  checklist: ListChecks,
  rubric: ClipboardCheck,
  question: MessageCircleQuestion,
  hint: Sparkles,
  answer: CheckCircle2,
  solution: Quote,
  qa: CircleHelp,
};

function titleFor(node: DirectiveNode): string {
  const configured = node.attributes.title;
  if (typeof configured === "string" && configured.trim()) return configured;
  return node.name.replace(/(^|-)([a-z])/g, (_, prefix: string, letter: string) => `${prefix ? " " : ""}${letter.toUpperCase()}`);
}

function FigureNode({ node, resolveResource }: { node: DirectiveNode; resolveResource?: HypoDocRendererProps["resolveResource"] }) {
  const source = typeof node.attributes.src === "string" ? node.attributes.src : "";
  const caption = typeof node.attributes.caption === "string" ? node.attributes.caption : source;
  return (
    <><figure className="hd-figure" id={node.sourceId ?? undefined} style={{ width: figureWidth(node.attributes.width) }}>
      <WorkspaceImage src={source} alt={caption || "图片不可用"} resolveResource={resolveResource} />
      {caption ? <figcaption>{caption}</figcaption> : null}
    </figure>{renderNodes(node.children, resolveResource)}</>
  );
}

function Directive({ node, resolveResource }: { node: DirectiveNode; resolveResource?: HypoDocRendererProps["resolveResource"] }) {
  const notes = useContext(SheetNotes);
  const noteNumber = node.sourceId ? notes.get(node.sourceId) : undefined;
  if (node.name === "dense") {const normalized=normalizeDense(node);return <DenseLayout node={normalized}>{renderNodes(normalized.children, resolveResource)}</DenseLayout>;}
  if (node.name === "topic") return <div className="hd-topic" role="group" data-topic-id={node.sourceId??node.id} data-after={String(node.attributes.after??'')}>
    <h4 className="hd-topic-title">{String(node.attributes.title??'')}</h4>
    <div className="hd-topic-body hd-dense" data-layout={node.attributes.layout?String(node.attributes.layout):undefined}>{renderNodes(node.children,resolveResource)}</div>
  </div>;
  if (node.name === "panel") return <div className="hd-panel" id={node.sourceId ?? undefined} data-flow={String(node.attributes.flow??'auto')} data-weight={String(node.attributes.weight??1)}>
    {node.attributes.title ? <div className="hd-panel-title">{String(node.attributes.title)}</div> : null}
    <div className="hd-panel-content">{renderNodes(node.children, resolveResource)}</div>
  </div>;
  if (node.name === "note" && noteNumber !== undefined) {
    return <section className="hd-sheet-note" id={node.sourceId!}>
      <span className="hd-sheet-note-marker">[{noteNumber}]</span>
      <div>{renderNodes(node.children, resolveResource)}</div>
    </section>;
  }
  if (node.name === "figure") return <FigureNode node={node} resolveResource={resolveResource} />;
  if (node.name === "ref") {
    const target = typeof node.attributes.target === "string" ? node.attributes.target : "";
    const number = notes.get(target);
    if (number !== undefined) return <sup className="hd-note-reference"><a href={`#${target}`} aria-label={`说明 ${number}`}>[{number}]</a></sup>;
    return <><a className="hd-reference" href={`#${target}`}>{target ? `See ${target}` : "[引用未完成]"}</a>{renderNodes(node.children, resolveResource)}</>;
  }
  if (node.name === "choice") {
    return (
      <div className="hd-choice" id={node.sourceId ?? undefined}>
        <span className="hd-choice-marker" aria-hidden="true" />
        <div>{renderNodes(node.children, resolveResource)}</div>
      </div>
    );
  }
  if (node.name === "choices") {
    return <div className="hd-choices">{renderNodes(node.children, resolveResource)}</div>;
  }
  if (node.name === "table") {
    const density = ["compact", "comfortable"].includes(String(node.attributes.density)) ? String(node.attributes.density) : "normal";
    return (
      <figure className="hd-controlled-table" id={node.sourceId ?? undefined} style={{ width: node.attributes.width ? figureWidth(node.attributes.width) : "100%" }} data-density={density}>
        {node.attributes.caption ? <figcaption>{String(node.attributes.caption)}</figcaption> : null}
        {renderNodes(node.children, resolveResource)}
      </figure>
    );
  }

  const Icon = icons[node.name];
  if (!Icon) return <div data-directive={node.name}>{renderNodes(node.children, resolveResource)}</div>;
  const assessment = ["qa", "question", "hint", "answer", "solution"].includes(node.name);
  return (
    <section
      className={`hd-directive hd-${node.name}${assessment ? " hd-assessment" : ""}`}
      id={node.sourceId ?? undefined}
      data-directive={node.name}
    >
      <header className="hd-directive-header">
        <Icon aria-hidden={true} size={17} />
        <span>{titleFor(node)}</span>
        {node.name === "qa" && typeof node.attributes.kind === "string" ? (
          <span className="hd-directive-kind">{node.attributes.kind}</span>
        ) : null}
      </header>
      <div className="hd-directive-body">{renderNodes(node.children, resolveResource)}</div>
    </section>
  );
}

function renderNode(node: HypoDocNode, resolveResource?: HypoDocRendererProps["resolveResource"]): ReactNode {
  switch (node.type) {
    case "markdown":
      return <Markdown key={node.id} value={node.value} resolveResource={resolveResource} sourceLine={node.position.start.line} />;
    case "heading":
      return <DocumentHeading node={node} />;
    case "thematicBreak":
      return <hr key={node.id} />;
    case "code":
      return node.language === "mermaid" ? (
        <MermaidBlock key={node.id} code={node.value} />
      ) : (
        <AsyncCode key={node.id} code={node.value} language={node.language ?? "text"} sourceLine={node.position.start.line} />
      );
    case "directive":
      return <Directive key={node.id} node={node} resolveResource={resolveResource} />;
  }
}

function renderNodes(nodes: HypoDocNode[], resolveResource?: HypoDocRendererProps["resolveResource"]): ReactNode {
  return nodes.map((node, index) => <RecoverableBlock key={`${node.id}:${index}`} node={node}>
    <NodeContent node={node} resolveResource={resolveResource} />
  </RecoverableBlock>);
}

function DocumentHeading({ node }: { node: HeadingNode }) {
  const anchors = useContext(HeadingAnchors);
  const navigate = useContext(SourceNavigation);
  const label = anchors.get(node.id) ?? { id: node.id, text: headingText(node.text).text };
  const Tag = `h${node.depth}` as "h1";
  return <Tag id={label.id} data-source-line={node.position.start.line} onDoubleClick={event => navigateOnDoubleClick(event, navigate, node.position.start.line)}>
    {label.id !== node.id ? <span className="hd-source-anchor" id={node.id} aria-hidden="true" /> : null}
    <Markdown value={label.text} inline />
  </Tag>;
}

function NodeContent({ node, resolveResource }: { node: HypoDocNode; resolveResource?: HypoDocRendererProps["resolveResource"] }) {
  return renderNode(node, resolveResource);
}

function FrameSurface({
  frame,
  index,
  total,
  resolveResource,
  onNavigateSource,
}: {
  frame: SlideFrame;
  index: number;
  total: number;
  resolveResource?: HypoDocRendererProps["resolveResource"];
  onNavigateSource?: HypoDocRendererProps["onNavigateSource"];
}) {
  const breadcrumb = [frame.part?.title, frame.section?.title].filter(Boolean).join(" / ");
  const divider = frame.kind !== "content";
  return (
    <section
      className={`hd-slide-frame hd-slide-${frame.kind}`}
      data-slide-frame={frame.id}
      data-slide-index={index}
      aria-label={`Slide ${index + 1} of ${total}: ${frame.title}`}
    >
      {divider ? (
        <div className="hd-slide-divider-content">
          <span>
            {frame.kind === "title"
              ? "Presentation"
              : frame.kind === "section-divider"
                ? "Part"
                : "Section"}
          </span>
          <h2>{frame.title}</h2>
          {frame.subtitle ? <p className="hd-slide-subtitle">{frame.subtitle}</p> : null}
          {frame.byline ? <p className="hd-slide-byline">{frame.byline}</p> : null}
        </div>
      ) : (
        <>
          <header className="hd-slide-header">
            <div>
              {breadcrumb ? <p>{breadcrumb}</p> : null}
              <button
                type="button"
                onClick={() => onNavigateSource?.(frame.position.start.line)}
                title="Go to slide source"
              >
                {frame.title}
              </button>
            </div>
            {frame.continuation > 1 ? <span>Continued {frame.continuation}</span> : null}
          </header>
          <div className="hd-slide-body">{renderNodes(frame.nodes, resolveResource)}</div>
        </>
      )}
      {frame.kind === "content" ? (
        <footer className="hd-slide-footer">
          <span>{frame.part?.title ?? deckTitleFallback(frame)}</span>
          <span>{index + 1} / {total}</span>
        </footer>
      ) : null}
    </section>
  );
}

const SLIDE_LOGICAL_WIDTH = 960;
const SLIDE_LOGICAL_HEIGHT = 540;

function ScaledFrameSurface({
  mode,
  scaleMode,
  ...frameProps
}: Parameters<typeof FrameSurface>[0] & {
  mode: "waterfall" | "presentation";
  scaleMode: "fit" | "readable";
}) {
  const viewportRef = useRef<HTMLDivElement>(null);
  const [bounds, setBounds] = useState({ width: SLIDE_LOGICAL_WIDTH, height: SLIDE_LOGICAL_HEIGHT });

  useEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport || typeof ResizeObserver === "undefined") return;
    const updateBounds = () => {
      const next = viewport.getBoundingClientRect();
      if (next.width > 0 && next.height > 0) {
        setBounds({ width: next.width, height: next.height });
      }
    };
    updateBounds();
    const observer = new ResizeObserver(updateBounds);
    observer.observe(viewport);
    return () => observer.disconnect();
  }, []);

  const fitScale = Math.min(
    1,
    bounds.width / SLIDE_LOGICAL_WIDTH,
    mode === "presentation" ? bounds.height / SLIDE_LOGICAL_HEIGHT : 1,
  );
  const minimumReadableScale = mode === "presentation" && scaleMode === "readable" && bounds.width < 720
    ? 0.62
    : 0;
  const scale = Math.max(fitScale, minimumReadableScale);
  const scaledWidth = SLIDE_LOGICAL_WIDTH * scale;
  const scaledHeight = SLIDE_LOGICAL_HEIGHT * scale;

  useEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport || viewport.scrollWidth <= viewport.clientWidth) return;
    viewport.scrollLeft = (viewport.scrollWidth - viewport.clientWidth) / 2;
  }, [scale]);

  return (
    <div
      ref={viewportRef}
      className={`hd-slide-viewport hd-slide-viewport-${mode}`}
      data-slide-viewport={mode}
      data-slide-scale={scale.toFixed(4)}
      data-slide-logical-size={`${SLIDE_LOGICAL_WIDTH}x${SLIDE_LOGICAL_HEIGHT}`}
      style={mode === "waterfall" ? { height: `${scaledHeight}px` } : undefined}
    >
      <div className="hd-slide-scale-box" style={{ width: `${scaledWidth}px`, height: `${scaledHeight}px` }}>
        <div className="hd-slide-logical-canvas" style={{ transform: `scale(${scale})` }}>
          <FrameSurface {...frameProps} />
        </div>
      </div>
    </div>
  );
}

function deckTitleFallback(frame: SlideFrame): string {
  return frame.section?.title ?? "HypoDoc";
}

function BlockedPreview({ document, onNavigateSource }: Pick<HypoDocRendererProps, "document" | "onNavigateSource">) {
  return (
    <section className="hd-preview-blocked" role="alert">
      <AlertCircle aria-hidden="true" size={28} />
      <h2>Preview paused</h2>
      <p>This document contains unsupported or unsafe input. Fix the reported issues to resume rendering.</p>
      <ol>
        {document.diagnostics.map((diagnostic, index) => (
          <li key={`${diagnostic.code}-${diagnostic.range.start.offset}-${index}`}>
            <button type="button" onClick={() => onNavigateSource?.(diagnostic.range.start.line)}>
              <strong>{diagnostic.code}</strong>
              <span>{diagnostic.message}</span>
              <small>Line {diagnostic.range.start.line}</small>
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}

export function HypoDocRenderer({ document, mode = "strict", resolveResource, onNavigateSource, onOpenLink }: HypoDocRendererProps) {
  if (!document.valid && mode === "strict") return <BlockedPreview document={document} onNavigateSource={onNavigateSource} />;
  const anchors = headingAnchors(document.nodes);
  const wrap = (content: ReactNode) => <OpenDocumentLink.Provider value={onOpenLink}><SourceNavigation.Provider value={onNavigateSource}><HeadingAnchors.Provider value={anchors}>{content}</HeadingAnchors.Provider></SourceNavigation.Provider></OpenDocumentLink.Provider>;
  const handout = document.metadata.layout === "handout";
  const sheet = document.metadata.layout === "sheet";
  const inkPaper = handout && document.metadata.theme === "ink-paper";
  if (sheet) return wrap(<SheetTypography.Provider value={true}><SheetNotes.Provider value={sheetNoteNumbers(document.nodes)}>
    <article className={`hd-document hd-sheet${document.metadata.orientation === "landscape" ? " hd-sheet-landscape" : ""}`} data-profile={document.profile} onClick={followDocumentAnchor}>
      {mode === "preview" ? <PreviewDiagnostics diagnostics={document.diagnostics} onNavigateSource={onNavigateSource} /> : null}
      <header className="hd-sheet-title">
        <h1>{spaceCjkText(document.title)}</h1>
        {document.metadata.subtitle ? <p>{spaceCjkText(String(document.metadata.subtitle))}</p> : null}
        {document.metadata.author ? <p>{spaceCjkText(String(document.metadata.author))}</p> : null}
        {document.metadata.date ? <p className="hd-sheet-date">{String(document.metadata.date)}</p> : null}
      </header>
      <div className="hd-sheet-content">{renderNodes(document.nodes, resolveResource)}</div>
    </article>
  </SheetNotes.Provider></SheetTypography.Provider>);
  const hasTitle = typeof document.metadata.title === "string" && document.metadata.title.trim().length > 0;
  const first = document.nodes[0];
  const duplicateTitle = hasTitle && first?.type === "heading" && first.depth === 1 && headingText(first.text).text.trim() === document.title;
  const bodyNodes = duplicateTitle ? document.nodes.slice(1) : document.nodes;
  return wrap(
    <article className={`hd-document${handout ? " hd-handout" : ""}${inkPaper ? " hd-ink-paper" : ""}`} data-profile={document.profile} onClick={followDocumentAnchor}>
      {mode === "preview" ? <PreviewDiagnostics diagnostics={document.diagnostics} onNavigateSource={onNavigateSource} /> : null}
      {handout ? <header className="hd-handout-title">
        <p className="hd-handout-byline">{String(document.metadata.course ?? "")} {String(document.metadata.date ?? "")}</p>
        <h1>{document.title}</h1>
        {document.metadata.subtitle ? <p className="hd-subtitle">{String(document.metadata.subtitle)}</p> : null}
        {document.metadata.author ? <p>{String(document.metadata.author)}</p> : null}
      </header> : hasTitle ? <header className="hd-document-title" onDoubleClick={event => navigateOnDoubleClick(event, onNavigateSource, duplicateTitle ? first.position.start.line : 1)}>
        <h1 id={duplicateTitle ? anchors.get(first.id)?.id : undefined}>{duplicateTitle ? <span className="hd-source-anchor" id={first.id} aria-hidden="true" /> : null}<Markdown value={document.title} inline /></h1>
        {document.metadata.subtitle ? <p className="hd-subtitle"><Markdown value={String(document.metadata.subtitle)} inline /></p> : null}
        {document.metadata.author || document.metadata.date ? <p className="hd-document-byline">{spaceCjkText([document.metadata.author, document.metadata.date].filter(Boolean).map(String).join(" · "))}</p> : null}
      </header> : document.metadata.subtitle ? <p className="hd-subtitle">{String(document.metadata.subtitle)}</p> : null}
      {handout ? <div className="hd-handout-content">{renderNodes(document.nodes, resolveResource)}</div> : renderNodes(bodyNodes, resolveResource)}
    </article>
  );
}

export function HypoDocSlideDeckRenderer({
  deck,
  mode,
  activeFrame = 0,
  scaleMode = "fit",
  resolveResource,
  onNavigateSource,
}: HypoDocSlideDeckRendererProps) {
  if (!deck.valid) {
    return (
      <section className="hd-preview-blocked" role="alert">
        <AlertCircle aria-hidden="true" size={28} />
        <h2>Slides unavailable</h2>
        <p>The deck projection is invalid. The host can fall back to document view.</p>
      </section>
    );
  }
  const safeIndex = Math.min(Math.max(0, activeFrame), Math.max(0, deck.frames.length - 1));
  const frames = mode === "presentation" ? deck.frames.slice(safeIndex, safeIndex + 1) : deck.frames;
  const palette = ["red", "blue", "yellow", "gray", "mono"].includes(String(deck.metadata.palette))
    ? String(deck.metadata.palette)
    : "red";
  return (
    <article
      className={`hd-slide-deck hd-slide-deck-${mode} hd-slide-palette-${palette}`}
      data-slide-count={deck.frames.length}
      aria-label={`${deck.title} slide deck`}
      aria-live={mode === "presentation" ? "polite" : undefined}
    >
      {mode === "waterfall" && deck.preambleNodes.length ? (
        <section className="hd-slide-preamble">
          <h2>{deck.title}</h2>
          {renderNodes(deck.preambleNodes, resolveResource)}
        </section>
      ) : null}
      {frames.map((frame, offset) => {
        const index = mode === "presentation" ? safeIndex : offset;
        return (
          <ScaledFrameSurface
            key={frame.id}
            mode={mode}
            scaleMode={scaleMode}
            frame={frame}
            index={index}
            total={deck.frames.length}
            resolveResource={resolveResource}
            onNavigateSource={onNavigateSource}
          />
        );
      })}
    </article>
  );
}
