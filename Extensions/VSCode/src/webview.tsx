import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { HypoDocSourcePreview } from "@hypodoc/render-web";
import type { MarpDeck } from "@hypodoc/render-marp";
import { layoutDenseSlides } from "@hypodoc/render-model";
import "@hypodoc/render-web/styles.css";
import "./vscode.css";

declare function acquireVsCodeApi(): { postMessage(message: unknown): void };
const vscode = acquireVsCodeApi();
const host = document.getElementById("root");
if (!host) throw new Error("Preview root is missing.");
const root = createRoot(host);
const navigate = (line: number) => vscode.postMessage({ type: "navigate", line });
const openLink = (href: string) => vscode.postMessage({ type: "link", href });

function Slides({ deck, themeName }: { deck: MarpDeck; themeName: string }) {
  const [single, setSingle] = useState(false);
  const [index, setIndex] = useState(0);
  const [overflow, setOverflow] = useState<number[]>([]);
  const container = useRef<HTMLDivElement>(null);
  const active = Math.min(index, Math.max(0, deck.html.length - 1));
  useEffect(() => {
    let cancelled = false;
    if (container.current) void layoutDenseSlides(container.current);
    const measure = () => {
      if (cancelled || !container.current) return;
      const bad: number[] = [];
      container.current.querySelectorAll<HTMLElement>("[data-page]").forEach(item => {
        const section = item.querySelector("section");
        if (!section) return;
        const r = section.getBoundingClientRect();
        if ([...section.querySelectorAll("h1,h2,h3,p,li,pre,table,img,.hd-callout")].some(el => {
          const b = el.getBoundingClientRect();
          return b.width > 0 && b.height > 0 && (b.bottom > r.bottom + 2 || b.right > r.right + 2 || b.left < r.left - 2 || b.top < r.top - 2);
        })) bad.push(Number(item.dataset.page) + 1);
      });
      setOverflow(bad);
    };
    void document.fonts.ready.then(measure);
    const observer = new ResizeObserver(measure);
    if (container.current) observer.observe(container.current);
    container.current?.addEventListener("load", measure, true);
    return () => { cancelled = true; observer.disconnect(); container.current?.removeEventListener("load", measure, true); };
  }, [deck, single, active]);
  return <div className="hd-marp-preview">
    <style>{deck.css}</style>
    <div className="hd-marp-toolbar">
      <strong>Marp · {deck.html.length} 页</strong><span>{themeName}</span>
      <button onClick={() => setSingle(!single)}>{single ? "连续预览" : "单页预览"}</button>
      {single && <><button disabled={active === 0} onClick={() => setIndex(active - 1)}>上一页</button><span>{active + 1}</span><button disabled={active + 1 >= deck.html.length} onClick={() => setIndex(active + 1)}>下一页</button></>}
      <button onClick={() => vscode.postMessage({ type: "theme" })}>选择主题</button>
      <button onClick={() => vscode.postMessage({ type: "export" })}>导出 HTML</button>
    </div>
    {(deck.warnings.length > 0 || overflow.length > 0) && <details className="hd-marp-warnings"><summary>预览提示（正文继续显示）</summary>
      {deck.warnings.map((w, i) => <div key={i}><button onClick={() => navigate(w.line)}>行 {w.line}</button> {w.message}</div>)}
      {overflow.length > 0 && <div>当前显示的第 {overflow.join("、")} 页可能超出画布，请检查或拆页。</div>}
    </details>}
    <div ref={container} className="hd-marp-pages" onClick={event => { if ((event.target as Element).closest("a")) event.preventDefault(); }}>
      {deck.html.map((html, i) => !single || i === active ? <article key={i} data-page={i}>
        <button className="hd-marp-source" onClick={() => navigate(deck.lines[i] ?? 1)}>第 {i + 1} 页 · 定位源码</button>
        <div className="marpit" dangerouslySetInnerHTML={{ __html: html }} />
      </article> : null)}
    </div>
  </div>;
}

window.addEventListener("message", (event: MessageEvent<unknown>) => {
  const message = event.data;
  if (!message || typeof message !== "object" || !("type" in message)) return;
  if (message.type === "error" && "message" in message && typeof message.message === "string") {
    root.render(<p role="alert">{message.message}</p>); return;
  }
  if (message.type === "slides" && "deck" in message && message.deck && typeof message.deck === "object") {
    const deck = message.deck as MarpDeck;
    if (!Array.isArray(deck.html) || !deck.html.every(s => typeof s === "string") || typeof deck.css !== "string" || !Array.isArray(deck.lines) || !Array.isArray(deck.warnings)) return;
    root.render(<Slides deck={deck} themeName={"themeName" in message ? String(message.themeName) : "Marp"} />); return;
  }
  if (message.type !== "document" || !("source" in message) || typeof message.source !== "string" || !("resources" in message) || !message.resources || typeof message.resources !== "object") return;
  const resources = message.resources as Record<string, string>;
  root.render(<HypoDocSourcePreview source={message.source} notice={"notice" in message && typeof message.notice === "string" ? message.notice : undefined} resolveResource={path => resources[path] ?? null} onNavigateSource={navigate} onOpenLink={openLink} />);
});
root.render(<p>正在准备 HypoDoc 预览…</p>);
vscode.postMessage({ type: "ready" });
