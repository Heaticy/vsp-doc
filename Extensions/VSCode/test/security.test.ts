import { readFileSync, mkdtempSync, writeFileSync, symlinkSync, rmSync } from "node:fs";
import { resolve, posix, join } from "node:path";
import { tmpdir } from "node:os";
import { createRequire } from "node:module";
import vm from "node:vm";
import { transformSync } from "esbuild";
import { describe, expect, it, vi } from "vitest";
import * as parser from "@hypodoc/parser-core";
import * as marp from "@hypodoc/render-marp";
import * as resources from "../src/resources";

function preview(initial: string, autoReady = true, active = true) {
  let source = initial;
  let receive: (m: unknown) => void;
  let changed: (m: unknown) => void;
  let closed: () => void;
  let activeChanged: (editor: any) => void;
  let saved: (document: any) => void;
  const commands = new Map<string, (...args: any[]) => unknown>();
  const uri = (value: string) => ({ toString: () => value, scheme: "file", fsPath: value });
  const document = { languageId: "markdown", fileName: "/docs/input.md", uri: uri("/docs/input.md"), getText: () => source, lineCount: 30 };
  const webview = {
    html: "", cspSource: "webview:", postMessage: vi.fn().mockResolvedValue(true),
    asWebviewUri: (u: any) => uri(`webview:${u.toString()}`),
    onDidReceiveMessage: (fn: typeof receive) => { receive = fn; return { dispose: vi.fn() }; },
  };
  const panel = { webview, onDidDispose: (fn: () => void) => { closed = fn; return { dispose: vi.fn() }; }, dispose: () => closed?.() };
  const disposable = () => ({ dispose: vi.fn() });
  const status: any = { show: vi.fn(), hide: vi.fn(), dispose: vi.fn() };
  const log = { info: vi.fn(), warn: vi.fn(), dispose: vi.fn() };
  class TabInputWebview { constructor(public viewType: string) {} }
  const obsoleteTab = { input: new TabInputWebview("mainThreadWebview-hypomarkdown.preview") };
  const sourceTab = { input: { uri: document.uri } };
  const currentTab = { input: new TabInputWebview("hypodoc.preview") };
  class Position { constructor(public line: number, public character: number) {} }
  class Range { constructor(public start: any, public end: any) {} }
  const vscode = {
    Uri: { joinPath: (base: any, ...parts: string[]) => uri(posix.join(base.toString(), ...parts)), file: uri, parse: uri },
    env: { openExternal: vi.fn().mockResolvedValue(true) },
    ViewColumn: { One: 1, Beside: 2, Active: 1 },
    StatusBarAlignment: { Right: 2 },
    Position, Range, Selection: Range,
    TextEditorRevealType: { InCenterIfOutsideViewport: 1 },
    TabInputWebview,
    commands: { registerCommand: (name: string, fn: (...args: any[]) => unknown) => { commands.set(name, fn); return disposable(); } },
    window: {
      activeTextEditor: active ? { document, viewColumn: 1 } : undefined,
      createWebviewPanel: vi.fn().mockReturnValue(panel),
      showWarningMessage: vi.fn().mockResolvedValue(undefined), showErrorMessage: vi.fn(),
      showOpenDialog: vi.fn().mockResolvedValue(undefined), showSaveDialog: vi.fn().mockResolvedValue(undefined),
      showInformationMessage: vi.fn().mockResolvedValue(undefined),
      showTextDocument: vi.fn(),
      createStatusBarItem: vi.fn().mockReturnValue(status),
      createOutputChannel: vi.fn().mockReturnValue(log),
      onDidChangeActiveTextEditor: (fn: typeof activeChanged) => { activeChanged = fn; return disposable(); },
      tabGroups: { all: [{ tabs: [obsoleteTab, sourceTab, currentTab] }], close: vi.fn().mockResolvedValue(true) },
    },
    workspace: { isTrusted: false, openTextDocument: vi.fn(), fs: { writeFile: vi.fn().mockResolvedValue(undefined) }, onDidChangeTextDocument: (fn: typeof changed) => { changed = fn; return disposable(); }, onDidSaveTextDocument: (fn: typeof saved) => { saved = fn; return disposable(); } },
  };
  const require = createRequire(import.meta.url);
  const load = (filename: string): any => {
    const module = { exports: {} as any };
    const { code } = transformSync(readFileSync(resolve(import.meta.dirname, "../src", filename), "utf8"), { loader: "ts", format: "cjs", target: "es2022" });
    vm.runInNewContext(code, { module, exports: module.exports, Buffer, setTimeout, clearTimeout,
      require: (name: string) => name === "./preview-entry" ? load("preview-entry.ts") :
        ({ vscode, "@hypodoc/parser-core": parser, "@hypodoc/render-marp": marp, "./resources": resources } as Record<string, unknown>)[name] ?? require(name),
    });
    return module.exports;
  };
  load("extension.ts").activate({ extensionUri: uri("/extension"), extension: { packageJSON: { version: "test-build" } }, subscriptions: [] });
  commands.get("hypodoc.openPreview")!();
  if (autoReady) receive!({ type: "ready" });
  return { vscode, webview, commands, status, log, saved: (document: any) => saved(document), changed: (document: any) => changed({ document }), active: (editor: any) => { vscode.window.activeTextEditor = editor; activeChanged(editor); }, receive: (m: unknown) => receive(m), close: () => panel.dispose(), edit: (value: string) => { source = value; changed({ document }); } };
}

