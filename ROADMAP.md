# Roadmap

## 1.0.0

- 命令和包统一为 `hypodoc`，不保留 `hypolatex` 别名。
- HypoDoc-Spec 并回主仓库，只保留语法本身；IR、能力协商、一致性测试不再维护。
- 一个给 AI 读的中文 Skill，语法只写一处。
- 测试只测产出的 PDF；CI 只跑单元测试和真实编译。
- Desktop / VS Code / TS 包冻结：代码保留，不进 CI。
- 打磨默认 Slides（封面、字号、页眉页脚）和 Sheet 表头。

## 之后

- **高密度图文 Slides**：一页放大量图、表、公式的汇报（真实需求，来自 2026-10 那份 24 图课件）。基础 Slides 主题打磨好之后再做。原实现在 `archive/pre-rearch-2026-10-15` 分支（`dense_layout.py`、`dense_slides.py`、`topic_search.py`、`filters/dense.lua`）。要改的方向：不让 AI 写 `fontsize` / `gap` / `seed` 这类排版参数，默认效果要直接好看。
