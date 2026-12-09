# Codex hooks

The startup hook restores the development workflow from the project guidance. The pre-tool
hook checks applicable requests against repository rules, including the deny rules in
[Claude settings](../.claude/settings.json). [AGENTS.md](../AGENTS.md) remains the
source for the full workflow.

Use a Git clone with Git and Python 3 on your PATH. The hook commands use
`python` on Windows and `python3` on macOS and Linux. Start Codex in the clone or
one of its subdirectories. In Codex CLI, open `/hooks` to review and trust these
project hooks after inspecting their configuration and script.

The hooks provide local checks. Repository permissions, branch rules and review
still apply.
