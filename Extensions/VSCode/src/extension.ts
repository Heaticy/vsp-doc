import * as vscode from "vscode";
import path from "node:path";
import { randomBytes } from "node:crypto";
import { parseHypoDoc, type HypoDocNode } from "@hypodoc/parser-core";
import { exportHtml, isSlideSource, renderSlides, type MarpDeck } from "@hypodoc/render-marp";
import { embedFile, loadTheme } from "./resources";
import { registerPreviewEntry } from "./preview-entry";

let log: vscode.LogOutputChannel | undefined;
let runtimeVersion = "development";

class PreviewController {
  readonly panel: vscode.WebviewPanel;
  private readonly disposables: vscode.Disposable[] = [];
  private ready = false;
  private disposed = false;
  private timer?: ReturnType<typeof setTimeout>;
  private themeCss?: string;
  private themeName = "默认主题";
  private deck?: MarpDeck;
  private lastSource = "";

  constructor(private extensionUri: vscode.Uri, private document: vscode.TextDocument, column: vscode.ViewColumn, private sourceColumn: vscode.ViewColumn) {
    this.panel = vscode.window.createWebviewPanel("hypodoc.preview", `HypoDoc: ${path.basename(document.fileName)}`, column, {
      enableScripts: true, retainContextWhenHidden: true,
      localResourceRoots: [vscode.Uri.joinPath(extensionUri, "dist"), vscode.Uri.joinPath(document.uri, "..")],
    });
    this.disposables.push(
      vscode.workspace.onDidChangeTextDocument(event => {
        if (event.document.uri.toString() !== this.document.uri.toString()) return;
        this.lastSource = event.document.getText();
        clearTimeout(this.timer);
        this.timer = setTimeout(() => void this.update(), 180);
      }),
      vscode.workspace.onDidSaveTextDocument(saved => {
        const editor = vscode.window.activeTextEditor;
        if (saved.uri.toString() === this.document.uri.toString()) { void this.update(); return; }
        if (!(this.document.isUntitled || this.document.isClosed) || saved.languageId !== "markdown" ||
            editor?.document.uri.toString() !== saved.uri.toString() || saved.getText() !== this.lastSource) return;
        this.document = saved;
        this.sourceColumn = editor.viewColumn ?? this.sourceColumn;
        this.panel.title = `HypoDoc: ${path.basename(saved.fileName)}`;
        this.panel.webview.options = { ...this.panel.webview.options, localResourceRoots: [
          vscode.Uri.joinPath(this.extensionUri, "dist"), vscode.Uri.joinPath(saved.uri, ".."),
        ] };
        log?.info("Document rebound after save", saved.uri.toString());
        void this.update();
      }),
      this.panel.webview.onDidReceiveMessage((message: unknown) => {
        if (!message || typeof message !== "object" || !("type" in message)) return;
        if (message.type === "ready") {
          this.ready = true;
          log?.info("Webview ready", runtimeVersion, this.document.uri.toString());
          void this.update();
        }
        if (message.type === "theme") void this.selectTheme();
        if (message.type === "export") void this.export();
        if (message.type === "navigate" && "line" in message && Number.isInteger(message.line)) void this.revealLine(Number(message.line));
        if (message.type === "link" && "href" in message && typeof message.href === "string" && /^https?:\/\//i.test(message.href)) {
          void vscode.env.openExternal(vscode.Uri.parse(message.href));
        }
      }),
      this.panel.onDidDispose(() => { this.dispose(); if (preview === this) preview = null; }),
    );
    // Register the ready handler before loading the webview; don't race its first listener.
    this.panel.webview.html = this.html();
  }

  private async revealLine(oneBasedLine: number) {
    if (this.disposed) return;
    const editor = await vscode.window.showTextDocument(this.document, this.sourceColumn, true);
    const position = new vscode.Position(Math.max(0, Math.min(oneBasedLine - 1, this.document.lineCount - 1)), 0);
    editor.selection = new vscode.Selection(position, position);
    editor.revealRange(new vscode.Range(position, position), vscode.TextEditorRevealType.InCenterIfOutsideViewport);
  }

  private image = (name: string) => this.document.uri.scheme === "file" ? embedFile(path.dirname(this.document.uri.fsPath), name) : null;

