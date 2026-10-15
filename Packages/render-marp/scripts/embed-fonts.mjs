// Mechanical, reproducible font snapshot for a bundled/offline VS Code renderer.
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
const require=createRequire(import.meta.url);
const coreRequire=createRequire(require.resolve('@marp-team/marp-core'));
const root=dirname(coreRequire.resolve('katex/package.json'));
const css=readdirSync(join(root,'dist/fonts')).filter(f=>f.endsWith('.woff2')).sort().map(file=>{
  const name=file.slice(0,-6), family=name.replace(/-(Regular|BoldItalic|Bold|Italic)$/,''), bold=/Bold/.test(name), italic=/Italic/.test(name);
  return `@font-face{font-family:${family};font-style:${italic?'italic':'normal'};font-weight:${bold?'700':'400'};src:url(data:font/woff2;base64,${readFileSync(join(root,'dist/fonts',file)).toString('base64')}) format('woff2')}`;
}).join('\n');
writeFileSync(new URL('../src/katex-fonts.json',import.meta.url),JSON.stringify(css)+'\n');
writeFileSync(new URL('../KATEX-LICENSE.txt',import.meta.url),readFileSync(join(root,'LICENSE')));
console.log('Embedded KaTeX fonts from',JSON.parse(readFileSync(join(root,'package.json'))).version);
