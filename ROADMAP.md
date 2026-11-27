# Roadmap

## 2.0（进行中）

- 1 套薄底座（共享语义核、优雅降级、统一诊断）× 2 大体裁（Doc / Slides）× 3 层深度（L1 Markdown→PDF、L2 纯净 HTML、L3 `.tex` 直编）。
- 外部主题三种接入：`theme.tex` 样式覆盖、`theme.json` 接管（vsp-beamer）、`web/theme.json` 网页样式与控件。
- `hypodoc audit` 几何/光栅审计，`preview` / `watch` 反馈回路。
- Desktop / VS Code / TS 包继续冻结：代码保留，不进 CI。

## 之后

- **高密度图文 Slides**：一页放大量图、表、公式的汇报（真实需求，来自 2026-10 那份 24 图课件）。原实现在 `archive/pre-rearch-2026-10-15` 分支（`dense_layout.py`、`dense_slides.py`、`topic_search.py`、`filters/dense.lua`）。方向：不让 AI 写 `fontsize` / `gap` / `seed` 这类排版参数，默认效果要直接好看。
- 网页导出的 PPTX / DOCX：暂不计划。
