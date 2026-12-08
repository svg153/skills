---
name: session-handoff-prompt
description: "Trigger: continuing long multi-issue work in a fresh chat; session approaching token, turn, or cost thresholds; task domain changes and the session should be reset. Produce a self-contained continuation prompt when an agent session nears context or cost limits, so a fresh session can resume the work from durable state without losing decisions, queue order, or constraints."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Session Handoff Prompt

## Activation Contract

Use when an agent session must end (context/cost thresholds reached, task domain changed, or the user asks to continue elsewhere) but the work continues. The deliverable is a single continuation prompt for a fresh session that has zero memory of this conversation.

Do not hand off state that only lives in conversation context: if it matters, persist it first.

## Step 1 — Persist state to durable surfaces

Before writing the prompt, move critical state out of the session:

- Work queue, decisions, blockers, and evidence belong in GitHub issues/PRs, repo docs, or committed files.
- Session-local artifacts (scratch notes, generated bodies) go to the session artifacts directory, referenced by path.
- Verify each durable claim against its source of truth (GitHub API or git), never from memory.

## Step 2 — Compose the prompt

The continuation prompt must contain, in this order:

1. **Objective**: one sentence stating the standing goal.
2. **Verified durable state**: integration branch and its latest SHA, open PRs with numbers and states, open issues with numbers and one-line scope, worktrees/branches in flight. Each item verified live, not recalled.
3. **Ordered queue**: the exact next-work order, including dependency order and which items need owner decisions.
4. **Protocol**: the workflow rules the new session must follow (branch naming, push verification, review gates, merge policy, comment analysis on issues).
5. **Constraints**: model/tool routing rules, language of responses, cost or hygiene limits.
6. **Pointers**: paths to key docs, skills, and artifacts the new session should read first.
7. **Stop conditions**: what makes the new session pause and ask instead of proceeding.

Keep it compact: cite numbers and paths, not narratives. A prompt over ~150 lines usually means state that should live in a tracker comment instead.

## Step 3 — Verify before delivering

- Re-query the live state (open PRs, branch SHAs, issue states) and reconcile with the prompt.
- Confirm no in-flight work is left unmentioned (uncommitted changes, open reviews, blocked merges).
- Tell the user where the prompt came from and that the new session starts cold.

## Anti-patterns

- Handing off remembered state that the remote contradicts.
- Including full file contents, logs, or diffs in the prompt when a pointer would do.
- Omitting the queue order or protocol, forcing the new session to rediscover conventions.
- Continuing the same session past thresholds to "save" the handoff effort.
