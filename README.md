# Claude Code Tooling — Omar Belghith

Version-controlled subset of `~/.claude`: the authored skills, agents, commands, and rules that power the Claude Code workflow. Everything else in `~/.claude` (transcripts, settings, plugins, memory) is deliberately untracked — see `.gitignore` (allowlist strategy).

**PRIVATE repo** — the `cognna-*` skills encode Cognna-internal conventions. Never make public.

## Layout

- `skills/` — model- and user-invoked skills. Cognna stack (`cognna-*` incl. the `cognna-pr` shipping procedure), methodology from mattpocock/skills (`grilling`, `diagnosing-bugs`, `handoff`, `writing-great-skills`), and the `skill-check` harness (lint, description collisions, trigger evals, security scanner) with its `trigger-cases/`.
- `agents/` — `django-reviewer`, `database-reviewer` pre-push review agents.
- `commands/` — `/daily` (TODAY.md from Jira + Gmail + radar + Monday maintenance).
- `rules/` — global rules loaded into every project.

## Rituals

- New/edited skill → follow `writing-great-skills`, add trigger cases, run `skill-check`.
- Third-party skill/plugin → `skill-check/scripts/skill_scan.py` + full read BEFORE installing.
- After every task / before `/clear` → `distill` skill; commit resulting tooling edits here.
