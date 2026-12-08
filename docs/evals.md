# Behavioral skill evaluations

The repository uses **Waza** for catalog behavioral evaluation. The framework decision is recorded in `docs/adr/0001-behavioral-skill-evaluations.md`.

## What the evals prove

Catalog suites test trigger boundaries and integration behavior. They are regression evidence, not a universal quality or popularity score. A green suite means the declared cases passed under the recorded executor/model conditions; it does not prove a skill is correct for every prompt or every agent host.

The representative set includes:

- `github-build-or-reuse` — **catalog routing only**: specialized build/reuse decisions activate it while generic evidence research and existing-repository delivery do not. Intrinsic behavior is owned upstream by `ghspain/github-build-or-reuse`.
- `social-publishing` — attribution, privacy, and typo-only boundaries.
- `github-repo-autopilot` - autonomous repository delivery, auditable reversible decisions, deferred non-blocking research, and no-merge / CI safety boundaries.
- `evidence-based-decision-research` — primary-evidence discipline and false-precision refusal.
- `wayback-evidence-capture` — fixed-snapshot-only evidence export with hashes and provenance; refuses live-site screenshots and certified-evidence claims.
- `personal-agentic-delivery` — selected-mode isolation, concept batching within effective budgets, local-only authorization and real size/correctness gates.
- `issue-creation` — a compact issue-first/approval-gate workflow.
- `planning` — new-work structuring, provider ownership, degraded GitHub/Jira operation, and the explicit mutation boundary of the planning capability plugin.
- `smart-shopping-advisor` — Costco Same-Day basket routing via store profiles, live dated prices and offer validity, membership amortization, and corporate-analysis / recipe boundaries.
- `backlog-management` — existing-backlog cleanup, cross-provider source-of-truth rules, degraded provider reads, and the boundary with greenfield planning.

## Canonical skill source

Behavioral evidence must point at the real portable skill, never an eval-only copy. A suite name resolves uniquely to one of:

```text
skills/<name>/SKILL.md
plugins/<plugin>/skills/<name>/SKILL.md
```

The validator fails if the name is missing or becomes ambiguous across those namespaces. Capability-plugin skills therefore get the same Waza evidence without being copied into the root catalog merely for testing.

For embedded capability skills, the owning package must contain both `plugin.json` and `distribution.config.json`. This keeps behavioral evidence attached to a real generated/distributable capability boundary.

## Upstream ownership boundary

For a `download` + `authoritative: upstream` root catalog skill, do not copy the upstream behavioral suite into this catalog. The upstream repository should test the product's intrinsic promises; the catalog adds only behavior that is specific to coexistence, routing, packaging, synchronization or catalog policy.

`github-build-or-reuse` is the first explicit example:

```text
ghspain/github-build-or-reuse/evals/...   intrinsic product behavior
svg153/skills/evals/github-build-or-reuse integration/routing behavior
```

Its mirrored runtime payload remains replaceable by the generic sync mechanism, while local integration evals stay outside that payload.

## Repository convention

Production suites live in `evals/<skill-name>/`, never in generated cross-agent manifests or inside an upstream-authoritative mirrored payload. The `skill:` field in `eval.yaml` must equal the suite directory name, and tasks live under `tasks/*.yaml`.

Each suite must resolve to exactly one canonical skill source. Each task has one routing grader: legacy `trigger` (lexical prompt matching, pointing to the canonical SKILL.md) or `skill_invocation` (actual SDK events). Positive invocation requires the target name; negative invocation forbids it. Natural invocation requires `inject_skill_body: false` and no synthetic routing nudge. A positive still needs an independent behavioral grader. The first event-based pilot is `github-build-or-reuse` (catalog integration only); no other suites are migrated until live evidence is reviewed.

## Pull-request validation: no model credentials

PR validation is intentionally unprivileged:

