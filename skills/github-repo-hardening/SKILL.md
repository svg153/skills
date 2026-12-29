---
name: github-repo-hardening
description: "Trigger: repository hardening, repo governance consistency, CI setup for OSS repos, branch protection, Dependabot, CodeQL, issue/PR templates, release automation, repo badges, K8s-grade repo hygiene, consistency across a portfolio of public repos. Plan and apply repeatable repository hardening safely."
license: MIT
metadata:
  author: svg153
  version: "1.0"
---

# GitHub Repository Hardening

## Activation Contract

Use to bring any public repository to a consistent, reviewable quality baseline
(typecheck/lint/CI, release automation, Dependabot, CodeQL, templates, meta files,
badges, branch protection) — especially to keep a **portfolio** of OSS repos consistent.
`assets/config.schema.json` is the configuration contract; `scripts/harden.mjs` is the
execution authority. Start with read-only discovery and read
[execution safety](references/execution-safety.md) before planning. Module catalog and
per-module checklists: [modules](references/modules.md).

## Hard Rules

- Infer owner, repo, stack and existing state before asking. Ask only unresolved values,
  open-ended; never invent governance the repo does not have.
- Reconcile read-only first: inventory every module target, classify each as
  `missing | matches | differs`, and present per-module decisions. Disabled modules cause
  no module-specific calls.
- **Never delete** GitHub resources or files. Conflicting resources are proposed for
  `replace` (same path, managed content) or left alone with a report note; removal is a
  human decision outside this skill.
- All artifacts in English (international repos): workflows, templates, docs, commits, PRs.
- Run `plan` before mutation. Apply only with the exact SHA-256 authorization value from
  the reviewed plan; never reuse it after any config, discovery or plan change.
- Require `gh`, authentication, target access and a valid configuration before mutation.
- Secrets never enter plans, reports or artifacts; API keys stay out of config files.

## Decision Gates

| Situation | Action |
| --- | --- |
| Target matches the managed template | Skip, report alignment, ask nothing. |
| Target missing, module enabled | Propose create from template. |
| Target differs or incompatible | Ask one per-module choice: `replace`, `adapt`, or `leave`. |
| Discovery or permissions unavailable | Never assume absent; stop that module's decision. |
| No interactive authority | Stop with a decision-required handoff; invent no flags. |
| Config, discovery or plan changed | Reconcile again and regenerate the final plan. |

## Execution Steps

1. Reconcile read-only (discovery) and build the reviewed manifest from confirmed facts.
2. Validate the manifest against `assets/config.schema.json`.
3. Plan: `node scripts/harden.mjs --config hardening.json --mode plan` (writes a JSON plan
   with an authorization value; read-only).
4. Review the report; approve its exact authorization value.
5. Apply: `node scripts/harden.mjs --config hardening.json --mode apply --authorize '<value>'`.
6. Verify: re-run discovery, confirm every `create|replace` landed, run the repo's own gates
   (`npm run typecheck`, `npm run lint`, its test runner, `node ci/validate-manifest.mjs` when
   present), and report per-repo evidence (PR link, CI run, check names).
7. For portfolios: repeat per repo; never batch-apply across repos without a plan per repo.

## Output Contract

Emit one JSON report with `validation`, `discovery`, `plan`, `completed`, `skipped`,
`failures` and `authorization` evidence. Nonzero exit never claims success; partial
mutations stay visible in the report. A plain plan is read-only evidence, never permission.

## References

- [Execution safety](references/execution-safety.md)
- [Modules](references/modules.md)
- [Configuration schema](assets/config.schema.json)
- [Example configuration](assets/example.config.json)
- [Hardening executor](scripts/harden.mjs)
- [Portable test runner](scripts/run-tests.mjs)