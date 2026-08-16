# Vendored: claude-context-optimizer (overhead audit only)

Two files lifted from [egorfedorov/claude-context-optimizer](https://github.com/egorfedorov/claude-context-optimizer)
(MIT, see LICENSE) on 2026-08-16: `src/overhead.js` and its only local dependency
`src/utils.js`. Zero npm dependencies.

## Why only these two

The full plugin was evaluated and **not installed**. Its Read Cache registers a
PreToolUse hook on `Read` — the same tool lean-ctx's redirect hook intercepts.
Both would fight over the same call, and because lean-ctx redirects `Read` to the
`ctx_read` MCP tool, CCO's dedup would never see the real read anyway. Its
headline feature arrives pre-neutralised while still costing a fifth hook system.

`overhead.js` is the exception: it reads Claude Code's *own* transcripts under
`~/.claude/projects/<munged-cwd>/*.jsonl`, so it needs none of CCO's hooks,
session store, or state. It runs standalone.

## Use

    ~/.claude/scripts/context-floor.sh

Measures the fixed context floor every session starts with — the payload paid
before you type a word — and itemises what is locally attributable.

## Known caveats

- **Model table is a generation behind.** It reports `opus-4.8` and a 200K budget.
  Omar runs `opus-5[1m]` with a 1M window, so its cost and percentage figures are
  wrong. The raw token counts are correct; ignore the $ and % columns.
- **Itemisation is incomplete.** On 2026-08-16 it found 1,092 tokens of local
  config (MEMORY.md 575, global CLAUDE.md 343, agents 174) and missed the 21 skill
  descriptions, `rules/context7.md`, and the project CLAUDE.md — 2,952 by manual
  count. Treat its "system prompt, tools & MCP" bucket as a remainder, not a
  measurement.
- The wrapper filters the project's crypto-donation footer out of routine output.
  Credit where due: this tool independently corroborated a hand-rolled floor
  measurement to within 51 tokens (51.7K vs 51,649).

## Updating

Re-copy `src/overhead.js` and `src/utils.js` from a fresh clone. Nothing else in
this directory is used.
