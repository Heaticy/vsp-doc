---
name: hypodoc
description: 把用户的材料写成排版好的 PDF 或离线网页：中英文长文、课程笔记、短文、复习题/试卷、速查表、通知、作业要求、清单/事务文书，或 Beamer 幻灯片（含 vsp-beamer 风格）。你写带语义标记的 Markdown（或必要时直接写 .tex），`hypodoc` 命令负责排版、诊断与审计。用户想要“做成 PDF / 讲义 / 试卷 / 通知 / 幻灯片 / 手机能看的网页”时使用。
kind: tool
domain: office
uses: []
risk: write_confirm
vault_refs: []
---

# HypoDoc

你负责内容和语义，`hypodoc` 负责排版。闭环：**plan → assets → generate → build → audit → polish**。

## 0. 环境

```sh
hypodoc doctor
```

显示 `Ready` 就可以开始。找不到 `hypodoc` 时，在 HypoDoc 仓库根目录运行 `python3 scripts/setup.py`。缺 Pandoc、XeLaTeX 或 TeX 宏包时，把 doctor 给出的安装命令告诉用户，得到同意后再装系统软件。

## 1. plan：选体裁与深度

先定体裁：

- **Doc**（文章、笔记、试卷、通知、清单、速查表）→ 读 [references/doc.md](references/doc.md)
- **Slides**（演示、讲课、汇报）→ 读 [references/slides.md](references/slides.md)

再定深度，默认 L1，只有需要时才往下走：

| 深度 | 何时选 | 命令 | 参考 |
| --- | --- | --- | --- |
| **L1** 语义 Markdown → PDF | 几乎所有情况；内置主题或外部主题 | `hypodoc build x.md` | [syntax.md](references/syntax.md)、[themes.md](references/themes.md) |
| **L1 接管** | 用户要 vsp-beamer 等自带文档类的 Beamer 主题，但内容用 Markdown 写 | 桥接目录 `theme.json` + `hypodoc build x.md` | [latex-and-vsp.md](references/latex-and-vsp.md) |
| **L2** 同一份 Markdown → 网页 | 要在手机上看、发链接、网页演示或交互控件 | `hypodoc build x.md --format html` | [html-mapping.md](references/html-mapping.md) |
| **L3** 直接编译 `.tex` | Markdown 表达不了的版面；用户已有 LaTeX 或 vsp-beamer 模板 | `hypodoc build x.tex [--tex-root DIR]` | [latex-and-vsp.md](references/latex-and-vsp.md) |

L1 与 L2 用同一份源文件，可以同时交付 PDF 和网页。不要为了样式细节跳到 L3。

## 2. assets：准备素材

- 在源文件旁建 `assets/`，图片用相对路径（`assets/x.png`），确认文件存在。
- 用户材料中的事实、数字、引文照原样保留；缺的信息问用户，不编造。
- 外部主题（vsp-beamer 等）的校徽和背景图留在主题仓库，通过 `texinputs` / `--tex-root` 引用，不复制进项目。

## 3. generate：写源文件

```sh
hypodoc init report.md --template notes --theme course-notes
```

模板：`document` `notes` `article` `review` `cheatsheet` `notice` `assignment` `sheet` `slides`。`init` 不会覆盖已有文件。保留 frontmatter 的 `profile` / `layout`，改 `title` 等字段，再写正文。范例见 [examples/](examples/)：

- [notes-finite-difference.md](examples/notes-finite-difference.md)：课程笔记，含公式、表格、图、练习
- [slides-finite-difference.md](examples/slides-finite-difference.md)：讲课幻灯片

写作规则：

- 普通内容用普通 Markdown；特殊语义用 [syntax.md](references/syntax.md) 里的块（`note`、`warning`、`qa`、`.figure`、`.table`、`cols`、`grid`…），不要写 HTML 或 LaTeX 命令。
- 标题不手写编号，程序自动编号。
- 题目放进 `qa`，答案放进 `answer` / `solution`；`answer_mode: student` 输出学生版。
- 幻灯片每页一个 `###` 标题、一个观点，放不下就拆页。

## 4. build：构建

```sh
hypodoc build report.md --json
hypodoc build report.md --format html --json      # 需要网页时
```

`--json` 输出一行。只有硬错误才返回 `ok: false`，按 `error` 修正（缺少源文件或图片、frontmatter / YAML 解析失败、外部主题缺 `theme.tex`、theme.json 字段错误…）。未知块名不会失败：正文照常保留，并在 `diagnostics` 中给出 `IGNORED_DIRECTIVE` 警告。`diagnostics` 中：

- `LAYOUT_OVERFLOW`：内容超出版面，`frame_title` 指出幻灯片标题或章节，`page` 指出页码；`LAYOUT_OVERFLOW_MINOR` 是 2pt 以内的微小溢出，可忽略。
- `UNDEFINED_REFERENCE`、`FLOAT_TOO_LARGE`、`MISSING_GLYPH`、`FONT_FALLBACK`、`IGNORED_DIRECTIVE`：按名称处理。

交付前用 `--strict` 再构建一次：严重溢出、浮动体过大或缺字时失败，并保留上一次的 PDF。答案版：`--answer-mode review -o report-answers.pdf`。编辑过程中可用 `hypodoc watch report.md` 自动重建。

## 5. audit：检查成品

```sh
hypodoc audit report.pdf --render-dir pages --json
```

机器检查文字/图片越界、图片遮挡正文、空白页；`pages/` 里的逐页 PNG 必须亲眼看：

- 文字、表格、公式是否被裁掉；幻灯片底部是否被截断。
- 图片是否显示、大小是否合适。
- 分页是否别扭：标题孤零零在页底、某页大半空白。
- 学生版没有答案，答案版有答案。

网页用 `hypodoc preview report.html`（或幻灯片目录）打开检查，含公式时确认已渲染。

## 6. polish：修正并交付

问题都改源文件（删减文字、拆表、拆页、调 `width`），然后回到 build。只修改 Markdown（或 L3 的 `.tex`）；生成的 TeX、PDF、HTML 都由 `hypodoc` 重新产出。

交给用户：源文件、`assets/`、PDF（有答案版就一起给）、需要时的 HTML。告诉用户以后改内容只需编辑源文件再运行 `hypodoc build`。
