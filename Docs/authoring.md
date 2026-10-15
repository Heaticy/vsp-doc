# 写作指南

先用 `hypolatex init` 创建源文件，再替换成自己的内容；也可以[查看内置模板](../Renderers/LaTeX/src/hypolatex/resources/starters)。以下写法用于正文共享；主题、封面和紧凑排版在 PDF 与预览中可以有不同表现。

## 文档类型和主题

```yaml
---
title: 我的技术说明
profile: article
theme: tech-minimal
---
```

| 类型 | `profile` | 可用主题 |
| --- | --- | --- |
| 长文 | `book` | `plain`、`classic-readable`、`tech-minimal`、`warm-handbook`、`academic-clean` |
| 报告、题目、速查表 | `article` | 同上 |
| Slides | `beamer` | 推荐 `school`、`simple`、`nature`；旧 plain / minimal / shanghaitech / glass 继续兼容 |

PDF 文档另提供两个场景主题：`course-notes`（课程笔记）和 `professional-doc`（正式文档），均支持 `book` / `article`。它们统一中英文衬线字体、数学字体与页眉页脚，默认使用更宽松的 Box 和矢量封面；不要求 Web 预览呈现相同版式。

```sh
hypolatex init notes.md --template notes
hypolatex init report.md --template report
```

详细配置和设计边界见 [文档排版](../Renderers/LaTeX/docs/document-design.md)。

普通文档只需选类型和主题，不必设置字体、封面、色值。旧 `document_type` / `documentclass` 仅用于兼容已有文件，新文档用 `profile`，不要混写。

产品大类分为文稿、演示、文告与事务文书（Sheet）。具体用途放在模板层，样式放在主题层；详见[文档大类与模板](document-types.md)。

**短文直接用 `profile: article`**：默认首页标题／摘要与正文连续排版，不插入独立封面或目录。`init --template article` 创建短文，旧项目任务模板改用 `--template project`。`title_layout: cover` 可显式恢复整页封面，`toc: true` 可开启目录。Book 仍默认保留封面和目录。文档字体默认采用 Pagella＋Pagella Math＋Noto Serif CJK。

## 正文与提示块

通用文告使用 `init --template handout`，作业要求和通知分别使用 `assignment` / `notice`：它们仍是 Article，采用正式的 `layout: handout`，可选择 `ink-paper` 古风或 `plain` 白底主题。**粗体即重点**，不需要 HTML 或新行内标记。正文使用现有语义块和普通 Markdown，连续分页；详见[文告指南](handouts.md)。

事务文书使用 `init --template sheet` 和 `layout: sheet`，支持文字、列表、表格与编号说明混排，默认竖版单栏，可用 `orientation: landscape` 切换横版。相同说明用带 ID 的 `.note` 定义一次，在明细中用 `[说明](#note-id)` 共用编号引用。中英文间距默认由渲染器处理，不改动代码、数学表达式或链接地址。

常规标题、段落、列表、代码围栏、公式和 Markdown 表格可以直接使用。提示块使用显式的带花括号语法：

```markdown
::: {.note title="注意"}
这里是需要提醒读者的内容。
:::
```

常用块包括 `note`、`tip`、`warning`、`summary`、`objective`、`info`、`task`、`requirement`、`deliverable`、`checklist`、`rubric`。不要用未定义块名代替普通标题。

受控表格需要稳定标识：

```markdown
::: {.table #options kind="comparison" caption="方案比较"}
| 方案 | 特点 |
| --- | --- |
| 简短说明 | 快速阅读 |
| 完整报告 | 充分展开 |
:::
```

简单表格无需外层 `.table`。专用列宽、复杂密度或跨页设置见 [LaTeX 表格说明](../Renderers/LaTeX/docs/c3-authoring.md)，不要把这些扩展默认用于共享模板。

## 复习题与答案

`qa` 需要 `#标识` 和 `kind="open"`；`hint`、`answer`、`solution` 放在其中。嵌套使用不同长度围栏：

```markdown
:::: {.qa #question-one kind="open" title="练习"}
::: {.question}
这道题要回答什么？
:::
::: {.answer}
这里是答案。
:::
::::
```

默认 `answer_mode: student` 隐藏答案与解析。构建带答案版时：

```sh
uv run --project Renderers/LaTeX hypolatex build Renderers/LaTeX/src/hypolatex/resources/starters/review.md --answer-mode review --output build/review.pdf
```

`teacher` 也显示答案。CLI 参数优先于 frontmatter。

PDF 后端也支持 `kind="single-choice"` / `kind="multiple-choice"`：在 `.qa` 内使用 `.choices` 包住带 `#标识` 的 `.choice`，在 `.answer choices="选项ID"` 中指定答案（多选用逗号分隔）。输出按 A、B、C 排列；答案引用不存在的选项或单选题选中多项会报错，不静默忽略。完整例子见[文档排版](../Renderers/LaTeX/docs/document-design.md)。

## 图片

目录可以这样组织：

```text
my-document/
  document.md
  assets/
    diagram.png
```

