# L3 直编与 vsp-beamer

## 何时用 L3

Markdown 语义块无法表达、需要逐像素控制版面，或用户已有 LaTeX 工程 / vsp-beamer 模板时，直接写或编译 `.tex`：

```sh
hypodoc build paper.tex --json
hypodoc build paper.tex --tex-root ../shared --keep-temp build/tex-debug
hypodoc audit paper.pdf --render-dir build/pages
```

- 不经过 Pandoc；在 `.tex` 所在目录编译，`\input`、`\graphicspath` 等相对路径照常工作；辅助文件写到隔离目录，源目录保持干净。
- `--tex-root DIR`（可重复）递归加入 `TEXINPUTS`。
- `--keep-temp DIR` 留下 `.log`、`.aux` 等调试产物。
- 只支持 PDF；`--format html` 会报错。

最小文档：

```tex
\documentclass{article}
\usepackage{hypodoc-base}   % 中英文安全字体、常用宏包、A4 页边距
\begin{document}
中文与 English 混排。
\end{document}
```

`hypodoc-base` 选项：`nofonts`（保留文档类字体）、`nogeometry`（保留页边距；Beamer 自动生效）。

## vsp-beamer：L3 直编

```sh
hypodoc build $VSP/templates/tutorial-red-shtu.tex --tex-root $VSP -o out/tutorial.pdf
```

vsp-beamer 需要 XeLaTeX 和 Noto CJK SC 字体。不要把它的校徽、背景图复制进 HypoDoc 项目；通过 `--tex-root` 挂载。

## vsp-beamer：L1 theme.json 桥接

用 HypoDoc Markdown 输出 vsp-beamer 风格 PDF：建一个桥接目录，只放 `theme.json`：

```json
{
  "document_class": "beamer",
  "class_options": "10pt",
  "texinputs": ["/path/to/vsp-beamer/themes", "/path/to/vsp-beamer/shared-assets"],
  "preamble": ["\\usepackage[UTF8,fontset=none]{ctex}", "\\usetheme{tutorial-red-shtu}"],
  "title_command": "\\VSPtitleframe",
  "section_command": "\\begin{frame}[plain,noframenumbering]\\sectionpage\\end{frame}",
  "closing_command": "\\VSPendframe{#1}",
  "block_mapping": {"note": "vspquote", "tip": "vspquotegreen", "warning": "vspquotered"}
}
```

Markdown frontmatter 写 `profile: beamer`、`theme: ./桥接目录`、可选 `closing: 结束语`，然后 `hypodoc build talk.md`。

| 字段 | 说明 |
| --- | --- |
| `document_class` | 必填，开启接管模式 |
| `class_options` | 追加文档类选项 |
| `manage_fonts` | `true` 才使用 HypoDoc 字体；vsp-beamer 保持 `false` |
| `texinputs` | 加入 TEXINPUTS 的目录（相对 `theme.json`），必须存在 |
| `preamble` / `after_meta` | 语义层之前 / 元数据之后的原始 TeX |
| `title_command` `section_command` `subsection_command` `closing_command` | 页面命令；结束页 `#1` 为 `closing` |
| `block_mapping` | 语义块 → 主题环境（环境只接收一个参数：标题） |
| `files` | 随 TeX 导出的桥接目录内文件 glob |

字段写错时构建直接失败，按报错修正。

## 诊断与审计

`--json` 的 `diagnostics`：`LAYOUT_OVERFLOW`（超过 2pt 的水平溢出或任何垂直溢出，`--strict` 失败）、`LAYOUT_OVERFLOW_MINOR`（只警告）、`UNDEFINED_REFERENCE`、`FLOAT_TOO_LARGE`、`MISSING_GLYPH`、`FONT_FALLBACK`、`FONT_WARNING`；带 `tex_line`、`frame_title`（幻灯片标题或章节名）和 `page`。

`hypodoc audit x.pdf --json` 报告 `TEXT_OUT_OF_PAGE`、`IMAGE_OUT_OF_PAGE`、`IMAGE_COVERS_TEXT`、`BLANK_PAGE`；`--render-dir` 输出逐页 PNG 供目视检查。有 `mutool` 时检查最完整，否则降级到 Poppler（只检查文字边界和空白页）。
