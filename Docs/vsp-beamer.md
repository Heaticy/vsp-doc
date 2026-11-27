# 与 vsp-beamer 一起使用

vsp-beamer 是独立维护的 Beamer 主题仓库（`themes/`、`templates/`、`shared-assets/`）。HypoDoc 不复制它的主题、校徽或背景图，只在构建时通过 `TEXINPUTS` 挂载你本地的检出目录。下文用 `$VSP` 表示该目录。

vsp-beamer 要求 XeLaTeX 与系统字体 Noto CJK SC（Debian/Ubuntu：`fonts-noto-cjk`）。

## L3：直接编译 vsp-beamer 的 `.tex`

```sh
hypodoc build $VSP/templates/tutorial-red-shtu.tex --tex-root $VSP -o build/tutorial.pdf --json
hypodoc audit build/tutorial.pdf --render-dir build/tutorial-pages
```

- `.tex` 输入跳过 Pandoc，在源文件所在目录编译，`\input`、`\graphicspath` 等相对路径照常工作。
- 辅助文件写入隔离的临时 `-outdir`，源目录不会出现 `.aux` / `.log`；`--keep-temp DIR` 把整个工作目录留下来调试。
- `--tex-root` 可重复，每个目录递归加入 `TEXINPUTS`（`DIR//`），所以 `\usetheme{tutorial-red-shtu}` 与 `\VSPasset{...}` 都能找到。
- 诊断与 Markdown 构建相同；`--strict` 遇到超过 2pt 的水平溢出、垂直溢出或缺字时失败。

自己的 L3 文档可以只写 `\usepackage{hypodoc-base}`（中英文安全字体、`amsmath`、`graphicx`、`booktabs`、`tabularray`、`listings`、`hyperref` 与 A4 合理页边距）。选项 `nofonts` 保留文档类字体，`nogeometry` 保留页边距；在 Beamer 中自动不设页边距。

## L1 桥接

想用 HypoDoc 的语义 Markdown 输出 vsp-beamer 风格的 PDF，只需一个很薄的桥接目录。例如 `bridges/vsp-red/theme.json`：

```json
{
  "document_class": "beamer",
  "class_options": "10pt",
  "texinputs": ["/path/to/vsp-beamer/themes", "/path/to/vsp-beamer/shared-assets"],
  "preamble": ["\\usepackage[UTF8,fontset=none]{ctex}", "\\usetheme{tutorial-red-shtu}"],
  "title_command": "\\VSPtitleframe",
  "section_command": "\\begin{frame}[plain,noframenumbering]\\sectionpage\\end{frame}",
  "closing_command": "\\VSPendframe{#1}",
  "block_mapping": {
    "note": "vspquote", "info": "vspquoteblue", "objective": "vspquoteblue",
    "tip": "vspquotegreen", "warning": "vspquotered", "summary": "vspquotepurple"
  }
}
```

Markdown 中选择它：

```yaml
---
title: HypoDoc on VSP-Beamer
author: 演讲者
profile: beamer
theme: ./bridges/vsp-red
closing: Questions?
---
```

然后照常 `hypodoc build talk.md`。

| 字段 | 说明 |
| --- | --- |
| `document_class` | 必填，进入接管模式，例如 `beamer` |
| `class_options` | 追加到文档类选项（HypoDoc 始终给出 `aspectratio` 与 `t`） |
| `manage_fonts` | `true` 时使用 HypoDoc 的字体角色；vsp-beamer 自己管字体，保持 `false` |
| `texinputs` | 加入 `TEXINPUTS` 的目录，相对路径按 `theme.json` 所在目录解析，必须存在 |
| `preamble` | 在 HypoDoc 语义层之前插入的导言（字符串或字符串列表） |
| `after_meta` | 在 `\title` 等元数据之后插入 |
| `title_command` / `section_command` / `subsection_command` | 封面、节、小节分隔页命令 |
| `closing_command` | 结束页，`#1` 是 frontmatter 的 `closing` |
| `block_mapping` | 语义块 → 主题环境；环境接收一个参数：块标题。未映射的块使用 HypoDoc 默认样式 |
| `files` | 需要随 TeX 导出的桥接目录内文件（glob），默认只导出 `theme.json` / `theme.tex` |

桥接目录里如果也有 `theme.tex`，它会在映射之后被 `\input`，可以放少量覆盖。原始 TeX 在 Pandoc 之后插入，不会被转义。

注意：接管模式下 `hypodoc convert` 导出的 `.tex` 依赖 `texinputs` 中的外部目录；移动到别的机器上编译时，需要同样设置 `TEXINPUTS`（或用 `hypodoc build foo.tex --tex-root $VSP`）。

## 验证

HypoDoc 的集成测试在检测到 `/tmp/hypodoc-study/vsp-beamer` 时会真实执行上面两条路径并运行 `hypodoc audit`；没有该目录时跳过，另有一套自包含的 mock `theme.json` 接管测试始终运行。
