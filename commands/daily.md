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

**Step 3 — Write fresh TODAY.md**
Generate a new TODAY.md with today's date using this structure:

```
# 📅 [Day], [Date]

## 🔥 On Fire — Production Issues
[Only if there are CRITICAL/urgent items from Gmail alerts or Jira blockers]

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
