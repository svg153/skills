# Local junction sync (single-source skills)

This repository is the single source of truth for locally installed agent skills.
Agent runtimes that read skills from user directories consume the catalog through
NTFS junctions instead of independent copies.

## Layout

| Path | Role |
| --- | --- |
| `C:\Users\<user>\.copilot\repos\skills\skills\<name>` | Canonical skill payload (this repo). |
| `~\.copilot\skills\<name>` | Junction → `repos\skills\skills\<name>` (Copilot CLI / Copilot App). |
| `~\.codex\skills\<name>` | Junction → `repos\skills\skills\<name>` (Codex). |
| `~\.claude\skills` | Junction → `~\.copilot\skills` (Claude shares the same installed set). |
| `~\.agents\skills` | Junction → `~\.copilot\skills` (shared discovery path). |

Non-catalog infrastructure directories (for example `~\.codex\skills\_shared` and
`.system`) are left untouched; only catalog skills are junctioned.

## Remote-reference skills (stubs)

Some catalog entries are **remote references**: their full payload lives in the
official upstream repository, and this repo keeps only a stub
(`SKILL.md` + `metadata.yaml` + top-level license/attribution files +
`agents/openai.yaml` when present). The stub's `metadata.yaml` keeps the
authoritative pointer: `origin`, `origin_path`, `origin_ref`, and `license`.

Rationale: vendoring payloads of upstream skills that we never modify adds
hundreds of files (~30 MB for the big ones) without value. The catalog still
lists and distributes the skill, and its origin metadata records where the full
payload comes from.

Consequences:

- `sync` stays on the `manual`/curated mode on purpose. These stubs are NOT
  `download`-managed: the daily upstream-sync workflow must not re-vendor the
  payload into this repo.
- Installed junctions for a stub skill resolve to the stub. When the full skill
  is needed locally, materialize the payload on demand from the official
  repository, outside this repo, for example:

```bat
git clone https://github.com/<owner>/<repo> "%TEMP%\<repo>"
robocopy "%TEMP%\<repo>\<origin_path>" "%USERPROFILE%\.copilot\skills-upstream\<name>" /E
```

  or install it with the skills CLI directly from upstream
  (`npx skills add <owner>/<repo>`), and point the junction at that copy
  instead of the repo stub.
- To update a stub to a newer upstream revision, change `origin_ref` in
  `metadata.yaml` in a normal PR; do not commit the payload.

## Why

- One edit propagates to every agent runtime: no copy drift between `.copilot`,
  `.codex`, and `.claude`.
- Edits an agent makes to an installed skill land directly in the repo working
  tree, where validators and CI can review them.
- `git pull` in the repo instantly updates every agent.

## Creating a junction

From an elevated or user-level `cmd.exe` (no admin rights needed for `/J`):

```bat
rmdir "%USERPROFILE%\.copilot\skills\<name>"
mklink /J "%USERPROFILE%\.copilot\skills\<name>" "%USERPROFILE%\.copilot\repos\skills\skills\<name>"
```

Repeat for `~\.codex\skills\<name>` when the skill is shared with Codex.

## Removing a junction safely

Always delete the junction itself, never its contents:

```bat
rmdir "%USERPROFILE%\.copilot\skills\<name>"
```

`rmdir` (and `Remove-Item` without `-Recurse` on the link) removes only the link.
Avoid `rd /s` or `Remove-Item -Recurse` on a junction: on some PowerShell versions
it can delete the target directory contents.

## Drift handling

A daily automation runs in this repo:

1. `git pull --rebase` the default branch.
2. Detect working-tree changes under `skills/` that originate from agent edits
   made through the junctions.
3. Commit them on `chore/skill-sync-<date>` and push, so catalog changes always
   go through the normal PR/CI validation path.

## Verification

After any junction change, confirm:

```powershell
Get-Item ~\.copilot\skills\<name> | Select-Object LinkType, Target
(Get-FileHash ~\.copilot\skills\<name>\SKILL.md).Hash -eq (Get-FileHash repos\skills\skills\<name>\SKILL.md).Hash
```

Both agents must still list the skill (for example `skills` CLI listing or the
runtime's skill discovery output).