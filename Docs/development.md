# 开发

HypoDoc 是一个 Python CLI：Markdown 经 Pandoc + Lua filter 转成 LaTeX，再用 XeLaTeX 编译成 PDF（L1）；同一份 Markdown 经 `html_render.py` 映射成纯净 HTML（L2）；手写 `.tex` 可直接编译（L3）。作者（通常是 AI）只写语义，排版全部由渲染器负责。分层与契约见[架构](architecture.md)。

## 目录

| 目录 | 内容 |
| --- | --- |
| `src/hypodoc/` | CLI（`cli.py`）、转换（`convert.py`）、构建与 L3 直编（`build.py`）、诊断（`build_diagnostics.py`）、PDF 审计（`audit.py`）、网页（`html_render.py` `web_slides.py` `web_document.py`）、预览与监听（`serve.py`）、frontmatter 与主题校验（`document_options.py` `typography.py` `slides.py` `themes.py`） |
| `src/hypodoc/resources/filters/` | Lua filter：`hypodoc.lua` 语义块与表格图片，`document.lua` 题目与引用，`handout.lua` / `sheet.lua` 文告与事务文书，`slides.lua` 幻灯片 |
| `src/hypodoc/resources/documents/directives.json` | 语义块及其属性的登记表 |
| `src/hypodoc/resources/starters/` | `hypodoc init` 的模板 |
| `src/hypodoc/resources/slides/` | 幻灯片主题（`<theme>.tex`）与素材 |
| `src/hypodoc/resources/templates/` | Pandoc 模板：文档、幻灯片、`theme.json` 接管模板 |
| `src/hypodoc/resources/web/` | 网页运行时：基础 CSS、`hypodeck.js`、离线 KaTeX 与 Reveal.js |
| `tex/latex/hypodoc/` | 文档用 TeX 宏包与文档主题（`hypodoc-theme-*.sty`）；L3 用的 `hypodoc-base.sty` |
| `tests/` | `unit/` 不调用 TeX；`integration/` 真实编译 PDF |
| `Skills/hypodoc/` | AI Skill，语法唯一来源 |

## 环境与测试

```sh
uv sync --group dev
uv run --group dev python -m pytest -q tests
uv run --group dev python -m pytest -q tests/unit   # 几秒，不需要 TeX
```

集成测试需要 Pandoc、XeLaTeX、latexmk 和 Poppler，缺少时直接失败；`mutool` 可选。`tests/unit/test_repository_guards.py` 检查文档相对链接、Skill 自包含和发布包内容。测试只检查产品行为：PDF 文字、页数、页面尺寸、字体、报错信息、CLI 输出。改了版面还要渲染几页看一眼：`pdftoppm -r 80 -png out.pdf page`。

## 新增一个语义块

1. `directives.json` 登记块名和属性（文告与 sheet 按它校验）。
2. `hypodoc.lua`：把名字加入 `supported` 和 `environments`，写出 `\begin{HypoXxx}`。
3. 在 `tex/latex/hypodoc/hypodoc-callouts.sty` 定义环境；幻灯片在 `src/hypodoc/resources/slides/semantics.tex` 定义；网页在 `src/hypodoc/html_render.py` 映射（登记为 `environment` 的块自动成为 `.hypo-block`）。
4. 加一条集成测试，构建含该块的文档并检查 PDF 文字。
5. 在 `Skills/hypodoc/references/syntax.md` 加一行和一个最小例子。

## 新增一个主题

- **文档主题**：新建 `tex/latex/hypodoc/hypodoc-theme-<名>.sty`，在 `hypodoc.sty` 的 `\HypoUseTheme` 分支中加载；在 `src/hypodoc/themes.py` 的 `THEME_REGISTRY` 登记支持的 profile。
- **内置幻灯片主题**：新建 `src/hypodoc/resources/slides/<名>.tex` 及素材，在 `themes.py` 和 `slide_resources.py` 的素材清单中登记。
- **外部幻灯片主题**：在项目目录提供 `theme.tex`（或接管模式的 `theme.json`，见 [vsp-beamer 指南](vsp-beamer.md)），由 Markdown 的 `theme` 路径或 build / convert 的 `--theme` 选择，无需修改登记表。与内置主题使用同一套[主题作者接口](themes-and-fonts.md#beamer-主题作者接口)，最小示例在 [Examples/external-theme](../Examples/external-theme/slides.md)。`themes.resolve_theme` 对内置主题返回 ID 字符串，对外部主题返回源文件相对解析、校验后的 `Path`；`slide_resources.export` 导出内容快照，共享层在根目录、外部主题文件在 `theme/` 下。模板通过 `\HypoThemeDir` 提供素材路径，不改变当前目录或 Markdown 的图片搜索规则。
- 主题使用说明在 `Skills/hypodoc/references/themes.md` 维护；新增主题或接口行为时补构建测试。外部主题的路径、安全复制测试在 `tests/unit/test_external_theme_selection.py`，真实构建与可移动 TeX 导出测试在 `tests/integration/test_external_themes.py`。

## 约定

- Markdown 是作者维护的源文件；问题在渲染器修，不靠手改生成的 TeX。
- 语法只写在 `Skills/hypodoc/references/syntax.md`，人类文档链接过去。
- 公开示例自包含；用户素材、生成文件不提交。
- 第一方代码 MIT；第三方素材保留各自许可证（见 `resources/*/NOTICE.md`）。
