# 文档大类、版式与起步模板

HypoDoc 的产品入口按文稿、演示、文告和事务文书组织。具体用途放在模板层；视觉风格由主题控制，不把每个题材都变成一种文档类型。

| 产品大类 | 组织方式 | 当前源文件配置 | 起步模板 |
| --- | --- | --- | --- |
| 文稿 | 章节和段落连续展开 | `profile: book` 或 `article` | `document`、`article`、`notes`、`report` 等 |
| 演示 | 按画面组织讲解 | `profile: beamer` | `slides`、`slides-short`（无封面的一两页）、`slides-dense`（密集图文混排）、`slides-topics`（H4/H5 分层主题） |
| 文告 | 向特定读者交代事项、背景和要求 | `profile: article`、`layout: handout` | 通用 `handout`；具体 `assignment`、`notice` |
| 事务文书 / Sheet | 围绕一件事务组织信息，供查阅、检查、确认、执行或留存 | `profile: article`、`layout: sheet` | 通用 `sheet` |

Book 和 Article 是文稿的结构选择。文告、Sheet 是产品大类，当前实现复用 Article，通过 `layout` 提供独立的默认版式；不会为了它们新增一套共享 Markdown 语法。

- **大类**决定主要使用方式。
- **版式**决定组织、分页、密度和方向。
- **模板**提供具体用途的起步内容。
- **主题**控制字体角色、色彩和装饰。

作业要求属于文告下的 `assignment` 模板，不等同于通用 Handout。结算单、交接单、检查表等用途可以由通用 Sheet 承载；当前不预置这些业务模板，也不内置财务计算。

## 文告

文告以交代清楚一件事为重心。文字、要求、注释、图片和例子可自由组合，不要求固定栏目或单页。

```sh
hypolatex init handout.md --template handout
hypolatex init assignment.md --template assignment
hypolatex init notice.md --template notice
```

`handout` 是白底通用起步模板；`assignment` 保留课程作业要求和古风样式；`notice` 提供通知用的起步内容。三者均使用 `layout: handout`。详见[文告指南](handouts.md)。

## Sheet

Sheet 是混合内容的事务文书，不是表格专用文档。段落、列表、表格、图片、补充说明和确认文字都可以出现；作者根据实际事项组织内容，不必填满预设栏目。

```sh
hypolatex init sheet.md --template sheet
hypolatex build sheet.md --strict
```

```yaml
---
title: 文书标题
profile: article
layout: sheet
theme: plain
orientation: portrait
---
```

默认竖版单栏、白底、宋体正文与标题，纯数值表格单元格使用已有代码字体；字体仍可通过既有字体设置调整。标题与正文同页，不自动添加封面或目录。PDF 正文默认 10 pt，可用既有 `fontsize: 11pt` / `12pt` 调整。章节不编号，表格复用已有 tabularray 样式和列布局，Sheet 的连续表格通过 `longtblr` 跨页并重复表头。金额可以用 Markdown 的右对齐列表示。

需要横向空间时使用 `orientation: landscape`；它仍然是单栏。第一版不提供自动双栏、自动切换方向或强制单页缩字号。Web 保持连续阅读，横版提示扩大阅读宽度，不承诺与 PDF 完全同页同换行。

## 编号说明与引用

相同说明只写一次。用现有 `.note` 块的稳定 ID 定义说明，在正文或表格中用普通 Markdown 内链引用它：

```markdown
| 项目 | 说明 |
| --- | --- |
| 第一项 | [说明](#note-common) |
| 第二项 | [说明](#note-common) |

# 说明

::: {.note #note-common}
这条共同说明只维护一次。
:::
```

在 Sheet 中，带 ID 的 `.note` 按出现顺序编号，内链显示为上标 `[1]`、`[2]` 等；重复引用共享编号，调整说明顺序后编号一起更新。说明区呈现为编号与正文，不额外重复服务名、冒号或卡片标题。编号由渲染器生成，源文件不需要手工维护数字。没有 ID 的 `.note` 继续作为普通提示块。

`.note` 的可选稳定 ID 已在共享规范中登记，并作为引用目标；正文和表格使用普通 Markdown 内链，块级引用可使用已有 `.ref`。Sheet 的编号和展示由渲染器负责，不新增脚注 DSL。说明内容的合并由作者完成，渲染器不会因两段文字相似而擅自合并。不要用编号说明表达尚未确认的事实；缺失、暂估和已确认的状态应在正文中明确。

## 中英文间距

中英文以及汉字与数字之间的间距是默认排版行为。Web 只调整可见文本，包括表格和行内强调；不改源文件、链接地址、代码或数学表达式。LaTeX 使用 xeCJK 的中西文间距。已有空格不会重复插入；代码和公式继续按原内容显示。

`layout`、`orientation` 是注册的渲染提示，参考规范通过 compatibility 模式将它们隔离到 sidecar；核心语义仍为 Article。Sheet 当前支持 `theme: plain`，拒绝未知方向、独立封面以及原始 HTML / TeX。