```bash
python -m pip install 'PyYAML>=6,<7'
python scripts/validate-evals.py
skill_dir="$(python scripts/validate-evals.py --resolve-skill-dir <name>)"
waza spec verify --skill "$skill_dir" --eval evals/<name>/eval.yaml
```

`.github/workflows/eval-static.yml` runs the repository validator, a pinned, checksum-verified Waza `spec verify` and `waza preflight` (local static inspection of task files and graders; it never starts an agent or model). The preflight step fails on `unknown schema field ignored` warnings and on an invalid task, because Waza loads a task with an unknown field as a warning and silently drops the field. It does not call an LLM and receives no model secret. Invalid paths, ambiguous skill sources, duplicate task IDs, missing positive/negative coverage, mismatched trigger graders, malformed catalog ownership, and invalid capability-package ownership fail before behavioral execution.

The static workflow watches both root catalog skills and `plugins/**/skills/**/SKILL.md`, so changing an embedded planning skill cannot bypass its behavioral contract.

## Trusted model-backed runs

`.github/workflows/eval-behavioral.yml` runs only from `workflow_dispatch` or the repository schedule. It is deliberately absent from `pull_request`, so untrusted fork code cannot receive model-backed execution credentials.

The `copilot-sdk` executor uses the GitHub Copilot SDK's **documented authentication variables** rather than a repository-specific variable name:

1. `COPILOT_GITHUB_TOKEN` — preferred explicit user/service token;
2. `GH_TOKEN` — GitHub CLI-compatible fallback supported by the SDK;
3. `GITHUB_TOKEN` — GitHub Actions built-in token.

The repository workflow supports two trusted modes:

- **organization-owned repository:** use the built-in `GITHUB_TOKEN` with `copilot-requests: write`; no stored Copilot secret is required, but the organization must enable the GitHub policy that allows Copilot CLI/requests billed to the organization;
- **user-owned repository:** configure the repository secret `COPILOT_GITHUB_TOKEN` with a Copilot-compatible user token. The SDK supports OAuth/GitHub App user tokens and fine-grained PATs; do not use a deprecated classic `ghp_` PAT.

`svg153/skills` is currently user-owned. If `COPILOT_GITHUB_TOKEN` is absent, behavior now depends on the trigger:

- a **scheduled** run records an explicit `skipped — no supported Copilot credential` job summary and exits without model evidence, avoiding a noisy weekly failure;
- a **manual `workflow_dispatch`** fails deliberately before model execution. A manually requested evidence run must never appear green when no model actually ran.

The previous `COPILOT_SDK_TOKEN` name was removed because it is not an authentication variable consumed by Waza/Copilot SDK.

