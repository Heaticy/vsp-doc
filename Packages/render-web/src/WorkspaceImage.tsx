import { useState, type ComponentPropsWithoutRef } from "react";
import { isSafeWorkspaceResource } from "@hypodoc/render-model";

export function WorkspaceImage({ src, alt, resolveResource, ...props }: ComponentPropsWithoutRef<"img"> & {
  resolveResource?: (source: string) => string | null;
}) {
  const safe = typeof src === "string" && isSafeWorkspaceResource(src);
  const resolved = safe ? resolveResource ? resolveResource(src) : src : null;
  const [failedSource, setFailedSource] = useState<string | null>(null);
  if (!resolved || failedSource === resolved) return <span className="hd-resource-blocked" title="图片未能加载，请检查文件路径">{alt || "图片不可用"}</span>;
  return <img {...props} src={resolved} alt={alt ?? ""} loading="lazy" onError={() => setFailedSource(resolved)} />;
}

export function figureWidth(value: unknown): string {
  if (typeof value !== "string") return "80%";
  const numeric = Number(value);
  if (Number.isFinite(numeric) && numeric > 0 && numeric <= 1) return `${numeric * 100}%`;
  if (/^(?:\d+(?:\.\d+)?|\.\d+)%$/.test(value) && parseFloat(value) > 0) return `${Math.min(100, parseFloat(value))}%`;
  if (/^(?:\d+(?:\.\d+)?|\.\d+)(?:px|pt|cm|mm|in|em|rem)$/.test(value) && parseFloat(value) > 0) return value;
  return "80%";
}
