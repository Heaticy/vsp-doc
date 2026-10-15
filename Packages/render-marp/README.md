# HypoDoc Marp adapter

Node-side adapter around `@marp-team/marp-core`, used by the VS Code extension.
It does not implement a second slide layout engine. Plain Markdown, slide
boundaries, GFM tables, code, math and selected theme CSS are rendered by Marp.
HypoDoc figure/callout blocks are converted by a markdown-it plugin.

`renderSlides(source, {themeCss, resolveImage})` returns page HTML, scoped CSS,
source lines and warnings. `exportHtml(deck)` makes script-free offline HTML.
Image resolution and explicitly authorized theme loading belong to the host.

Named project themes use `themes: { school: css }` and `defaultTheme: "simple"`.
Markdown `theme` overrides the project default. Missing theme selects the builtin
simple/default style; unknown names fail instead of silently changing appearance.
Content heading numbers default on (`number_headings: false` disables them).
Caption numbering is opt-in with `number_figures: true`.
See `Examples/MarkdownHTMLDemo` for source, reproducible theme snapshots and
browser-level assertions, independent of the extension UI.

The AI hierarchy uses the existing SlideDeck projection, with cover/dividers,
continuations, student answer removal and numbered references to supported
figures/tables/questions. Handwritten input does not need those structures.
Advanced table-config column layouts, arbitrary HTML layouts and arbitrary TeX
macros are not all mapped. Unknown attributes warn; invalid references fail.
See `Docs/vscode.md` and `Skills/LaTeX/references/slides.md` for the user contract.

`src/katex-fonts.json` is a generated snapshot of KaTeX 0.17.0 woff2 fonts.
Regenerate after dependency updates with `node scripts/embed-fonts.mjs` from
this package directory. `KATEX-LICENSE.txt` retains upstream licensing. No
VSP-Marp CSS, school assets or commercial fonts are distributed by this package.
