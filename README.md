# HypoDoc

**把材料交给 AI，用语义 Markdown 写出文档和幻灯片，生成 PDF 与离线网页。**

适合中文技术文档、课程笔记、复习题、通知、事务文书、速查表和学术演示。源文件始终可编辑；不需要手工维护生成的 LaTeX。用 `hypodoc --version` 查看安装版本。

![文档排版示例](assets/readme/showcase-banner.png)

## 一套底座 × 两大体裁 × 三层深度

| | 说明 |
| --- | --- |
| **1 套薄底座** | 共享语义核：同一份 Markdown 的语义块（`note`、`qa`、`.figure`、`.table`…）、答案模式、交叉引用和诊断在 PDF 与网页中含义一致；无法表达的写法降级为保留内容的警告，而不是静默丢失。 |
| **2 大体裁** | **Doc**：`book` 长文、`article` 短文，以及 `handout`（文告）、`sheet`（事务文书）、`cheatsheet`（速查表）版式。**Slides**：`profile: beamer` 的演示。 |
| **3 层深度** | **L1** 语义 Markdown → PDF（内置主题，或经 `theme.json` 接管外部 Beamer 主题）；**L2** 同一份 Markdown → 纯净 HTML（单文件文档或离线 Reveal 幻灯片）；**L3** 直接编译手写 `.tex`（`hypodoc-base.sty`、vsp-beamer 等）。 |

设计细节见 [架构说明](Docs/architecture.md)。

## 第一次使用

需要 **Python 3.11+**。在仓库根目录运行准备脚本：

```sh
git clone https://github.com/HypoxanthineOvO/HypoDoc.git
cd HypoDoc
python3 scripts/setup.py
hypodoc doctor
```

脚本准备独立 Python 环境和用户级 `hypodoc` 命令，检查 Pandoc / TeX；**不自动执行系统安装，不修改 shell 配置**。系统依赖、平台说明、更新与卸载见 [安装指南](Docs/installation.md)。

## 开箱命令

```sh
# Slides：PDF 与离线网页
hypodoc init talk.md --template slides --theme simple
hypodoc build talk.md                      # talk.pdf
hypodoc build talk.md --format html        # talk-web/index.html
hypodoc preview talk-web --open            # 本地 HTTP 预览

# Doc：长文、通知、复习题
hypodoc init notes.md --template notes
hypodoc build notes.md --strict --json     # 溢出或缺字时失败，保留旧 PDF
hypodoc build notes.md --format html       # 单文件、手机可读的 notes.html

# 复习题一源两版
hypodoc init review.md --template review
hypodoc build review.md                                     # 学生版（无答案）
hypodoc build review.md --answer-mode review -o review-answers.pdf

# 编辑时自动重建
hypodoc watch talk.md --format html

# L3：直接编译手写 TeX，再做几何审计
hypodoc build paper.tex --keep-temp build/tex-debug
hypodoc audit paper.pdf --render-dir build/pages --json
```

`init --template` 可选：`document` `notes` `article` `review` `cheatsheet` `notice` `assignment` `sheet` `slides`。不会覆盖已有文件。

## 主题

`hypodoc themes` 列出全部内置主题及适用 profile。

| 幻灯片主题 | 特点 |
| --- | --- |
| `simple` | 默认；淡底、细线、克制的内容层级 |
| `school` | 上海科技大学标识、章节导航与双层页脚；`school_cover: standard / diagonal` |
| `academic` | 组会与论文分享，公式和定理友好 |
| `lecture` | 讲课节奏：题目、提示、答案 |
| `pitch` | 路演评审，结论先行、大字少字 |
| `nature` | 自然摄影封面、浅色几何正文 |
| `ink` | 宣纸宋体朱印，与文档主题 `ink-paper` 配套 |
| `dark` | 深色背景，适合暗场投影 |
| `tech` | VSP-Beamer tutorial-tech：电路标题栏、校徽与卡片；`palette: dark / light` |

文档主题：`plain` `classic-readable` `course-notes` `professional-doc` `tech-minimal` `warm-handbook` `ink-paper`。

外部主题有三种接入方式：在 `theme.tex` 中只覆盖样式；在 `theme.json` 中接管文档类、字体与页面命令（例如 [vsp-beamer](Docs/vsp-beamer.md)）；以及通过 `web/theme.json` 为网页提供样式、脚本和自定义控件。见 [主题与字体](Docs/themes-and-fonts.md)。

## 不止是“编译成功”

- `--json`：机器可读的输出路径与诊断（`LAYOUT_OVERFLOW`、`UNDEFINED_REFERENCE`、`FLOAT_TOO_LARGE`、`MISSING_GLYPH`、`FONT_FALLBACK`…），定位到幻灯片标题、章节或页码；出错时输出 `{"ok": false, "error": ...}`。
- `--strict`：大于 2pt 的水平溢出、任何垂直溢出、浮动体过大或缺字都会失败，不替换已有 PDF；2pt 以内的微小溢出只作警告。
- `hypodoc audit`：检查文字与图片越出页面、图片遮挡正文、空白页，并可逐页输出 PNG。日志与审计都不能代替人工看页。

## 让 AI 帮你完成

把仓库链接、材料和要求发给能执行终端命令的 AI，并让它读 [`Skills/hypodoc/SKILL.md`](Skills/hypodoc/SKILL.md)。Skill 按 `plan → assets → generate → build → audit → polish` 闭环工作，并在 L1/L2/L3 之间选择合适的深度。安装方式见 [Skills/README.md](Skills/README.md)。

## 指南

[文档目录](Docs/README.md) · [安装](Docs/installation.md) · [架构](Docs/architecture.md) · [主题与字体](Docs/themes-and-fonts.md) · [vsp-beamer](Docs/vsp-beamer.md) · [升级](Docs/upgrading.md) · [开发](Docs/development.md) · [发布](Docs/releasing.md) · [更新记录](CHANGELOG.md) · [路线图](ROADMAP.md)

写作语法：[语法参考](Skills/hypodoc/references/syntax.md)。

## 开发

```sh
uv sync --group dev
uv run hypodoc build src/hypodoc/resources/starters/slides.md --output build/slides.pdf
uv run python -m pytest -q
```

集成测试真实编译 PDF，需要 Pandoc、XeLaTeX、latexmk 与 poppler-utils；`mutool`（mupdf-tools）可选。

第一方代码使用 [MIT](LICENSE)。第三方主题、摄影素材与学校标识保留各自条款，见 [资源说明](src/hypodoc/resources/slides/NOTICE.md)；学校样式不表示学校背书。依赖许可见 [清单](reports/third-party-licenses.md)。
