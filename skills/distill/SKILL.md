---
name: distill
description: Distill the session's learnings into memory, skills, and the vault. Use when a task wraps up, before the user clears the conversation, or when the user says "distill".
---

# Distill

Turn what this session *learned* into artifacts that survive it. Runs after every completed task and always before `/clear`. The bar: a fresh session tomorrow should not have to rediscover anything this one figured out the hard way.

## What counts as a learning

Scan the session for these, in priority order:

1. **Corrections and preferences** — anything the user pushed back on, rephrased, or approved after adjustment. These become `feedback` memories (with **Why** and **How to apply**).
2. **Hard-won facts** — things discovered through digging that aren't recorded anywhere: a quirk of the codebase's CI, a convention not in the docs, an external system's actual behavior vs. its documentation. → `project`/`reference` memories, or an edit to the relevant `cognna-*` skill if it's a durable convention.
3. **Repeated patterns** — something now seen in 2+ tasks/projects. Per the scoped-knowledge rule, this is the promotion trigger: generalize it (project-scoped → global memory, or ad-hoc practice → skill).
4. **Vault-worthy knowledge** — decisions, people, project state that belongs in the Second Brain → propose `/bedrock:preserve` with the structured entities.

Explicitly **not** learnings: what the repo already records (code, git history, CLAUDE.md), session-only context (ticket numbers in flight, one-off values), and restatements of existing memories.

## How to distill

1. List candidate learnings (often 0–3; an empty list is a valid outcome — say so in one line and stop).
2. For each: pick the destination — memory file (new or **update existing** — check `MEMORY.md` first), skill edit, or vault entity. One learning, one home; link related memories with `[[name]]`.
3. Apply memory writes directly. For skill edits and vault writes, state the proposed change in one line each and apply unless the user objects; follow `writing-great-skills` when editing a skill (no sediment — prune while you're in there).
4. If a new skill was authored this session, confirm its trigger cases exist in `skill-check/trigger-cases/`.
5. If anything under `~/.claude/{skills,agents,commands,rules}` changed this session, commit it in the `~/.claude` git repo with a one-line message and `git push` (use `git -c commit.gpgsign=false commit` if the 1Password agent is unreachable; the remote is HTTPS + gh token, so push works regardless). The repo is PRIVATE and must stay so; never create new remotes for it.

## Completion criterion

Every candidate learning is either persisted (say where) or explicitly discarded (say why). No "I'll remember this" without a file behind it.