Once a supported credential path is available, the workflow runs suites under `evals/` using the `copilot-sdk` executor, including capability-plugin skill suites. Which suites run, with which model and at what cost is described in [Cost controls](#cost-controls).

### Workspace isolation

Waza gives each task an empty temp workspace, but the agent is an ordinary process with the runner user's privileges and can discover and modify the real checkout (for example through `~/work`). A first model-backed run (44134233088) showed this: one autopilot task ran `git init` in the checkout's parent directory followed by `git clean -ffd`, deleting `evals/` so every later suite failed with `failed to load spec`.

`scripts/run-behavioral-suites.sh` therefore:

- resolves the suite list to absolute paths once, before any suite runs;
- runs each suite from a fresh, disposable copy of the repository under `$RUNNER_TEMP`, so any mutation stays in the copy;
- makes the real checkout and its parent directory read-only while a suite runs (defense in depth; it stops accidental `git clean`, `git checkout`, `rm` and `git init`, not a deliberate `chmod`);
- compares `HEAD`, the current ref and `git status --porcelain` (ignoring the results directory) before and after each suite, and aborts with an error naming the suite if the checkout changed.

The script refuses to start when the checkout is not clean.

### Token exposure and single-suite runs

- When `COPILOT_GITHUB_TOKEN` is present (`user-token` mode) the agent environment contains no `GITHUB_TOKEN` or `GH_TOKEN`: the workflow does not export it and `scripts/run-behavioral-suites.sh` unsets any ambient one. The Copilot SDK only needs `COPILOT_GITHUB_TOKEN`, and a model-driven agent then cannot call `gh` against the live repository. `GITHUB_TOKEN` (`github.token`) is passed only in `actions-token` mode.
- Tasks that need repository state must provide it as inline `inputs.files` fixtures and set a task-level `timeout_seconds`, instead of relying on the live repository (see `autopilot-maintain-repo-no-merge`).
- `workflow_dispatch` accepts an optional `suite` input to run a single suite. It is passed through an environment variable, must match `[a-z0-9-]+` and must exist as `evals/<suite>/eval.yaml`; empty runs every suite. Scheduled runs only run changed suites (see below).

Each model-backed run retains for 14 days Waza JSON, JUnit XML and per-task transcripts where available. Treat those artifacts as diagnostic evidence, not as a one-dimensional public quality score.

## Cost controls

Model-backed runs spend Copilot AI Credits (Waza 0.41 reports them; premium requests are the legacy unit). Three controls keep that bounded.

### Schedule policy: only changed suites

The schedule (`17 4 * * 1`, Mondays 04:17 UTC) no longer runs all suites. `scripts/eval_cost.py select` runs a suite only if one of its inputs changed since the last successful model-backed run:

- `evals/<suite>/**`;
- the skill directory the suite targets, resolved from the `skill:` field to `skills/<skill>/` or `plugins/*/skills/<skill>/`;
- the shared machinery: `scripts/run-behavioral-suites.sh`, `scripts/install-waza-ci.sh` (the Waza pin) and `.github/workflows/eval-behavioral.yml`. A change to any of these runs **every** suite. `scripts/eval_cost.py` itself is deliberately not shared machinery: it is unit-tested and only decides what to run.

**Baseline.** A run that executed suites and finished successfully on the default branch uploads a tiny artifact, `waza-eval-baseline` (`baseline.json` with the run's SHA, retention 90 days), as its last step. The next scheduled run lists those artifacts with `gh api` (needs `actions: read`; the step is the only one that receives a token) and diffs that SHA against `HEAD` (the checkout uses `fetch-depth: 0` for this). Properties:

- it is written only after every step succeeded, so a failing suite leaves the old baseline in place and that suite is retried on the next schedule;
- it is written only by runs that covered every suite with each suite's own model: scheduled runs, or manual runs without `suite` and with `model: default`. Single-suite or model-override manual runs never advance it;
- scheduled runs that selected nothing write no marker and keep the old one.

**No baseline = run nothing.** If no unexpired marker exists (first run after this policy lands, or no model-backed run for 90 days) or the baseline commit is unreachable, the scheduled run evaluates nothing, spends zero AI Credits and says so in the step summary. Create the baseline with one manual dispatch (empty `suite`, `model: default`); that run costs a full pass (see below).

**Manual dispatch** keeps its previous behaviour: every suite, or the single `suite`. `force_all: true` ignores `suite` and runs everything; it never consults the baseline.

### Model registry and dispatch

`config/eval-models.json` is the canonical model allowlist and profile registry (#114). CI checks both static choice dropdowns against it. The shell delegates actor and judge validation to Python. New IDs are documented candidates, not account-qualified or skill-quality evidence. `default` selects the suite model or the calibrated Haiku 4.5 fallback until a cheaper candidate is measured; no implicit `auto` actor selection. A separate `judge_model` input overrides the Waza judge default (task-level grader model settings may still take precedence). Judge overrides never advance the catalog baseline. Select `inventory_only: true` to run `waza models --json` and list account-visible IDs without inference; The MAI Code 2 Flash candidate uses `mai-code-2-flash`; every actual run first checks selected IDs against the current SDK inventory before inference. No new model is quality-qualified by inventory alone.

### Bounded model matrix

For trusted manual comparison, select one catalog suite, keep model=default, provide 2–4 comma-separated registry IDs in `matrix_models` (e.g. `mai-code-2-flash,claude-haiku-5.5`), a fixed optional judge, and `trials: 1` for smoke or 2–3 for preliminary repeatability. Each cell has its own disposable checkout and `eval-results/<suite>--<model>/results.json` plus JUnit and transcripts. The cumulative budget stops before the next cell if exhausted; a single in-flight cell can still overshoot. This uses Waza's native model/trial/judge flags per cell so the wrapper can retain the existing budget gate. Matrix/explicit trial overrides never advance catalog baselines. All actor and judge defaults are resolved explicitly from parsed YAML or the registry fallback; report configuration must agree. Actual usage/model metrics remain the source of observed model provenance; no tested tier is inferred or published automatically. Each completed cell emits `declared-contract.json` (task and suite content hashes) and `evidence-status.json` (execution classification, requested/reported models, observed usage IDs, per-task trial and per-grader counts, credits and run/commit provenance). The workflow adds `evidence-index.json` and a model-by-task summary table. Broken or skipped evidence has no behavioral pass rate; calibration remains a separate kind. These indexes complement, not replace, raw Waza artifacts.

### Model and budget per suite class

Waza 0.41.0 (the original cost-control implementation; the current pin is v0.42.3) supports `config.model`, `config.timeout_seconds` (and per-task `timeout_seconds`), `config.first_event_timeout_seconds` and a `--model` CLI override (checked against the source at tag `v0.41.0`). It still has **no max-turns / turn-cap setting** and no hard spend cap in `waza run` (AI-credit budgets exist only in the opt-in `compare collect` flow and are documented there as not atomic spending caps): `max_iterations` and `max_tool_calls` exist only as `behavior` grader rules that fail a task after the fact and do not stop spending. The per-task timeout is therefore the only hard cap.

| Class | Suites | Model | Timeout per task |
| --- | --- | --- | --- |
| Routing | `github-build-or-reuse` (2 of 3 tasks are trigger-only; the third adds one verdict check) | `claude-haiku-4.5` (`config.model`) | 150 s |
| Behavior | every other suite (all mix trigger graders with response-quality prompt graders) | registry fallback `claude-haiku-4.5` (`model` unset) | 300 s |

Source for the choice (GitHub Docs, [model multipliers](https://docs.github.com/en/copilot/reference/copilot-billing/request-based-billing-legacy/model-multipliers-for-annual-plans), read 2026-11-17): Claude Haiku 4.5 is 0.33x, the cheapest widely available model listed; MAI-Code-1.1-Flash is 0.25x but is left off the allowlist because its Copilot CLI model id could not be verified without a run. The page lists no 0x model and says multipliers apply only to Pro/Pro+ annual plans still on request-based billing; GitHub moved other plans to usage-based billing on 2026-06-01 ([models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing)), so re-check the table before relying on a multiplier. Token prices on the [models and pricing](https://docs.github.com/en/copilot/reference/copilot-billing/models-and-pricing) page (same date): Claude Haiku 4.5 $1.00 in / $5.00 out per 1M tokens, Claude Sonnet 4.6 $3.00 / $15.00; newer cheaper candidates such as Claude Haiku 5.5 ($0.10 / $0.50) and MAI Code 2 Flash ($0.05 / $0.25) are not allowlisted because their Copilot CLI model ids were not verified without a model run. Switching the routing suite to one of them is the next cost lever once an id is confirmed. Behavior suites now use the calibrated registry fallback until #114 qualifies a cheaper actor and appropriate judge.

`workflow_dispatch` input `model` (registry IDs or `default`) overrides every selected suite's model. It is a `choice` input, re-validated against the same allowlist in `scripts/run-behavioral-suites.sh`, and reaches the script only through the `WAZA_MODEL` environment variable, never through `${{ }}` inside `run:`. Validation (`scripts/validate-evals.py`) rejects any `config.model` outside the allowlist and any `timeout_seconds` outside 1..600.

### Cost reporting

After each run the step summary has an `AI Credits per suite` table (suite, model, AI Credits, tasks) built from `summary.usage.ai_credits` in each `results.json` (the authoritative total Waza reads from the Copilot SDK; if it is absent, the per-model `model_metrics.<model>.ai_credits` are summed only when every model reports one, because Waza treats a partial aggregate as unavailable). A suite with no AI Credits falls back to the legacy `summary.usage.premium_requests` (older results only), shown as `N premium requests (legacy)` and left out of the credit total, which is then flagged `(partial)`. A suite whose usage is missing or unparsable shows `not reported`. The totals cover the sessions Waza starts (tasks, triggers, prompt graders), not account-wide Copilot usage.

### Run budget guard

`workflow_dispatch` input `max_credits` (default `50`, string) caps the cumulative AI Credits of one run via `scripts/run-behavioral-suites.sh` and `scripts/eval_cost.py guard`. The guard runs **between suites**, summing the `results.json` files already written; it is cumulative, so each suite is checked against all spend that preceded it. Scheduled runs get the same default because `inputs` are empty there (`inputs.max_credits || '50'`).

It is fail-closed: the run aborts and fails, and no baseline marker is written, when the cumulative spend exceeds the cap **or** any finished suite reports no AI Credits (missing, unparsable or partial usage makes the total a lower bound that cannot be verified).

Overshoot is bounded by one suite: Waza has no native atomic spend cap — its execution budgets cover wall time, model turns and tool calls only — so the suite in flight when the cap is crossed always completes. Set `max_credits: 0` to disable the guard. Because the default 50 does not fund a full manual pass, raising the cap is the explicit consent step before running a full baseline.

### Cost expectations

Measured on the default model with Waza 0.38.6, in the legacy premium-request unit and **before the graders were actually running** (see "Task graders" below; prompt graders add judge sessions, so expect higher numbers; first measurement in AI Credits comes from the next run's summary), premium requests per suite per run: backlog-management 4, deck-design-system 1, design-engineering 14, evidence-based-decision-research 3, github-build-or-reuse 34 (3 routing tasks, 2-3 minutes each with live research), github-repo-autopilot 36-38. Those six are about 92-94 of the total; the other eleven suites were not measured.

| Scenario | Legacy premium requests (0.38.6, graders not running) |
| --- | --- |
| Old weekly schedule, those six suites only | about 92-94 per week |
| Scheduled run, nothing changed (or no baseline) | 0 |
| Scheduled run, one suite changed | that suite's cost, e.g. 1-14, up to 38 for autopilot |
| `github-build-or-reuse` with Haiku (expected) | roughly 34 x 0.33, about 11; unmeasured, check the first summary |
| Full manual pass | previous total, minus the routing saving |

Weekly cost is now proportional to churn instead of constant. Shared-machinery changes (workflow, runner script, Waza bump) still trigger a full pass, so batch them.

### Forcing a full run

Actions > Trusted Behavioral Skill Evaluations > Run workflow, then either leave `suite` empty or tick `force_all`, keep `model: default`, run from the default branch. Or `gh workflow run eval-behavioral.yml -f force_all=true`.
## Interpreting workflow status

The trusted runner verifies each attempted suite's fresh `results.json` and Waza exit code before continuing, independently of the optional credit cap. `RAN/PASS` means complete successful grader evidence; `RAN/FAIL` means completed behavioral failure (the suite remains red); `SKIPPED` and `ERROR` mean incomplete or invalid evidence and abort further suites. Missing reports, stale reports, empty graders, no judge verdict, incomplete trials and inconsistent counts or exit codes cannot create a green baseline. Offline regression fixtures exercise these cases; a deliberate negative control is not an operational error. Before starting an actor, the runner records the declared task IDs, trial count and grader names/types from the canonical suite; completed evidence must include every declared grader in every trial (extra Waza-generated assertions are allowed). Fresh JUnit counts must agree with the JSON report. Checkpoints are not yet supported by this catalog evidence contract. This is not a security sandbox or proof of the correctness of grader criteria. The Copilot secret is scoped to credential detection, inventory and execution steps rather than the whole job. Scheduled no-op runs remain explicitly skipped in their job summary and do not write a baseline.


Do not infer behavioral evidence from the workflow name alone:

- static Waza verification proves only schema/path/grader contract validity;
- a scheduled trusted run may be deliberately skipped when no supported credential exists;
- a successful manual trusted run implies the workflow found a supported credential and reached model-backed execution, but the retained Waza results remain the actual task-level evidence;
- a failed manual run with no credential is an evidence-integrity guard, not a skill regression.

### Repeatable evaluator calibration

Set `calibration_only: true` on the trusted workflow, leave `suite` empty and `force_all` false, and use an explicit inexpensive actor/judge and a small credit budget (e.g. 10). The two controls live under `tests/fixtures/eval-calibration/`, outside the catalog. A correctly failing negative control returns Waza exit 1; the wrapper returns green only when both actor text checks pass, the known-good judge passes, the deliberate-failure judge fails with explicit evidence, and JSON/JUnit and the budget guard agree. No catalog baseline marker is written. Original live evidence: [run 48185643933](https://github.com/svg153/skills/actions/runs/48185643933).

## Local execution

Root catalog skill:

```bash
waza run evals/github-build-or-reuse/eval.yaml \
  --output eval-results/github-build-or-reuse/results.json \
  --reporter junit:eval-results/github-build-or-reuse/junit.xml

waza spec verify \
  --skill skills/github-build-or-reuse \
  --eval evals/github-build-or-reuse/eval.yaml
```

Capability-plugin skill:

```bash
waza spec verify \
  --skill plugins/planning/skills/planning \
  --eval evals/planning/eval.yaml
```

`./scripts/install-waza-ci.sh` is intentionally CI-specific: it pins Waza v0.42.3 and verifies the Linux x86_64 release SHA-256.

## Task graders

A task file keeps `graders:` at the **top level**, next to `inputs:` and `expected:`. Under `expected:` Waza accepts only `should_trigger`, `output_contains`, `output_not_contains`, `output_contains_any`, `outcomes`, `tool_calls` and `behavior`. Before the Waza 0.41 upgrade every task here nested `graders:` under `expected:`; Waza logged `unknown schema field ignored for same-major compatibility` and ran those tasks with no grader at all, so neither the trigger check nor the prompt judges ever executed. `scripts/validate-evals.py` now rejects `expected.graders` and requires top-level graders, and the static workflow fails on the preflight warning.

```yaml
id: example
name: Example
inputs:
  prompt: ...
expected:
  should_trigger: true
graders:
  - type: trigger
    name: activation
    config: {skill_path: skills/example/SKILL.md, mode: positive, threshold: 0.6}
```

Consequence for cost: the prompt graders now run, each as a judge session counted in the task's AI Credits. Re-measure the per-suite cost from the first summary after this change.

## Adding or changing an eval

1. Decide who owns the behavior: upstream intrinsic contract or catalog/plugin integration concern.
2. Target the canonical `SKILL.md`; do not create a testing copy.
3. Start from actual activation/hard rules rather than generic benchmark prompts.
4. Add at least one positive prompt and one realistic non-trigger boundary.
5. Positive cases need a behavioral grader in addition to trigger accuracy.
6. Prefer stable behavioral contracts over stylistic wording checks.
7. Keep catalog evals outside upstream-authoritative mirrored payloads.
8. Run `python scripts/validate-evals.py`, Waza `spec verify` and `waza preflight evals/<name>/eval.yaml` (it prints a warning for any ignored field).
9. Use a trusted behavioral run before treating a major behavior change as validated.
