# 安装

## 一条命令

需要 Python 3.11+ 和 Git。克隆仓库后在根目录运行：

```sh
python3 scripts/setup.py
hypodoc doctor
```

脚本在仓库 `.venv` 中安装 CLI（有 uv 时用 uv），并创建用户级命令：Linux/macOS 为 `~/.local/bin/hypodoc`，Windows 为 `%LOCALAPPDATA%/HypoDoc/bin/hypodoc.cmd`。它不改系统 Python 和 shell 配置；同名但不是它创建的命令会保留。Windows 把 `python3` 换成 `python` 或 `py -3`。

选项：`--dry-run` 只打印计划；`--no-launcher` 不创建用户命令；`--install-system` 在 apt 系 Linux 上执行打印出的系统安装命令（TeX 可能占数 GB）。

## 系统依赖

| 用途 | 需要 |
| --- | --- |
| `hypodoc init` | 只需 Python CLI |
| `hypodoc convert`（生成 TeX） | Pandoc |
| `hypodoc build`（生成 PDF） | Pandoc、XeLaTeX、latexmk、中文 TeX 宏包与字体包 |
| `hypodoc build foo.tex`（L3 直编） | XeLaTeX、latexmk（不需要 Pandoc） |
| `hypodoc build --format html` | Pandoc；KaTeX 与 Reveal.js 随包提供，不需联网 |
| `hypodoc preview` / `watch` | 只需 Python CLI |
| 导出离线 HTML 中的 PDF/TikZ 矢量图 | Poppler：`pdftocairo`（`poppler-utils`） |
| `hypodoc audit` / 把 PDF 渲染成图片检查 | 可选 Poppler（`pdftoppm`、`pdftotext`、`pdfinfo`）与可选 MuPDF（`mupdf-tools` 中的 `mutool`） |

**Ubuntu / Debian**

```sh
sudo apt-get update
sudo apt-get install -y python3-venv pandoc texlive-xetex texlive-latex-extra texlive-lang-chinese texlive-fonts-extra fonts-texgyre-math latexmk fonts-noto-cjk poppler-utils
# 可选：启用完整几何越界/图文遮挡审计
sudo apt-get install -y mupdf-tools
```

**macOS**：Python 3.11+、[Pandoc](https://pandoc.org/installing.html)、[MacTeX](https://tug.org/mactex/)（完整版；BasicTeX 需自行补中文宏包）。Homebrew 用户可 `brew install python pandoc poppler`。重开终端确认 `/Library/TeX/texbin` 在 PATH 中。

**Windows**：推荐 WSL + Ubuntu，按上面的 apt 命令安装。原生 Windows 用 Python、Git、Pandoc 安装器和 [TeX Live](https://tug.org/texlive/)；用 MiKTeX 时 latexmk 还需要 Perl。

Pandoc 不要求特定版本，`doctor` 会用真实 Lua filter 检查可用性。

## 从 wheel 安装

```sh
uv tool install /path/to/hypodoc-1.0.0-py3-none-any.whl
```

模板、主题、TeX 宏包和图片随 wheel 提供，不需要仓库。

## 排错

| 现象 | 处理 |
| --- | --- |
| 找不到 `hypodoc` | 用 setup 打印的完整路径，或 `.venv/bin/hypodoc`（Windows `.venv\Scripts\hypodoc.exe`） |
| 找不到 Pandoc / XeLaTeX / latexmk | 安装后重开终端，再运行 `hypodoc doctor` |
| 缺某个 `.sty` | 用 TeX 发行版安装报错中的宏包 |
| 提示字体后备 | 能用；想用首选字体就装上，见[主题、封面与字体](themes-and-fonts.md) |
| 图片找不到 | 图片放在 Markdown 旁，用相对路径 |
| 构建成功但有 `LAYOUT_OVERFLOW` | 改源文件内容或拆分；`--strict` 让它直接失败 |

## 更新与卸载

更新：`git pull --ff-only` 后再运行 `python3 scripts/setup.py`。

卸载：删除仓库 `.venv` 和 setup 创建的命令入口（文件内含 `Managed by HypoDoc setup`）；wheel 安装用 `uv tool uninstall hypodoc`。Pandoc、TeX 和字体可能被其他程序使用，需要时自行卸载。
