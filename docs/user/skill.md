# 作为 Claude Code / Codex skill 使用

把整个目录放进 `.claude/skills/gpt-anime-denoise/`（或 Codex 的 skills 目录），`SKILL.md` 会告诉 agent 在 GPT 出完二次元图后运行这一步。

SKILL 使用的命令仍然是 `uv run --project <skill目录> gpt-anime-denoise ...` 与 `uv run --project <skill目录> gpt-anime-denoise-app`，第一次运行会用 `uv.lock` 准备好项目环境。
