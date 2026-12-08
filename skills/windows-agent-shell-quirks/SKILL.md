---
name: windows-agent-shell-quirks
description: "Trigger: running gh, git, npm, or make commands in PowerShell on Windows; debugging failed agent shell commands on Windows; writing portable automation scripts for Windows agents. Avoid recurring Windows PowerShell command failures for coding agents: chaining rules, no heredocs, gh/git JSON pitfalls, backslash paths, worktree cleanup locks, and pager handling, with tested workarounds for each."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.1"
---

# Windows Agent Shell Quirks

## Activation Contract

Use whenever an agent runs shell commands through PowerShell on Windows (GitHub Copilot CLI/app sessions, CI agents, script authoring). Every rule below comes from observed failures; apply them proactively instead of rediscovering them.

## Chaining and statements

- `&&` only chains native executables. It fails before PowerShell keywords (`if`, `foreach`, `$var = ...`, `function`). Use `;` for PowerShell statements: `$x = 1; if ($x) { ... }`.
- Chain native commands freely: `git fetch origin; gh pr view 12` works, but `git fetch origin && Write-Output done` does not.

## No heredocs

PowerShell has no `<<'EOF'` heredoc. To feed a script to an interpreter, pipe a single-quoted here-string:

```powershell
@'
print("hello")
'@ | python -
```

For short snippets prefer `python -c "..."` or `node -e "..."` with careful quoting.

## Paths

- Always use Windows backslash paths (`C:\repo\src`); forward slashes break tools that expect native paths and UNC-style paths (`\\?\C:\...`).
- Quote paths with spaces. UNC paths in .NET-backed tools may need the `\\?\` prefix.

## gh CLI JSON pitfalls

- `gh --jq` (and `-t`) with nested empty arrays or objects can print misleading partial output. For anything structural, get raw JSON and parse: `gh pr view 1 --json reviewRequests | ConvertFrom-Json`, or use `python -c "import json,sys; ..."`.
- An empty `reviewRequests` array can still be reported as "requested" by loose jq filters. Verify reviewer state by length, not truthiness of a filter.
- `gh api` returns non-zero on 4xx; a `200` on reviewer assignment does not guarantee the request registered (see `copilot-review-recovery`).

## git on Windows

- Always disable pagers: `git --no-pager log`, or pipe to `Out-Host`/`cat`. Interactive pagers hang agent sessions.
- `git ls-remote --exit-code` exits 2 when the ref is absent, 0 when present; treat exit 2 as "ref missing", not as a generic error.
- `git worktree remove` fails while any process holds files in the worktree (editors, terminals, language servers). Close handles, then retry; `--force` plus `git worktree prune` is the last resort, never the first.
- `git branch -D <b>` fails with "cannot delete branch used by worktree" while `<b>` is the checked-out branch of any worktree. Check out another branch first (`git checkout -q <other>`), then delete.
- Line endings: set `core.autocrlf` awareness before mass edits; mixed CRLF/LF inflates diffs and breaks `git diff --check` expectations. If a file is CRLF in the working tree but LF in the index, normalize before committing: `[System.IO.File]::WriteAllText($path, (Get-Content $path -Raw), [System.Text.UTF8Encoding]::new($false))`.

## npm/make on Windows

- `make` on Windows often needs Git Bash; check for a documented Windows launcher flow before assuming GNU make semantics.
- Long-running commands (builds, tests) in agent sessions: raise the wait budget instead of re-running.

## Anti-patterns

- Retrying a failed PowerShell one-liner verbatim after a syntax error instead of fixing the chaining.
- Parsing gh output with ad-hoc string matching when JSON parsing is available.
- Killing worktrees with `Remove-Item -Recurse -Force` while a session still holds them.
- Assuming Unix tool behavior (heredocs, `&&` after keywords, forward-slash-only paths).
