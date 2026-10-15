import * as vscode from "vscode";

/** A labelled, clickable entry remains available when editor actions overflow. */
export function registerPreviewEntry(context: vscode.ExtensionContext) {
  const item = vscode.window.createStatusBarItem("hypodoc.preview", vscode.StatusBarAlignment.Right, 200);
  item.name = "HypoDoc 预览";
  item.text = "$(open-preview) HypoDoc 预览";
  item.tooltip = "打开当前 Markdown / Slides 的 HypoDoc 预览";
  item.accessibilityInformation = { label: "HypoDoc 预览", role: "button" };
  const update = (editor = vscode.window.activeTextEditor) => {
    if (editor?.document.languageId !== "markdown") { item.hide(); return; }
    item.command = {
      command: "hypodoc.openPreviewToSide",
      title: "HypoDoc 预览",
      arguments: [editor.document.uri],
    };
    item.show();
  };
  context.subscriptions.push(item, vscode.window.onDidChangeActiveTextEditor(update));
  update();
  // Generated previews contain no editable source. Close obsolete preview tabs
  // left behind by the replaced extension, preserving all source editors.
  const obsolete = vscode.window.tabGroups.all.flatMap(group => group.tabs).filter(tab =>
    tab.input instanceof vscode.TabInputWebview &&
    ["hypomarkdown.preview", "mainThreadWebview-hypomarkdown.preview"].includes(tab.input.viewType),
  );
  if (obsolete.length) void vscode.window.tabGroups.close(obsolete, true).then(undefined, () => undefined);
}
