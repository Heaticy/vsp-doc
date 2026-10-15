---
title: 图文混排汇报
profile: beamer
theme: simple
font_preset: portable
title_page: false
section_dividers: false
subsection_dividers: false
---

### 项目进展

:::: {.dense layout="auto" fontsize="7" gap="1.5" seed="0"}
::: {.panel #overview title="当前结论"}
这一段描述本页要传达的主要结论。文字会根据可用宽度重新换行，并与其他内容共同参与布局。

- 已经完成的工作。
- 仍需验证的问题。
:::

::: {.panel #results title="结果对照" flow="auto"}
| 项目 | 进展 |
| --- | --- |
| 平台搭建 | 已完成 |
| 数据采集 | 进行中 |
| 结果分析 | 待补充 |

表格与这段描述保持在同一组，可以上下排，也可以左右排。
:::

::: {.panel #next title="下一步"}
说明下一阶段的行动、负责人和预期结果。

在图文组中插入独立一行的 Markdown 图片即可参与混排。
:::
::::
