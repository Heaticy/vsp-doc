# Third-Party License Report

HypoDoc first-party code is licensed under [MIT](../LICENSE). No Node.js or JavaScript package manager is required to build or run HypoDoc.

## Python runtime dependencies

- `PyYAML` (`>=6.0,<7.0`): MIT
- `typer` (`>=0.12,<1.0`): MIT (and its transitive dependencies `click`: BSD-3-Clause, `typing-extensions`: PSF-2.0)

## Vendored browser runtimes

- **Reveal.js 5.2.1** (MIT): Core runtime (`reveal.js`, `reveal.esm.js`, `reveal.css`, `reset.css`) vendored in `src/hypodoc/resources/web/reveal/`; upstream license is included as `src/hypodoc/resources/web/reveal/LICENSE`. Builds use these local files offline with no CDN requests.
- **KaTeX 0.16.47** (MIT): Slim offline bundle (`katex.min.js`, `katex.min.css`, `contrib/auto-render.min.js`, and WOFF2 fonts `fonts/*.woff2`) vendored in `src/hypodoc/resources/web/katex/`; upstream license is included as `src/hypodoc/resources/web/katex/LICENSE`.

## Theme & visual assets

Third-party Beamer themes, photography, background artwork, and institutional marks retain their own terms; see:

- `src/hypodoc/resources/slides/NOTICE.md`
- `src/hypodoc/resources/documents/NOTICE.md`
