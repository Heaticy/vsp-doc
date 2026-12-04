# 模板与主题

模板决定结构（profile、layout、起步内容），主题决定外观。先按场景选模板，再在可用主题里选一个；`hypodoc init x.md --template T --theme H` 一步写好。`hypodoc themes` 列出当前安装的全部内置主题。

## 选择表

| 场景 | 模板 | profile / layout | 推荐主题 | 也可用 |
| --- | --- | --- | --- | --- |
| 长篇教程、书稿、手册 | `document` | book | `classic-readable` | 其余文档主题 |
| 课程笔记、讲义 | `notes` | book | `course-notes` | `warm-handbook` `classic-readable` |
| 技术短文、说明、报告 | `article` | article | `professional-doc` | `tech-minimal` `classic-readable` |
| 复习题、练习、试卷 | `review` | article | `warm-handbook` | `course-notes` `plain` |
| 速查表、公式卡 | `cheatsheet` | article / cheatsheet | `tech-minimal` | 其余文档主题 |
| 通知、公告、说明 | `notice` | article / handout | `plain` | `ink-paper` |
| 作业要求、提交说明 | `assignment` | article / handout | `ink-paper` | `plain` |
| 清单、登记表、结算单 | `sheet` | article / sheet | `plain` | — |
| 演示、讲课、汇报 | `slides` | beamer | `simple` | 见下方幻灯片主题 |

文告（notice、assignment）只能用 `plain` 或 `ink-paper`；sheet 只能用 `plain`；`ink-paper` 只能用于文告。

## 文档主题

- `plain`：白底、无装饰，适合正式文件、文告和事务文书。
- `classic-readable`：书籍感的衬线排版，长篇阅读舒适；默认插画封面。
- `course-notes`：课程笔记，推导行距舒展、浅色 Box、网格曲线封面。
- `professional-doc`：蓝灰正式风格，适合技术说明和报告；几何封面。
- `tech-minimal`：克制的技术风格，适合表格密集的评测、指南和速查表。
- `warm-handbook`：亲和的手册风格，适合复习资料和分步讲解。
- `ink-paper`：宣纸淡墨山水背景、宋体标题、朱红重点，用于作业要求等文告；与幻灯片 `ink` 成套。

## 幻灯片主题

按用途：

- `school`：上海科技大学，完整页眉页脚与导航；`school_cover: standard`（默认）或 `diagonal`。
  ![school](../assets/themes/slides-school.jpg)
- `academic`：组会、论文分享，适合公式与定理较多的内容。
  ![academic](../assets/themes/slides-academic.jpg)
- `lecture`：讲课，适合“题目—提示—答案”的节奏。
  ![lecture](../assets/themes/slides-lecture.jpg)
- `pitch`：路演、评审，结论先行、大字少字。
  ![pitch](../assets/themes/slides-pitch.jpg)

按风格：

- `simple`：默认，克制细线，什么场合都不出错。
  ![simple](../assets/themes/slides-simple.jpg)
- `nature`：自然摄影封面，正文浅色几何。
  ![nature](../assets/themes/slides-nature.jpg)
- `ink`：宣纸宋体朱印，与文档主题 `ink-paper` 配套。
  ![ink](../assets/themes/slides-ink.jpg)
- `dark`：深色背景，适合技术分享和暗场投影。
  ![dark](../assets/themes/slides-dark.jpg)
- `tech`：VSP-Beamer tutorial-tech，电路标题栏与卡片；`palette: dark`（默认）或 `light`。

拿不准就用 `simple`；给上科大场合用 `school`。

## 外部幻灯片主题

`profile: beamer` 的 `theme` 也可写目录路径，例如：

```yaml
profile: beamer
theme: ../../主题/si100b-circuit
```

以 `./`、`../`、`/` 开头或含 `/`、`\` 的值视为外部主题路径，相对源 Markdown 所在目录解析，支持中文和空格。`hypodoc build lecture.md --theme DIR` 和 `convert --theme` 使用同一规则并覆盖 frontmatter。`hypodoc themes` 只列内置主题；外部主题无需登记。

## 外部主题作者速查

外部主题目录里可以有：

| 文件 | 作用 |
| --- | --- |
| `theme.tex` | 在 HypoDoc 幻灯片底座上覆盖颜色、字体角色、Beamer 模板、语义块样式；素材用 `\HypoThemeDir/...` 引用 |
| `theme.json` | 接管模式：`document_class`、`texinputs`、`preamble`、`title_command`、`section_command`、`closing_command`、`block_mapping` 等，主题自带文档类与字体（例如 vsp-beamer），见 [latex-and-vsp.md](latex-and-vsp.md) |
| `components.json` | 注册主题自己的语义构件（PDF 与网页模板） |
| `web/theme.json`、`web/theme.css`、`web/widgets/NAME.js` | 网页样式、脚本、标识、控件与 `widget_tag_prefix`，见 [html-mapping.md](html-mapping.md) |

HypoDoc 只读复制主题目录，不接受软链接。`convert` 把主题和共享层导出到 TeX 旁的 `hypodoc-resources-<摘要>/`；移动 TeX 时一同移动。

## 封面

book 默认有封面和目录；article 默认把标题、摘要排在正文首页。要换封面样式时设 `cover_layout`（article 还需 `title_layout: cover`）：

| `cover_layout` | 效果 | 图片 |
| --- | --- | --- |
| `plain` | 纯文字 | 不用 |
| `notebook` / `editorial` | 网格曲线 / 几何矢量封面 | 不用 |
| `paper-ink` | 纸墨留白，标题为主 | 不用 |
| `info-panel` | 信息面板，适合复习资料、指南 | 不用 |
| `top-title-image` | 上方标题、下方图片 | 用 `cover_image` |
| `full-bleed-card` | 满版图片加文字卡片 | 用 `cover_image` |
| `integrated-art` | 满版插画，文字排进图中留白 | 用 `cover_image` |
| `artwork` | 上部标题、下部无文字插画 | 必须给 `cover_image` |

`cover_image` 写相对路径，例如 `assets/cover.png`。
