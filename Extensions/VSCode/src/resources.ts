import { readFileSync, realpathSync } from "node:fs";
import path from "node:path";
import { isSafeWorkspaceResource } from "@hypodoc/render-model";

const mime: Record<string, string> = { ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml", ".otf": "font/otf", ".ttf": "font/ttf", ".woff": "font/woff", ".woff2": "font/woff2" };

export function embedFile(root: string, relative: string, fonts = false): string | null {
  if (!isSafeWorkspaceResource(relative)) return null;
  try {
    const base = realpathSync(root);
    const target = realpathSync(path.resolve(base, relative.replaceAll("\\", "/")));
    if (!target.startsWith(base + path.sep)) return null; // Includes symlink escapes.
    const type = mime[path.extname(target).toLowerCase()];
    if (!type || (!fonts && !type.startsWith("image/"))) return null;
    const data = readFileSync(target);
    if (data.byteLength > 10 * 1024 * 1024) return null;
    return `data:${type};base64,${data.toString("base64")}`;
  } catch { return null; }
}

/** A theme is explicitly selected by the user, never loaded from document metadata. */
export function loadTheme(filename: string): string {
  let css = readFileSync(filename, "utf8");
  if (Buffer.byteLength(css) > 5 * 1024 * 1024) throw new Error("主题 CSS 超过 5 MB。");
  if (!/\/\*\s*@theme\s+[^*]+\*\//.test(css)) throw new Error("CSS 缺少 Marp @theme 声明。");
  if (/@import\b/i.test(css)) throw new Error("请先编译主题；暂不加载 CSS @import。");
  const dir = path.dirname(filename);
  const candidate = path.resolve(dir, "../..");
  let vspRoot: string | null = null;
  try {
    if (JSON.parse(readFileSync(path.join(candidate, "package.json"), "utf8")).name === "vsp-marp") vspRoot = candidate;
  } catch { /* A normal standalone CSS theme. */ }
  css = css.replace(/url\(\s*(['"]?)(.*?)\1\s*\)/gi, (_whole, _quote, raw: string) => {
    if (/^data:(?:image\/(?:png|jpeg|gif|webp|svg\+xml)|font\/[\w-]+);base64,[\w+/=]+$/i.test(raw)) return `url("${raw}")`;
    if (raw.startsWith("#")) return `url("${raw}")`;
    const prefix = "https://heaticy-1310163554.cos.ap-shanghai.myqcloud.com/vsp-marp/assets/";
    const data = vspRoot && raw.startsWith(prefix)
      ? embedFile(path.join(vspRoot, "shared-assets"), raw.slice(prefix.length), true)
      : embedFile(dir, raw, true);
    if (!data) throw new Error(`主题资源无法离线读取：${raw.slice(0,160)}。请选择包含配套素材的主题。`);
    return `url("${data}")`;
  });
  return css;
}
