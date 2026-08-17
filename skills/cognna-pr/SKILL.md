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

**Merge timing — the staging PR merges first, the master PR waits.** Staging merges as soon as it's green so QA can test on the staging environment. The master PR stays open until the feature is actually ready to release; **merging it is the deploy**. So a feature whose code exists only on `staging` with an open, green master PR is the workflow working correctly — never report that as drift, a divergence problem, or unmerged work. Check for an open master PR before concluding anything about parity (`gh pr list --state open --search "CIG-XXXX in:title"`).

The cost of that wait is drift: a long-lived master PR falls behind (e.g. CIG-19162's #4981 sat 92 commits behind after a week). Migration numbering is the usual casualty — expect to renumber before merging.

## Migration collisions on a long-lived master PR

`Code Integrity` goes red with `INTEGRITY_MIGRATIONS: failure` and `Conflicting migrations detected; multiple leaf nodes`. Master gained a migration with the same number as yours. Twice on #4981 alone (`47b0e1270`, `ea5ea8f2b`), so treat it as routine.

**Verify against the PR's merge commit, not your branch** — the collision exists only in the merged graph, so a clean branch proves nothing:

```bash
git fetch origin refs/pull/<PR>/merge
git worktree add <scratch>/merge FETCH_HEAD --detach   # copy .env in
```

`manage.py makemigrations --check` is the wrong tool here: it hits `check_consistent_history` against your local dev DB and dies before saying anything useful. Use the loader directly — no DB needed:

```python
loader = MigrationLoader(None, ignore_no_migrations=True)   # None = no connection
loader.detect_conflicts()                                    # what CI's migrate reports
sorted(n for a, n in loader.graph.leaf_nodes() if a == "<app>")
MigrationAutodetector(loader.project_state(), ProjectState.from_apps(apps)).changes(...)
```

Want conflicts empty, one leaf per app, **and zero pending changes**. That last check is the one people miss: when the colliding migrations are all `AlterField` on the same field (the `activity_log` choices lists are), the last migration in the chain wins outright — so a renumbered migration must also absorb whatever master's version added, or it silently drops those entries from field state and the next `makemigrations` generates a corrective migration. Renumber, re-parent onto master's migration, fold in its additions at the enum's own ordering, then re-run until pending is 0.

The staging module numbers separately and is usually unaffected.

## Cherry-pick and stash conflicts (expected, every ticket — budget for them)

Staging diverges from master over time, so conflicts are normal:

1. On conflict, open the file. The usual resolution is to accept the **incoming** (cherry-picked/stashed) content and discard the stale staging-side code — but **verify that the other side is actually stale before discarding it.** When rebasing a long-lived branch, both sides are often *new*: on #5024 (2026-08-17) staging had just added `_failure_detail()` and the branch had added `classify_failure()` at the same spot. They were orthogonal (`detail=` vs `category=`), both live, both with their own tests. Taking "incoming" would have deleted a function staging shipped that day and silently reverted a call site to `detail=str(exc)`. Check usage on both sides (`git grep <symbol> origin/staging`, `git grep <symbol> <commit>`) before choosing; often the answer is **keep both**.
1b. **Then audit the hunks git auto-merged.** A rebase that reports one conflict may have silently mis-merged the non-conflicting call sites of the same change. On #5024 two of three sites came out right and the third needed manual merging — grep every call site of the touched symbols before continuing.
2. `git add <file> && git cherry-pick --continue`.
3. Review each conflict individually — never `--strategy-option=theirs` blindly; verify the resolved file before continuing.

**Ruff pre-commit failure:** `ruff format <file> && git add <file> && git commit` — a fresh commit, not `--amend`, and never `--no-verify`.

## Reading CI correctly

`gh pr checks <PR> --watch=false` for the one-shot view. Two separate runs exist per commit: `Code Integrity` (Ruff, test groups, coverage) and `PR #XXXX` (CodeQL only).

- **Backend tests run ONLY on staging-targeted PRs** (`if: github.base_ref == 'staging'` on the test job, verified 2026-07-21). On master/release PRs the matrix is genuinely skipped and the **Coverage Report check no-ops to green** without running anything — green coverage does NOT mean tests ran there. Run the affected app suites locally before pushing master/release PRs; CI will not catch test regressions on them.
- **Staging PRs** show `Tests (group N)` explicitly and all must pass. The matrix was 4 groups; observed as **3** on 2026-08-17 (#5024). Read the count off the run rather than assuming a number.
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

**A resolved thread does not mean the code was changed.** On 2026-08-17 all six threads across #5024/#4981 were resolved, yet two were never fixed: `svg` was still in the icon `FileExtensionValidator`, and the flagged copy was verbatim. When auditing a PR you did not write, **check the code for each comment rather than trusting `isResolved`** — resolving is a one-click action and gets used to clear the queue. Two of the six were also worse than Copilot described, so read the surrounding lines, not just the flagged one.

## Completion criterion

Both PRs green (per the CI-reading rules above, not raw check names), every Copilot comment fixed or answered, every thread resolved, ticket transitionable. Never `Co-Authored-By: Claude` in commits. Do not poll CI in a loop — check on demand.
