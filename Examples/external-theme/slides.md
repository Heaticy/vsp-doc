---
profile: beamer
title: 外部主题最小示例
author: 课程组
institute: 示例课程
theme: ./主题/minimal
font_preset: portable
closing: 欢迎讨论
---

# 共享主题

### 主题与内容

同一目录可以供多份讲义共用，源文件只需设置 `theme`。

::: {.note title="主题接口"}
字体、语义块与页面钩子由共享层提供默认值；主题只覆盖需要改变的样式。
:::

### 行内代码

直接写 `signal_a & signal_b`，无需额外的 LaTeX 兼容宏。
