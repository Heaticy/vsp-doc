# HypoDoc

**把材料交给 AI，用 Markdown 写出文档和 Slides，生成 PDF 与离线网页。**

适合中文技术文档、项目说明、复习资料、速查表和学术演示。源文件始终可编辑；不需要手工维护生成的 LaTeX。

以下介绍当前源码提供的功能；已发布安装包的能力以对应 Release 说明为准。用 `hypodoc --version` 查看安装版本。

![文档排版示例](assets/readme/showcase-banner.png)

## 让 AI 帮你完成

把仓库链接、材料和要求发给能够执行终端命令的 AI：

> 请使用 https://github.com/HypoxanthineOvO/HypoDoc 把下面的材料整理成中文文档或 Slides。先读 README，运行环境准备，涉及系统软件安装先征求我的确认。创建 Markdown，选择适合的主题，生成并检查 PDF，交付源文件和成品。材料如下：……

详细流程见 [AI 使用指南](Docs/ai-guide.md)。只能聊天、不能执行工具的 AI 可以协助写源文件，但不能代替本机构建。

## 第一次使用

需要 **Python 3.11+**。在仓库根目录运行准备脚本：

```sh
git clone https://github.com/HypoxanthineOvO/HypoDoc.git
cd HypoDoc
python3 scripts/setup.py
```

脚本准备独立 Python 环境和用户级 `hypodoc` 命令，检查 Pandoc / TeX；**不自动执行系统安装，不修改 shell 配置**。缺依赖时会告诉你怎么补齐。普通用户不需要 Node.js。

如果命令目录不在 PATH 中，可以重开终端或使用脚本打印的完整 CLI 路径。Windows 使用 `python scripts/setup.py`。系统安装、更新、卸载与平台说明见 [安装指南](Docs/installation.md)。

## 三条命令，得到第一份 Slides

```sh
hypodoc init slides.md --template slides --theme school
hypodoc doctor
hypodoc build slides.md
```

生成 `slides.pdf`。编辑 `slides.md` 后再次构建即可。

创建长文同样简单：

```sh
hypodoc init document.md --template document
hypodoc build document.md
```

需要指定位置时加 `--output build/result.pdf`；需要 TeX 时用 `hypodoc convert slides.md`。同一份 Slides 可输出离线 Reveal.js 网页：

```sh
hypodoc build slides.md --format html --output build/web/
python3 -m http.server --directory build/web/ 8000
```

用浏览器打开 `http://127.0.0.1:8000/`。Reveal.js 随包提供，不依赖 CDN；图片保持原分辨率，PDF/TikZ 图在构建时转成 SVG。外部主题可用语义 div/span 为 PDF 和网页分别定义布局，并从主题的 `web/widgets/` 加载交互控件。写法见[幻灯片语法](Skills/hypodoc/references/syntax.md#同一份源文件输出网页)，接口见[主题作者文档](Docs/themes-and-fonts.md#双目标语义构件接口)。

## 选择样式与模板

| Slides 主题 | 特点 |
| --- | --- |
| `school` | 上海科技大学标识、完整章节导航与双层页脚；标准／斜切封面 |
| `simple` | 淡底、细线、克制的内容层级 |
| `nature` | 自然摄影封面、浅色几何正文背景、协调的彩色内容块 |

```yaml
---
title: 我的报告
profile: beamer
theme: school
school_cover: diagonal
---
```

`school_cover` 可选 `standard`、`diagonal`。主题与素材随包提供，普通构建不会联网克隆主题。

只做一两页正文时，使用 `hypodoc init short.md --template slides-short`：默认无封面、无章节分隔页。已有演示也可设置 `title_page: false` 关闭封面，保留 `title` 作为文档元数据。

文档入口包括文稿、演示、文告与事务文书（Sheet）。`init --template` 可选 `document`（长文）、`article`（短文）、`handout`（通用文告）、`assignment`（作业要求）、`notice`（通知）、`sheet`（通用事务文书）、`project`（项目任务）、`notes`（课程笔记）、`report`（技术说明）、`slides`、`review`（复习题）、`cheatsheet`（速查表）。Article 默认首页标题区、不额外插入封面和目录；Book 保留长文结构。Sheet 支持文字与表格混排、共用编号说明，默认竖版，可选横版。层级和写法见[文档大类与模板](Docs/document-types.md)。用 `hypodoc themes` 查看主题；常用写法见[写作指南](Docs/authoring.md)。

## 不止是“编译成功”

- `hypodoc build slides.md --json`：机器可读的输出路径、溢出与字体提示。
- `hypodoc build slides.md --strict`：遇到溢出或缺字则失败，不替换已有 PDF。
- 字体优先使用熟悉的 Times / Consolas / Cascadia；缺少时使用 TeX 发行版的后备字体并明确提示。无需为构建安装商业字体。
- PDF 仍需检查内容和排版；日志不能覆盖所有绝对定位或图片中的问题。

## 查看与交付

VS Code 扩展提供 Marp Slides 实时预览、单页/连续查看、源码定位和离线 HTML 导出，不需要先安装 TeX。可选择 VSP-Marp 仓库中的本地主题 CSS；见 [VS Code 指南](Docs/vscode.md)。此路线与下述 LaTeX PDF 是不同渲染后端，高级标记尚未全部映射。

交付 Markdown、实际素材和 PDF。Desktop / VS Code 用于查看；浏览器打印不等同于 LaTeX 导出。当前不输出可编辑 `.pptx` 或 `.docx`。

## 指南

[安装](Docs/installation.md) · [AI 使用](Docs/ai-guide.md) · [写作](Docs/authoring.md) · [开发](Docs/development.md) · [测试](Docs/testing.md) · [发布](Docs/releasing.md)

渲染器参考：[用户指南](Docs/renderer/user-guide.md) · [主题](Docs/renderer/themes.md) · [字体](Docs/renderer/fonts.md) · [Slides](Docs/renderer/beamer.md) · [图片](Docs/renderer/figures.md) · [CLI](Docs/renderer/reference/cli.md)

## 开发

在仓库根目录用 uv 运行，不需要先执行 setup：

```sh
uv sync --group dev
uv run hypodoc build src/hypodoc/resources/starters/beamer.md --output build/slides.pdf
uv run python -m pytest -q
```

测试会真实编译 PDF，需要 Pandoc、XeLaTeX、latexmk 和 poppler-utils。

第一方代码使用 [MIT](LICENSE)。第三方主题、摄影素材与学校标识保留各自条款，见 [资源说明](src/hypodoc/resources/slides/NOTICE.md)；学校样式不表示学校背书。依赖许可见 [清单](reports/third-party-licenses.md)。
