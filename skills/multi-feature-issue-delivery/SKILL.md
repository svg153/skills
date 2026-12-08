---
name: multi-feature-issue-delivery
description: "Trigger: issue with N bundled features, epic issue, benchmarking gap issue, partial delivery, feature 1 of 5, closing an issue partially. Deliver issues that bundle several features as one PR per feature, keeping the issue open until the last feature lands: per-feature PR bodies that relate instead of close, progress comments with evidence, and a verified close at the end."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Multi-Feature Issue Delivery

## Activation Contract

Use when a tracked issue bundles several independent features or work items (e.g. "Benchmarking: 5 features from similar apps") and you will deliver them incrementally across multiple PRs/sessions. Prevents two recurring mistakes: closing the issue after feature 1 (losing the rest), or refusing to ship feature 1 until everything is done (blocking delivery).

## Rules

1. **One PR per feature.** Each feature gets its own branch, PR, and verification run. Do not batch unrelated features into one PR just because they share an issue.
2. **Never write `Closes #N` / `Fixes #N` in a partial PR body.** Use a relation line instead, e.g. `Relacionado con #N (feature 1 de 5; el issue queda abierto)`. Auto-close keywords close the whole issue on merge.
3. **Comment after each merge** with exactly what shipped, the verification evidence (test counts, build status), and what remains — so any fresh session can resume from the issue alone. Format: feature name, PR link, evidence, remaining features list.
4. **Verify before claiming coverage.** Before implementing a feature, audit whether it already exists (the codebase may already cover it). If it does, comment the evidence on the issue and skip implementation instead of building duplicates.
5. **Close only at the last feature** (or with a dedicated closing PR/comment) listing all delivered features with PR links. Verify the issue state actually changed via API after closing — permission denials can be silent.
6. **Session boundaries**: when handing off between sessions, the issue comment thread is the durable state. Keep feature numbering stable (`feature 2 de 5`) so a cold session knows where to resume.

## Partial PR body skeleton

```markdown
## Objetivo
Entregar <feature X> ...

Relacionado con #N (feature K de M; el issue queda abierto hasta entregar el resto).

## Verificación realizada
- <command> → <result>
```

## Anti-patterns

- Using `Closes #N` "because it's the natural thing" on a multi-feature issue.
- Marking a feature done from memory without re-checking the tracker state.
- Implementing a feature that already exists because the issue says it is missing.
- One mega-PR for all features: unreviewable, and one feature needing rework blocks everything.