  async update() {
    if (this.disposed) return;
    this.deck = undefined;
    let source = this.lastSource;
    try {
      source = this.document.getText();
      this.lastSource = source;
      if (isSlideSource(source)) {
        this.deck = renderSlides(source, { themeCss: this.themeCss, resolveImage: this.image, preview: true });
        if (this.ready) await this.panel.webview.postMessage({ type: "slides", deck: this.deck, themeName: this.themeName });
      } else {
        await this.sendDocument(source);
      }
    } catch (error) {
      log?.warn("Preview recovered", this.document.uri.toString(), error instanceof Error ? error.message : String(error));
      await this.sendDocument(source, error instanceof Error ? error.message : "此处暂按普通文档显示。", true);
    }
  }

  private async sendDocument(source: string, notice?: string, recover = false) {
    const resources: Record<string, string> = Object.create(null);
    const include = (name: string) => {
      let path = name;
      try { path = decodeURIComponent(name); } catch { return; }
      const value = this.image(path);
      if (value) resources[name] = value;
    };
    try {
      const visit = (node: HypoDocNode) => {
        if (node.type === "directive") {
          if (node.name === "figure" && typeof node.attributes.src === "string") include(node.attributes.src);
          node.children.forEach(visit);
        } else if (node.type === "markdown") {
          for (const match of node.value.matchAll(/!\[[^\]]*\]\((?:<([^>]+)>|([^\s)]+))(?:\s+["'][^"']*["'])?\)/g)) include(match[1] ?? match[2] ?? "");
          for (const match of node.value.matchAll(/^\s*\[[^\]]+\]:\s*(?:<([^>]+)>|([^\s]+))/gm)) include(match[1] ?? match[2] ?? "");
        }
      };
      parseHypoDoc(source).nodes.forEach(visit);
    } catch (error) { if (!recover) throw error; }
    if (this.ready && !this.disposed) await this.panel.webview.postMessage({ type: "document", source, resources, notice });
  }

  async selectTheme() {
    if (!vscode.workspace.isTrusted) { void vscode.window.showWarningMessage("请先信任工作区，再加载第三方主题 CSS。"); return; }
    const result = await vscode.window.showOpenDialog({ canSelectMany: false, filters: { "Marp CSS": ["css"] }, title: "选择 Marp 主题（取消不改变当前主题）" });
    if (!result?.[0] || this.disposed) return;
    try {
      const css = loadTheme(result[0].fsPath);
      this.themeCss = css;
      this.themeName = path.basename(result[0].fsPath);
      await this.update();
    } catch (error) { void vscode.window.showErrorMessage(String(error)); }
  }

  async export() {
    try {
    // Refresh from the editor, including changes not yet handled by the debounce.
    await this.update();
    if (!this.deck) { void vscode.window.showWarningMessage("HTML 导出目前用于 Slides。请设置 marp: true 或 profile: beamer。"); return; }
    const html = exportHtml(this.deck);
    if (this.deck.warnings.length) {
      const choice = await vscode.window.showWarningMessage(`有 ${this.deck.warnings.length} 条预览提示（可能包含缺图或未支持的标记），仍然导出？`, { modal: true }, "仍然导出");
      if (choice !== "仍然导出") return;
    }
    const target = await vscode.window.showSaveDialog({ defaultUri: vscode.Uri.file(this.document.fileName.replace(/\.(md|markdown)$/i, "") + ".html"), filters: { HTML: ["html"] } });
    if (!target) return;
    if (target.toString() === this.document.uri.toString()) { void vscode.window.showErrorMessage("不能覆盖 Markdown 源文件。"); return; }
    await vscode.workspace.fs.writeFile(target, Buffer.from(html));
    void vscode.window.showInformationMessage("已导出 HTML。用浏览器打开后可以打印为 PDF；请检查页面尺寸和分页。", "打开 HTML").then(choice => {
      if (choice === "打开 HTML") void vscode.env.openExternal(target);
    });
    } catch (error) {
      void vscode.window.showErrorMessage(`导出失败：${error instanceof Error ? error.message : String(error)}`);
    }
  }

  private html() {
    const webview = this.panel.webview;
    const script = webview.asWebviewUri(vscode.Uri.joinPath(this.extensionUri, "dist", "webview.js"));
    const style = webview.asWebviewUri(vscode.Uri.joinPath(this.extensionUri, "dist", "webview.css"));
    const token = randomBytes(24).toString("hex");
    return `<!doctype html><html lang="zh-CN" data-host="vscode"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src ${webview.cspSource} data:; font-src ${webview.cspSource} data:; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${token}' ${webview.cspSource}; connect-src 'none'; object-src 'none'; frame-src 'none'; base-uri 'none'; form-action 'none'"><link rel="stylesheet" href="${style}"><title>HypoDoc Preview</title></head><body><main id="root"></main><script type="module" nonce="${token}" src="${script}"></script></body></html>`;
  }

  dispose() {
    if (this.disposed) return;
    this.disposed = true;
    clearTimeout(this.timer);
    while (this.disposables.length) this.disposables.pop()?.dispose();
  }
}

