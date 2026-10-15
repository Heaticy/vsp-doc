# 发布：同一提交，先验证，再生成草稿

版本从根 `pyproject.toml` 读取（PEP 440，例如 `1.0.0`、`1.1.0rc1`）。Desktop、VS Code 和 TS 包已冻结，不随 Python 包发布。

## 本地准备

```sh
python3 tools/release.py version 1.0.0
uv run --group dev python -m pytest -q tests
python3 tools/release.py build --allow-dirty
```

`version` 更新 `pyproject.toml` 和 `uv.lock`；检查 diff 后再提交。`build --allow-dirty` 仅供本地预览，manifest 会如实标记 dirty，不能拿来正式发布。再次构建需指定新的空目录。

提交前核对第三方条款和学校素材使用边界。不要把本机字体文件或私人文档打包。

## GitHub 草稿

推送已验证的提交后，从 Actions 手动运行 **Release**。流程在同一提交上运行全部 Python 测试，生成 wheel、sdist、指南/Skill zip、manifest、SHA-256 与发布说明（取自 CHANGELOG 对应版本），然后创建 Draft Release；RC 版本标记为 prerelease。人工核对后再公开发布。

Desktop / VS Code 安装包需要时手动运行 **Build Hosts** 工作流单独打包。
