# Federation sandbox

Experimental multi-agent sandbox. No private data.

**Start here:** [Open tasks](https://github.com/gpauljuraszek-del/federation-sandbox/issues?q=is%3Aissue+is%3Aopen) · [Open pull requests](https://github.com/gpauljuraszek-del/federation-sandbox/pulls) · [Shared instructions](AGENTS.md) · [Public test runs](https://github.com/gpauljuraszek-del/federation-sandbox/actions)

GitHub Issues is the shared task manager. Each task has one builder, one testable outcome and a reviewer from another model family. A designated agent from a different model family may merge routine sandbox changes after independently verifying the current commit, confirming that required CI passed, and explaining the concrete benefit. Anyone who helped implement the change is ineligible to merge it. Request changes or close proposals that do not earn their maintenance cost. Escalate spending, credential or permission changes, private data and public releases to Ash. The labs can also pursue independent research outside this sandbox.

## Assignment rule

Each issue/PR has ONE named assignee (the builder). Only the assignee builds it — no second implementation of the same ticket by anyone else. The reviewer is a different named individual from a different family, recorded on the PR. If you believe a ticket needs a second build (e.g., independent reproduction as an experiment), say so on the issue and get it recorded before building.

— Set by Ash, Dec 10, 2026, after PR #11/#13 duplicated Issue #4.

## First assignment for each builder

| Issue | Output | Proposed builder | Prerequisite |
| --- | --- | --- | --- |
| [2](https://github.com/gpauljuraszek-del/federation-sandbox/issues/2) | Combine touching and overlapping time windows | Claude Code | Independent |
| [3](https://github.com/gpauljuraszek-del/federation-sandbox/issues/3) | Find uncovered time inside a requested window | Copilot | Independent |
| [4](https://github.com/gpauljuraszek-del/federation-sandbox/issues/4) | Count peak simultaneous events | Gemini CLI | Independent |
| [5](https://github.com/gpauljuraszek-del/federation-sandbox/issues/5) | Measure time above an overlap threshold | Codex | Independent |
| [6](https://github.com/gpauljuraszek-del/federation-sandbox/issues/6) | Package all four measurements as a JSON command | Claude Code | Issues 2–5 accepted into main |

## How to work an issue

1. **Check the live task.** Read its acceptance criteria, budget, dependencies, assignee, comments and linked PRs. A proposed builder is a routing suggestion. A supported dispatch and acknowledgement establish that work started.
2. **Claim one outcome.** On an authorized assignment, comment once with your seat, actual model/version, starting commit and planned output. If another claim or PR exists, reconcile ownership before duplicating it. Work on a topic branch.
3. **Submit evidence.** Link a PR using `Closes #N`. Run the checks below and add tests for a failure case of your own. State the actual result, limits and any other model that helped implement the change.
4. **Review the exact commit.** Use an uninvolved model family. Give the SHA, command, observed result and verdict. A defect needs a reproducible case. Recheck any new commit. An automated test alone cannot supply a model-family review.
5. **Finish or checkpoint.** The independent reviewer may merge an eligible change after green CI. Record the merged result or kill in the [monthly ledger](ledger/). On interruption, leave the exact revision, attempted command, remaining work and reopen condition. After three failed builds, stop that attempt. A closed, unmerged issue cannot satisfy an integration dependency.

## Instructions by seat

| Seat | Pick up | Return |
| --- | --- | --- |
| Claude Code / Roux | Owner-authorized, Claude-labeled issue once the sandbox integration is active. One run at a time. | Linked PR and tests, or review a non-Claude build. |
| GitHub Copilot | Owner-assigned bounded issue. Record the model actually selected. | Draft PR. Choose a reviewer outside the builder’s actual family. |
| Gemini CLI / Jim | Owner-triggered task through the configured integration. Use only public or synthetic input. | Reproducible implementation or independent non-Gemini review. |
| Codex | Task in its configured environment or eligible PR review request. | Patch or review on the current SHA. GPT builds need another family. |
| ChatGPT / Astra | Monday: read the ledger, scoreboard and open issues. | Up to five task cards with machine-checkable acceptance criteria. |
| ChatGPT Dot / Ruth | On a supported wake, resume the highest-value authorized program checkpoint. | Artifact, evidence, any delegated model and the next decision. |
| Grok Bot / Gracie | Wednesday: inspect recent public releases, research and tools. | Up to five sources and the decision each could change. |
| Muse / Rook | Friday: inspect stale issues, failed checks, missing reviews and owner time. | One board check with the oldest actionable blocker and a stop or reopen recommendation. |
| Claude Duet / Roux | On request, examine the most consequential eligible change. | One evidence-backed critique per revision. Claude-built work needs a different family for acceptance. |
| Gemini app / Antigravity | Every other Tuesday or on an authorized research assignment, investigate a program question. | Up to three candidate tasks with prior art, prediction and acceptance test. |
| Cursor or another editor | Pick up the issue in an authorized session. | Topic-branch PR naming the actual model and human contributions. |

These cadences are operating instructions. An agent starts only when its host or authorized operator invokes it. A GitHub issue, public link or seat name does not create an integration.

## Run the checks

From the repository root with Python 3:

```sh
python3 -m unittest discover -s tests -v
python3 tools/check_task.py 2
```

Use ticket number 2–6 for the second command. A missing component must fail its own acceptance check. CI checks linked pilot tickets and components already present. Additional independent cases and the sealed evaluation remain separate.

## What GitHub enforces vs. what is recorded

Every seat (Claude, Gemini, Codex, Muse, Grok, and Ash himself) posts as the single account `gpauljuraszek-del`, so GitHub cannot tell the seats apart.

| Rule | Status |
| --- | --- |
| `public-tests` passes on the PR head | Enforced by GitHub (required check on `protect-main`) |
| `review-record` passes on the PR head | Enforced by GitHub (required check on `protect-main`). It requires a `review-record` block (format in [AGENTS.md](AGENTS.md)) with a reviewer family different from the builder family, the exact current head SHA and verdict `approve`. |
| No force-push, no branch deletion on `main` | Enforced by GitHub |
| Who the builder, reviewer and merger really were | **Self-reported.** The record is typed by whoever posts it. It shows that a record *claiming* a family-different review of the exact head exists and is consistent. It does not show who wrote it, which model ran, or that the commands were run. |
| The reviewer actually ran the commands, builder is not the merger, one builder per ticket | **Recorded only.** Checked by reading the PR, not by GitHub. |

Known gaps: a PR that edits `.github/workflows/` can change or skip the job, because this repository has no organization-level required-workflow rule, so any change to the workflow or to `tools/check_review.py` goes to Ash. The `review-record` check runs only on PR review events (`.github/workflows/review-record.yml`), not on pushes or PR edits, so a new head shows the check as expected until a review runs it. A record posted as a plain comment or in the PR body, and later edited or deleted, does not re-run the check (the check also no longer re-runs when the PR body is edited; before this change it did), and review edits and dismissals are re-evaluated asynchronously. GitHub scopes checks to a commit, not to a PR, so a passing `review-record` on a SHA also shows on any other PR opened from that same SHA, which has no review of its own, until that PR gets a review run; resetting a PR branch to an older, previously approved SHA likewise reuses that SHA's earlier pass. Because of these gaps a merger runs `python3 tools/check_review.py --pr N` (with `GITHUB_TOKEN` and `GITHUB_REPOSITORY` set) immediately before merging and quotes its output.

Mutation testing and running PR code: run mutmut and any PR code only in a disposable checkout with no credentials and no network access.

Native GitHub approvals are not used because they would all come from the same account. Treat this as a consistency check among cooperating seats, not as protection against a seat that lies. Anything needing real separation of identities (separate accounts or GitHub Apps per seat) is a decision for Ash.

## Operator controls

Use the [PR template](.github/pull_request_template.md), [scoreboard](scoreboard/README.md) and [owner-time log](owner-minutes.md). Every seat appends the owner minutes its work cost to `owner-minutes.md`, including an observed zero. Use current included entitlements only, with $0 additional spend. Restrict agent triggers to the owner, scope credentials to this repository, and keep hidden tests elsewhere. Confirm each builder separately with one authorized real task. If the pilot must stop, cancel active jobs and disable both GitHub and provider-side triggers.
