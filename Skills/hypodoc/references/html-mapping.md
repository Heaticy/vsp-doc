# L2：纯净 HTML 映射

`hypodoc build x.md --format html` 把同一份 Markdown 映射成干净的语义 HTML。无需改写源文件。

## 两种输出

| profile | 默认输出 | 形态 |
| --- | --- | --- |
| `beamer` | `<stem>-web/index.html` | 离线 Reveal.js 目录（`vendor/` 含 Reveal、KaTeX、`hypodeck.js`；`assets/` 含图片；`theme/` 含外部主题网页文件） |
| `book` / `article`（含 handout、sheet、cheatsheet 版式） | `<stem>.html` | 单个自包含 HTML（内联 CSS、KaTeX 字体、图片），手机 480px 可读 |

`--answer-mode`、`--allow-placeholders`、`--json` 与 PDF 构建相同。幻灯片含交互控件时用 `hypodoc preview <目录> --open` 通过 HTTP 打开。

## DOM 约定

| Markdown | HTML |
| --- | --- |
| `###` 一页 | `<section class="hypo-slide" data-section="章节" data-index="n" data-total="N">`，含 `.hypo-slide-header` / `.hypo-slide-body` / `.hypo-slide-footer` |
| 封面、章节页、结束页 | `section.hypo-cover[data-kind=cover]`、`section.hypo-divider[data-kind=section]`、`[data-kind=closing]` |
| `::: note` 等语义块 | `<aside class="hypo-block hypo-note" data-kind="note">` + `.hypo-block-title` + `.hypo-block-body` |
| `qa` 题目 | `<section class="hypo-qa">`；选项 `ol.hypo-choices[type=A]`；`- [x]` 轻量选择题同样识别 |
| `answer` / `solution` | `answer_mode: student` 时完全不输出 |
| `.figure` | `figure.hypo-figure` + 编号图注 |
| `.table` | `table.hypo-table.hypo-table-<kind>` + 编号表题；`yaml` 配置块不输出 |
| `cols` / `col`、`grid` | `.hypo-cols` / `.hypo-col`、`.hypo-grid` / `.hypo-cell` |
| `$...$`、`$$...$$` | `span.math.inline` / `span.math.display`，KaTeX 渲染 |
| TikZ 代码块 | 构建时转 SVG；工具缺失时显示源码 |
| 属性 `{key=value}` | 透传为 `data-key="value"` |
| `.pdf-only` / `.web-only` | 网页中去掉 / 保留 |

未知块保留内容并给出 `IGNORED_DIRECTIVE` 警告。

## 主题与控件

外部主题在 `web/theme.json`（或 `components.json` 的 `web` 段）中可选设置：`styles`、`scripts`、`widget_tag_prefix`（如 `"si-"`）、`exclude_globs`、`logo`、`logo_light`、`palette`、`incremental`。

`incremental: true`（主题设置，或文档 frontmatter 的 `web: {incremental: true}`，后者优先）让 `::: incremental` 里的列表项输出为 `<li class="fragment">`，翻页键逐条显示；`::: nonincremental` 里的列表照常一次显示。默认关闭，两个块都只输出普通 `<div>`。PDF 不受影响。

`::: {.web widget=NAME k=v}` 输出 `<div class="hypo-widget" data-widget="NAME" data-k="v">`，块内容在 `.hypo-widget-fallback` 中作为静态回退；`web/widgets/NAME.js` 存在时自动加载。设置了 `widget_tag_prefix` 时额外输出 `<PREFIX-NAME k="v" hidden>`，注册后才显示。

运行时 `window.HypoDeck` 提供 `reveal`、`theme`、`setTheme()`、`widgets()`、`emit()`、`fit()`；在宿主与自定义元素上派发 `hypo:enter`、`hypo:leave`、`hypo:theme`，兼容派发 `slideenter`、`slideleave`。页面属性 `{data-fit=false}` 关闭自动缩放。明暗配色由 `html[data-theme]` 控制，右上角 `◐` 切换。
