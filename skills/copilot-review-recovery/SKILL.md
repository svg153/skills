---
name: copilot-review-recovery
description: "Trigger: Copilot review request disappears after assignment; re-review request rejected for a bot reviewer; assigning Copilot to a PR returns success but no reviewer is visible; waiting for automated review without polling forever. Run a bounded state machine when a bot reviewer such as GitHub Copilot silently drops review requests, submits only a COMMENTED review that removes the request, or rejects re-review, and recover with recorded evidence instead of infinite polling."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Copilot Review Recovery

## Activation Contract

Use when a PR requires bot review (GitHub Copilot or similar) and the review automation misbehaves: the assignment API returns success but no reviewer appears, a submitted `COMMENTED` review removes the reviewer request, or a re-review request is rejected. Use to decide the next bounded action, not to poll indefinitely.

Do not use this skill to skip review requirements or to fabricate approval. It only defines a bounded recovery when review automation fails.

## Known GitHub behaviors

These are platform behaviors, not bugs to fight:

- A bot that submits a `COMMENTED` review removes itself from `reviewRequests`.
- A second assignment request can return HTTP 200 while `reviewRequests` stays empty (silent rejection).
- REST (`gh api repos/<owner>/<repo>/pulls/<n>/requested_reviewers`) can be fresher than GraphQL (`gh pr view --json reviewRequests`); check both when they disagree.
- Dismissing a commented review to force re-review is usually rejected and escalates rather than helps.

## Bounded state machine

Advance through states; never loop back more than twice on the same state.

1. **requested** — assign the bot once and verify with both REST and GraphQL:

   ```bash
   gh api -X POST repos/<owner>/<repo>/pulls/<n>/requested_reviewers -f 'reviewers[]=Copilot'
   gh api repos/<owner>/<repo>/pulls/<n>/requested_reviewers
   gh pr view <n> --json reviewRequests,reviews,headRefOid
   ```

   If the request is absent after one retry, go to **recovery**.

2. **reviewed** — a review exists: record the review id, the head SHA it reviewed, and every inline comment id.

3. **addressed** — implement or technically reject every comment: reply with the fixing commit SHA for valid feedback, or the reason plus evidence for not-applicable feedback. Rerun affected gates and push.

4. **re-review-requested** — request re-review once for the new head SHA and wait through the next CI cycle. If the request is absent after one retry, go to **recovery**.

5. **final-review-verified** — a review exists for the current head SHA with no unresolved actionable comments. The PR may proceed to merge per repository policy.

## Recovery (terminal for the review wait)

Enter recovery only when all of these hold:

- Every bot comment has been answered or resolved.
- The latest head SHA is pushed and required checks are green (or capacity-blocked per `ci-capacity-fallback`).
- Assignment and re-review were attempted with bounded retries and demonstrably failed (record the API responses).

Then, exactly once:

1. Record evidence on the PR: head SHA, check conclusions, comment answers, the failed assignment/re-review responses, timestamp.
2. Mark the state visibly, for example a label like `review-recovery: owner-merge-required` and a PR comment stating recovery was triggered and why.
3. Mirror a short note on the linked issue.
4. Stop polling. Leave the merge to the owner, or to an owner-authorized admin merge per `ci-capacity-fallback`.

Never represent a recovery merge as bot approval, and never keep requesting the reviewer after recovery is recorded.

## Anti-patterns

- Polling or re-requesting every few minutes hoping the state changes.
- Dismissing the bot's commented review to force a new one.
- Treating "200 OK" on the assignment endpoint as proof the request registered.
- Merging while actionable comments are unanswered.
- Reporting the bot review as passed when it never existed.
