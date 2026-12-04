# Slides 体裁

`profile: beamer`。`#` 章节（生成章节页），`##` 小节，`###` 一页的标题；每页内容前必须有 `###`。放不下时单独一行 `---` 续页。

## 内置主题

`simple`（默认）、`school`、`academic`、`lecture`、`pitch`、`nature`、`ink`、`dark`、`tech`（`palette: dark` / `light`）。预览图见 [themes.md](themes.md#幻灯片主题)。

## 常用 frontmatter

`title` `subtitle` `author` `institute` `date`、`aspectratio: "169"` / `"43"`、`title_page`、`section_dividers`、`subsection_dividers`、`closing`、`answer_mode`、`font_preset`。

## 输出

- PDF：`hypodoc build talk.md`；交付前 `--strict`。
- 网页：`hypodoc build talk.md --format html` → `talk-web/`，`hypodoc preview talk-web --open` 预览。映射见 [html-mapping.md](html-mapping.md)。
- 外部主题：`theme: ./目录`。`theme.tex` 覆盖样式；`theme.json` 接管文档类（vsp-beamer），见 [latex-and-vsp.md](latex-and-vsp.md)。

## 写作规则

- 一页一个观点；超过 6 条要点或一张大表就拆页。
- 双栏用 `cols` / `col`，多图用 `grid`；图片给 `width`。
- 交互只在网页需要时才用 `.web widget=NAME`，块内放 PDF 也能看的静态内容。
