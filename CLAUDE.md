@AGENTS.md

## Claude Code

- `.claude/settings.json` blocks reads of secret files and asks before push, merge, any `harbor run` (a model run spends credits), publishing a task or a CI edit. Keep personal settings in `.claude/settings.local.json`. `tz init` writes its hooks there too.
