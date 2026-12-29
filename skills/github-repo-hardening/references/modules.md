# Modules

Each module is optional (`managed: false` or omitted disables it and its API/file calls).
Templates live in `assets/templates/`; the renderer substitutes `{{owner}}`, `{{repo}}`,
`{{node_version}}`, `{{ci_check_name}}`.

| Module | Targets | Notes |
| --- | --- | --- |
| `ci` | `.github/workflows/ci.yml` | Node repos: `npm ci`, typecheck, lint, pure/standalone test suites, manifest + i18n validators when present. Python repos: `ruff`/`pytest` equivalents. |
| `release` | `.github/workflows/release.yml` | Auto GitHub release on `v*` tags (`--generate-notes --verify-tag`). |
| `dependabot` | `.github/dependabot.yml` | `github-actions` weekly + `npm`/`pip` monthly, grouped. |
| `codeql` | `.github/workflows/codeql.yml` | `javascript-typescript` (or detected language) on PR/main/weekly schedule. |
| `templates` | `.github/PULL_REQUEST_TEMPLATE.md`, `.github/ISSUE_TEMPLATE/*` | PR checklist with safety/i18n/evidence; bug + feature issue forms. |
| `meta` | `CODEOWNERS`, `.editorconfig`, `.gitattributes`, `.gitignore` | Owner line, LF + binary rules, ignores for tooling dirs. |
| `changelog` | `CHANGELOG.md` | Keep-a-Changelog skeleton; entries maintained per release. |
| `badges` | `README.md` patch | CI + release + license badges; link row to Contributing/Changelog/Roadmap. |
| `protection` | branch protection of `main` | Required status check = CI job name, `strict: true`; admins not enforced when solo maintainer (documented tradeoff). |
| `media` | `README.md` media section | Demo video/GIF + screenshots gallery + architecture diagram (Mermaid) when the repo lacks them. |

## Per-module checklist

- **ci**: gates match the stack; pure/host-independent suites runnable without proprietary
  CLIs; job name stable for `protection`.
- **release**: tag-triggered; notes auto-generated; no npm publish unless intended.
- **templates**: forms (YAML) preferred over markdown issues; PR template asks for evidence.
- **protection**: check name must equal the CI job name exactly; `strict` true so branches
  carry `main` before merge.
- **media**: demo media shows no secrets; screenshots ≥ listing minimums when the platform
  requires them (e.g. Orca directory: ≥1280×800).

## Stack recipes

- **Node/TS plugin or app**: `package.json` scripts `typecheck|lint|test:ci|test`; vendored
  host types when the toolchain ignores its generated types dir; `tsx`/node-test shim for
  host-independent suites (see `svg153/orca-plugin-nan-usage` `ci/`).
- **Python**: `requirements-dev.txt` pin, `ruff check`, `pytest`, `validate-*.py` scripts.
- **Docs/notes repos**: link check + i18n/consistency scripts instead of compile gates.

## Portfolio consistency

Keep one shared baseline across repos: same CI job name, same badge row, same PR checklist,
same Dependabot/CodeQL cadence. Deviations must be recorded in the repo README ("Deviations")
so consistency is auditable, not accidental.