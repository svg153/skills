---
name: perf-complexity-regression
description: "Trigger: slow endpoint, quadratic loop, minutes to seconds, profiling, algorithmic regression, backtest too slow, dashboard timeout. Diagnose super-linear code, replace the rescan with an index, prove identical output, and guard with an operation counter instead of a timing test."
license: Apache-2.0
metadata:
  author: svg153
  version: "1.0"
---

## When to Use

A routine is correct but its cost grows faster than its input: a request takes minutes, a year of
data hangs, a dashboard never renders. Use when the symptom scales with history length, list size or
horizon, not with a fixed constant.

## Method

1. **Measure before touching anything.** Time the entry point at 4–5 sizes (e.g. 720, 2160, 4380,
   8760 units). If each doubling takes ~4x, it is quadratic; ~8x is cubic.
2. **Find the inner rescan.** Look for a list comprehension or `any()` over the *whole* collection
   inside a loop over origins, steps or candidates. A timezone conversion, a regex compile, a JSON
   parse or a `stat()` call in that inner position is the usual cost.
3. **Replace with an index.** Precompute once per call (bucket, sorted positions, dict), then answer
   the inner query with `bisect`/lookup. Build the index once and pass it down; do not rebuild it per
   call site.
4. **Prove the output is identical.** Run the old and new implementation over the same fixture and
   compare every produced value (medians, last-value picks, fallbacks). Equality, not "close".
5. **Guard with a counter.** Patch the expensive helper and count invocations; assert a bound. A
   wall-clock assertion is flaky on CI and will be deleted or disabled.

## Counter Guard Shape

```python
calls = 0
real = module._expensive
def counting(value):
    nonlocal calls
    calls += 1
    return real(value)

monkeypatch.setattr(module, "_expensive", counting)
run_the_workflow()
assert calls < 20_000   # pre-fix was several hundred thousand
```

Calibrate the bound from the *fixed* number with headroom (3–5x); state the pre-fix order of
magnitude in the failure message.

## Rules

- Never change an algorithm without a measured "before" and "after" in the PR body.
- Preserve semantics exactly, including tie-breaking and fallbacks; a faster-but-different result is
  a bug, not an optimisation.
- Prefer standard library (`bisect`, `itertools`, `defaultdict`) to a new dependency.
- If the hot path is I/O (network, SQLite), index or batch the query instead; the same shape applies.
- Report both the largest size and the user-visible surface it unblocks (e.g. the dashboard).

## Verification

```bash
python -m pytest tests/<module>_test.py -q
python -m pytest -q          # full suite, coverage gate unchanged
```

Compare the timing table before/after in the same environment.