在正文引用 `![流程图](assets/diagram.png)`。图片必须实际存在；不自动下载远程图片，不使用绝对路径或 `..` 越界。PNG / JPEG 是最直接的选择。进一步的图号与布局见 [图片说明](../Renderers/LaTeX/docs/figures.md)。

## Slides

使用 `hypolatex init slides.md --template slides --theme school` 开始。School 的 `school_cover` 可选 standard、diagonal；Simple 是简约细线，Nature 是摄影封面与浅几何正文。

只做一两页时，使用 `hypolatex init short.md --template slides-short`。它默认生成两页正文，不插入封面和章节分隔页；只要一页就删除第二个 `###` 及其内容。也可加 `--theme school` 或 `--theme nature`。

已有演示可在 YAML 中设置 `title_page: false`、`section_dividers: false`、`subsection_dividers: false`，然后直接从 `### 页面标题` 开始，不必写章节或总结页。`title` 仍可保留作文件元数据和主题页脚；HTML 预览与 PDF 都遵守封面开关。省略 `title_page` 时保留原有封面行为。

`font_preset: preferred` 优先本机首选字体，缺少时明确后备；`portable` 使用开放的 TeX 字体。构建不需要克隆上游主题或安装商业字体。

从 [beamer.md](../Renderers/LaTeX/src/hypolatex/resources/starters/beamer.md) 开始：

- `#` 是章节，`##` 是子章节，`###` 是一页内容的标题。
- 默认模板关闭章节分隔页，生成标题页和三页内容。
- 单独一行 `---` 可继续新的一页；新观点更推荐用新的 `###`。
- 一页保留一个主要观点，避免长段落和超宽表格。
- 导出是 Beamer PDF，不是 `.pptx`。`build --json` 返回真实编译警告，`--strict` 在溢出/缺字时失败；仍需检查实际页面。

详见 [Slides 参考](../Skills/LaTeX/references/slides.md)。

## LaTeX 专用能力

速查表模板使用 `layout: cheatsheet` 获得紧凑 PDF，但正文仍是共享写法。`cheatsheet-grid` / `cheatsheet-cell` 多栏扩展、精确图片位置、复杂封面及高级字体覆盖不属于默认跨端模板；确实需要时再查 [LaTeX 详细指南](../Renderers/LaTeX/docs/user-guide.md)，并接受查看端可能不支持。

## 高密度图文混排

使用 `hypolatex init mixed.md --template slides-dense` 创建无封面的图文混排演示。每个 `###` 页面内放一个 `.dense`，再用 `.panel` 将相关图片、描述、列表、公式或表格组织成组。页面说明也应放在一个图文组中；不要把正文放到 `.dense` 外。

```markdown
### 实验结果

:::: {.dense layout="auto" fontsize="7" gap="1.5" seed="0"}
::: {.panel #measurement title="测量结果" flow="auto"}
![](assets/result.png)

这里描述图中的现象。描述会实际换行测高，与图片一起排版。
:::

::: {.panel #comparison title="参数对照"}
| 项目 | 结果 |
| --- | --- |
| 条件 A | 待填写 |
| 条件 B | 待填写 |

表格会按所分配的列宽重新换行，不转成图片。
:::
::::
```

- `layout`：`auto` 在行、列和嵌套分区中搜索；`rows` 优先横向行带；`columns` 优先纵向分栏；`mosaic` 在分栏内继续横竖组合。按源码顺序保留阅读关系，不任意打散段落。
- `flow`：`auto` 在上下排、左右排和成对图注图片的同行排列中选择；`stack` 固定上下排；`beside` 固定左右排。左右排要求组内第一块是唯一一张图片或一张表格，后面跟描述。2–4 对连续的“图注段落＋图片”可自动同行展示；其他多图组合保留上下排，需要分别分配大小时用多个组。
- `fontsize`：组内正文的字号，单位为 TeX pt，默认 7，可设 4–14。HTML 按逻辑画布比例换算。布局搜索不会偷偷缩小文字或删除内容，也不会改图片内的字。
- `gap`：组间距离，单位 mm，默认 1.5，可设 0.5–6。`seed` 为 0–1000000 的整数，在接近最优的候选中稳定选取；同一输入和环境下结果可复现。
- `weight`：`.panel` 的面积偏好，默认 1，可设 0.25–4；它是软偏好，不保证某组一定比其他组大。

每页支持 1–24 个非空组。文字按实际字体、字号、宽度测量；图片等比缩放，先尝试较大尺寸，再寻找能放全内容的组合，最后利用剩余空间单独放大图片。标题、图注和描述保留为文本。算法使用有界搜索，不保证数学意义上的全局最优。

紧密排布默认采用适度居中：主题标题、图文组标题、图片及图注居中；表格占满所分配的组宽，公式按显示公式居中。排布和图片放大结束后，将组群整体居中于可用区域（有主题时在主题正文区内，无主题时在本页内容区内），不改变组间相对位置和阅读顺序。正文、列表及表格单元格仍按阅读需要对齐，不因图片居中而全部变成居中段落。

从使用方式看有三种，旧的平铺混排仍完整支持：

