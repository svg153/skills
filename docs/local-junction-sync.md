# Local junction sync (single-source skills)

The catalog repository `svg153/skills` is the single source of truth for
locally installed agent skills. Agent runtimes that read skills from user
directories consume the catalog through NTFS junctions instead of independent
copies.

## Two-checkout topology

Two local checkouts of `svg153/skills` exist, each with a single job:

| Checkout | Role | Rules |
| --- | --- | --- |
| `C:\Users\<user>\.copilot\repos\skills` | **Sync clone.** Serves the junctions and is maintained by the daily `skill-sync-daily` automation. | Stays on `main` always. No feature branches, no manual edits, no `git checkout` to other branches. |
| `C:\Users\<user>\skills` | **Dev clone.** Day-to-day feature work: branches, commits, PRs, `npx skills`, new skills. | Feature branches and PRs happen here only. Push, then merge via PR; the sync clone picks the result up on the next daily pull. |

Why two clones: a single checkout cannot both stay pinned on `main` (junctions
and the daily sync require it) and host day-to-day branch work — checking a
feature branch out of the sync clone silently breaks every installed skill.
Keeping the work in the dev clone makes that failure mode impossible: the sync
clone's branch guard then only ever flags genuine accidents.

## Layout

| Path | Role |
| --- | --- |
| `C:\Users\<user>\.copilot\repos\skills\skills\<name>` | Canonical skill payload (sync clone). |
| `C:\Users\<user>\skills` | Dev clone for feature work and PRs. |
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

A daily automation (`skill-sync-daily`) runs in the sync clone
(`~\.copilot\repos\skills`):

1. `git pull --rebase` the default branch (this is also how merged PRs from the
   dev clone reach the junctions).
2. Detect working-tree changes under `skills/` that originate from agent edits
   made through the junctions.
3. Run the privacy gate (see below); only if it passes, commit them on
   `chore/skill-sync-<date>` and push, so catalog changes always go through the
   normal PR/CI validation path.
4. End on `main`, always. If the sync clone is found on any other branch, the
   automation stops and reports instead of touching it — that state means
   someone ran feature work in the sync clone by mistake; move it to the dev
   clone instead.

Quick day-to-day commands (run in the **dev clone**, not the sync clone):

```powershell
cd $env:USERPROFILE\skills
git checkout -b task/<topic>      # feature work here only
git push -u origin task/<topic>   # then open a PR and merge it
```

## Privacy gate (mandatory before any sync commit or push)

`svg153/skills` is a **public** repository: every push publishes content, even
without a PR, and git history is permanent. Agent edits arrive through the
junctions and land in the sync clone's working tree, so the sync automation
must screen what it is about to publish (step 3.5 in `skill-sync-daily`).

Block the commit (leave changes in the working tree, report file:line and the
matched pattern) when a diff contains:

- **Secrets**: GitHub PATs (`ghp_…`, `github_pat_…`), `sk-…`/`sk-ant-…` keys,
  AWS keys, Slack tokens, private key blocks, or any literal
  `password`/`passwd`/`secret` assignment. Placeholders, environment variables,
  Credential Manager references and `example.com`/`example.invalid` values are
  fine.
- **Real-machine paths**: `C:\Users\<real-username>`, `/home/<real-username>`,
  `/Users/<real-username>` (use `<user>` placeholders in docs).
- **Private network/identity**: LAN IPs (`192.168.x.x`, `10.x.x.x`), internal
  hostnames (`.home`, `.lan`, `.local`), Tailscale/VPN host names.
- **Session artifacts**: session-state UUIDs with content, offer tokens,
  cookies.

When a skill legitimately needs machine-specific data (for example a home
router profile), the fix is not to publish it: mark the skill
`sync.strategy: local` in `metadata.yaml` and keep the specifics out of the
public catalog, or generalize the content to placeholders. Remember that git
history stays public even after sanitizing: removal requires an explicit,
owner-approved history rewrite.

## Verification

After any junction change, confirm:

```powershell
Get-Item ~\.copilot\skills\<name> | Select-Object LinkType, Target
(Get-FileHash ~\.copilot\skills\<name>\SKILL.md).Hash -eq (Get-FileHash repos\skills\skills\<name>\SKILL.md).Hash
```

Both agents must still list the skill (for example `skills` CLI listing or the
runtime's skill discovery output).