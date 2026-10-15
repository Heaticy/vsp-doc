import type { Diagnostic } from "@hypodoc/parser-core";

export function PreviewDiagnostics({ diagnostics, onNavigateSource }: {
  diagnostics: Diagnostic[];
  onNavigateSource?: (line: number) => void;
}) {
  if (!diagnostics.length) return null;
  return <details className="hd-preview-notice">
    <summary>{diagnostics.length} 条预览提示 · 正文继续显示</summary>
    <ul>{diagnostics.slice(0, 20).map((item, index) => <li key={`${item.code}-${index}`}>
      <button type="button" onClick={() => onNavigateSource?.(item.range.start.line)}>行 {item.range.start.line}</button>
      <span>{item.message}</span>
    </li>)}</ul>
    {diagnostics.length > 20 ? <p>另有 {diagnostics.length - 20} 条提示。</p> : null}
  </details>;
}
