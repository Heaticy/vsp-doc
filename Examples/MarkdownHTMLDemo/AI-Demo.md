---
title: AI Slides 结构与引用
subtitle: 保留既有写法，比较两条输出路线
author: HypoDoc
institute: 同源排版实验
date: "2026-09-22"
profile: beamer
theme: simple
size: 16:9
aspectratio: "169"
section_dividers: true
subsection_dividers: true
frame_title_inheritance_limit: 3
continued_title_style: subtle
number_headings: true
number_figures: true
answer_mode: student
font_preset: portable
---

# 结构与内容

## 页面生成

### 显式页面

封面来自 YAML，一级和二级标题表示章节，不被重新解释为普通内容页。

::: {.note title="保留结构"}
三级标题开始内容页；下面的分隔符产生续页，并继承当前标题。
:::

---

这是续页正文。原稿没有重复写三级标题，标题由程序生成。

### 图片与引用

::: {.figure label="fig:evidence" src="assets/chart.png" width="60%" caption="准确率示例，数据仅用于排版"}
:::

图片编号：

::: {.ref target="fig:evidence"}
:::

### 受控表格

::: {.table #tab:results kind="comparison" width="80%" density="compact" caption="两种方法的比较"}
| 方法 | 准确率 |
| --- | ---: |
| Baseline | 85.2% |
| HypoDoc | 92.8% |
:::

表格编号：

::: {.ref target="tab:results"}
:::

# 可见性与编号

### 问题与答案

:::: {.qa #quiz kind="open" title="思考题"}
::: {.question label="q:check"}
为什么不能只通过“编译成功”判断排版正确？
:::
::: {.answer}
ONLY_TEACHER_ANSWER：还需检查图表、页序、溢出和内容可见性。
:::
::::

学生版不应包含答案正文；将 YAML 的 answer_mode 改为 review 后显示。

### 9. 手写编号示例 {.manual-number}

本页显式保留作者的编号，不再叠加自动编号。

公式：$E=mc^2$。

```python
def verify(source):
    return check_structure(source)
```
