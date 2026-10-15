---
marp: true
size: 16:9
paginate: true
header: HypoDoc · Markdown 排版实验
number_figures: true
---

# 普通 Markdown，也能排好

一份源文件，检查标题、表格、内容块、图片与公式。

- 不写主题时使用默认样式。
- 通过 `theme: school` 选择上科大样式。
- 内容和控制信息分开，正文不需要改写。

---

## 表格：宽度、表头与对齐

普通 Markdown 表格，默认占正文宽度的 80%，整体居中。

| 方法 | 分组 | 准确率 |
| :--- | :---: | ---: |
| Baseline | 对照组 | 85.2% |
| HypoDoc | 实验组 | 92.8% |

表头和表体使用同一套单元格留白。数值仅为排版示例。

---

## 宽表与中英文混排

Readable text should keep natural word spacing rather than stretch every line to both edges.

| 模块 | 说明 | 输入 | 输出 |
| :--- | :--- | :--- | :--- |
| Parser | 保留普通 Markdown 和可选控制信息 | handwritten-source.md | structured-document.json |
| Renderer | 根据主题布局，检查文本和图表 | structured-document.json | presentation-output.html |

长字段允许换行，不挤进相邻单元格。

---

## 内容块：标签从属于正文

::: {.warning #problem title="问题 · Problem"}
块标题比正文小一档；不能只改 CSS，还要检查最终计算字号。
:::

::: {.task #challenge title="挑战 · Challenge"}
在保留主题布局的同时，让控制标记具有明确、稳定的含义。
:::

---

## 普通图片：不需要专用容器

![w:75% #c](assets/chart.svg)

这里使用普通图片语法，只增加宽度和居中标记；没有自动图注。

---

## 增强图片：独立的图注与宽度

::: {.figure src="assets/chart.svg" width="60%" caption="两种方法的准确率对比，数据仅为示例"}
:::

宽度以正文区域为基准；开启 `number_figures` 后，图号自动生成。

---

## 代码、公式与结构保留

公式：$E=mc^2$。代码缩进和内容保持不变。

```python
def render_document(source, theme="simple"):
    return renderer.render(source, theme=theme)
```

这份 Demo 只用于检查 Markdown 到 HTML 的映射，不依赖编辑器按钮。