| 组织方式 | 写法 | 区域分配 |
| --- | --- | --- |
| 平铺图文混排 | `.dense` 内直接写多个 `.panel` | 全页统一排组，不要求 H4 主题 |
| 主题自适应混排 | H4 主题、H5 图文组，或显式 `.topic` | 外层按实测内容搜索大小与排列，各主题内部再次排组 |
| 固定主题网格 | 在有主题的 `.dense` 上指定 `columns`，可配 `column-weights` | 作者锁定外框，内部继续自动排组 |

这三种组织方式共用 `rows`、`columns`、`mosaic` 三类组间算法，`auto` 是自动比较选择入口。组内则有上下排、左右排和成对图注图片同行三种关系；后者由 `flow="auto"` 自动识别。主题外层的 3＋1、1＋3、非等宽两行、通高侧栏等是候选几何结构，不是另一套主题或必须手选的模式。

PDF 使用 XeLaTeX 测量，并支持 `simple`、`school`、`nature` 三种打包主题。因此含 `.dense` 的 `convert` 也需要 XeLaTeX；普通文档的 `convert` 依赖不变。HTML、Desktop 和 VS Code 在字体及图片加载后测量；HTML 导出只授权内置布局脚本的 CSP 哈希，不允许文档内容执行脚本。浏览器与 TeX 的字体和换行不同，两端可能选择不同布局，但必须保留同样的内容。

目前支持普通文字、列表、公式、独立图片和简单可编辑表格；暂不支持合并单元格、高级 `table-config`、代码块、脚注、原始 HTML/LaTeX、组内语义提示框及自动图表编号交叉引用。图片、表格的数字编号应明确写在图文组标题中。无法容纳时 PDF 构建失败并保留旧输出；浏览器显示完整回退内容和错误提示，不截断或悄悄拆页。HTML 打印前应等布局完成并确认无错误提示。

### 按主题分层：H4 保留主题归属，外层和内层共同排版

使用 `hypolatex init topics.md --template slides-topics` 开始。一页有多个主题时，在 `.dense` 内用四级标题划分主题，五级标题表示主题内的图文组。正文直接跟在 H4 后也可以，会成为该主题的介绍块。H5 下的图片、段落、列表和公式保持为同一组，不会被拆到其他主题。

```markdown
### 本页四个主题
::::::: {.dense fontsize="7" layout="auto"}
#### 平台
##### 设备与描述
![](assets/platform.png)

设备说明。
#### 温度
##### 测量结果
![](assets/temperature.png)
#### 模型
##### 功耗关系
$$P=C V^2 f$$
#### 结论
相关结论与下一步。
:::::::
```

先测量主题在不同宽度下的内容，再搜索外层结构和组内排法。外层候选包括三上一下、一上三下、不同宽高的两行分区、纵向分栏、通栏和多行排列；不会按主题数量默认等分。公式过宽或内容较高时，相关主题会参与争取更宽或更高的区域。整页同时评估图文实际占用面积、留白、横向内容的宽度需求、各主题的面积分配和阅读顺序。

外层也会尝试通高侧栏加右侧分区的递归切分。组内连续的“图注段落＋图片”配对可以自动横排，配对关系保持不变。评分会对同页图片面积过度失衡作软性惩罚，不设图片内部字号或绝对图片尺寸门槛。这是有界候选搜索，不能保证任意输入的数学全局最优。

默认 `topic-order="auto"` 保留首个主题的引导地位以及其余主题的相对次序，允许将一个较宽的主题后置为通栏，作为整合说明。需要严格按照源码顺序时设置 `topic-order="source"`；此时仍可搜索多行通栏结构，但不会交换主题。显式 `.topic #mechanism title="机制解释" after="compute,memory"` 可声明先后依赖；未知依赖或循环依赖会明确报错。依赖是硬约束，不通过标题关键词猜测逻辑。

`columns="2"` / `columns="4"` 和 `column-weights="3,2"` 保留为作者显式锁定网格的选项；未指定时默认自适应搜索。旧稿如果带有 `columns="2"`，删除它即可启用新的外层搜索。主题归属始终不变，任何内层排版都不能越过所选主题边界。`seed` 用于可复现的组内候选选择，外层根据实际测量结果确定。

支持最多 8 个主题，每页合计最多 24 个图文组。需要显式配置时可以在 `.dense` 里写 `.topic title="主题" layout="rows"`，并在其中写 `.panel` 或 H5；显式主题与 H4 简写不要混用。旧的平铺 `.panel` 写法仍可使用。

公式在最终渲染器中实测。XeLaTeX 先排公式与段落，再测整个组的盒子；公式审计另外记录常规公式的自然宽度、基线上高度与基线下深度，完整高度为两者之和，显示公式还包含上下留白。带 `\tag` 等复杂标记的公式以整个图文组的实测为准。浏览器等待数学字体就绪，测量 KaTeX 实际渲染边界。宽公式不能像段落一样任意断行；用 `aligned` 等结构显式换行，或调整主题宽度。不会拉伸公式、自动缩小公式字号或让它越过主题边界。