describe("VS Code preview behavior", () => {
  it("keeps live preview attached when an untitled document is saved to a file", async () => {
    vi.useFakeTimers();
    const p = preview("# Draft");
    (p.vscode.window.activeTextEditor!.document as any).isUntitled = true;
    let text = "# Draft";
    const uri = { toString: () => "/docs/saved.md", scheme: "file", fsPath: "/docs/saved.md" };
    const document = { uri, fileName: uri.fsPath, languageId: "markdown", getText: () => text, lineCount: 1 };
    p.active({ document, viewColumn: 2 });
    p.saved(document);
    text = "# Updated after save";
    p.changed(document);
    await vi.advanceTimersByTimeAsync(200);
    expect(p.webview.postMessage).toHaveBeenLastCalledWith(expect.objectContaining({ source: text }));
    p.close(); vi.useRealTimers();
  });
  it("opens clicked web links through the host but rejects command and file URLs", () => {
    const p = preview("# Links");
    p.receive({ type: "link", href: "https://example.test/docs" });
    p.receive({ type: "link", href: "command:evil" });
    p.receive({ type: "link", href: "file:///private/secret" });
    expect(p.vscode.env.openExternal).toHaveBeenCalledOnce();
    expect(p.vscode.env.openExternal.mock.calls[0][0].toString()).toBe("https://example.test/docs");
    p.close();
  });
  it("records the loaded runtime version and Webview readiness", () => {
    const p = preview("# Version");
    expect(p.log.info).toHaveBeenCalledWith("Activated", "test-build", "/extension");
    expect(p.log.info).toHaveBeenCalledWith("Webview ready", "test-build", "/docs/input.md");
    p.close();
  });
  it("reveals source in its original editor group instead of always moving to group one", async () => {
    const p = preview("# Group");
    p.vscode.window.activeTextEditor!.viewColumn = 3;
    const editor = { revealRange: vi.fn(), selection: undefined };
    p.vscode.window.showTextDocument.mockResolvedValue(editor);
    await p.commands.get("hypodoc.openPreviewToSide")!();
    p.receive({ type: "navigate", line: 7 });
    await vi.waitFor(() => expect(editor.revealRange).toHaveBeenCalled());
    expect(p.vscode.window.showTextDocument).toHaveBeenCalledWith(p.vscode.window.activeTextEditor!.document, 3, true);
    p.close();
  });
  it("opens the selected Markdown file with no active editor", async () => {
    const p = preview("", false, false);
    const uri = { toString: () => "/home/heyx/selected.md", scheme: "file", fsPath: "/home/heyx/selected.md" };
    const document = { uri, fileName: uri.fsPath, languageId: "markdown", getText: () => "# From sidebar", lineCount: 1 };
    p.vscode.window.showOpenDialog.mockResolvedValue([uri] as any);
    p.vscode.workspace.openTextDocument.mockResolvedValue(document);
    p.vscode.window.showTextDocument.mockResolvedValue({ document, viewColumn: 1 });
    await p.commands.get("hypodoc.openDocument")!();
    p.receive({ type: "ready" });
    expect(p.webview.postMessage).toHaveBeenLastCalledWith(expect.objectContaining({ source: "# From sidebar" }));
    p.close();
  });
  it("exposes a clickable labelled preview entry for the current Markdown file", async () => {
    const p = preview("# From status button");
    expect(p.status.show).toHaveBeenCalled();
    expect(p.status.text).toContain("HypoDoc 预览");
    await p.commands.get(p.status.command.command)!(...p.status.command.arguments);
    p.receive({ type: "ready" });
    expect(p.webview.postMessage).toHaveBeenLastCalledWith(expect.objectContaining({ source: "# From status button" }));
    p.active({ document: { languageId: "typescript" } });
    expect(p.status.hide).toHaveBeenCalled();
    p.close();
  });
  it("closes only the obsolete generated preview tab, keeping source and current previews", () => {
    const p = preview("# Current source");
    const { tabGroups } = p.vscode.window;
    expect(tabGroups.close).toHaveBeenCalledWith([tabGroups.all[0].tabs[0]], true);
    p.close();
  });
  it.each([true, false])("previews the clicked Markdown resource when active editor exists: %s", async active => {
    const p = preview("# Previously active");
    const uri = { toString: () => "/remote/from-explorer.md", scheme: "file", fsPath: "/remote/from-explorer.md" };
    const document = { uri, fileName: uri.fsPath, languageId: "markdown", getText: () => "# Selected from Explorer", lineCount: 1 };
    p.vscode.workspace.openTextDocument.mockResolvedValue(document);
    p.vscode.window.showTextDocument.mockResolvedValue({ document, viewColumn: 1 });
    if (!active) p.vscode.window.activeTextEditor = undefined as any;
    await p.commands.get("hypodoc.openPreviewToSide")!(uri);
    p.receive({ type: "ready" });
    expect(p.vscode.workspace.openTextDocument).toHaveBeenCalledWith(uri);
    expect(p.webview.postMessage).toHaveBeenLastCalledWith(expect.objectContaining({ source: "# Selected from Explorer" }));
    p.close();
  });
  it("waits for webview readiness and creates a restricted CSP", () => {
    const p = preview("# Current document", false);
    expect(p.webview.postMessage).not.toHaveBeenCalled();
    p.receive({ type: "ready" });
    expect(p.webview.postMessage).toHaveBeenCalledWith(expect.objectContaining({ source: "# Current document" }));
    expect(p.webview.html).toContain("connect-src 'none'");
    expect(p.webview.html).toContain("frame-src 'none'");
    const options = p.vscode.window.createWebviewPanel.mock.calls[0][3];
    expect(options.localResourceRoots.map((u: any) => u.toString())).toEqual(["/extension/dist", "/docs"]);
    p.close();
  });
  it("sends Marp HTML for Slides, not the legacy renderer", () => {
    const p = preview("---\nmarp: true\n---\n# One\n---\n# Two");
    expect(p.webview.postMessage.mock.calls[0][0].type).toBe("slides");
    expect(p.webview.postMessage.mock.calls[0][0].deck.html).toHaveLength(2);
    p.close();
  });
  it("debounces edits and does not send after disposal", async () => {
    vi.useFakeTimers();
    const p = preview("# Old"); p.edit("# New");
    await vi.advanceTimersByTimeAsync(200);
    expect(p.webview.postMessage).toHaveBeenLastCalledWith(expect.objectContaining({ source: "# New" }));
    p.edit("# Never"); p.close(); await vi.advanceTimersByTimeAsync(200);
    expect(p.webview.postMessage).toHaveBeenCalledTimes(2);
    vi.useRealTimers();
  });
  it("reports malformed YAML without retaining a successful old preview", () => {
    const p = preview("---\nmarp: [\n---\n# Test");
    expect(p.webview.postMessage.mock.calls[0][0]).toMatchObject({ type: "document", source: "---\nmarp: [\n---\n# Test" });
    expect(p.webview.postMessage.mock.calls[0][0].notice).toBeTruthy();
    p.close();
  });
  it("keeps the source readable when Slides metadata or layout cannot be projected", () => {
    const source = "---\nprofile: beamer\n---\n## Missing part\nStill visible.\n";
    const p = preview(source);
    expect(p.webview.postMessage.mock.calls[0][0]).toMatchObject({ type: "document", source });
    expect(p.webview.postMessage.mock.calls[0][0].notice).toBeTruthy();
    p.close();
  });
  it("requires workspace trust before loading third-party CSS", async () => {
    const p = preview("# Test"); await p.commands.get("hypodoc.selectMarpTheme")!();
    expect(p.vscode.window.showWarningMessage).toHaveBeenCalled();
    expect(p.vscode.window.showOpenDialog).not.toHaveBeenCalled(); p.close();
  });
  it("exports current text after explicit save selection, even before ready", async () => {
    const p = preview("---\nmarp: true\n---\n# Latest", false);
    p.vscode.window.showSaveDialog.mockResolvedValue({ toString: () => "/docs/output.html" } as any);
    await p.commands.get("hypodoc.exportHtml")!();
    const call = p.vscode.workspace.fs.writeFile.mock.calls[0];
    expect(call?.[1].toString()).toContain("Latest"); p.close();
  });
});

