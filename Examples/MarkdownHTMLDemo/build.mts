import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { createHash } from "node:crypto";
import { renderSlides, exportHtml } from "../../Packages/render-marp/src/index";
import { embedFile, loadTheme } from "../../Extensions/VSCode/src/resources";

const here = dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2);
const ai = args.includes("--ai");
const stem = ai ? "AI" : "Demo";
const value = (flag: string) => { const i=args.indexOf(flag); if(i<0)return undefined; if(!args[i+1]||args[i+1]!.startsWith('--'))throw new Error(`Missing ${flag} value`);return args[i+1]; };
const out = resolve(value("--output") ?? join(here, ai ? "../../build/experiments/ai-slide-output" : "../../build/experiments/markdown-html-v2"));
const vspRoot = value("--vsp-root");
const snapshot = value("--theme-css");
const source = readFileSync(join(here,ai ? "AI-Demo.md" : "Demo.md"),"utf8");
mkdirSync(join(out,"assets"),{recursive:true});
copyFileSync(join(here,"assets/chart.svg"),join(out,"assets/chart.svg"));
if(ai) copyFileSync(join(here,"assets/chart.png"),join(out,"assets/chart.png"));
const themes:Record<string,string> = {};
if(vspRoot || snapshot) {
  themes.school = snapshot ? readFileSync(resolve(snapshot),"utf8") : loadTheme(resolve(vspRoot!,"dist/themes/tutorial-red-shtu.css"));
  if(Buffer.byteLength(themes.school)>16*1024*1024)throw new Error("Theme snapshot exceeds 16 MB");
  mkdirSync(join(out,"themes"),{recursive:true});
  writeFileSync(join(out,"themes/school.css"),themes.school);
}
writeFileSync(join(out,"hypodoc.json"), JSON.stringify({ defaultTheme:"simple", themes: themes.school ? { school:"themes/school.css" } : {} },null,2));
const manifest:Record<string,unknown> = { defaultTheme:"simple", bodySha256:createHash('sha256').update(source.replace(/^---\n[\s\S]*?\n---\n/,"")).digest('hex'), variants:{} };
for(const name of ["default", ...(themes.school ? ["school"] : [])]) {
  const md = name === "school" ? (ai ? source.replace("theme: simple", "theme: school") : source.replace("marp: true\n","marp: true\ntheme: school\n")) : source;
  const deck = renderSlides(md,{ themes, defaultTheme:"simple", resolveImage: path=>embedFile(out,path) });
  writeFileSync(join(out,`${stem}-${name}.md`),md);
  writeFileSync(join(out,`${stem}-${name}.html`),exportHtml(deck));
  writeFileSync(join(out,`${stem}-${name}.json`),JSON.stringify(deck));
  (manifest.variants as Record<string,unknown>)[name] = {theme:deck.theme,pages:deck.html.length,warnings:deck.warnings,htmlSha256:createHash('sha256').update(exportHtml(deck)).digest('hex')};
  console.log(name, deck.theme,deck.html.length,"pages",deck.warnings);
}
writeFileSync(join(out,"manifest.json"),JSON.stringify(manifest,null,2));
console.log(out);
