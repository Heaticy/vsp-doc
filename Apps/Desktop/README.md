# HypoDoc Desktop

离线 Markdown 编辑、实时预览与 Slides 演示。日常交互以内容优先、少打断为方向；当前仍是源码／预览编辑器，不是 Typora 式原位所见即所得编辑器。

## 日常操作

| 操作 | 快捷键（macOS 使用 Cmd） |
| --- | --- |
| 新建 | Ctrl+N |
| 打开文件／文件夹 | Ctrl+O / Ctrl+Shift+O |
| 保存／另存为 | Ctrl+S / Ctrl+Shift+S |
| 打印／Web PDF | Ctrl+P |
| 切换分栏／阅读 | Ctrl+\ |
| 演示翻页 | 左右方向键、PageUp / PageDown、空格 |
| 演示首页／末页 | Home / End |
| 退出演示 | Esc，或“Exit presentation”按钮 |

打开菜单也提供新建、打开文件和文件夹；更多菜单提供另存为、导入／导出 Markdown、打印和设置。

- 未保存状态根据当前内容与最近保存快照比较，而不是根据是否启用自动备份判断。
- 打开另一文件或新建前可保存、放弃或取消；保存失败、取消保存都不会替换当前内容。
- 保存过程中继续输入，新输入仍显示为未保存。关闭 Electron 窗口时，默认保留编辑；要先保存可选择“Keep editing”返回编辑器。
- 切换阅读模式、主题和行号保留编辑器、光标和撤销历史。打开不同文件则隔离撤销历史。
- 本地草稿是恢复备份，不是写回原文件；恢复的草稿会标为未保存。当前仍只备份最近一个草稿。
- 浏览器开发模式下“保存”是下载 Markdown 副本，不会覆盖用户磁盘上的原文件。

## 预览与导出

HTML 预览按块容错：未闭合代码块、语义块、未知属性、错误 frontmatter 都尽量显示当前内容，其余正文继续渲染。提示默认折叠；单个渲染组件失败时显示该块原文，修正后自动恢复。原始 HTML 作为转义文字显示，图片仍受本地资源限制，体积限制仍保留。

打印使用点击时的源文件快照，重新校验，不导出过期预览。打印在独立浅色画布中完成，不切换用户的编辑或演示模式；等待字体、图片和 Mermaid 完成，资源失败或超时给出错误。普通文档使用连续分页，Slides 使用固定 16:9 画布。系统打印窗口仍可覆盖纸张和缩放设置。

这里的 PDF 是 **Web 打印输出，不是 LaTeX 编译结果**。LaTeX 导出、Desktop/VSCode 两端渲染统一、磁盘外部修改同步、双向滚动联动、最近文件与多文档会话尚未在本轮实现。

Desktop 的本地图片路径映射仍需后续完善；出现图片占位或加载失败时，本轮打印会报错而不是把缺图成品当成成功。

## 开发与验证

在仓库根目录运行：

```sh
pnpm --filter @hypodoc/desktop typecheck
pnpm --filter @hypodoc/desktop test
pnpm --filter @hypodoc/desktop build
pnpm --filter @hypodoc/desktop dev
```

开发服务器运行在 `http://127.0.0.1:4317`。另一个终端运行浏览器测试：

```sh
python3 Apps/Desktop/test/playwright_polish.py
SKIP_VISUAL_DIFF=1 python3 Apps/Desktop/test/playwright_smoke.py
HYPODOC_SLIDES_SCREENSHOTS=Apps/Desktop/test-results/slides python3 Apps/Desktop/test/playwright_slides.py
```

需要 Python Playwright、其 Chromium 浏览器、Pillow，以及用于校验 PDF 的 Poppler `pdfinfo` / `pdftotext`。日常流程测试使用模拟宿主桥，覆盖取消／失败／并发保存；真实 Electron 关闭保护由宿主单元测试另行验证。截图、测试 PDF 输出到忽略的 `test-results`，不覆盖正式视觉基线。
