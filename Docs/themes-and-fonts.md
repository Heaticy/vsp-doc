# 主题、封面与字体

主题和模板怎么选见[模板与主题](../Skills/hypodoc/references/themes.md)，frontmatter 字段的完整列表见[语法参考](../Skills/hypodoc/references/syntax.md#frontmatter)。本页补充排版细节。

## Book 与 Article

| | `profile: article` | `profile: book` |
| --- | --- | --- |
| 标题区 `title_layout` | `inline`：首页标题区，正文紧接 | `cover`：独立封面 |
| 目录 `toc` | 关 | 开（罗马页码，正文从 1 编号） |
| 一级标题 | 节，连续排版 | 章，另起新页 |

`title_layout` 可选 `inline` / `cover` / `none`。`cover: true` 是开启封面的兼容写法，与 `title_layout` 同时写时必须一致。article 开启 `toc: true` 时目录与正文连续排版。

## 封面

`cover_layout` 选结构，`cover_image` 给相对路径的图片。省略时用主题默认：`classic-readable` 为 `integrated-art`，`course-notes` 为 `notebook`，`professional-doc` 为 `editorial`，其余为 `plain`。article 要用封面还需 `title_layout: cover`。

| `cover_layout` | 结构 | 适合 |
| --- | --- | --- |
| `plain` | 纯文字 | 草稿、极简文档 |
| `notebook` | 网格与曲线矢量图 | 课程笔记 |
| `editorial` | 蓝灰几何矢量图 | 正式技术文档 |
| `paper-ink` | 纸墨留白、大标题 | 阅读笔记、安静的书稿 |
| `info-panel` | 信息面板与强调线 | 复习资料、指南、作业包 |
| `top-title-image` | 上方标题，下方图片 | 标题清晰度优先的书稿 |
| `full-bleed-card` | 满版图片，文字放在卡片上 | 图片丰富、无留白区 |
| `integrated-art` | 满版插画，文字直接排进留白 | 图片已预留标题区 |
| `artwork` | 上部标题与署名，下部无文字插画 | 生成的无字背景图；必须给 `cover_image` |

封面文字都由 LaTeX 排版，可选中、可搜索。矢量封面不显示 `cover_image`。

## 文档字体

| 角色 | 首选 | 后备 |
| --- | --- | --- |
| 拉丁正文 | TeX Gyre Pagella | Latin Modern Roman |
| 中文正文 | Noto Serif CJK SC | FandolSong |
| 数学 | TeX Gyre Pagella Math | Latin Modern Math |
| 拉丁代码 | Cascadia Mono | Latin Modern Mono |
| 中文代码 | Noto Sans Mono CJK SC | FandolFang |
| 无衬线 | TeX Gyre Heros / Noto Sans CJK SC | Latin Modern Sans / FandolHei |

标题、Box 标题、页眉页脚沿用正文家族，用字重和字号区分层次。覆盖字段：`mainfont` `cjkfont` `mathfont` `monofont` `sansfont` `titlefont` `cjktitlefont`，只写字体家族名。显式指定的字体找不到时构建失败；省略时才使用后备。`mathfont` 必须是 OpenType 数学字体。构建不会下载字体。

## 幻灯片字体

`font_preset: preferred`（默认）：英文优先 Times New Roman，代码优先 Consolas / Cascadia Mono，缺少时用 TeX Gyre Termes / Latin Modern Mono；中文优先 Noto Serif CJK SC，缺少时用 Fandol。数学用 TeX Gyre Termes Math。`font_preset: portable` 只用开放字体，适合需要在不同机器上得到相同结果的场合。实际使用的后备字体会出现在构建诊断 `FONT_FALLBACK` 中。

## 版面字段

- `paper`：`a4` / `letter`；`hypodoc build --paper` 优先。
- `fontsize`：`10pt` / `11pt` / `12pt`，默认 11pt（sheet 默认 10pt）。
- `line_stretch`：1.0–1.6。
- `box_density`：`compact` / `normal` / `comfortable`，只调语义块留白。
- `accent`：六位十六进制色，如 `"#245B69"`。
- `resource-root`：文档目录下的素材目录，图片先在这里查找。

字体变化会影响换行与分页，换字体后应重新看一遍 PDF。
