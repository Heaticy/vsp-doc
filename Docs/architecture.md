# 架构

HypoDoc 是一个薄底座：作者写语义 Markdown，HypoDoc 把同一套语义映射到 PDF 与网页，并给出可机读的诊断。它不试图成为通用排版引擎；深度定制交给主题或直接手写 TeX。

## 1 套底座：共享语义核

- **登记表**：`src/hypodoc/resources/documents/directives.json` 列出全部语义块（`note`、`tip`、`warning`、`qa`、`question`、`answer`、`solution`、`.figure`、`.table`、`cols`、`grid`…）及其属性。PDF 的 Lua filter 与网页映射器 `html_render.py` 读同一份登记表。
- **答案模式**：`answer_mode: student`（默认）在 PDF 与 HTML 中都删除 `answer` / `solution`；`review` / `teacher` 显示。
- **编号与引用**：图、表、题按出现顺序编号，`[ref](#id)` 与 `::: ref` 在两个目标中给出同样的“图 1”“表 2”。
- **诊断**：每个问题都是 `code + message (+ tex_line / frame_title / page)`。CLI 的 `--json` 原样输出，外部 CI 可按 `code` 过滤（例如 `LAYOUT_OVERFLOW`、`MISSING_GLYPH`）。

### 优雅降级

能保留内容的问题都降级为警告，而不是失败：

| 情况 | 处理 | 诊断 |
| --- | --- | --- |
| 未知的块名 | 拆掉外壳，保留内容 | `IGNORED_DIRECTIVE` |
| 无效属性 | 忽略该属性 | `IGNORED_ATTRIBUTE` |
| 网页里的原始 LaTeX | 不显示 | `IGNORED_RAW` |
| TikZ 工具缺失或编译失败 | 网页显示源码 | `TIKZ_UNAVAILABLE` / `TIKZ_FAILED` |
| 缺失素材 + `--allow-placeholders` | 显示占位框 | `MISSING_ASSET` |
| 字体不存在 | 使用 TeX Live 后备字体 | `FONT_FALLBACK` |
| 不大于 2pt 的水平溢出 | 正常输出 | `LAYOUT_OVERFLOW_MINOR` |

会让成品错误的问题依旧失败：缺失素材（未允许占位）、标题手写编号、题目结构错误；`--strict` 下还有超过 2pt 的水平溢出、垂直溢出、`FLOAT_TOO_LARGE` 和 `MISSING_GLYPH`。

## 2 大体裁

- **Doc**：`profile: book` / `article`；`layout` 可为 `standard`、`handout`、`sheet`、`cheatsheet`。PDF 由 `tex/latex/hypodoc/` 的宏包排版；网页为单文件 HTML（内联 CSS、离线 KaTeX、内联图片），480px 宽的手机上也可读。
- **Slides**：`profile: beamer`。PDF 由 `resources/templates/hypodoc-slides.tex` + `resources/slides/` 主题排版；网页为离线 Reveal.js 目录。

## 3 层深度

| 层 | 输入 | 输出 | 适用 |
| --- | --- | --- | --- |
| **L1** | 语义 Markdown | PDF（Pandoc + Lua + XeLaTeX） | 绝大多数文档和演示；可用内置主题、`theme.tex` 外部主题，或 `theme.json` 接管外部 Beamer 主题 |
| **L2** | 同一份 Markdown | 纯净 HTML（`--format html`） | 手机阅读、网页发布、交互控件 |
| **L3** | 手写 `.tex` | PDF（`hypodoc build foo.tex`） | 需要完全掌控版面；已有 LaTeX 工程；vsp-beamer 模板 |

L1 与 L2 共用语义核；L3 跳过 Pandoc，只复用构建隔离、TEXINPUTS 注入、诊断和 `hypodoc audit`。L3 文件可加 `\usepackage{hypodoc-base}` 获得中英文安全字体、常用宏包和合理页边距。

## L2：纯净 HTML 映射

`html_render.py` 把 Pandoc AST 一对一映射到语义 HTML：

- 幻灯片：`<section class="hypo-slide" data-section="…" data-index="…" data-total="…">`；封面 `data-kind="cover"`，章节页 `data-kind="section"`。
- 语义块：`<aside class="hypo-block hypo-<kind>" data-kind="<kind>">`；题目 `<section class="hypo-qa">`；表格 `.hypo-table`（`.table` 的 `yaml` 配置块不会输出）；图 `.hypo-figure`；分栏 `.hypo-cols` / `.hypo-col`；网格 `.hypo-grid`。
- 公式：`<span class="math inline|display">`，由随包的 KaTeX 自动渲染，不依赖 CDN。
- 明暗两套默认配色由 `html[data-theme]` 切换，右上角 `◐` 按钮可用。

渲染器内不包含任何课程或品牌标记。

## 外部主题与控件契约

### PDF（L1）

- `theme.tex`：导言区片段，只覆盖颜色、字体角色、Beamer 模板和语义块样式，见 [主题与字体](themes-and-fonts.md#beamer-主题作者接口)。
- `theme.json`（接管模式）：声明 `document_class` 后，外部主题拥有文档类、字体与页面装饰，HypoDoc 只把语义映射到主题声明的命令。字段见 [vsp-beamer 指南](vsp-beamer.md#l1-桥接)。

### 网页（L2）

`web/theme.json`（或 `components.json` 的 `web` 段）可选字段：

| 字段 | 作用 |
| --- | --- |
| `styles` | 追加的样式表（相对 `web/`）；缺省时自动使用 `web/theme.css` |
| `scripts` | 追加的脚本（ES module） |
| `widget_tag_prefix` | 为 `.web widget=NAME` 额外输出 `<PREFIX-NAME …>` 自定义元素，例如 `"si-"` |
| `exclude_globs` | 不复制到网页的主题文件 |
| `logo` / `logo_light` | 深色 / 浅色配色下的标识 |
| `palette` | 初始配色 `light` / `dark` |
| `incremental` | `true` 时 `::: incremental` 里的列表项在网页中逐条出现（Reveal fragment，`::: nonincremental` 里的除外）；默认 `false`。文档 frontmatter 的 `web: {incremental: …}` 优先于主题 |

控件宿主是 `<div class="hypo-widget" data-widget="NAME" data-…>`，内部 `.hypo-widget-fallback` 保留静态内容；`web/widgets/NAME.js` 存在时自动加载。运行时 `window.HypoDeck` 提供 `reveal`、`theme`、`setTheme()`、`widgets()`、`emit()`、`fit()`，并在宿主与自定义元素上派发 `hypo:enter` / `hypo:leave` / `hypo:theme`（同时派发兼容事件 `slideenter` / `slideleave`）。`data-fit="false"` 的页面不做自动缩放。

## 主要模块

| 模块 | 职责 |
| --- | --- |
| `convert.py` | Markdown → LaTeX（含接管模板注入） |
| `build.py` | PDF 构建、`build_tex` L3 直编、`_latex_environment` TEXINPUTS |
| `build_diagnostics.py` | 日志 → 诊断（`collect(log, tex)`），`blocking()` 决定 `--strict` |
| `html_render.py` / `web_slides.py` / `web_document.py` | L2 映射器与两种网页输出 |
| `audit.py` | PDF 几何与光栅审计 |
| `serve.py` | `preview` 与 `watch` |
| `themes.py` / `slide_resources.py` | 主题解析、`theme.json` 校验、资源快照 |
