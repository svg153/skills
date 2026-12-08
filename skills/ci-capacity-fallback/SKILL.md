---
name: ci-capacity-fallback
description: "Trigger: CI checks fail in seconds with no logs; GitHub Actions reports unavailable or exhausted minutes; deciding whether a red CI check is a capacity failure or a real failure; delivering a change when Actions capacity is unavailable. Detect GitHub Actions capacity or minute-quota failures, distinguish them from real test failures, validate the change with local gates, and deliver an evidence-backed owner-authorized recovery merge instead of blocking delivery on unavailable CI minutes."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# CI Capacity Fallback

## Activation Contract

Use when PR checks fail or never produce logs and the failure signature matches a GitHub Actions capacity or minute-quota problem rather than the code change. Also use when the user asks how to proceed while Actions minutes are exhausted or queued indefinitely.

Do not use this skill to explain, waive, or bypass a real failing check. A capacity failure never excuses an unverified change.

## Step 1 — Classify the failure

Capacity/quota failures look like this:

- A required check fails in seconds (often under 30s) on a commit that never ran the job's steps.
- `gh run view <run-id> --log` returns nothing or "log not found" for the failed job.
- The run annotation mentions available minutes, billing, or the organization/owner running out of Actions minutes.
- Jobs stay queued for a very long time and then fail or are canceled.

Genuine failures produce step logs, error output, and non-zero exit codes from the actual test or build commands. When logs exist, this skill does not apply: diagnose the real failure instead.

Verify with evidence before classifying:

```bash
gh pr checks <pr-number> --json name,conclusion,detailsUrl
gh run view <run-id> --json jobs --jq '.jobs[] | {name, conclusion, startedAt, completedAt}'
gh run view <run-id> --log-failed
```

Record the run URL, job names, durations, and the missing/failed-log evidence. Re-run the failed job once (`gh run rerun <run-id> --failed`) to confirm the failure is reproducible as a capacity condition and not a transient scheduling artifact.

## Step 2 — Validate locally

Run the repository's own gate entry points (Makefile, Taskfile, or documented scripts) locally, in priority order:

1. Typecheck
2. Lint
3. The test suite covering the change (targeted first, then full)
4. Build, when the change affects compiled output

Use the narrowest command that covers the change first, then the full gate. Capture for each gate: the exact command, pass/fail, and a short output summary (counts, durations, failures). Pre-existing failures unrelated to the change are recorded as such with evidence, not silently ignored.

Local validation must cover at least the same ground the capacity-blocked checks would have covered for the changed surface.

## Step 3 — Recovery merge decision

A recovery merge requires ALL of:

- Explicit owner authorization (in the request, or granted before the merge; never inferred).
- Local gates green or unrelated pre-existing failures documented.
- The only red checks are classified capacity failures with recorded evidence.
- No real technical failure is being bypassed.
- Every review requirement is satisfied or demonstrably unavailable after a bounded recovery attempt (see `copilot-review-recovery`).

Record before merging, in the PR (and mirrored on the linked issue):

- Exact head commit SHA.
- Local gate commands and results.
- Capacity-failure evidence: run URL, job, duration, missing-log or quota message.
- Timestamp and the owner authorization statement.
- An explicit statement that the merge is owner-authorized recovery, NOT reviewer approval and NOT a bypass of a real failure.

Merge at most once per PR through the repository-approved admin path (for example `gh pr merge <pr-number> --admin --squash`). Never present the merge as approved by CI or by a reviewer.

## Step 4 — Post-merge

Verify the merge commit on the integration branch, close or update linked issues with the evidence summary, and clean up the feature worktree/branch. Report to the user which checks were capacity-blocked so they can be re-verified when Actions minutes are restored.

## Anti-patterns

- Treating every red check as a capacity failure without reading job duration and logs.
- Merging without local gates because "CI is down".
- Repeatedly re-running jobs hoping for capacity instead of validating locally.
- Using the recovery path to bypass a real test failure, lint error, or missing review.
- Recording the merge as green CI or reviewer approval.
