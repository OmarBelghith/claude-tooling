---
name: skill-check
description: Health-check and security-scan the Claude Code skill library — lint SKILL.md structure, detect description near-collisions, run trigger-routing evals, and scan skills for malicious patterns. Use when asked to check/lint/test skills, when authoring or editing a skill, and ALWAYS before installing any third-party skill, agent, or plugin.
---

# skill-check

Testing harness for the skill library, adapted from the eval framework in Shubhamsaboo/awesome-llm-apps (`agent_skills/evals/`). Four checks; the first three are free and deterministic.

All scripts are stdlib-only Python 3. `SKILL_DIR` below means this skill's directory.

## 1. Lint (structure)

```bash
python3 "$SKILL_DIR/scripts/skill_lint.py" ~/.claude/skills ~/.claude/commands ~/.claude/agents
```

Checks frontmatter parses, `name` matches directory, description present and carries a trigger cue, body non-empty, no placeholder markers. ERRORs must be fixed; WARNs are judgment calls.

## 2. Collision check (routing signal)

```bash
python3 "$SKILL_DIR/scripts/collision_check.py" ~/.claude/skills
```

IDF-weighted cosine similarity between all skill descriptions. Pairs ≥ 0.55 mean the router has weak signal to choose between them — sharpen the *distinguishing* nouns in each description (shared boilerplate like "Cognna backend" is fine; the differentiators must be strong).

## 3. Trigger evals (routing accuracy)

```bash
python3 "$SKILL_DIR/scripts/trigger_eval.py" ~/.claude/skills
```

Runs the cases in `trigger-cases/*.json` (positive prompts that should route to the skill, near-miss negatives that shouldn't) using lexical scoring as a cheap router proxy.

**Deep mode (token-tier, on request or when lexical FAILs appear):** for each FAIL/AMBIGUOUS case, *you* (Claude) act as the router: read only the skill descriptions, decide honestly which skill you would invoke for the prompt, and compare with the expectation. Lexical FAIL + model PASS = fine, note it. Model FAIL = edit the description (or the case if it was unreasonable) and re-run.

When a new skill is authored, write a `trigger-cases/<name>.json` for it (3–5 positives, 2–3 negatives naming the `better` skill) as part of authoring — not later. User-invoked skills (`disable-model-invocation: true`) need no trigger cases — they don't route.

**Authoring/editing skills:** follow `~/.claude/skills/writing-great-skills/SKILL.md` — invocation choice (model- vs user-invoked), description = triggers only, information hierarchy, leading words, and the failure modes (sediment, sprawl, no-ops, negation). Prune while you're in there.

## 4. Security scan (before install, and after)

```bash
python3 "$SKILL_DIR/scripts/skill_scan.py" <path-to-candidate-skill-or-cloned-repo>
```

Flags pipe-to-shell, credential/SSH/keychain access, exfil endpoints, obfuscated blobs, install lures, and prompt-injection phrasing ("don't tell the user", "ignore previous instructions"). Findings are leads, not verdicts — read every HIGH hit in context before judging. Security-tooling files legitimately contain these strings (the scanner notes this).

**Standing rule: no third-party skill/agent/plugin gets copied into `~/.claude/` without running this scan AND reading the skill text in full.** A skill is executable instructions for the agent; treat it like a dependency with shell access.

## Reporting

Summarize per check: pass/fail counts, then only the findings that need action. Don't paste raw script output wholesale. If everything is green, say so in two lines.
