# VS Code：边写边看 Slides

这是现有 HypoDoc 扩展的新预览路线：普通文档继续使用阅读视图，声明 `marp: true` 或 `profile: beamer` 的 Slides 使用 Marp Core。不是 LaTeX PDF 的像素级预览。

## 安装与开始

在 VS Code 扩展面板的 `…` 菜单选择 **Install from VSIX…**，安装本轮提供的 `.vsix`。目前是本地预览版本，未上传 Marketplace。

Windows / macOS 通过 Remote SSH、WSL 或 Dev Container 打开远端文件时，HypoDoc 需要安装在对应的远端工作区。扩展声明为 `workspace` 类型，以便读取 Markdown 旁的图片和主题。安装或更新后执行 **Developer: Reload Window**。

1. 命令面板执行 **HypoDoc: New Slides**，或打开现有 Markdown。
2. 点击编辑器右上角 **H ▶** 图标打开预览；窗口底部还有带文字的 **HypoDoc 预览** 按钮，可直接点击。也可以右键 Markdown 编辑器、标签页或资源管理器中的 `.md` / `.markdown` 文件打开预览。
3. 修改文本，侧边自动刷新；不必先保存。预览绑定打开它时的文档，不跟随其他编辑器自动切换。
4. 使用“单页预览／连续预览”“上一页／下一页”；点击“定位源码”返回对应页的起始行。

打开 Markdown 源文件后，预览图标显示在**编辑器右上角**。此扩展不添加活动栏或专用侧栏。

文档预览显示 frontmatter 中的标题、作者和日期；正文标题支持强调、行内代码和公式。章节内链使用自然标题锚点（重复标题追加 `-1`、`-2`），也支持 `{#自定义ID}`；宽表格只在表格内部横向滚动，图片保持比例并限制在正文宽度内。双击标题、段落或代码可定位源码；HTTP / HTTPS 外链经 VS Code 在浏览器打开。

更新是否实际运行，可在 VS Code 的“输出”面板选择 **HypoDoc** 查看：`Activated` 记录加载版本和扩展路径，`Webview ready` 记录预览完成初始化。源码修改、VSIX 安装和当前窗口运行是三个不同状态，安装成功不能替代运行版本检查。

HTML 预览采用局部容错：未知指令保留内部内容，未闭合标记尽量显示已有内容，公式或图表失败局部降级。提示默认折叠，不替换整页正文。Slides 暂时无法排版时先以文档阅读方式保留内容，修正后自动恢复 Slides。预览不会把存在提示的源文件改成“验证通过”。

预览和 HTML 导出不需要 Node.js、Python、Pandoc 或 TeX 的用户级安装；运行时由 VS Code 扩展宿主提供。开发者构建扩展仍需要 Node.js/pnpm。

打开 Markdown **源码编辑器** 后，顶部图标和底部按钮会自动显示。顶部动作因窗口宽度收进 `…` 菜单时，仍可直接点击底部 **HypoDoc 预览**。

升级时应移除已被替代的 **Hypo Markdown**（`hypomarkdown.hypomarkdown-vscode`），只保留 HypoDoc 的入口，避免重复预览按钮。当前版本直接提供点击式预览，不需要配置旧插件的引擎路径。

```markdown
---
marp: true
size: 16:9
paginate: true
---

# 我的报告

作者 · 单位

---

## 结果

| 方法 | 准确率 |
| --- | ---: |
| 基线 | 85% |
| 我们的方法 | 92% |
```

`marp: true` 使用 `---` 分页；普通图片、列表、表格、代码和 KaTeX 公式由 Marp 渲染。`profile: beamer` 保留 AI 的 H1 章节／H2 子章节／H3 内容页规则，按元数据生成封面、章节页和续页。两种输入不应因 AI 润色而被擅自互换。此能力位于源码适配器，早期预览 VSIX 不会自动获得后续改动。

## 图片和内容块

本地图片路径以 Markdown 文件所在目录为基准。首次使用图片前请保存文档；未保存的文档可以预览文字，但无法定位本地图片。

```markdown
![w:480px #c](assets/chart.png)

::: {.figure src="assets/chart.png" width="60%" caption="图 1：实验结果"}
:::

::: {.warning title="问题 · Problem"}
这里是普通 Markdown 正文。
:::
```

- `w:480px` 沿用 Marp 的图片尺寸写法，`#c` 居中；不自动把 alt 文本变成 caption。
- `.figure` 支持 `src`、`caption`、`width`（百分比或 px），默认 80% 宽并保持比例。
- 支持 note/info/tip/warning/task/objective/summary 等内容块；标题作为小标签，不作为页面标题。
- `.table` 可控制 width、caption、kind、density；列宽等高级控制尚未映射。
- AI 文稿的图表 label 与 `.ref` 支持编号查找；普通手写不需要 `.ref`。缺失、重复或隐藏的目标会报错。
- 暂未实现的指令和属性会给出提示，不能把该预览视作完整 AI Writing DSL 的验收。
- 用户原始 HTML 不执行；不会完整兼容上游模板中手写的 `<div>` 分栏。布局标记映射是下一步，不影响当前基础 Markdown 使用。

## 复用 VSP-Marp 主题

在可信工作区中点击预览顶部“选择主题”，或执行 **HypoDoc: Select Marp Theme CSS**。

对于已经克隆的 VSP-Marp 仓库，选择：

```text
vsp-marp/dist/themes/tutorial-red-shtu.css
```

扩展识别该仓库结构，将 CSS 中的 COS 素材链接映射到该仓库自己的 `shared-assets/` 并嵌入，不访问 COS，不要求安装它的 CLI 或 Skill。若只有孤立 CSS 而没有配套素材，会明确报错，不输出缺图主题。

也可选择其他带 `/* @theme 名称 */` 声明的独立 Marp CSS；相对资源必须位于 CSS 所在目录内。暂不支持 `@import` 和远程资源。选择的主题仅在本次预览会话生效，重新打开需重新选择。

VSP-Marp 源码与学校素材没有复制进扩展安装包。接入加载能力不等于为第三方主题授予再分发许可。扩展附加了小范围默认规则：普通一级标题可见、表格单元格留白、HypoDoc 内容块，以及上科大页码/页脚避开底部装饰。

## 导出与限制

“导出 HTML”或 **HypoDoc: Export Slides as HTML** 会读取当前编辑内容，选择路径后保存。图片与已加载主题资源嵌入文件，可以离线打开；如有缺图/未支持属性，先提醒再由用户决定是否导出。

用浏览器打开 HTML 后打印为 PDF，使用背景图形、关闭浏览器自带页眉页脚，并确认页面尺寸/分页。16:9/4:3 页面尺寸写入打印 CSS。本版本没有内置浏览器安装器或一键 PDF 编译按钮；正式 LaTeX PDF 继续使用 `hypolatex build`。

预览提供画布越界提示，但不能检测所有背景装饰碰撞或不合理留白，不能替代人工查看 PDF。

## 安全与验证范围

- 文稿不运行脚本，也不能通过链接执行 VS Code 命令。
- 不请求外网图片/字体；公式字体随扩展提供。
- 本地图片拒绝绝对路径、目录穿越和符号链接越界，单个资源限制 10 MB。
- 主题必须由用户主动选择，且要求可信工作区。
- 本轮验证包含真实 Marp 渲染、VS Code API 模拟测试、构建后 Webview 的 Chromium 交互和离线 HTML/PDF 检查。真实 VS Code 客户端安装体验仍需本机试用确认。
