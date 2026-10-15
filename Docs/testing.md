# 测试

测试只检查产品行为：生成的 PDF、报错信息和 CLI 输出；不检查文档措辞、链接或发布脚本。

## Python：全部测试

需要 Pandoc、XeLaTeX、latexmk 和 poppler-utils（`pdftotext` / `pdfinfo`）。缺少工具时测试失败，不静默跳过。

```sh
uv sync --group dev
uv run --group dev python -m pytest -q tests
```

`tests/unit` 不调用 TeX，几秒内完成；`tests/integration` 真实编译 PDF，检查页数、页面尺寸、字体和文字内容，以及出错时保留已有输出。CI 只运行这一组。

能提取文字不等于视觉合格；修改布局后仍应人工检查代表页面。

## TypeScript（冻结，不进 CI）

```sh
pnpm install --frozen-lockfile
pnpm typecheck
pnpm test
```
