---
name: ast-architecture-guards
description: "Trigger: enforce architecture boundaries, stop core-imports-UI regressions, private cross-module imports, exception convention, import layering. Add AST-based ratchet tests that fail when a forbidden dependency returns, so a refactor cannot silently be undone."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.0"
---

## When to Use

A refactor removed a bad dependency or standardised a convention, and nothing prevents it from
coming back. Use this for Python codebases where the rule is **structural** (who imports whom,
which names are shared, which base class an error inherits) rather than behavioural.

Do not use it for style (that is a linter) or for rules a linter already enforces.

## Guard Types

| Rule | Detection |
|---|---|
| Layer inversion (core must not import the adapter) | `ast.Import` / `ast.ImportFrom` resolved to the forbidden top-level package |
| Private symbol shared across modules | `ImportFrom` where an alias starts with `_` and is not a re-export (`name != asname`) |
| Exception root convention | walk `ClassDef` bases, resolve transitively, compare against allowed roots |
| Re-export identity | assert the compatibility module exposes the *same object* (`is`), not a copy |

## How to Resolve a Relative Import

`from ..web.store import X` inside `pkg/comparator/` means package parts
`["comparator"]`, climb `level - 1`, then the module parts. Do not guess from the file path alone —
build the target from the defining package so `from .web import store` and
`from home_energy_analyzer.web import store` are both caught.

```python
package = list(path.relative_to(SRC).parts[:-1])
climb = node.level - 1
target = package[: len(package) - climb] + node.module.split(".")
```

Compare `defining.resolve() == path.resolve()` to skip a module importing its own names.

## Ratchet Rule

Freeze today's debt instead of blocking the first commit:

1. Keep an explicit `ALLOWLIST` of known violations.
2. Fail when a violation is **not** in the allowlist (new debt).
3. Fail when an allowlist entry is **stale** (fixed debt must shrink the list).
4. Add the counter test for the detector itself, so a broken regex cannot pass silently.

## Rules

- Read source with `encoding="utf-8"` and skip `__pycache__`.
- Ignore dunder re-exports such as `__version__`.
- Never write files into `src/` from a test; if you need a fixture module, parse a string instead.
- A guard must explain the original defect in its docstring with the issue number: the next reader
  needs to know why the rule exists.
- Assert an empty list plus a readable diff (`f"{file}:{line} <- {name}"`), not `assert not found`.

## Verification

```bash
python -m pytest tests/test_architecture_boundaries.py -q
```

Then prove the guard bites: temporarily reintroduce one violation and confirm the test fails.
