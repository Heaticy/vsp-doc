# Slides And Beamer

Use `profile: beamer`; `document_type: beamer`, `slides`, and `presentation` are legacy read aliases, not canonical output.

The existing AI hierarchy below remains authoritative. Do not rewrite it to a Marp H2-per-page structure to obtain HTML output. The Marp adapter projects this hierarchy into a cover, optional dividers and content/continuation pages. A handwritten `marp: true` document is a separate convenience input; AI polishing must not silently switch its structural interpretation.

## Structure

- H1 (`#`) is a section and may create a section divider.
- H2 (`##`) is a subsection and may create a subsection divider.
- H3 (`###`) is a frame title.
- For one or two standalone pages, use `hypodoc init short.md --template slides-short`. Set `title_page: false`, `section_dividers: false`, and `subsection_dividers: false`, and start directly with H3; H1/H2 are optional. Keep `title` for metadata/footers. The title-page switch applies to both PDF and HTML; omitted means the existing cover behavior. Delete the second H3 and its content for one page.
- A thematic break (`---`) starts a new frame and may inherit the preceding H3 title.
- `strict_structure: true` rejects H2 without H1 and content without a frame title.

Use this canonical frontmatter:

```yaml
---
title: Function Matrix
profile: beamer
theme: school
school_cover: standard
aspectratio: "169"
footline: full
section_dividers: false
subsection_dividers: false
frame_title_inheritance_limit: 3
continued_title_style: subtle
strict_structure: true
---
```

`palette` is `red`, `blue`, `yellow`, `gray`, or `mono`. `aspectratio` is `43`, `54`, `149`, `1610`, `169`, or `32`. `footline` is `full`, `page`, or `none`. `continued_title_style` is `subtle`, `suffix`, or `none`.

Keep `frame_title_inheritance_limit` small. Continuations work for one short overflow frame; a new idea needs a new H3 title. Density/overfull lint is heuristic, so inspect every exported page.

The existing `continued 2/3` marker means continuation 2 with an inheritance limit of 3, not a measured total of three pages. Use `continued_title_style: none` when this notation would confuse the reader; do not change old source interpretation silently.

## Numbering, Figures And References

- On the current packaged school/simple/nature LaTeX themes, `number_headings: true` adds content-frame numbers. `false` permits authors to write their own numbers. If omitted in AI mode, existing numbering behavior is retained. `{.manual-number}` and `{.unnumbered}` remain supported per heading.
- `number_figures: false` hides displayed caption prefixes but does not invalidate existing label counters. Plain handwritten Marp images do not gain a caption; standalone images in the AI/Pandoc input preserve their prior alt-as-caption behavior.
- `.figure` accepts the existing `width="0.6"` and now also `width="60%"`; HTML and LaTeX normalize both to relative width. Caption, identifier and width are independent controls.
- Use existing `label="fig:result"` or the canonical block identifier for a referenced figure. `.ref target="fig:result"` is an AI-maintained enhancement, not a requirement for ordinary handwritten content. Missing, duplicate, hidden or unnumbered HTML reference targets fail explicitly.
- The HTML bridge supports controlled table width, caption, kind and density. Advanced `table-config` column layouts are not yet mapped; do not substitute a displayed YAML code block for the intended table layout.
- `size: "16:9"` is compatible with `aspectratio: "169"`; corresponding 4:3, 16:10, 5:4, 14:9 and 3:2 ratios are accepted. If both fields exist they must agree. Theme appearance outside 16:9 still needs visual review.
- Student output excludes answer/solution bodies before HTML generation; review/teacher output includes them. Check actual output text for leakage, not only CSS visibility.

## Slide Content

Supported semantic blocks include `objective`, `info`, `task`, `requirement`, `deliverable`, `checklist`, `rubric`, `question`, `hint`, `answer`, and `solution`. Controlled `.table` blocks work on slides. Prefer one claim or comparison per frame, short lists, and assets that remain legible at presentation distance.

Local asset paths must stay workspace-relative. Images preserve aspect ratio even when width and height are supplied. Add `stretch=true` only when deliberate distortion/fill is required. Standalone captionless images are centered and height-capped; captioned images keep their caption and receive a default 100% width / 65% text-height bounding box (explicit dimensions take precedence). Side-by-side figures need explicit widths whose sum remains below 100%.

## Preview And Export

Use Desktop/VS Code waterfall view to check order and presentation view for keyboard/fullscreen behavior. Validate that title, H1/H2 dividers, H3 frames, continuation frames, callouts, tables, math, code, and footer roles appear in the same order in PDF. Browser wrapping and TeX typography may differ; semantic membership may not.