describe("offline resource boundary", () => {
  it("embeds local images but rejects traversal, schemes and symlink escapes", () => {
    const root = mkdtempSync(join(tmpdir(), "hypodoc-resources-"));
    const other = mkdtempSync(join(tmpdir(), "hypodoc-private-"));
    try {
      writeFileSync(join(root, "safe.png"), "image"); writeFileSync(join(other, "secret.png"), "secret");
      expect(resources.embedFile(root, "safe.png")).toMatch(/^data:image\/png;base64,/);
      expect(resources.embedFile(root, "./safe.png")).toMatch(/^data:image\/png;base64,/);
      expect(resources.embedFile(root, "../secret.png")).toBeNull();
      expect(resources.embedFile(root, "https://example.test/a.png")).toBeNull();
      if (process.platform !== "win32") { symlinkSync(join(other, "secret.png"), join(root, "link.png")); expect(resources.embedFile(root, "link.png")).toBeNull(); }
    } finally { rmSync(root, { recursive: true }); rmSync(other, { recursive: true }); }
  });
  it("rejects remote theme dependencies instead of fetching them", () => {
    const root = mkdtempSync(join(tmpdir(), "hypodoc-theme-"));
    try {
      const filename = join(root, "theme.css");
      writeFileSync(filename, '/* @theme test */ section{background:url(https://example.test/a.png)}');
      expect(() => resources.loadTheme(filename)).toThrow(/离线/);
    } finally { rmSync(root, { recursive: true }); }
  });
});
