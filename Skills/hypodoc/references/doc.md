# Doc 体裁

`profile: book` 长文（封面 + 目录，一级标题为章）；`profile: article` 短文（首页标题区，一级标题为节）。`layout` 再细分版式。

| 场景 | 模板 | profile / layout | 推荐主题 |
| --- | --- | --- | --- |
| 长篇教程、书稿 | `document` | book | `classic-readable` |
| 课程笔记、讲义 | `notes` | book | `course-notes` |
| 技术短文、报告 | `article` | article | `professional-doc` |
| 复习题、试卷 | `review` | article | `warm-handbook` |
| 速查表 | `cheatsheet` | article / cheatsheet | `tech-minimal` |
| 通知、公告 | `notice` | article / handout | `plain` |
| 作业要求 | `assignment` | article / handout | `ink-paper` |
| 清单、明细、结算单 | `sheet` | article / sheet | `plain` |

## 输出

- PDF：`hypodoc build x.md`（`--paper a4|letter`）。
- 手机可读网页：`hypodoc build x.md --format html` → 单文件 `x.html`，可直接发给别人。
- 题目双版：学生版默认无答案；`--answer-mode review -o x-answers.pdf` 出答案版，网页同理。

## 要点

- 一级标题不手写编号；sheet 的跨页明细表直接写普通 Markdown 表格，长表自动续页。
- 通知类短文首选 handout 版式 + 移动端 HTML。
- 速查表多栏用 `cheatsheet-grid` / `cheatsheet-cell`。
- 全部语法见 [syntax.md](syntax.md)，主题与封面见 [themes.md](themes.md)。
