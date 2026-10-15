# 从 0.x 升级到 1.0

## 命令

`hypolatex` 改名为 `hypodoc`，没有保留别名。重新运行 `python3 scripts/setup.py` 即可得到新命令；脚本、CI 和别名里的 `hypolatex` 全部替换为 `hypodoc`。

## 模板

| 0.x | 1.0 |
| --- | --- |
| `--template report` | `--template article`（可加 `--theme professional-doc`） |
| `--template project` | `--template article`，用 `objective` / `task` / `deliverable` 等语义块 |
| `--template handout` | `--template notice`（通用文告）或 `assignment`（作业要求） |
| `--template slides-short` | `--template slides`，frontmatter 加 `title_page: false` |

1.0 的模板共 9 个：`document` `notes` `article` `review` `cheatsheet` `notice` `assignment` `sheet` `slides`。已有源文件不受影响，模板只在 `init` 时使用。

## 主题

| 0.x | 1.0 |
| --- | --- |
| `academic-clean` | `classic-readable` 或 `course-notes` |
| Beamer `shanghaitech` | `school` |
| Beamer `minimal` | `simple` |
| Beamer `glass` | `simple` 或 `nature` |
| Beamer `plain` | `simple` |

幻灯片未写 `theme` 时默认 `simple`。全部主题见[模板与主题](../Skills/hypodoc/references/themes.md)。

## 参数

- `--school-cover` 已移除，改在 frontmatter 写 `school_cover: diagonal`。

## 其他

- HypoDoc-Spec 已并回本仓库，语法只在 [语法参考](../Skills/hypodoc/references/syntax.md) 一处维护；IR、能力协商与一致性测试不再提供。
- 高密度图文幻灯片（`.dense` / `.panel` / `.topic`）移出 1.0，计划见 [ROADMAP](../ROADMAP.md)。含这些块的源文件需改成普通的 `###` 分页。
- 旧的 `Skills/Authoring`、`Skills/LaTeX` 合并为 [Skills/hypodoc](../Skills/hypodoc/SKILL.md)。
