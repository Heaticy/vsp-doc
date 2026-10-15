# VS Code 预览

> 已冻结：代码保留，不随 1.0 发布、不进 CI。它是 HTML 预览，与 `hypodoc build` 生成的 PDF 不是同一套排版，高级标记没有全部支持。

## 安装与使用

在扩展面板的 `…` 菜单选择 **Install from VSIX…** 安装 `hypodoc-vscode.vsix`（未上架 Marketplace）。通过 Remote SSH / WSL / Dev Container 编辑时，需装在远端工作区。

1. 打开 Markdown 源码编辑器，点击右上角 **H ▶** 或底部 **HypoDoc 预览**；也可右键 `.md` 文件打开。
2. 编辑时预览自动刷新，不必保存。
3. 可切换单页／连续预览、翻页，点击“定位源码”跳到对应行。

`profile: beamer` 的文件按 H1 章节／H2 小节／H3 页面生成幻灯片预览；`marp: true` 的文件按 Marp 规则用 `---` 分页。两种写法不要互换。普通文档显示为阅读视图。

本地图片相对 Markdown 文件解析，需先保存文档。`.figure`、`.table`（宽度、图注、kind、density）、常见语义块和 `.ref` 有对应显示；未支持的标记会给出提示并保留内容。

## 主题与导出

**HypoDoc: Select Marp Theme CSS** 可选择本地 Marp 主题 CSS（需要可信工作区；仅本次预览生效）。选择 VSP-Marp 仓库的 `dist/themes/*.css` 时，素材从该仓库的 `shared-assets/` 嵌入。

**HypoDoc: Export Slides as HTML** 导出单个离线 HTML，图片和主题资源已嵌入。用浏览器打印为 PDF 时开启背景图形、关闭页眉页脚。正式 PDF 请用 `hypodoc build`。

预览不运行文档中的脚本或 HTML，不加载网络资源。
