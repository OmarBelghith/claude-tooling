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

- **Backend tests run ONLY on staging-targeted PRs** (`if: github.base_ref == 'staging'` on the test job, verified 2026-07-21). On master/release PRs the matrix is genuinely skipped and the **Coverage Report check no-ops to green** without running anything — green coverage does NOT mean tests ran there. Run the affected app suites locally before pushing master/release PRs; CI will not catch test regressions on them.
- **Staging PRs** show `Tests (group 1)`–`(group 4)` explicitly; all four must pass.
- **Code Integrity gates on step OUTCOMES** (needs-outputs), so a green-looking job list can still fail the gate — the authoritative detail is the bot's "Code Integrity Report" PR comment (e.g. a single ruff B904 error surfaces only there). CI ruff = repo default rules (includes B904, excludes E501) + `ruff format --check`.
- **`Running Copilot Code Review` with conclusion `failure`** means Copilot found issues or errored — not a CI failure. Go check its inline comments.

## Release-time flow (how tickets actually reach master)

At release cut, feature PRs are **retargeted from `master` to the release branch** — backend `release/YYYYMMDD/x_y_z`, frontend `prod-release/x.y.z`. Features merge into the release branch; a single release PR (💫 title) then merges release → master.

- To sync a feature PR with the release: **merge the release branch into the feature branch** (release branches contain master, so this also resolves master conflicts in one merge). Never push feature content directly onto a release branch — merge its PR instead.
- Backend production migrations must **mirror the staging migration folder file-for-file** (same operations, renumbered, dependencies remapped) — Omar's explicit convention. Enum `choices()` order must match what migrations recorded, or `makemigrations --check` pends a phantom AlterField.
- The permission classifier blocks pushes to `release/*` / `prod-release/*`: prepare and verify the commit in a scratch worktree, then hand Omar one `!`-prefixed push command (force-pushes pinned with `--force-with-lease=refs/heads/<branch>:<old-sha>`).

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
