import { parseHypoDoc } from "@hypodoc/parser-core";
import { createRenderDocument } from "@hypodoc/render-model";
import { HypoDocRenderer, type HypoDocRendererProps } from "./HypoDocRenderer";
import { Markdown } from "./Markdown";

export function HypoDocSourcePreview({ source, resolveResource, onNavigateSource, onOpenLink, notice }: {
  source: string;
  notice?: string;
  resolveResource?: HypoDocRendererProps["resolveResource"];
  onNavigateSource?: HypoDocRendererProps["onNavigateSource"];
  onOpenLink?: HypoDocRendererProps["onOpenLink"];
}) {
  let document;
  try { document = createRenderDocument(parseHypoDoc(source), { theme: "system", answerMode: "review" }); }
  catch { /* Unexpected parser failure still leaves the source readable. */ }
  return <>
    {notice ? <details className="hd-preview-notice"><summary>部分排版已降级，正文继续显示</summary><p>{notice}</p></details> : null}
    {document ? <HypoDocRenderer document={document} mode="preview" resolveResource={resolveResource} onNavigateSource={onNavigateSource} onOpenLink={onOpenLink} />
      : <article className="hd-document"><p className="hd-preview-notice">暂按普通 Markdown 显示。</p><Markdown value={source} resolveResource={resolveResource} /></article>}
  </>;
}