let preview: PreviewController | null = null;
async function openPreview(context: vscode.ExtensionContext, beside = true, resource?: vscode.Uri) {
  let editor = vscode.window.activeTextEditor;
  if (resource && editor?.document.uri.toString() !== resource.toString()) {
    try {
      const document = await vscode.workspace.openTextDocument(resource);
      if (document.languageId !== "markdown") { void vscode.window.showWarningMessage("请先打开 Markdown 文件。"); return; }
      editor = await vscode.window.showTextDocument(document, { preview: true });
    } catch (error) { void vscode.window.showErrorMessage(`无法打开预览文档：${error instanceof Error ? error.message : String(error)}`); return; }
  }
  if (!editor || editor.document.languageId !== "markdown") { void vscode.window.showWarningMessage("请先打开 Markdown 文件。"); return; }
  preview?.panel.dispose();
  preview = new PreviewController(context.extensionUri, editor.document, beside ? vscode.ViewColumn.Beside : editor.viewColumn ?? vscode.ViewColumn.Active, editor.viewColumn ?? vscode.ViewColumn.Active);
}

export function activate(context: vscode.ExtensionContext) {
  runtimeVersion = context.extension.packageJSON.version;
  log = vscode.window.createOutputChannel("HypoDoc", { log: true });
  context.subscriptions.push(log);
  log.info("Activated", runtimeVersion, context.extensionUri.toString());
  context.subscriptions.push(
    vscode.commands.registerCommand("hypodoc.openDocument", async () => {
      const selected = await vscode.window.showOpenDialog({
        canSelectMany: false,
        filters: { Markdown: ["md", "markdown"] },
        title: "打开 Markdown 文件",
      });
      if (selected?.[0]) await openPreview(context, true, selected[0]);
    }),
    vscode.commands.registerCommand("hypodoc.newDocument", async () => {
      const document = await vscode.workspace.openTextDocument({ language: "markdown", content: "# 未命名文档\n\n" });
      await vscode.window.showTextDocument(document);
      await openPreview(context);
    }),
    vscode.commands.registerCommand("hypodoc.openPreview", (resource?: vscode.Uri) => openPreview(context, false, resource)),
    vscode.commands.registerCommand("hypodoc.openPreviewToSide", (resource?: vscode.Uri) => openPreview(context, true, resource)),
    vscode.commands.registerCommand("hypodoc.selectMarpTheme", async () => { if (!preview) await openPreview(context); return preview?.selectTheme(); }),
    vscode.commands.registerCommand("hypodoc.exportHtml", async () => { if (!preview) await openPreview(context); return preview?.export(); }),
    vscode.commands.registerCommand("hypodoc.newSlides", async () => {
      const document = await vscode.workspace.openTextDocument({ language: "markdown", content: '---\nmarp: true\nsize: 16:9\npaginate: true\n---\n\n# 我的报告\n\n作者 · 单位\n\n---\n\n## 实验结果\n\n| 方法 | 准确率 |\n| --- | ---: |\n| 基线 | 85% |\n| 我们的方法 | 92% |\n\n::: {.note title="结论"}\n这里写最重要的结论。\n:::\n' });
      await vscode.window.showTextDocument(document);
      await openPreview(context);
    }),
  );
  registerPreviewEntry(context);
}
export function deactivate() { preview?.panel.dispose(); preview = null; }
