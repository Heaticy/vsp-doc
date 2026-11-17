# HypoDoc 语法参考

普通 Markdown（段落、列表、粗体、链接、代码、公式、表格、图片）照常写。下面只列 HypoDoc 额外认识的东西，例子都可直接构建。

## Frontmatter

| 字段 | 取值 | 说明 |
| --- | --- | --- |
| `title` `subtitle` `author` `date` | 文本 | 标题区；`author` 可写列表 |
| `profile` `layout` | 由模板写好，保留即可 | `book` 长文 / `article` 短文 / `beamer` 幻灯片；layout 为 `cheatsheet` `handout` `sheet` |
| `theme` | 内置 ID；beamer 也可用外部主题目录路径，见 [themes.md](themes.md#外部幻灯片主题) | 必须与模板匹配；以 `./`、`../`、`/` 开头或含 `/`、`\` 的值按路径处理，相对源 `.md` 所在目录解析；目录必须有 `theme.tex` |
| `answer_mode` | `student`（默认）/ `review` / `teacher` | `student` 删除 answer、solution；另两种都显示 |
| `number_headings` | `true` / `false` | 标题自动编号开关 |
| `abstract` `course` `organization` | 文本 | 文档摘要、课程标签、机构 |
| `article_label` `short_title` | 文本 | 短文标题上方小标签、续页页眉 |
| `title_layout` `toc` | `inline`/`cover`/`none`；`true`/`false` | 标题区与目录；book 默认封面 + 目录，article 默认首页标题区 |
| `cover_layout` `cover_image` | 见 [themes.md](themes.md) | 封面样式与封面图 |
| `paper` `fontsize` `line_stretch` `accent` | `a4`/`letter`；`10pt`–`12pt`；1.0–1.6；`"#245B69"` | 文档版面与强调色 |
| `mainfont` `cjkfont` `mathfont` `monofont` | 已安装的字体名 | 文档字体覆盖，一般不写 |
| `orientation` | `portrait` / `landscape` | 仅 sheet |
| `title_page` `section_dividers` `subsection_dividers` | `true` / `false` | 幻灯片封面页、H1/H2 分隔页 |
| `aspectratio` `institute` | `"169"` `"43"`；文本 | 幻灯片比例（带引号）、署名单位 |
| `school_cover` | `standard` / `diagonal` | 仅 `theme: school` |
| `font_preset` | `preferred` / `portable` | 幻灯片字体；`portable` 只用开放字体 |

## 标题与编号

标题自动编号，标题文字里不写编号。确实要保留原文编号或不编号时加属性：

```markdown
## 第三章 {.manual-number}
## 附录 {.unnumbered}
```

标题以 `1.`、`一、`、`第三章`、`(1)` 之类开头而没有这两个标记时，构建会报错。

## 语义块

`::: {.名称 title="标题"}` 包住内容，`title` 可省。可用名称：提醒类 `note` `tip` `warning` `summary`；任务说明类 `objective` `info` `task` `requirement` `deliverable` `checklist` `rubric`。块里可放列表、公式、表格、代码。

```markdown
::: {.warning title="常见误区"}
步长越小并不意味着越准确。
:::
```

## 题目与答案

一道题用 `qa` 包住，必须有 `#id` 和 `kind`。里面放 `question`（恰好一个）、`hint`、`choices`、`answer`、`solution`。外层四个冒号，内层三个，选项组五个。

```markdown
:::: {.qa #ex-square kind="open" title="练习 1"}
::: {.question}
取 $f(x)=x^2$，计算前向差分。
:::
::: {.hint}
展开 $(x+h)^2$。
:::
::: {.answer}
$2x+h$。
:::
::: {.solution}
误差项为 $\frac{h}{2}f''=h$。
:::
::::
```

选择题用 `kind="single-choice"` 或 `"multiple-choice"`；每个 `choice` 带 `#id`，`answer` 的 `choices` 写正确项（多选用逗号分隔）。选项自动排成 A、B、C，答案处自动显示“参考选项：B”。

```markdown
:::: {.qa #ex-step kind="single-choice"}
::: {.question}
中心差分的最优步长约为？
:::
::::: {.choices}
::: {.choice #s8}
$10^{-8}$
:::
::: {.choice #s5}
$10^{-5}$
:::
:::::
::: {.answer choices="s5"}
平衡 $h^2$ 与 $\varepsilon/h$ 得 $\varepsilon^{1/3}$。
:::
::::
```

一份源文件出两版：`hypodoc build x.md` 是学生版，`hypodoc build x.md --answer-mode review -o x-answers.pdf` 是答案版。不需要答案的题目可以单独写 `::: {.question title="…"}`。

## 表格

普通 Markdown 表格直接写，对齐用 `:---` / `---:`。需要表题、编号或样式时套 `.table` 并给 `#id`：

```markdown
::: {.table #tab-methods kind="comparison" caption="两种差分公式"}
| 方法 | 截断误差 |
| --- | --- |
| 前向差分 | $O(h)$ |
| 中心差分 | $O(h^2)$ |
:::
```

`kind`：`default` `comparison` `checklist` `rubric`。普通文档还可加 `width="0.8"`、`density="compact"`，或在表格前放一个 `yaml` 代码块设列宽：`columns: [{width: 0.3}, {align: right}]`。不支持合并单元格。

## 图片

只显示图片用普通语法，alt 文字成为图注：`![误差曲线](assets/error.png){width=70%}`。需要编号、引用时用 `.figure`（空块）：

```markdown
::: {.figure #fig-error src="assets/error.png" caption="两种公式的误差" width="0.8"}
:::
```

`width` 可写 `0.8`、`80%`、`12cm`；普通文档还可加 `placement="H"` 固定在原位。`caption` 写纯文本。路径相对于 Markdown 文件，文件必须存在。

## 交叉引用

`figure`、`.table`、`question`、`note` 带 `#id` 后，可用块级 `ref` 单独成段生成“图 1”“表 2”“题 3”：

```markdown
::: {.ref target="fig-error"}
:::
```

正文句子里直接写“如下图”“比较表中”往往更自然。

## 代码与公式

代码用围栏并标语言；要展示含围栏的内容时，外层围栏比内层多一个反引号（内层 3 个，外层 4 个）。行内公式 `$...$`，独立公式 `$$...$$`，写标准 LaTeX 数学。

## 幻灯片

`#` 是章节，`##` 是小节，`###` 是一页的标题，每页内容前必须有 `###`。放不下时单独一行 `---` 续一页，沿用上一页标题（最多续 2 次）。不要封面时设 `title_page: false`，直接从 `###` 开始。语义块、`qa`、`.figure`、`.table` 同样可用。

```markdown
# 误差分析

### 截断误差

- 前向差分：一阶
- 中心差分：二阶
```

### 同一份源文件输出网页

```sh
hypodoc build slides.md --format html --output build/web/
python3 -m http.server --directory build/web/ 8000
# 浏览器打开 http://127.0.0.1:8000/
```

网页使用随 HypoDoc 分发的 Reveal.js 5.2.1（MIT），不加载 CDN。`###` 对应一页，`#` 提供章节眉题；封面由 `title_page` 控制。输出目录包含运行时、主题、原分辨率图片和构建时转成 SVG 的 PDF/TikZ 图，可整体复制到静态网站。交互控件是 ES module，本地预览需用 HTTP 服务；直接打开 `index.html` 可看静态回退内容。

#### 外部主题的语义构件

主题在 `components.json` 注册自己的类名。正文写内容，字体、颜色、留白和两端的排版由主题决定。例如一个课程主题可以提供论文页、图注、定义和多图预设：

````markdown
### Neural Rendering Hardware

:::: {.paper layout=photo-with-citation}
::: {.photo caption="(a) Rendering · (b) Accelerator · (c) Applications"}
![](assets/overview.png){width=95mm height=29mm}
:::

::: statement
ICARUS: our NeRF accelerator
:::

::: description
ACM TOG (SIGGRAPH Asia) 2022
:::

::: note
NeRF makes views of a 3D scene. An accelerator makes a task faster.
:::
::::
````

`layout` 选主题里的版面形状，例如 `two-up-with-note`、`photo-fact-right`、`three-up-with-statistics`。可复用图片宽高；不要在正文写字号、颜色、换行或间距指令。主题可以注册 `.photo`、`.crop`、`.card`、`.figure`、`.image-card`、`.level`、`.ladder` 等短类名；这些名称和预设属于该主题，HypoDoc 不内置课程构件。主题作者接口见 [主题、封面与字体](../../../Docs/themes-and-fonts.md#双目标语义构件接口)。

#### 网页交互与按目标显隐

```markdown
::: {.web widget=abstraction step=3 levelbar=0}
这里放同一页的静态图和说明，PDF 照常排版。
:::

::: {.web-only}
这段只出现在网页。
:::

::: {.pdf-only}
这段只出现在 PDF。
:::
```

PDF 去掉 `.web` 的外壳，保留内部内容。网页输出 `<si-abstraction step="3" levelbar="0">`，加载主题 `web/widgets/abstraction.js`；该模块自行注册 custom element。控件文件或注册缺失时仍显示块内内容。除 `widget` 外的属性原样传递；属性值指向现存本地文件时，构建会把文件复制到网页中相同的相对路径。

主题目录的 `web/widgets/` 就是注册表，HypoDoc 不包含课程控件。切页时控件收到 `slideenter` / `slideleave`；换深浅色时网页设置 `html[data-theme]` 和控件 `theme` 属性。相邻页相同 `data-id` 的普通元素由 Reveal 原生 auto-animate 过渡；custom element 内参与过渡的元素应放在 light DOM 中。

TikZ 可作为语义构件的内容保留为 `latex` 代码块；网页构建用主题 `web/diagram-preamble.tex` 单独编译并嵌入 SVG。LaTeX 图形的库、宏和色板由该导言提供。

## 文告与事务文书

notice、assignment、sheet 中标题不编号，重点用 `**粗体**`；块的属性只用 `title`、`#id`、`kind`、`caption`、`src`、`target`、`choices`。

Sheet 里相同的说明写一次：给 `note` 加 `#id`，在表格或正文中用 `[说明](#id)` 引用，渲染为上标 [1]，多处引用共用编号。

```markdown
| 器材 | 数量 | 备注 |
| --- | ---: | --- |
| 投影仪 | 2 | 当天归还 [说明](#n-return) |
| 话筒 | 4 | [说明](#n-return) |

# 说明

::: {.note #n-return}
活动结束当天下午 5 点前归还至 A 楼 201。
:::
```

## 速查表多栏

`layout: cheatsheet` 已把正文排紧；需要多栏卡片时用 `cheatsheet-grid`（`columns` 1–6）包住 `cheatsheet-cell`（`type`：`concept` `formula` `workflow` `keypoint` `example` `term` `warning` `note`；`span` 跨列）：

```markdown
:::: {.cheatsheet-grid columns="3"}
::: {.cheatsheet-cell type="formula" title="求导"}
$(x^n)'=nx^{n-1}$
:::
::::
```
