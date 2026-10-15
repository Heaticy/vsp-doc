# HypoDoc for VS Code

Markdown 文档阅读预览，以及使用 Marp Core 的 Slides 实时预览。

- **HypoDoc: New Slides** 创建普通 Markdown 示例。
- 编辑器右上角 **H ▶** 图标、窗口底部 **HypoDoc 预览** 按钮直接打开侧边预览。
- 编辑器工具栏、编辑器／标签页右键和 Markdown 文件右键提供预览入口。
- 单页/连续预览、前后翻页、点击定位源码。
- **HypoDoc: Select Marp Theme CSS** 加载本地主题，包括 VSP-Marp 上科大主题及配套素材。
- **HypoDoc: Export Slides as HTML** 导出可离线查看的 HTML。
- 局部标记有问题时继续显示正文，提示默认折叠；单个块失败时保留原文。

Slides 使用 `marp: true` 或 `profile: beamer`；无需用户安装 TeX、Python 或 Node.js。LaTeX 导出仍走独立工具链，不承诺与 Marp 版像素一致。

Remote SSH / WSL / Container 中扩展运行在对应远端工作区。升级时移除已被替代的旧 **Hypo Markdown** 插件，只保留 HypoDoc 的预览入口。

VSP 主题不随包分发，需选择自己已有仓库中的 `dist/themes/*.css`。高级 DSL 和原始 HTML 布局没有全部实现；PDF 通过浏览器打印 HTML，不是内置 PDF 编译命令。

完整使用说明见仓库 [VS Code 指南](https://github.com/HypoxanthineOvO/HypoDoc/blob/main/Docs/vscode.md)。

本扩展包含 Marp Core、Marpit 和 KaTeX；对应许可随安装包提供。第三方主题和学校素材保留各自条款。
