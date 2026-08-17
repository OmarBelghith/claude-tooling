---
description: Archive yesterday's log and generate a fresh TODAY.md from Jira + Gmail
---

You are managing Omar's daily task board at:
`/Users/omarbelghith/Library/Mobile Documents/iCloud~md~obsidian/Documents/Omar's Vault/cognna/TODAY.md`

**Step 1 — Archive**
Read TODAY.md. If the date in the heading is not today (2026-06-10 or current date):
- Copy it to `wiki/daily/YYYY-MM-DD.md` (use the date from the heading)
- Append a summary line to `wiki/log.md`: "## YYYY-MM-DD archived — X tasks done, Y carried over"

**Step 2 — Pull fresh data**
Use ToolSearch to load and call:
- `mcp__claude_ai_Atlassian_Rovo__searchJiraIssuesUsingJql` — query: `assignee = currentUser() AND status in ("To Do", "In Progress") ORDER BY priority DESC` (cloudId: 413b68aa-72a1-4573-a632-ee87e1d15c4b)
- `mcp__claude_ai_Gmail__search_threads` — query: `is:unread label:inbox` for obelghith@cognna.com (get subjects only, flag anything CRITICAL)

**Step 2.5 — Radar (tech & security headlines)**
Fetch both in parallel with WebFetch:
- `https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30` — Hacker News front page (JSON)
- `https://feeds.feedburner.com/TheHackersNews` — The Hacker News security feed (RSS)

Filter to items relevant to Omar's world: SIEM/XDR, detection/threat intel, actively exploited CVEs (especially GCP, Kubernetes, Django/Python, Elasticsearch, PostgreSQL, Redis stack), AI/LLM engineering and agent tooling, and notable Python/Django releases. Hard cap: 6 items total, prefer security over general tech when competing. Skip product launches, funding news, and anything that wouldn't change what an engineer does this week.

**Step 2.6 — Monday maintenance (Mondays only)**
If today is Monday, run the skill-check harness (lint + collision + trigger evals per `~/.claude/skills/skill-check/SKILL.md`) and report a one-line result under the Radar section (e.g. "🧰 Skill library: 21 checked, all green" or the issues found). Also add a reminder line to run `/bedrock:healthcheck` (don't run it automatically — it's Omar's call).

**Step 2.7 — Drift (compare against yesterday, not just today)**
A report that regenerates from scratch can't say "still blocked after three days." This step gives it that memory.

Read the last 7 files in `wiki/daily/` (newest first, skip missing days — a gap is a day off, not a signal). Ignore `README.md`.

Extraction, matched to how these files are actually written (not the template): task lines look like `- [ ] **CIG-18220** — description` or `- [ ] **Free-text task** — description`. A ticket's status comes from the SECTION it sits under (`Today's Focus`, `Code Reviews Queued`, `In Progress`, `Done Today`, `Blockers`), not from a parenthesis — the `(Status, Priority)` shape in the template below is aspirational and older archives don't use it. Existing files already annotate `— NEW` and `— carried` by hand; treat those as corroborating signal, not the source of truth. Also collect dates under `## 📅 Deadlines & Calendar` and lines under `## 🚧 Blockers`. Track non-ticket tasks (the `**Free-text task**` kind) too — several of Omar's real commitments have no Jira ID.

Compare that history against today's fresh Jira pull and report only what CHANGED or FAILED TO CHANGE:
- **Aging** — a ticket in the same status across 3+ consecutive archives. Say how many days: `CIG-XXXXX — In Progress 4 days running`.
- **Date moved** — a deadline that differs from the most recent archive that recorded it. Always give both values and the direction: `Fri 2026-08-21 → Wed 2026-08-19 (pulled in 2 days)`.
- **Blocker repeated** — the same blocker text present 2+ days running.
- **Stalled review** — a code review sub-task queued 3+ days without moving.
- **Silently gone** — a ticket that was in Today's Focus yesterday and is absent from today's Jira results without appearing under Done. Usually means reassigned or descoped; worth one line because it's the case you'd otherwise never notice.

Rules: only report a drift you can name the evidence for — the archive file and the value it held. If an item's history is ambiguous, skip it rather than guess. Hard cap 5 lines, ordered by how much they'd change today's plan. If nothing drifted, write `- Nothing drifted — all tracked items moved or are under 3 days old.` — an empty section is a result, not a gap.

**Step 3 — Write fresh TODAY.md**
Generate a new TODAY.md with today's date using this structure:

```
# 📅 [Day], [Date]

## 🔥 On Fire — Production Issues
[Only if there are CRITICAL/urgent items from Gmail alerts or Jira blockers]

## 📉 Drift — What Changed Since Yesterday
[Max 5 lines from Step 2.7. Each line names its evidence: what it was, what it is now, how many days.]
[Format: - **TICKET-ID** — In Progress 4 days running (since 2026-08-12)]

## 📋 Today's Focus
[Top 3–5 tickets: priority bugs first, then in-progress, then code reviews]
[Format: - [ ] **TICKET-ID** — Summary (Status, Priority)]

## 🔍 Code Reviews Queued
[All To Do code review sub-tasks assigned to Omar]

## 📝 In Progress
[Carried over from yesterday if not done]

## ✅ Done Today

## 🚧 Blockers

## 📅 Deadlines & Calendar
[Any tickets with deadlines this week; any calendar events from Gmail]

## 📡 Radar
[Max 6 items from Step 2.5. Format: - [Title](link) — one line on why it matters to us. Lead with any actively-exploited CVE touching our stack.]

## 🗒️ Notes & Captures
```

Write the file using the Write tool. Keep it focused — max 30 lines in Today's Focus + Code Reviews combined.
