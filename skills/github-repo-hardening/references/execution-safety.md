# Execution safety

Mandatory boundaries for `scripts/harden.mjs` and any agent driving it.

## Plan → authorize → apply

1. `--mode plan` performs **read-only** discovery (local filesystem + `gh api` GETs) and emits
   a JSON plan containing, per module target: path, classification (`missing|matches|differs`),
   proposed operation (`create|replace|skip`), and the plan's SHA-256 `authorization.value`.
2. The authorization value is a hash over the **normalized plan including discovery state**.
   Any change to config, discovery, target repo or plan invalidates it.
3. `--mode apply --authorize '<value>'` refuses to run unless the value matches the plan's
   current authorization exactly. Stale or partial values are rejected, not patched.

## Never delete

- The applier emits only `create`, `replace` (same path, managed content) and `skip`.
- Conflicting or legacy resources (old workflows, stale templates) are reported as
  `differs → replace/leave` decisions; removal is always a human decision made outside
  this skill (manual `git rm` / API delete with review).
- Branch protection changes use `PUT` on the protection endpoint only when the module is
  enabled and the plan was authorized; protection is never removed by this skill.

## Transport and auth

- All GitHub mutations go through `gh` CLI with the authenticated user; required scopes are
  checked up front (`repo`, `workflow` when workflows are written). Missing auth or scopes
  stop the apply phase before any mutation.
- Reads use `gh api` GET / local `fs`. No write happens during discovery or plan.

## Commit and PR hygiene

Commit and PR headers must satisfy the target repo's own rules (e.g. commitlint
`header-max-length`, conventional-commit types). Keep headers short and check the repo's
hook config before pushing; a red `commits` job blocks merge gates elsewhere.

## Secrets

- Config files and plans never contain tokens or API keys. Repositories whose checks need
  secrets keep them in the host's secret store (e.g. Orca plugin secret store), never in
  workflow files or repo config.

## Verification after apply

- Re-run discovery; every authorized `create|replace` must now classify as `matches`.
- Run the target repo's own gates (typecheck/lint/tests/manifest validators when present).
- Record evidence: PR link, CI run id, protection check names. A repo is only "hardened"
  when its CI is green on `main` after the change lands.