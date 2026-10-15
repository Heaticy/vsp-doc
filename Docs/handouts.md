# 文告：作业单、课程通知与短说明

文告沿用 HypoDoc Markdown，不是一种 HTML 写作模式。作者只维护元数据、标题、正文、表格、图片和已注册的语义块；字体、重点颜色、背景留白和分页由渲染器负责。

## 开始使用

```sh
hypolatex init assignment.md --template assignment
hypolatex build assignment.md --strict

hypolatex init notice.md --template notice
hypolatex build notice.md --strict
```

- `handout` 是通用文告起步模板，使用 `profile: article`、`layout: handout`、`theme: plain`。
- `assignment` 是文告下的作业要求模板，采用 `theme: ink-paper`，保留课程标签、提交要求和示例结构。
- `notice` 起步模板使用同一文告版式，主题为白底 `plain`。
- 目前文告支持这两个主题，不把未知主题静默替换为默认样式。
- 仍走正式的 Pandoc → HypoDoc filters → LaTeX → PDF 构建，非浏览器打印；不要求 Node.js 才能生成 PDF。

## 作者写什么

```markdown
---
title: 第一次作业提交要求
subtitle: 先定主题，再列提纲
profile: article
layout: handout
theme: ink-paper
course: 古代文学与现代风华
date: "2026"
number_headings: false
---

::: {.info title="提交信息"}
- **截止时间**：2026 年 10 月 10 日 24:00。
- **提交方式**：课程云盘。
- **文件命名**：学号 姓名 第一次提纲。
:::

# 提纲需要写些什么？

1. 题目与选题理由。
2. 写作思路。
3. 参考资料和希望讨论的问题。

::: {.requirement title="提交前请确认"}
**正文也请写上姓名。**
:::

# 案例

先说明这个例子展示什么，再给出案例和老师的建议。

::: {.note title="写作建议"}
把研究范围收小一点，再展开论证。
:::

![面批地点](assets/map.png)
```

图片文件要实际存在。需要明确图注或交叉引用时使用既有 `.figure` / `.ref`，不需要 `screenshot`、`portrait`、`landscape` 等样式类。

**粗体就是重点。** 文告主题统一渲染 Markdown `**粗体**`；古风主题使用深红色加粗，普通标题保持墨色。不新增 `==重点==` 或行内颜色语法，不把信息重要性编码为 HTML/CSS。

## 分页与图片

正文按章节连续组织，不写 `<!-- page -->`，不为了每张 A4 重新重复标题。LaTeX 根据字号、内容和图片自动续页：文告不是强制“一切塞进一页”。长文会自然生成多页；目前没有“必须单页”的自动压缩或重写功能。

古风背景是包内的不透明图像，整幅放置。图画从约页面高度的 80% 以下开始；文告的底部安全页边距将正文留在图画上方，不裁掉山峰或用白色遮罩盖图。白底通知不保留这块装饰用的大页边距。

`.figure` 图片保持完整宽高比，按正文宽度和页面可用高度缩放，不裁切；高度很大的截图可单独续到下一页。若原图字小，仍应保留原图供放大阅读，不擅自以摘要取代。首版不承诺 Web 与 TeX 逐像素同页同换行。

## Web 预览与离线 HTML

Desktop / VS Code 使用的共享 `render-web` 已识别文告配置。文档的白底、字体角色与强调色不随宿主深色模式变成深色背景；Web 是连续阅读布局，PDF 是分页布局。

源码开发环境还提供正式的离线导出入口：

```sh
pnpm --filter @hypodoc/render-web export:handout /absolute/path/assignment.md /absolute/path/assignment.html
```

它实际调用 `parser-core → render-model → render-web`，不是另一个解释 Markdown 的临时模板。源文件校验失败、图片缺失或越界时不替换现有 HTML；PNG/JPEG/WebP 图片与样式嵌入成品，可离线分享。生成的 HTML 是输出，不是作者继续维护的源文件。Web 运行时无需执行脚本，导出设置内容安全策略阻止外部请求。

当前宿主不新增“一键长图”按钮；连续 Web 输出可作为截图工具的输入。本次课程交付的长图来自这一正式 Web 输出，不使用私人 HTML 样式类。

## 规范与校验边界

- `profile: article` 和 `.info`、`.requirement`、`.note`、`.figure` 等语义不变。
- `layout: handout`、`theme: ink-paper`、`course`、`number_headings` 作为显式注册的渲染提示，经参考工具的 `compatibility` 模式验证并隔离到 sidecar，不进入核心语义。
- `course` 是显示用课程标签；`number_headings` 接受布尔值。不要给元数据任意增加 CSS 或脚本。
- 文告构建拒绝原始 HTML/TeX、私有块名和未登记的块属性；代码块中的示例文本保持字面内容。
- LaTeX 内置的块词汇快照从 Spec 注册表投影生成，并有漂移测试；它是能力保护层，不是新的共享规范。完整参考校验仍由 Spec 提供。

## 回归检查

```sh
python -m pytest tests/unit/test_handouts.py tests/integration/test_handout_rendering.py
pnpm --filter @hypodoc/parser-core test
pnpm --filter @hypodoc/render-model test
pnpm --filter @hypodoc/render-web test
```

第一条从 `Renderers/LaTeX` 运行，其余从仓库根目录运行。回归包括：原生模板、旧 Article 行为、粗体强调、保留已有输出、代码字面内容、资源边界、规范词汇同步及 Web/LaTeX 背景一致性。最终用户文档还需检查实际 PDF 与长图。
