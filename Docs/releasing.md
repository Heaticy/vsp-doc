# 发布

版本号在根 `pyproject.toml`（PEP 440，如 `1.0.0`、`1.1.0rc1`）。

```sh
python3 tools/release.py version 1.0.1        # 更新 pyproject.toml 与 uv.lock
uv run --group dev python -m pytest -q tests
python3 tools/release.py build --allow-dirty  # 本地预览，manifest 会标记 dirty
```

在 `CHANGELOG.md` 写好对应版本的条目，提交并推送。然后在 GitHub Actions 手动运行 **Release**：它在同一提交上跑全部测试，生成 wheel、sdist、Skill zip、manifest 和 SHA-256，并创建 Draft Release（rc 版本标为 prerelease）。核对后再公开。

仓库现在只保留 **Release** 与 **CI** 两个工作流。Desktop / VS Code 已冻结，不再随版本构建；确需旧版安装包时，从历史 tag 或分支恢复对应的构建工作流后自行构建。发布前确认没有打包本机字体或私人文档。
