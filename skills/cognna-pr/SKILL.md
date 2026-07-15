---
name: cognna-pr
description: The Cognna PR shipping procedure — dual master+staging PRs per ticket, branch naming, cherry-pick conflict handling, CI check interpretation, and Copilot review thread resolution. Use when creating branches/PRs, shipping a ticket, checking CI, cherry-picking to staging, or handling Copilot review comments in the backend or frontend repos.
---

# Cognna PR Workflow

Promoted from four session memories (July 2026) — this file is now the single source of truth for shipping a ticket. A ticket is done only when **both** PRs (master and staging) are green with zero open review threads.

## The dual-PR rule

Every ticket gets two branches and two PRs per repo involved (up to 4 PRs for a full-stack ticket). Master first, staging second via cherry-pick — master is the source of truth; staging is a separate environment that receives cherry-picks.

**Branch naming:** `feat/CIG-XXXX/short-description` or `bugfix/CIG-XXXX/short-description`; staging variant appends `-staging`. Branch from the target remote.

```bash
git fetch origin
git checkout -b feat/CIG-XXXX/thing origin/master
# implement, commit, push, PR → master
git checkout -b feat/CIG-XXXX/thing-staging origin/staging
git cherry-pick <sha(s) from the master branch>
# push, PR → staging
```

If master-branch files are dirty when switching: `git stash` → checkout staging branch → `git stash pop`.

## Cherry-pick and stash conflicts (expected, every ticket — budget for them)

Staging diverges from master over time, so conflicts are normal:

1. On conflict, open the file; accept the **incoming** (cherry-picked/stashed) content, discard the stale staging-side code.
2. `git add <file> && git cherry-pick --continue`.
3. Review each conflict individually — never `--strategy-option=theirs` blindly; verify the resolved file before continuing.

**Ruff pre-commit failure:** `ruff format <file> && git add <file> && git commit` — a fresh commit, not `--amend`, and never `--no-verify`.

## Reading CI correctly

`gh pr checks <PR> --watch=false` for the one-shot view. Two separate runs exist per commit: `Code Integrity` (Ruff, test groups, coverage) and `PR #XXXX` (CodeQL only).

- **Master PRs: test matrix may display as "skipped"** (`Tests (group ${{ matrix.test-group }})` unexpanded). Display artifact, not a failure. The real signal is the **Coverage Report** check — coverage needs test output, so green coverage = tests ran. Confirm via `gh run list --repo cognna/backend --commit <sha>` then `gh run view <runId> --json jobs --jq '.jobs[] | {name, conclusion}'`.
- **Staging PRs** show `Tests (group 1)`–`(group 4)` explicitly; all four must pass.
- **`Running Copilot Code Review` with conclusion `failure`** means Copilot found issues or errored — not a CI failure. Go check its inline comments.

## Copilot review threads

`gh pr view --json reviews,comments` misses inline comments. Use REST:

```bash
gh api repos/cognna/backend/pulls/<PR>/comments   # ALL inline comments
```

Copilot appears under **two logins**: `Copilot` (REST comment objects) and `copilot-pull-request-reviewer[bot]` (GraphQL threads/reviews) — match exactly (`select(.user.login == "Copilot")`), not lowercase substring. If a review body claims "generated N comments" but you see 0, check per-review comments: `gh api repos/cognna/backend/pulls/<PR>/reviews/<reviewId>/comments`.

**Reply** to a comment:

```bash
gh api repos/cognna/backend/pulls/<PR>/comments -X POST -F in_reply_to=<comment_id> -F body="Fixed: ..."
```

**Resolve threads** (REST can't — GraphQL only). Get unresolved thread IDs, then batch-resolve:

```bash
gh api graphql -f query='{ repository(owner: "cognna", name: "backend") {
  pullRequest(number: <PR>) { reviewThreads(first: 100) { nodes {
    id isResolved comments(first: 1) { nodes { author { login } body } } } } } } }'

for id in PRRT_x PRRT_y; do
  gh api graphql -f query="mutation { resolveReviewThread(input: {threadId: \"$id\"}) { thread { id isResolved } } }" \
    --jq '.data.resolveReviewThread.thread.isResolved'
done
```

Address every comment in code first, then resolve every thread — unresolved threads block approval and linger for reviewers after the fix.

## Completion criterion

Both PRs green (per the CI-reading rules above, not raw check names), every Copilot comment fixed or answered, every thread resolved, ticket transitionable. Never `Co-Authored-By: Claude` in commits. Do not poll CI in a loop — check on demand.
