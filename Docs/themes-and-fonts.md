# 主题、封面与字体

主题和模板怎么选见[模板与主题](../Skills/hypodoc/references/themes.md)，frontmatter 字段的完整列表见[语法参考](../Skills/hypodoc/references/syntax.md#frontmatter)。本页补充排版细节。

## Book 与 Article

| | `profile: article` | `profile: book` |
| --- | --- | --- |
| 标题区 `title_layout` | `inline`：首页标题区，正文紧接 | `cover`：独立封面 |
| 目录 `toc` | 关 | 开（罗马页码，正文从 1 编号） |
| 一级标题 | 节，连续排版 | 章，另起新页 |

`title_layout` 可选 `inline` / `cover` / `none`。`cover: true` 是开启封面的兼容写法，与 `title_layout` 同时写时必须一致。article 开启 `toc: true` 时目录与正文连续排版。

## 封面

`cover_layout` 选结构，`cover_image` 给相对路径的图片。省略时用主题默认：`classic-readable` 为 `integrated-art`，`course-notes` 为 `notebook`，`professional-doc` 为 `editorial`，其余为 `plain`。article 要用封面还需 `title_layout: cover`。

| `cover_layout` | 结构 | 适合 |
| --- | --- | --- |
| `plain` | 纯文字 | 草稿、极简文档 |
| `notebook` | 网格与曲线矢量图 | 课程笔记 |
| `editorial` | 蓝灰几何矢量图 | 正式技术文档 |
| `paper-ink` | 纸墨留白、大标题 | 阅读笔记、安静的书稿 |
| `info-panel` | 信息面板与强调线 | 复习资料、指南、作业包 |
| `top-title-image` | 上方标题，下方图片 | 标题清晰度优先的书稿 |
| `full-bleed-card` | 满版图片，文字放在卡片上 | 图片丰富、无留白区 |
| `integrated-art` | 满版插画，文字直接排进留白 | 图片已预留标题区 |
| `artwork` | 上部标题与署名，下部无文字插画 | 生成的无字背景图；必须给 `cover_image` |

封面文字都由 LaTeX 排版，可选中、可搜索。矢量封面不显示 `cover_image`。

## 文档字体

| 角色 | 首选 | 后备 |
| --- | --- | --- |
| 拉丁正文 | TeX Gyre Pagella | Latin Modern Roman |
| 中文正文 | Noto Serif CJK SC | FandolSong |
| 数学 | TeX Gyre Pagella Math | Latin Modern Math |
| 拉丁代码 | Cascadia Mono | Latin Modern Mono |
| 中文代码 | Noto Sans Mono CJK SC | FandolFang |
| 无衬线 | TeX Gyre Heros / Noto Sans CJK SC | Latin Modern Sans / FandolHei |

标题、Box 标题、页眉页脚沿用正文家族，用字重和字号区分层次。覆盖字段：`mainfont` `cjkfont` `mathfont` `monofont` `sansfont` `titlefont` `cjktitlefont`，只写字体家族名。显式指定的字体找不到时构建失败；省略时才使用后备。`mathfont` 必须是 OpenType 数学字体。构建不会下载字体。

## 幻灯片字体

幻灯片字体由主题选择正文、展示和数学角色，详见下方[主题作者接口](#颜色与字体)。`font_preset: preferred`（默认）按角色寻找本机字体，再用 TeX Live 字体后备；代码字体依次尝试 Consolas、Cascadia Mono、Menlo、Inconsolata，中文有 Fandol 后备。`font_preset: portable` 的拉丁字体只用开放字体，便于跨机器使用。实际使用的后备字体会出现在构建诊断 `FONT_FALLBACK` 中。

## 版面字段

- `paper`：`a4` / `letter`；`hypodoc build --paper` 优先。
- `fontsize`：`10pt` / `11pt` / `12pt`，默认 11pt（sheet 默认 10pt）。
- `line_stretch`：1.0–1.6。
- `box_density`：`compact` / `normal` / `comfortable`，只调语义块留白。
- `accent`：六位十六进制色，如 `"#245B69"`。
- `resource-root`：文档目录下的素材目录，图片先在这里查找。

字体变化会影响换行与分页，换字体后应重新看一遍 PDF。

## 外部幻灯片主题

课程仓库可以维护一个主题目录，让多份讲义共用。目录必须包含 `theme.tex`（样式覆盖）或 `theme.json`（接管模式），其余文件可按需放图片、PDF 和子 `.tex`。`theme` 的路径规则见[语法参考](../Skills/hypodoc/references/syntax.md#frontmatter)；路径相对于源 Markdown 所在目录，CLI `build --theme` / `convert --theme` 也按这个目录解析，并覆盖 frontmatter。中文和空格目录均可用。

例如，讲义选择 `theme: ../../主题/si100b-circuit`，主题目录里放 `theme.tex`、`assets/logo.pdf` 和 `parts/header.tex`。构建会只读主题源目录，在临时目录中使用快照；`convert` 则在输出 TeX 旁导出 `hypodoc-resources-<内容摘要>/`，共享层放在目录根部，整个外部主题的文件放在 `theme/` 下。移动 TeX 时连同资源目录一起移动，在 TeX 所在目录编译即可，原主题目录无需保留。

主题内所有素材与子文件使用 `\HypoThemeDir` 前缀。它指向主题副本的根目录，没有末尾斜线，子 `.tex` 中也继续用同一个根目录：

```tex
\includegraphics[width=12mm]{\HypoThemeDir/assets/logo.pdf}
\input{\HypoThemeDir/parts/header.tex}
```

HypoDoc 不改变 TeX 的当前目录，也不替主题设置全局 `\graphicspath`，Markdown 自己的图片路径仍按原规则处理。主题目录与其内容不允许软链接，也不接受 FIFO 等特殊文件；导出目录已有内容被改动或换成软链接时会报错，保留现有文件。修订源主题会生成新的摘要目录。

最小示例见 [slides.md](../Examples/external-theme/slides.md) 和 [theme.tex](../Examples/external-theme/主题/minimal/theme.tex)。在仓库根目录运行：

```sh
uv run hypodoc build Examples/external-theme/slides.md --strict -o build/external-theme.pdf
uv run hypodoc convert Examples/external-theme/slides.md -o build/external-theme.tex
# 可在 build/ 中运行 latexmk -xelatex external-theme.tex
```

### theme.json 接管模式

`theme.tex` 只在 HypoDoc 的 `ctexbeamer` 底座上覆盖样式。若外部主题自带完整的文档类、字体和页面装饰（例如 vsp-beamer），在主题目录放 `theme.json` 并声明 `document_class`：HypoDoc 改用薄接管模板，不再加载自己的字体（除非 `manage_fonts: true`），并把封面、节页、结束页和语义块映射到主题声明的命令。`texinputs` 中的目录在构建时加入 `TEXINPUTS`，因此主题仓库无需复制。完整字段与示例见 [vsp-beamer 指南](vsp-beamer.md#l1-桥接)。

接管模式下只有 `theme.json`、`theme.tex` 与 `files` 声明的文件进入资源快照。`theme.json` 字段写错（未知块名、不存在的目录、非法环境名）时构建直接失败。

### 叠加在内置主题上：`base`

外部主题只想换课程名、页脚或校徽、其余沿用某个内置主题时，在 `theme.json` 写 `{"base": "tech"}`（值为任一内置幻灯片主题），同目录仍放 `theme.tex`。构建先加载内置主题，再加载外部主题的 `theme.tex`；内置主题的资源和外部主题目录一起进入快照。`base` 不能与 `document_class` 同用。

## tech 主题

`theme: tech` 是 VSP-Beamer `tutorial-tech` 的 HypoDoc 版：PDF 直接加载随包的 `beamerthemetutorial-tech.sty` 与 `beamerthemeVSP.sty`，标题栏、电路装饰、校徽、页脚、卡片与参考 PDF 一致。frontmatter 的 `palette: dark`（默认）或 `palette: light` 选择深浅两版；其他主题写 `palette` 会报错。

- 字体：西文 Latin Modern Sans，等宽 Latin Modern Mono，中文 Noto Sans CJK SC，只用 Regular 与 Bold。Latin Modern 缺的符号（≥、⊕、→、希腊字母等）交给 Noto Sans CJK SC；三者都没有的 ✗ 用线条画出。
- 页脚为「短标题 | 短副标题 …… 页码」，取 `short_title`、`short_subtitle`（缺省用 `title`、`subtitle`）；封面可显示 `email`。
- 行内代码与正文同号，中文与代码之间的空格保留；代码块用 tech 的 listings 字号。
- 语义块画成 tech 的卡片，颜色随块种类。

## 双目标语义构件接口

外部主题可在 `theme.tex` 旁放 `components.json`，在 `web/` 放网页样式、字体、图案和 `widgets/`。HypoDoc 负责解析 Pandoc 原生 div/span、分发目标与复制资源；主题负责构件名称、版面和视觉。没有 `components.json`、也没写目标显隐块的旧文档走原来的 PDF 路径。

最小注册例：

```json
{
  "version": 1,
  "components": {
    "caption": {
      "latex": "{\\small ${content}\\par}",
      "html": "figcaption"
    },
    "paper": {
      "html": "article",
      "variants": {
        "photo-with-citation": {
          "latex": "\\centering ${image}\\par ${title}\\quad ${venue}",
          "html_template": "<figure>${image}</figure><h3>${title}</h3><p>${venue}</p>",
          "slots": [
            {"key": "image", "class": "photo", "index": 0, "mode": "image"},
            {"key": "title", "class": "statement", "index": 0, "mode": "inline"},
            {"key": "venue", "class": "description", "index": 0, "mode": "inline"}
          ]
        }
      }
    }
  }
}
```

- `${content}` 是该块的正文；其余占位符来自该块属性和主题 `defaults`。普通文字会先转义，LaTeX 模板是可信主题代码。
- `variants` 由正文的 `layout` 选择，未写时选 `default`。同一形状复用同一个预设，字体、间距和排版命令留在模板里。
- `slots` 从直接子 div 取语义字段；`class` 选类名，`index` 从 0 数。`mode=inline` 渲染正文行内内容，`blocks` 渲染代码或多个块，`image` 在 PDF 渲染图片内容、网页渲染完整图片构件，`attribute` 取 `field` 指定的属性。缺失字段输出空串；`before` / `after` 只在 PDF 字段非空时附加，适合可选图注或注释。
- `html` 选 HTML 标签，默认 `div`；`html_template` 可用同一组 slot 和块属性重新分组。不要把课程文字写进主题模板。
- 图片视口可由主题预设的 `photos` 列表给出，例如 `{"viewport":{"width":"516px","height":"240px","--crop-x":"-36px","--crop-y":"-60px"}}`。正文仍引用原图，不必另存低分辨率裁图。
- `html_asset` 插入主题相对路径的图形，PDF 会在网页构建时转成 SVG。主题图形与 Markdown 图形均保留矢量。

网页样式入口是 `web/theme.css`（或 `web/theme.json` 的 `styles` 列表）。每页是 `<section class="hypo-slide" data-section data-index data-total>`，内含 `.hypo-slide-header`（章节眉题、页标题、标识）、`.hypo-slide-body` 与 `.hypo-slide-footer`（短标题、页码）。画布按 `aspectratio` 固定，例如 16:9 为 1920×1080、4:3 为 1440×1080。网页设置项（`styles`、`scripts`、`widget_tag_prefix`、`exclude_globs`、`logo`、`logo_light`、`palette`、`incremental`）写在 `web/theme.json` 或 `components.json` 的 `web` 段，含义见[架构说明](architecture.md#外部主题与控件契约)。非控件内容溢出时等比缩小；控件页和 `data-fit="false"` 的页面不缩放。

`.web widget=NAME` 输出通用宿主 `<div class="hypo-widget" data-widget="NAME" data-…>`，内含静态回退 `.hypo-widget-fallback`。`web/widgets/NAME.js` 存在时自动以 ES module 加载。主题若设置 `widget_tag_prefix`（例如 `"si-"`），宿主内还会输出 `<si-NAME …属性… hidden>`；该元素注册后才显示并隐藏回退。运行时 `window.HypoDeck` 派发 `hypo:enter`、`hypo:leave`、`hypo:theme`，以及兼容事件 `slideenter` / `slideleave`。各控件独立于 HypoDoc 发版。

TikZ 的导言入口是 `web/diagram-preamble.tex`，相对于临时编译目录里的 `theme/` 引用主题文件。HypoDoc 添加 `standalone` 文档类和 `document` 环境，再把每张图编译为 SVG；主题导言不写这两层包装。图形构建需要 XeLaTeX 与 `pdftocairo`。

## Beamer 主题作者接口

内置主题和外部主题使用同一套接口。主题文件是导言区片段，不写 `\documentclass` 或 `\begin{document}`。**必须提供的是普通文件 `theme.tex`；没有必须重新定义的宏或颜色**，共享层已有可编译的默认值。主题通常会指定三种基础颜色、字体角色和 Beamer 模板。

### 加载顺序与共享层

1. 模板加载 `ctexbeamer`（10pt、顶部对齐、比例取自 `aspectratio`）、TikZ、graphicx、tabularray、booktabs、longtable、array、calc、listings、amssymb、unicode-math、xparse 和 tcolorbox；TikZ 的 calc、positioning、fadings 库与 tabularray 的 booktabs 库可直接用。
2. 加载 `fonts.tex`，设置默认字号、列表、代码和页边距，再加载 `semantics.tex`，提供语义块、颜色默认值和页面钩子。
3. 加载主题；外部主题是 `\HypoThemeDir/theme.tex`，内置主题是包内 `<ID>.tex`。两种主题都已能调用共享接口，无需自行复制或再次加载共享文件。
4. 模板按 `number_figures` 确定图注是否编号，再调用 `\HypoApplyFonts` 与 `\HypoFinishColors`，最后设置标题、作者等元数据并注册章节钩子。页钩子应在执行时读取 `\inserttitle` 等命令，不要在主题加载时把其值展开存下来。

模板提供 `\HypoResourceDir`（共享资源根）、`\HypoThemeDir`（当前主题根）、`\HypoFontPreset`、`\HypoAnswerMode` 和 `\SchoolCoverLayout`。后者仅供 school 的封面选项使用。`\passthrough{内容}` 与 `\tightlist` 由模板提供，行内代码无需主题补宏。

### 颜色与字体

| 名称 | 默认值 / 用法 |
| --- | --- |
| `ThemeAccent` | 主强调色，默认 `3A5A80` |
| `ThemeInk` | 正文墨色，默认 `25303D` |
| `ThemePaper` | 页面底色，默认 `FFFFFF` |
| `ThemeMuted` | 次要文字色，默认 `ThemeInk!65!ThemePaper` |
| `HypoColor<family>` | 语义块族颜色，未指定时用 `ThemeAccent` |
| `HypoColor<kind>` | 某一种语义块的颜色；存在时优先于族颜色 |
| `HypoTableHead` / `HypoTableHeadFg` | 表头底色 / 文字色，默认 `ThemeAccent!12!ThemePaper` / `ThemeInk` |
| `HypoTableRowHead` / `HypoTableStripe` | 行标题 / 条纹底色，默认 `ThemeAccent!7!ThemePaper` / `ThemeAccent!4!ThemePaper` |

用 `\definecolor` 或 `\colorlet` 覆盖颜色；模板在主题之后补齐未定义的可选颜色。Beamer 的普通文字、画布、结构、标题等颜色由主题用 `\setbeamercolor` 设置；改变 `ThemePaper` 后也应设置 `normal text` 和 `background canvas`。

字体入口为 `\HypoFonts{拉丁正文}{中文正文}{拉丁展示}{中文展示}{数学}`。拉丁角色可选 `Termes`、`Pagella`、`Garamond`、`Sans`；中文角色可选 `Song`、`Hei`；数学角色同拉丁。默认是 `Termes/Song/Termes/Song/Termes`，模板在主题加载后统一应用。展示角色设置无衬线字体，具体字族可通过 Beamer 的 `family=\rmfamily` / `\sffamily` 选择。等宽字体由共享层选择。`font_preset: portable` 让拉丁字体使用开放字体；中文也有 Fandol 后备。

需要自定义角色时，定义 `\HypoLatin<角色>` 或 `\HypoChinese<角色>`（一个参数，接收 `\setmainfont` / `\setsansfont` 或 CJK 对应命令），数学角色定义无参数的 `\HypoMath<角色>`，再传给 `\HypoFonts`。需要完全自定字体应用时，可重定义 `\HypoApplyFonts`。

### 封面、章节页与页眉页脚

以下宏已由共享层定义，主题用 `\renewcommand` 覆盖。页面钩子负责生成完整的 `frame`；需要从页码排除时自行加 `[plain,noframenumbering]`。

| 宏 | 参数与触发条件 |
| --- | --- |
| `\HypoTitlePage` | 无参数；`title_page: true` 时在正文前执行，默认开启 |
| `\HypoSectionPage` | 无参数；`section_dividers: true` 时在 H1 章节开始执行，默认开启 |
| `\HypoSubsectionPage` | 无参数；`subsection_dividers: true` 时在 H2 小节开始执行，默认关闭 |
| `\HypoClosingPage{文字}` | 一个参数；设置 `closing` 时在正文后执行 |

钩子内可用 `\inserttitle`、`\insertsubtitle`、`\insertauthor`、`\insertinstitute`、`\insertdate`、`\insertsectionhead`、`\insertsubsectionhead` 和对应编号。`\HypoIfSubtitle{有副标题时}{无副标题时}`、`\HypoIfNonEmpty{内容}{非空时}{空时}` 和 `\HypoTwoDigits{整数}` 是共享辅助命令。

页眉、页脚和帧标题使用原生 Beamer 接口：`\setbeamertemplate{headline}`、`{footline}`、`{frametitle}`、`{title page}`，配合 `\setbeamerfont`、`\setbeamercolor`、`\setbeamersize`。可读取 `\insertshorttitle`、`\insertshortauthor`、`\insertframenumber`、`\inserttotalframenumber` 等 Beamer 插入项。模板会在主题之后注册 `\AtBeginSection` / `\AtBeginSubsection`，主题通过上述 Hypo 页面钩子定制分隔页。

### 语义块与表格

共享层定义所有 Hypo 语义环境。主题通过 tcolorbox 样式覆盖外观，按以下顺序应用：`hypo/before`（共享的块前间距）、`hypo/block`（基础样式）、`hypo/run-in`（仅 hint、answer、solution 的行内标题）、`hypo/family <family>`、`hypo/kind <kind>`。`hypo/block skip` 和 `hypo/block top skip` 分别设置普通间距和页首强制留白。

| family | kind |
| --- | --- |
| `note` | `note`、`info`、`checklist`、`rubric` |
| `objective` | `objective`、`deliverable` |
| `tip` | `tip`、`hint` |
| `warning` | `warning`、`requirement` |
| `task` | `task`、`question` |
| `summary` | `summary` |
| `answer` | `answer`、`solution` |

块内可用颜色 `HypoBlockColor`，以及 `\HypoBlockKind`、`\HypoBlockFamily`、`\HypoBlockLabel`、`\HypoBlockTitle`（作者标题或默认标签）和 `\HypoBlockGivenTitle`（作者标题，可为空）。需要完全重画时，用 `\RenewDocumentEnvironment{ThemeBlock}{m m +b}{...}{}` 接收 kind、标题、正文，并调用 `\HypoBlockSetup{kind}{标题}` 初始化这些值。保留上层 `HypoAnswer` / `HypoSolution` 的答案显隐处理；`\ifHypoShowAnswers` 也可读取当前状态。

表格的配色使用上述 `HypoTable*` 颜色，字体默认 `\small`；其他表格外观可用原生 tabularray 接口定制。
