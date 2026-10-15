import { Marp } from "@marp-team/marp-core";
import { parse, stringify } from "yaml";
import { parseHypoDoc } from "@hypodoc/parser-core";
import { isSafeWorkspaceResource, denseCss, layoutDenseSlides, solveDenseLayout, growDensePlan, denseTopicRegions, denseTopicCandidates, denseTopicScore } from "@hypodoc/render-model";
import { createHash } from "node:crypto";
import katexFonts from "./katex-fonts.json";
import { prepareAiSlides, type PreparedPage } from "./ai-slides";

export interface SlideWarning { line: number; message: string }
export interface MarpDeck { html: string[]; css: string; lines: number[]; warnings: SlideWarning[]; width: number; height: number; theme: string; pages?: PreparedPage[] }
export interface MarpOptions {
  /** Interactive previews recover unsupported layout locally; strict callers keep validation. */
  preview?: boolean;
  /** Project-owned name -> CSS registry. Markdown selects a name, never a file path. */
  themes?: Record<string, string>;
  defaultTheme?: string;
  /** Backwards-compatible host-selected CSS; its declared name is registered. */
  themeCss?: string;
  resolveImage?: (path: string) => string | null;
}
const escape = (value: string) => value.replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);

function frontmatter(source: string) {
  if (Buffer.byteLength(source) > 2 * 1024 * 1024) throw new Error("文档超过 2 MB，请拆分后预览。");
  const match = /^---\s*\n([\s\S]*?)\n---\s*(?:\n|$)/.exec(source.replaceAll("\r\n", "\n"));
  const value: unknown = match ? parse(match[1]!, { maxAliasCount: 30 }) : {};
  if (!value || typeof value !== "object" || Array.isArray(value)) throw new Error("YAML 配置必须是键值对象。");
  return { metadata: value as Record<string, unknown>, body: match ? source.replaceAll("\r\n", "\n").slice(match[0].length) : source, offset: match ? match[0].split("\n").length - 1 : 0 };
}

export function isSlideSource(source: string): boolean {
  const { metadata } = frontmatter(source);
  return metadata.marp === true || metadata.profile === "beamer";
}

const enhancements = `
section { --hd-block-accent: #9d0a12; }
/* Scope through the deck identity, not DOM depth: outrank Marp's compiled theme selectors. */
.marpit section[data-theme] { text-align: left; }
.marpit section[data-theme]:not([class*="cover"]):not(.trans) > h1 { color: var(--color-accent, #9d0a12); }
.marpit section[data-theme] .hd-callout { margin: 14px 0; border-left: 4px solid var(--hd-block-accent); background: #f5f3f3; color: #211112; padding: 10px 16px; }
.marpit section[data-theme] .hd-callout > strong { display: block; font-size: .9em; font-weight: 600; line-height: 1.35; margin: 0 0 5px; }
.marpit section[data-theme] .hd-callout > p { margin: 5px 0; }
.marpit section[data-theme] .hd-callout > :last-child { margin-bottom: 0; }
.marpit section[data-theme] .hd-figure { margin: 12px auto; text-align: center; }
.marpit section[data-theme] .hd-figure img { display: block; width: 100%; max-width: 100%; height: auto; max-height: 430px; object-fit: contain; margin: auto; }
.marpit section[data-theme] .hd-figure figcaption { font-size: .75em; margin-top: 8px; }
.marpit section[data-theme] .hd-heading-number { font: inherit; margin-right: .2em; }
.marpit section[data-theme] table { display: table; width: 80%; max-width: 100%; margin: 16px auto; border-collapse: collapse; }
.marpit section[data-theme] th, .marpit section[data-theme] td { padding: 7px 12px; overflow-wrap: anywhere; word-break: normal; }
.marpit section[data-theme] th:first-child, .marpit section[data-theme] td:first-child { min-width: 7.5em; }
.marpit section[data-theme] .hd-missing { color: #9d0a12; border: 1px dashed; padding: 12px; }
.marpit section[data-theme].hd-title-page, .marpit section[data-theme].hd-section-page { display: flex; flex-direction: column; justify-content: center; }
.marpit section[data-theme].hd-title-page > p { font-size: .85em; margin: .35em 0; }
.marpit section[data-theme] .hd-reference { color: inherit; text-decoration: underline; }
.marpit section[data-theme] .hd-table-caption { display: block; font-size: .75em; font-weight: 400; text-align: center; margin: 8px; }
.marpit section[data-theme] .hd-table table { width: 100%; }
.marpit section[data-theme] .hd-table { margin: 16px auto; max-width: 100%; }
.marpit section[data-theme] .hd-table[data-density="compact"] th, .marpit section[data-theme] .hd-table[data-density="compact"] td { padding: 4px 8px; }
.marpit section[data-theme] .hd-table[data-density="comfortable"] th, .marpit section[data-theme] .hd-table[data-density="comfortable"] td { padding: 10px 16px; }
.marpit section[data-theme="tutorial-red-shtu"]::after { bottom: 46px; }
.marpit section[data-theme="tutorial-red-shtu"] > footer { left: 70px; right: 70px; bottom: 46px; width: auto; height: auto; font-size: 16px; }
`;

