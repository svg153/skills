---
name: audit-finding-issues
description: "Trigger: audit, find issues, security review, performance review, UX review, code quality sweep, file issues from findings. Turn an audit into one evidence-backed, verifiable issue per finding instead of vague advice, with explicit non-goals and a checkable acceptance list."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.0"
---

## When to Use

You are auditing a repository (code, performance, security, privacy, UX, tooling, features) and the
output must be actionable work items, not a narrative report.

## One Finding = One Issue

A finding is a **defect or gap with proof**, not an idea. If you cannot point at the line, the
measurement or the reproduction, it is not ready to file.

## Issue Body Shape

1. **Title** — the defect and its consequence: `privacy: the UI loads third-party fonts on every
   page view`.
2. **Finding** — two or three sentences, no hedging.
3. **Evidence** — `path:line`, a measured number, a command, or a failing test. Tables for
   before/after.
4. **Impact** — who is affected and severity (low / medium / high).
5. **Proposed fix** — the concrete change; list options when the trade-off is real.
6. **Acceptance criteria** — checkboxes that a reviewer can verify.
7. **Non-goals** — what the issue deliberately does not do.
8. **Refs** — the umbrella audit issue.

## Verify Before Filing

- Open the file and read the line you cite; do not file from memory or from a grep hit alone.
- Run the measurement you quote; never invent a number.
- Check for an existing issue first and comment there instead of duplicating.
- Confirm the label exists in the repository (`gh label list`); a failed label silently drops the
  whole command.
- If a claim depends on a version, environment or platform, say so.

## Rules

- One finding per issue; a bundle is unmergeable and unclosable.
- Prefer a defect you can reproduce over a stylistic preference.
- Separate "the code does X" from "X is bad": the evidence supports the first, the impact section
  argues the second.
- Record what you checked and found **absent** (e.g. "no CSP header anywhere in `src/`"), because a
  negative result is evidence too.
- Never claim a security or billing defect without a concrete path to the impact.
