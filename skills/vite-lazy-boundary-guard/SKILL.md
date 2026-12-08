---
name: vite-lazy-boundary-guard
description: "Trigger: Vite bundle regression, eager heavy import, chunk split, lazy loading guard, bundle analysis, initial-load bloat, React.lazy not working. Protect lazy-loaded code in Vite/React apps with a post-build chunk-boundary guard that fails when heavy buckets leak into the eager entry closure, plus a treemap-based bundle analysis workflow. Proven on a Vite + React + TypeScript app with 40+ chunks."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Vite Lazy Boundary Guard

## Activation Contract

Use when a Vite (or Rollup-based) app relies on `React.lazy` / dynamic `import()` to keep heavy code (charts, PDF/xlsx libs, calculation engines) out of the initial paint, and you need to either (a) diagnose what is actually in the eager closure, or (b) prevent regressions where a new static import silently re-eagerizes a lazy bucket.

Do not use for webpack code-splitting specifics or for apps that intentionally bundle everything eagerly.

## The core failure mode

`React.lazy(() => import("./Feature"))` looks correct, but one transitive **static** import (a type re-exported as a value, a barrel `index.ts`, a shared util) pulls the feature — and its heavy dependencies — into the entry chunk closure. The lazy boundary silently stops working: no error, no warning, only a slower first paint. Grep cannot find this: the leak is in the *graph*, not in a file.

## Workflow 1 — Diagnose (bundle analysis)

1. Generate the treemap: set `rollup-plugin-visualizer` with `template: "treemap"` and `filename: "dist/bundle-analysis.html"` behind an `ANALYZE=1` env flag so normal builds stay fast.
2. Parse the treemap JSON (it is embedded after `const data = `) to build per-chunk sums: for each `nodeMetas[uid]`, walk `moduleParts` to attribute each module's `renderedLength` to its chunk file.
3. Identify the **eager closure**: read `dist/index.html`, collect the entry `<script>` plus every `<link rel="modulepreload">` tag, then walk static `import ... from "./chunk-*.js"` / export edges between chunk files (chunks reference each other by relative filename). Anything reachable from the entry without a dynamic edge is eager.
4. Report heavy buckets present in the eager closure with their sizes — those are the regressions or misconfigured splits.

## Workflow 2 — Guard (prevent regressions)

Add a post-build script (`npm run check:chunks`, wired after `npm run build` and into CI) that:

- Reads `dist/index.html`, computes the eager entry closure exactly as in Workflow 1.
- Declares `LAZY_BUCKETS`: the exact chunk-name substrings that must NEVER appear in the closure (e.g. `lib-calculations`, `vendor-recharts`, `vendor-xlsx`, `feature-*`).
- Exits non-zero with the offending chunk list when any lazy bucket is reachable.

Key implementation details that matter:

- Match bucket names against chunk **filenames** (`chunk-lib-calculations-*.js` after `manualChunks`/`function(id)` naming), not module ids.
- Walk edges with a visited set; both `import` and `export ... from` statements create edges in Rollup output.
- Fail loudly (`process.exit(1)`) — a guard that only warns is not a guard.
- Re-run the guard after every refactor that moves code between barrels; barrels are the usual leak source.

## Fix patterns when a leak is found

- Replace value re-exports of types with `import type` / `export type` at the leak site.
- Split the shared module: keep the pure helper eager, move heavy companions behind the dynamic import.
- If a bucket must stay shared, carve a small eager `bucket-edge` chunk instead of promoting the whole bucket.

## Anti-patterns

- Trusting `React.lazy` presence in source as proof of code-splitting — always verify the built closure.
- Timing-based tests to detect bundle bloat (flaky); use the static graph guard instead.
- Patching `manualChunks` names without re-running the guard — chunk names drift silently.