/** Node-side renderer. Raw document HTML/CSS is never executed. Themes are host-selected. */
export function renderSlides(source: string, options: MarpOptions = {}): MarpDeck {
  const { metadata, body: originalBody, offset } = frontmatter(source);
  const prepared = metadata.profile === "beamer" ? prepareAiSlides(source) : null;
  const body = prepared?.body ?? originalBody;
  const warnings: SlideWarning[] = [];
  for (const key of ["number_headings", "number_figures"]) {
    if (metadata[key] !== undefined && typeof metadata[key] !== "boolean") throw new Error(`${key} 必须为 true 或 false。`);
  }
  let figureNumber = 0, tableNumber = 0, questionNumber = 0;
  const answerMode = metadata.answer_mode ?? "student";
  if (!["student", "review", "teacher"].includes(String(answerMode))) throw new Error("answer_mode 无效。");
  const numberedHeadings = metadata.number_headings ?? (metadata.profile !== "beamer");
  const numberedFigures = metadata.number_figures ?? (metadata.profile === "beamer");
  const targets = new Map<string, { id: string; text: string | null }>();
  const identifiers = new Set<string>();
  const register = (id: string | null, text: string | null) => {
    if (!id) return;
    if (identifiers.has(id)) throw new Error(`重复标识：${id}`);
    identifiers.add(id); targets.set(id, { id, text });
  };
  const marp = new Marp({ html: false, math: { lib: "katex", katexFontPath: false }, emoji: { unicode: false, shortcode: false }, script: false });
  const registered = new Map<string, string>([["simple", "default"], ["default", "default"], ["gaia", "gaia"], ["uncover", "uncover"]]);
  const hostTheme = options.themeCss ? marp.themeSet.add(options.themeCss) : null;
  if (hostTheme) registered.set(hostTheme.name, hostTheme.name);
  for (const [name, css] of Object.entries(options.themes ?? {})) {
    const theme = marp.themeSet.add(css);
    registered.set(name, theme.name);
    registered.set(theme.name, theme.name);
  }
  const themeValue = metadata.theme ?? options.defaultTheme ?? hostTheme?.name ?? "simple";
  let requestedTheme = typeof themeValue === "string" ? themeValue : "";
  if (!registered.has(requestedTheme)) {
    if (!options.preview) throw new Error(`未知或未加载的主题：${String(themeValue)}。可用主题：${[...registered.keys()].join(", ")}。`);
    warnings.push({ line: 1, message: `主题 ${String(themeValue)} 暂不可用，先使用默认主题显示。` });
    requestedTheme = hostTheme?.name ?? "simple";
  }
  const ratios: Record<string,string> = { "169":"16:9", "43":"4:3", "1610":"16:10", "54":"5:4", "149":"14:9", "32":"3:2" };
  const aspect = metadata.aspectratio == null ? undefined : ratios[String(metadata.aspectratio)];
  if (metadata.aspectratio != null && !aspect) throw new Error("不支持的 aspectratio。");
  const size = String(metadata.size ?? aspect ?? "16:9");
  if (!Object.values(ratios).includes(size)) throw new Error(`不支持的 size：${size}`);
  if (aspect && metadata.size && aspect !== metadata.size) throw new Error("size 与 aspectratio 不一致。");
  const ratio = size.split(":").map(Number);
  const canvasHeight = 720, canvasWidth = Math.round(canvasHeight * ratio[0]! / ratio[1]!);
  // Register explicit geometry, including ratios not shipped by a selected theme.
  const selectedTheme = marp.themeSet.get(registered.get(requestedTheme)!);
  if (selectedTheme && !["16:9", "4:3"].includes(size)) marp.themeSet.add(`/* @theme hypodoc-sized */\n/* @size ${size} ${canvasWidth}px ${canvasHeight}px */\n@import '${selectedTheme.name}';`);
  const config: Record<string, unknown> = { theme: !["16:9","4:3"].includes(size) ? "hypodoc-sized" : registered.get(requestedTheme), size, paginate: metadata.paginate !== false };
  for (const key of ["header", "footer", "title", "author", "description"])
    if (typeof metadata[key] === "string") config[key] = metadata[key];
  for (const key of ["style", "backgroundImage", "school_cover", "font_preset"])
    if (metadata[key] !== undefined) warnings.push({ line: 1, message: `${key} 未应用到此 Marp 预览。` });
  // Preserve source line positions: a safe header has a known, separate offset.
  const header = `---\n${stringify(config)}---\n`;
  const headerLines = header.split("\n").length - 1;
  const lines: number[] = [offset + 1];
  const locate = (line: number) => prepared ? prepared.lineMap[Math.max(0,line-headerLines)] ?? 1 : Math.max(1, line - headerLines + offset + 1);
  const warn = (line: number, message: string) => warnings.push({ line: locate(line), message });
  const widthOf = (value: string, line: number) => {
    try { return normalizeWidth(value); }
    catch (error) {
      if (!options.preview) throw error;
      warn(line, "宽度设置暂不可用，先使用默认宽度显示。");
      return "80%";
    }
  };
  // markdown-it is intentionally accessed through Marp's public plugin interface.
  marp.use((md: any) => {
    md.block.ruler.before("fence", "hypodoc_block", (state: any, start: number, end: number, silent: boolean) => {
      const first = state.src.slice(state.bMarks[start] + state.tShift[start], state.eMarks[start]);
      const opener = /^(\:{3,})\s*\{\s*\.([\w-]+)[^}]*\}\s*$/.exec(first);
      if (!opener) return false;
      const fence = opener[1]!;
      let close = start + 1;
      let codeFence = "";
      let nesting = 0;
      for (; close < end; close++) {
        const line = state.src.slice(state.bMarks[close] + state.tShift[close], state.eMarks[close]);
        const code = /^(`{3,}|~{3,})/.exec(line);
        if (code) {
          if (!codeFence) codeFence = code[1]!;
          else if (code[1]![0] === codeFence[0] && code[1]!.length >= codeFence.length) codeFence = "";
          continue;
        }
        if (codeFence) continue;
        if (line.startsWith(fence) && /^\:{3,}\s*\{/.test(line) && line.match(/^:+/)?.[0] === fence) nesting++;
        if (line.trim() === fence) { if (nesting === 0) break; nesting--; }
      }
      if (close === end) { if (!silent) warn(start, "内容块缺少关闭围栏，按原文显示。"); return false; }
      if (silent) return true;
      const node = parseHypoDoc(state.src.slice(state.bMarks[start], state.eMarks[close])).nodes[0];
      if (node?.type !== "directive") return false;
      const attrs = node.attributes;
      if (answerMode === "student" && ["answer", "solution"].includes(node.name)) {
        state.line = close + 1; return true;
      }
      const knownAttrs = node.name === "figure" ? ["src", "caption", "width", "label", "placement"]
        : node.name === "dense" ? ["layout", "gap", "fontsize", "seed", "columns", "column-weights", "topic-order"]
        : node.name === "topic" ? ["title", "layout", "after"]
        : node.name === "panel" ? ["title", "flow", "weight"]
        : node.name === "ref" ? ["target"]
        : node.name === "table" ? ["caption", "width", "kind", "density", "label"]
        : ["title", "caption", "label", "kind", "numbered", "choices"];
      for (const key of Object.keys(attrs)) if (!knownAttrs.includes(key)) warn(start, `.${node.name} 的 ${key} 暂未映射到 Marp。`);
      const label = typeof attrs.label === "string" ? attrs.label : node.sourceId;
      if (attrs.label && node.sourceId && attrs.label !== node.sourceId) throw new Error("label 与 #标识不一致。");
      if (["dense","topic","panel"].includes(node.name)) {
        if (node.name === "dense" && (node.children.length < 1 || node.children.length > 24 || node.children.some(child => child.type !== "directive" || !["panel","topic"].includes(child.name))))
          throw new Error("dense 必须包含 1–24 个 panel 图文组。");
        register(label, null);
        const token=state.push("hypo_dense_open","div",1);
        token.meta={kind:node.name,attrs,label};token.map=[start,close+1];
        state.md.block.tokenize(state,start+1,close);
        state.push("hypo_dense_close","div",-1).meta={kind:node.name};
      } else if (node.name === "figure") {
        const count = attrs.caption ? ++figureNumber : null;
        register(label, count ? String(count) : null);
        const token = state.push("hypo_figure", "", 0);
        token.meta = { src: String(attrs.src ?? ""), caption: String(attrs.caption ?? ""), width: String(attrs.width ?? "80%"), line: start, label, number: count };
        token.map = [start, close + 1];
      } else if (node.name === "ref") {
        const token = state.push("hypo_ref", "", 0);
        token.meta = { target: String(attrs.target ?? ""), line:start };
      } else if (node.name === "table") {
        if (node.children.some(child => child.type === "code" && child.meta?.includes("table-config"))) {
          if (!options.preview) throw new Error("table-config 高级列配置尚未映射到 Marp；不会把控制代码当作正文输出。");
          warn(start, "高级表格配置暂按原文显示，其余表格内容继续显示。");
        }
        const number = attrs.caption ? ++tableNumber : null;
        register(label, number ? String(number) : null);
        let density = String(attrs.density ?? "normal");
        if (!["normal","compact","comfortable"].includes(density)) {
          if (!options.preview) throw new Error(`未知表格密度：${density}`);
          warn(start, "表格密度设置暂不可用，先使用默认密度显示。");
          density = "normal";
        }
        const token = state.push("hypo_table_open", "div", 1);
        token.meta = {label,number,caption:String(attrs.caption??""),width:widthOf(String(attrs.width??"80%"),start),density,kind:String(attrs.kind??"default")};
        state.md.block.tokenize(state,start+1,close);
        state.push("hypo_close","div",-1);
      } else {
        const supported = ["note", "info", "tip", "warning", "task", "objective", "summary", "requirement", "deliverable", "checklist", "rubric", "question", "qa", "choices", "choice", "hint", "answer", "solution"];
        if (!supported.includes(node.name)) warn(start, `.${node.name} 暂仅显示内容，未实现完整 LaTeX 语义。`);
        const question = node.name === "question" && attrs.numbered !== "false" ? ++questionNumber : null;
        register(label, question ? String(question) : null);
        const token = state.push("hypo_open", "div", 1);
        token.meta = { title: String(attrs.title ?? attrs.caption ?? ""), kind: node.name, sourceId: label };
        token.map = [start, close + 1];
        state.md.block.tokenize(state, start + 1, close);
        state.push("hypo_close", "div", -1);
      }
      state.line = close + 1;
      return true;
    });
    md.renderer.rules.hypo_open = (tokens: any[], i: number) => {
      const { title, kind, sourceId } = tokens[i].meta;
      return `<div class="${kind === "table" ? "hd-table" : "hd-callout"} hd-${escape(kind)}" data-hypodoc-kind="${escape(kind)}"${sourceId ? ` id="${escape(sourceId)}"` : ""}>${title ? `<strong>${escape(title)}</strong>` : ""}\n`;
    };
    md.renderer.rules.hypo_close = () => "</div>\n";
    md.renderer.rules.hypo_dense_open = (tokens:any[],i:number) => {
      const {kind,attrs,label}=tokens[i].meta;
      const data=(keys:string[])=>keys.filter(key=>attrs[key]!==undefined).map(key=>` data-${key}="${escape(String(attrs[key]))}"`).join("");
      if(kind==="dense")return `<div class="hd-dense"${data(["layout","gap","fontsize","seed","columns","column-weights","topic-order"])}>\n`;
      if(kind==="topic")return `<div class="hd-topic" role="group"${data(["after"])}${label?` data-topic-id="${escape(label)}"`:""}><h4 class="hd-topic-title">${escape(String(attrs.title??''))}</h4><div class="hd-topic-body hd-dense"${data(["layout"])}>\n`;
      return `<div class="hd-panel"${label?` id="${escape(label)}"`:""}${data(["flow","weight"])}>${attrs.title?`<div class="hd-panel-title">${escape(String(attrs.title))}</div>`:""}<div class="hd-panel-content">\n`;
    };
    md.renderer.rules.hypo_dense_close = (tokens:any[],i:number) => tokens[i].meta.kind==="panel"?"</div></div>\n":tokens[i].meta.kind==="topic"?"</div></div>\n":"</div>\n";
    md.renderer.rules.hypo_ref = (tokens:any[],i:number) => {
      const {target,line}=tokens[i].meta;
      const resolved=targets.get(target);
      if (!resolved || !resolved.text) {
        if (!options.preview) throw new Error(`第 ${locate(line)} 行：引用 ${target} 不存在、被隐藏或没有编号。`);
        warn(line, `引用 ${target} 暂未找到，先保留标记。`);
        return `<span class="hd-reference-missing">[${escape(target)}]</span>`;
      }
      return `<a class="hd-reference" data-target="${escape(target)}" href="#${escape(encodeURIComponent(resolved.id))}">${escape(resolved.text)}</a>`;
    };
    md.renderer.rules.hypo_table_open = (tokens:any[],i:number) => {
      const {label,number,caption,width,density,kind}=tokens[i].meta;
      return `<div class="hd-table" data-hypodoc-kind="table" data-table-kind="${escape(kind)}" data-density="${density}" style="width:${width}"${label?` id="${escape(label)}"`:""}>${caption?`<div class="hd-table-caption">${numberedFigures&&number?`表 ${number}：`:""}${escape(caption)}</div>`:""}\n`;
    };
    const resolve = (src: string, line: number) => {
      let path = src;
      try { path = decodeURIComponent(src); } catch { /* Invalid escaping is not a valid file path. */ }
      if (!isSafeWorkspaceResource(path)) { warn(line, `图片路径被阻止：${src}`); return null; }
      const resolved = options.resolveImage?.(path) ?? null;
      if (!resolved) warn(line, `图片未找到或未获准访问：${src}`);
      return resolved;
    };
    md.core.ruler.after("inline", "hypodoc_safety", (state: any) => {
      const visit = (tokens: any[], parentLine = headerLines) => {
        for (const token of tokens) {
          const line = token.map?.[0] ?? parentLine;
          if (token.type === "marpit_comment") {
            const allowed = new Set(["class", "_class", "header", "_header", "footer", "_footer", "paginate", "_paginate"]);
            const directives = token.meta?.marpitParsedDirectives ?? {};
            for (const key of Object.keys(directives)) if (!allowed.has(key)) {
              warn(line, `忽略未支持的 Marp 注释配置：${key}`);
              delete directives[key];
            }
          }
          if (token.type === "image") {
            const url = resolve(token.attrGet("src") ?? "", line);
            if (url) { token.attrSet("src", url); token.meta = { ...token.meta, hypoResolved: true }; }
            else { token.type = "text"; token.tag = ""; token.content = "[图片不可用]"; token.children = null; token.attrs = []; }
          }
          if (token.children) visit(token.children, line);
        }
      };
      visit(state.tokens);
    });
    md.renderer.rules.hypo_figure = (tokens: any[], i: number) => {
      const { src, caption, width, line, label, number: counter } = tokens[i].meta;
      const url = resolve(src, line);
      const safeWidth = widthOf(width,line);
      const number = numberedFigures ? counter : null;
      return `<figure class="hd-figure" data-hypodoc-kind="figure" data-width="${safeWidth}" data-caption="${escape(caption)}"${label?` id="${escape(label)}"`:""}${number ? ` data-figure-number="${number}"` : ""} style="width:${safeWidth}">${url ? `<img src="${escape(url)}" alt="${escape(caption)}">` : '<div class="hd-missing">图片不可用</div>'}${caption ? `<figcaption>${number ? `<span class="hd-figure-number">图 ${number}：</span>` : ""}${escape(caption)}</figcaption>` : ""}</figure>`;
    };
    const image = md.renderer.rules.image;
    md.renderer.rules.image = (tokens: any[], i: number, opts: any, env: any, self: any) => {
      const token = tokens[i];
      const src = token.attrGet("src") ?? "";
      const url = token.meta?.hypoResolved ? src : resolve(src, token.meta?.sourceLine ?? headerLines);
      if (!url) return '<span class="hd-missing">图片不可用</span>';
      token.attrSet("src", url);
      const dimensions = token.meta?.marpitImage ?? {};
      let width = "";
      // Marpit deliberately omits percentage widths on inline images; our contract
      // defines them relative to the content paragraph instead of ignoring them.
      if (typeof dimensions.width === "string" && dimensions.width.endsWith("%")) {
        const percent = Number.parseFloat(dimensions.width);
        width = percent > 0 && percent <= 100 ? `width:${percent}%;` : "width:80%;";
        if (!(percent > 0 && percent <= 100)) warn(token.meta?.sourceLine ?? headerLines, "图片百分比宽度必须在 0–100% 之间，使用 80%。");
      } else if (!dimensions.width && !dimensions.height) width = "width:80%;";
      const align = /(?:^|\s)#l\b/.test(token.content) ? "margin-left:0;margin-right:auto;"
        : /(?:^|\s)#r\b/.test(token.content) ? "margin-left:auto;margin-right:0;" : "margin-left:auto;margin-right:auto;";
      token.attrSet("style", `${token.attrGet("style") ?? ""};display:block;${align}${width}max-width:100%;max-height:430px;object-fit:contain;`);
      return image ? image(tokens, i, opts, env, self) : self.renderToken(tokens, i, opts);
    };
    md.core.ruler.after("block", "hypodoc_sources", (state: any) => {
      let content = false;
      let top = 0;
      let headingNumber = 0;
      const result: any[] = [];
      for (const token of state.tokens) {
        if (["hypo_close","hypo_dense_close"].includes(token.type)) top--;
        if (token.type === "heading_open") {
          const inline = state.tokens[state.tokens.indexOf(token)+1];
          const attributes = /\s*\{([^}]*)\}\s*$/.exec(inline?.content ?? "");
          const unnumbered = attributes && /\.(?:unnumbered|manual-number)\b/.test(attributes[1]!);
          if (unnumbered) inline.content = inline.content.slice(0,attributes!.index).trimEnd();
          if (numberedHeadings && top === 0 && token.tag === (metadata.profile === "beamer" ? "h3" : "h2") && !unnumbered) {
            if (/^(?:\d+[.)、．]|[一二三四五六七八九十]+[、．])\s*/.test(inline?.content ?? "")) throw new Error("标题已含手写编号；请设置 number_headings: false 或使用 {.manual-number}。");
            token.meta = { ...token.meta, hypoHeadingNumber: ++headingNumber };
          }
        }
        // Support existing Beamer H3 frame boundaries without altering fenced code.
        if (!prepared && metadata.profile === "beamer" && token.type === "heading_open" && token.tag === "h3" && top === 0 && content) {
          const separator = new state.Token("hr", "hr", 0);
          separator.map = token.map;
          result.push(separator);
          lines.push(locate(token.map[0]));
          content = false;
        }
        if (token.type === "hr" && top === 0) { lines.push(locate((token.map?.[0] ?? 0) + 1)); content = false; }
        else if (!["html_block", "front_matter", "marpit_comment"].includes(token.type)) content = true;
        if (["hypo_open","hypo_table_open","hypo_dense_open"].includes(token.type)) top++;
        result.push(token);
      }
      state.tokens = result;
    });
    const heading = md.renderer.rules.heading_open;
    md.renderer.rules.heading_open = (tokens: any[], i: number, opts: any, env: any, self: any) => {
      const number = tokens[i].meta?.hypoHeadingNumber;
      return (heading ? heading(tokens, i, opts, env, self) : self.renderToken(tokens, i, opts)) + (number ? `<span class="hd-heading-number">${number}.</span> ` : "");
    };
    const link = md.renderer.rules.link_open;
    md.renderer.rules.link_open = (tokens: any[], i: number, opts: any, env: any, self: any) => {
      if (!(tokens[i].attrGet("href") ?? "").startsWith("#")) tokens[i].attrSet("href", "#");
      return link ? link(tokens, i, opts, env, self) : self.renderToken(tokens, i, opts);
    };
  });
  const rendered = marp.render(header + body, { htmlAsArray: true });
  const html = rendered.html as unknown as string[];
  if (prepared && html.length !== prepared.pages.length) throw new Error("AI 页面结构与 Marp 输出不一致，请检查页面内分隔符或元数据。");
  html.forEach((page,i) => {
    if (/class="[^"]*katex-error/.test(page)) warnings.push({line:prepared?.pages[i]?.sourceLine ?? lines[i] ?? 1,message:"KaTeX 无法渲染本页部分公式，请简化为支持的公式或使用 LaTeX 输出。"});
  });
  return { html, css: rendered.css + katexFonts + enhancements + denseCss, lines: html.map((_, i) => prepared?.pages[i]?.sourceLine ?? lines[i] ?? offset + 1), warnings, width: canvasWidth, height: canvasHeight, theme: requestedTheme, ...(prepared?{pages:prepared.pages}:{}) };
}

function normalizeWidth(value: string): string {
  const raw=value.trim();
  const fraction=/^(\d*\.?\d+)(?:\\(?:line|text|column)width)?$/.exec(raw);
  if(fraction) {
    const n=Number(fraction[1]);
    if(n>0&&n<=1)return `${Number((n*100).toFixed(6))}%`;
  }
  const percent=/^(\d*\.?\d+)%$/.exec(raw);
  if(percent&&Number(percent[1])>0&&Number(percent[1])<=100)return raw;
  if(/^(?:\d*\.)?\d+(?:px|cm|mm|in|pt)$/.test(raw)&&parseFloat(raw)>0)return raw;
  throw new Error(`无效宽度：${value}。使用 0–1 比例、百分比或有效长度。`);
}

export function exportHtml(deck: MarpDeck): string {
  const css = deck.css.replace(/<\/style/gi, "<\\/style");
  const hasDense = deck.html.some(page => page.includes('class="hd-dense"'));
  const runtime = hasDense ? `const __name=(fn)=>fn;const solveDenseLayout=${solveDenseLayout.toString()};const growDensePlan=${growDensePlan.toString()};const denseTopicRegions=${denseTopicRegions.toString()};const denseTopicCandidates=${denseTopicCandidates.toString()};const denseTopicScore=${denseTopicScore.toString()};(${layoutDenseSlides.toString()})(document,solveDenseLayout,growDensePlan,denseTopicRegions,denseTopicCandidates,denseTopicScore);` : "";
  const scriptPolicy = hasDense ? `'sha256-${createHash("sha256").update(runtime).digest("base64")}'` : "'none'";
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:; script-src ${scriptPolicy}; object-src 'none'; base-uri 'none'; form-action 'none'"><title>HypoDoc Slides</title><style>${css}\nbody{margin:0;background:#ddd}.marpit>svg{display:block;width:100%;height:auto;margin:16px auto}@media print{@page{size:${deck.width}px ${deck.height}px;margin:0}body{background:white}.marpit>svg{margin:0;break-after:page;width:${deck.width}px;height:${deck.height}px}}</style></head><body><div class="marpit">${deck.html.join("\n")}</div>${runtime ? `<script>${runtime}</script>` : ""}</body></html>`;
}
