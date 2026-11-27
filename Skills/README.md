# Skills

给 AI 智能体用的 HypoDoc Skill 在 [hypodoc/SKILL.md](hypodoc/SKILL.md)，参考资料在 `hypodoc/references/`，可模仿的范例在 `hypodoc/examples/`。目录自包含，可整体复制。

安装：把 `Skills/hypodoc/` 整个目录复制到智能体的 skills 目录，例如：

```sh
mkdir -p ~/.claude/skills ~/.codex/skills
cp -R Skills/hypodoc ~/.claude/skills/
cp -R Skills/hypodoc ~/.codex/skills/
```

发布包 `hypodoc-guides-skills-<版本>.zip`（由 `tools/release.py build` 生成）也包含同一目录。也可以直接让智能体读 `Skills/hypodoc/SKILL.md`。
