# Markdown → HTML 排版 Demo

这份样例不依赖 VS Code 界面，检查同一份正文在默认主题和 VSP 上科大主题中的实际输出。

## 主题规则

优先级：**文稿 `theme` → 项目 `defaultTheme` → 内置 `simple`**。程序显式传入的旧式 `themeCss` 仍作为宿主默认值兼容；文稿选择优先。未知主题报错，不静默回退。

- `simple` 是当前 HTML 路线的默认名，基于 Marp 的内置 default，并应用 HypoDoc 默认规则；不是 LaTeX Simple 的像素复刻。
- `school` 是项目为 `tutorial-red-shtu` CSS 注册的别名。不是任意机器天然存在的主题；生成目录的 `hypodoc.json` 和 `themes/school.css` 明确记录它。
- 两种产物的正文完全一致，School 版只额外设置 `theme: school`。

## 当前排版规则

| 项目 | 默认/可选行为 |
| --- | --- |
| 标题编号 | 内容页 H2 默认依次编号，封面 H1 不编号；`number_headings: false` 关闭。Beamer profile 对 H3 内容标题编号 |
| 普通图片 | 未给尺寸时使用 80% 宽、居中；`w:75%`/`w:480px` 指定宽度，`#l`/`#c`/`#r` 指定位置；不生成图注 |
| 增强图片 | `.figure width="60%" caption="…"`；宽度不再被主题额外缩到 95%，仍保留高度上限以容纳正文 |
| 图注编号 | 默认不编号；本 Demo 设置 `number_figures: true`，只给有 caption 的增强图片编号，原 caption 不必手写“图 1” |
| 表格 | 默认使用真正的 table 布局、80% 正文宽、居中；表头/表体统一 7px 12px 内边距 |
| 长字段 | 允许换行；第一列预留最小宽度，避免 Parser/Renderer 这样的短名称也被拆字 |
| 内容块 | 块标题是正文字号的 90%、600 字重；HTML 保留 warning/task 类型和原 ID |
| 正文 | 默认左对齐，避免英文词间距被拉大；主题内部特殊布局仍可按需设计 |

这些是当前候选默认值，不代表已经完成全部 AI Writing DSL 或任意主题兼容。

## 生成

开发环境执行：

```sh
# 不需要 VSP 仓库即可生成默认主题
pnpm exec tsx Examples/MarkdownHTMLDemo/build.mts

# 同时生成上科大主题；源码内不硬编码本机绝对路径
pnpm exec tsx Examples/MarkdownHTMLDemo/build.mts --vsp-root /path/to/vsp-marp
```

默认输出 `build/experiments/markdown-html-v2/`，含 Markdown、素材、主题快照、主题配置、HTML 和来源清单。VSP 的远程资源引用从用户指定仓库的 `shared-assets` 解析并嵌入；不下载、不发布学校素材。

已有主题快照后，不需要再次依赖原克隆：

```sh
pnpm exec tsx Examples/MarkdownHTMLDemo/build.mts \
  --theme-css build/experiments/markdown-html-v2/themes/school.css \
  --output build/experiments/markdown-html-rebuild
```

这是 Demo 构建入口，不是新安装器。正式共享主题代码和素材仍需遵守上游授权，快照仅作为本地复现产物。

## 浏览器验证

```sh
python3 Examples/MarkdownHTMLDemo/check.py build/experiments/markdown-html-v2
# 如果浏览器由环境单独提供：追加 --browser /path/to/chrome
```

验证两种主题各 7 页：实际块字号/字重、表格外框/行/单元格宽度、表格和普通图片的中心位置、增强图片宽度、图注/标题编号、网络请求、破图和画布越界，并生成 PDF。

检查必须包含实际行/单元格，不能只测 table 外框：某些主题将 table 设置为 block，外框正确而内容仍偏左。图片尺寸和居中也必须量实际元素，不能只检查源代码中的 CSS 字符串。

Remote 用户看对话中的翻页预览或 PDF；HTML 源文件保留为构建和交付材料，不把编辑器打开 HTML 当作渲染预览。

## AI 结构示例

`AI-Demo.md` 保留 `profile: beamer` 的已有结构，演示自动封面/章节页、继承标题的续页、图片/表格引用、学生版答案隐藏，以及单页保留手写编号。使用随附的 `assets/chart.png`，同一份源文件可用于当前 LaTeX Slides 主题和 Marp AI 适配器。

```sh
pnpm exec tsx Examples/MarkdownHTMLDemo/build.mts --ai
hypolatex build Examples/MarkdownHTMLDemo/AI-Demo.md --strict
hypolatex build Examples/MarkdownHTMLDemo/AI-Demo.md --answer-mode review --output build/ai-review.pdf --strict
```

这些示例不是要求手写用户采用完整 DSL。图注的区别是：手写 Marp 的 `![说明](图.png)` 通常只有替代说明；原 AI/Pandoc 独立图片沿用旧图注语义。新增强图注用 `.figure caption="…"` 明确表达。
