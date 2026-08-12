---
name: cognna-cpb-grill
description: Runs the ENG Discovery step of the Cognna PDLC for a CPB (a Jira Polaris product idea, project key CPB — distinct from ordinary CIG engineering tickets) — checks whether it belongs to Auth & Platform Core, fact-checks its assumptions against real backend/frontend master code, and drafts a plain-language review for the product owner with open questions and an effort estimate. Use when given a CPB key/URL/pasted product idea and asked which squad it belongs to, or asked to grill product on it for Discovery.
---

# Cognna CPB Discovery Review

## Inputs

A CPB key (e.g. `CPB-169`), a Polaris URL, or pasted ticket text. Fetch the issue via Jira (cloud ID `413b68aa-72a1-4573-a632-ee87e1d15c4b`, project `CPB`) even if the text was pasted — you need `assignee`/`reporter`/`status` to know who to tag later. If only a summary/title is available, `searchJiraIssuesUsingJql` on `summary ~ "..."`.

## Step 1 — Squad fit

Match the ticket's problem/solution against squad ownership (see [[reference-squad-structure]] memory for the full table and source doc — re-pull the doc if it's been a while, squads reorg):

- **Auth & Platform Core** (Omar's): auth/SSO/RBAC/multi-tenancy, API Gateway, Feature Flags, Entitlements/Subscription, Reporting, Notifications, Audit Logging, Tenant Config, Licensing.
- Integrations & Onboarding: connectors, BindPlane pipelines, collector lifecycle, onboarding/provisioning, ingestion contracts.
- Detection & Investigation Experience: detection/investigation UI, case workflows, AI Insights/Ask Cognna, query/search/serving layer.

State the verdict up front, citing the specific ownership line(s) matched — not "sounds like X." **If it's not Auth & Platform Core, stop here.** Report the verdict and reasoning only; don't fact-check or draft anything.

## Step 2 — Fact-check against real code (only if it's the squad's)

Before citing anything as a platform fact, see [[feedback-verify-master-before-facts]]:
1. `git status` + `git branch --show-current` in `backend/` and `frontend/` — these are Omar's active working trees and are frequently sitting on a stray feature/bugfix branch from unrelated work, not master.
2. If not on master: `git stash push -u` if dirty, `git checkout master`, `git pull --ff-only origin master`.
3. Investigate the ticket's claimed dependencies and "how this works today" assumptions with grep/an Explore agent. File:line evidence only, no guesses. If a background agent is also touching the repo, verify the branch yourself afterward rather than trusting its self-report.
4. Restore the original branch (`git checkout <original>`, `git stash pop`) when done — leave the repo as found.

If Omar states a fact about current behavior that conflicts with what the code search found, his statement wins — revise immediately, don't re-litigate (see [[feedback-trust-domain-expert-correction]]).

If the ticket names a specific vendor/tool that overlaps something we already have: don't just conclude "we don't need it." Compare honestly — what each can actually do, where ours falls short, what the vendor adds — and hand the trade-off to product instead of deciding for them (see [[feedback-fair-vendor-comparison]]). If the ticket's own "Dependencies" section is architecturally wrong given what we actually run, correct it plainly and say what we'd need instead.

## Step 3 — Draft the review, for a non-technical reader

Default assumption: the CPB owner is a Product Manager, not an engineer (see [[feedback-product-facing-comms]]). Plain, outcome-based language — no component/table/framework names, no acronyms. Describe mechanisms by what they do, not what they're called. No em dashes.

Order: (1) any vendor/tool comparison from Step 2 as a genuine trade-off, (2) open questions grounded only in facts from Step 2 — no generic PM-101 questions, (3) effort estimate on the CPB RICE scale (🔴 Quick Win/1wk … 🔴🔴🔴🔴🔴 Huge/4wk+), in weeks, covering backend + frontend + **QA** explicitly (the PDLC's Effort field is defined to include QA — say so, don't leave it implicit). Give two estimates if two build options exist.

**Always show the draft to Omar and get explicit approval before posting anything to Jira.**

## Step 4 — Post

Comment on the CPB, addressed to the actual assignee (not the reporter — Polaris ideas are often reported by a customer-facing account). Tag with a real mention: `lookupJiraAccountId` for the accountId, then `contentFormat: "adf"` with an inline `{"type":"mention","attrs":{"id":"<accountId>","text":"@Name"}}` node. Plain-markdown `[~accountid:...]` does NOT ping — it gets escaped to literal text (see [[reference-jira-adf-mentions]]). Verify it landed by re-fetching with `responseContentFormat: "adf"` and checking the mention node's `attrs.id`, not just trusting the write call's echo.
