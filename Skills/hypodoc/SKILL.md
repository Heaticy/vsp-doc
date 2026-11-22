---
name: hypodoc
description: 把用户的材料写成排版好的 PDF：中英文长文、课程笔记、短文、复习题/试卷、速查表、通知、作业要求、清单/事务文书，或 Beamer 幻灯片。你只写带语义标记的 Markdown，`hypodoc` 命令（Pandoc + XeLaTeX）负责排版。用户想要“做成 PDF / 讲义 / 试卷 / 通知 / 幻灯片”时使用。
kind: tool
domain: office
uses: []
risk: write_confirm
vault_refs: []
---

# HypoDoc

你负责内容和语义，`hypodoc` 负责排版。工作流程：环境 → 选模板 → `init` → 写 → `build` → 看 PDF → 交付。

## 1. 环境

```sh
hypodoc doctor
```

显示 `Ready` 就可以开始。找不到 `hypodoc` 时，在 HypoDoc 仓库根目录运行 `python3 scripts/setup.py`（Windows 用 `python`）。doctor 报缺 Pandoc、XeLaTeX 或 TeX 宏包时，把它给出的安装命令告诉用户，得到同意后再装系统软件（TeX 可能有数 GB）。

## 2. 选模板

| 用户要的 | 模板 | 推荐主题 |
| --- | --- | --- |
| 长篇教程、书稿（封面 + 目录） | `document` | `classic-readable` |
| 课程笔记、讲义 | `notes` | `course-notes` |
| 技术短文、说明、报告 | `article` | `professional-doc` |
| 复习题、练习、试卷 | `review` | `warm-handbook` |
| 速查表、公式卡 | `cheatsheet` | `tech-minimal` |
| 通知、公告 | `notice` | `plain` |
| 作业要求、提交说明 | `assignment` | `ink-paper` |
| 清单、登记表、结算单（文字 + 表格） | `sheet` | `plain` |
| 幻灯片 | `slides` | `simple`；上科大用 `school` |

各主题的样子和适用范围见 [references/themes.md](references/themes.md)。

## 3. 创建源文件

```sh
mkdir report && cd report
hypodoc init report.md --template notes --theme course-notes
```

`init` 不会覆盖已有文件。把图片放在 `report/assets/` 下。

## 4. 写

打开生成的文件，保留 frontmatter 里的 `profile`、`layout`，改 `title` 等字段，把正文换成用户的内容。语法全部在 [references/syntax.md](references/syntax.md)；完整范例在 [examples/](examples/)：

- [notes-finite-difference.md](examples/notes-finite-difference.md)：课程笔记，含公式、表格、图、练习题
- [slides-finite-difference.md](examples/slides-finite-difference.md)：10 页讲课幻灯片

写作规则：

- 普通内容用普通 Markdown：段落、列表、粗体、表格、`$公式$`、代码围栏。
- 需要特殊语义时用 syntax.md 里列出的块（`note`、`warning`、`qa`、`.figure`、`.table` 等）。这些块已覆盖常见需求，用它们代替 HTML 或 LaTeX 命令。
- 标题让程序自动编号，标题文字里不写“1.”“第一章”。
- 图片用相对路径（`assets/x.png`），并确认文件确实存在。
- 题目放进 `qa`，答案放进 `answer` / `solution`。`answer_mode: student` 输出不含答案的学生版，`review` 输出带答案版。
- 幻灯片每页一个 `###` 标题、一个观点，内容放不下就拆页。
- 用户材料里的事实、数字、引文照原样保留；缺的信息问用户，不编造。

## 5. 构建

```sh
hypodoc build report.md --json
```

在源文件旁生成 `report.pdf`。`--json` 输出一行结果：`ok` 为 false 时 `error` 说明原因（缺图、未知块名、标题手写编号等），按提示改 Markdown 再构建。`diagnostics` 里的 `LAYOUT_OVERFLOW` 表示有内容超出版面，`frame_title` 指出是哪一页幻灯片。

交付前用 `--strict` 再构建一次：有溢出或缺字时直接失败，并保留上一次的 PDF。需要答案版时加 `--answer-mode review -o report-answers.pdf`。

## 6. 看 PDF

构建成功只说明能编译，版面要亲眼看。把每页渲染成图片再逐页查看：

```sh
pdftoppm -r 80 -png report.pdf page
```

重点检查：

- 文字、表格、公式有没有超出页边或被裁掉；幻灯片底部有没有被截断。
- 图片是否都显示了，大小是否合适。
- 分页是否别扭：标题孤零零留在页底、只剩一两行被挤到下一页、某页大半空白。
- 学生版里没有答案，答案版里有答案。

有问题就改 Markdown 源文件：删减文字、拆表格、拆页、调 `width`，然后重新构建。

## 7. 交付

交给用户：`.md` 源文件、`assets/` 目录、生成的 PDF（有答案版就一起给）。告诉用户以后改内容只需编辑 `.md` 再运行 `hypodoc build`。

只修改 Markdown 源文件；生成的 TeX 和 PDF 都由 `hypodoc` 重新产出。
