/** Offline handout export through the real parser/model/Web renderer. */
import { readFileSync, realpathSync, mkdirSync, writeFileSync, renameSync, rmSync } from "node:fs";
import { dirname, extname, relative, resolve, sep } from "node:path";
import { randomUUID } from "node:crypto";
import { pathToFileURL } from "node:url";
import { renderToStaticMarkup } from "react-dom/server";
import { build } from "esbuild";
import { parseHypoDoc } from "@hypodoc/parser-core";
import { createRenderDocument, isSafeWorkspaceResource } from "@hypodoc/render-model";
import { HypoDocRenderer } from "../src";

export async function exportHandout(input: string, output: string): Promise<void> {
  const source = realpathSync(input), target = resolve(output);
  if (source === target || (extname(target).toLowerCase() !== ".html")) throw new Error("Output must be a separate .html file.");
  const parsed = parseHypoDoc(readFileSync(source, "utf8"));
  const document = createRenderDocument(parsed);
  if (!document.valid) throw new Error(document.diagnostics.map(d => `Line ${d.range.start.line}: ${d.message}`).join("\n"));
  if (document.metadata.layout !== "handout") throw new Error("This exporter requires layout: handout.");
  const root = realpathSync(dirname(source));
  const resolveResource = (name: string) => {
    if (!isSafeWorkspaceResource(name)) throw new Error(`Unsafe resource: ${name}`);
    const path = realpathSync(resolve(root, name));
    const rel = relative(root, path);
    if (rel === ".." || rel.startsWith(".." + sep) || rel.startsWith(sep)) throw new Error(`Resource escapes document directory: ${name}`);
    const mime = ({ ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp" } as Record<string, string>)[extname(path).toLowerCase()];
    if (!mime) throw new Error(`Use a PNG, JPEG or WebP image: ${name}`);
    return `data:${mime};base64,${readFileSync(path).toString("base64")}`;
  };
  const markup = renderToStaticMarkup(<HypoDocRenderer document={document} resolveResource={resolveResource} />);
  const bundled = await build({
    entryPoints: [resolve(import.meta.dirname, "../src/styles.css")], bundle: true, write: false,
    loader: { ".png": "dataurl", ".woff": "dataurl", ".woff2": "dataurl", ".ttf": "dataurl" },
    logLevel: "silent",
  });
  const css = bundled.outputFiles?.[0]?.text;
  if (!css) throw new Error("Stylesheet build produced no output.");
  const title = document.title.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
  const html = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; font-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>${title}</title><style>${css}</style></head><body>${markup}</body></html>`;
  mkdirSync(dirname(target), { recursive: true });
  const temporary = target + "." + randomUUID() + ".tmp";
  try { writeFileSync(temporary, html, { flag: "wx" }); renameSync(temporary, target); }
  finally { rmSync(temporary, { force: true }); }
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [input, output] = process.argv.slice(2);
  if (!input || !output) { console.error("Usage: export:handout INPUT.md OUTPUT.html"); process.exitCode = 2; }
  else exportHandout(input, output).then(() => console.log(`Created ${resolve(output)}`)).catch(error => {
    console.error(String(error)); process.exitCode = 1;
  });
}
