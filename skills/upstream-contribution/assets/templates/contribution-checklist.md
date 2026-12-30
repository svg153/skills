# Contribution checklist: <project> / <change>

Toolchain pins: <language versions>  ·  Guide(s): <paths>  ·  CI for external PRs: <needs approval?>

## The project's own rules

One row per normative sentence in CONTRIBUTING, the change-type guide and the acceptance checklist.

| Source (file:line) | Rule | Applies? | Evidence in the diff |
| --- | --- | --- | --- |
| | | yes / no | test, golden, command |

## Untrusted input (references/untrusted-input.md)

| Question | Status | Evidence |
| --- | --- | --- |
| Credentials / query strings in URLs | | |
| Input text quoted in messages | | |
| Recursion / nesting bounded | | |
| Globs over-match | | |
| Silent drops | | |
| One bad file fails all | | |
| Absent vs empty | | |
| Unresolved values pass allow-lists | | |
| Option values read as operands | | |
| Reference-implementation corpus run | | |

## Gates run locally

| Gate | Command | Toolchain | Result |
| --- | --- | --- | --- |
| format | | | |
| lint | | | |
| tests | | | |
| file standards | | | |

## Privacy

- [ ] No employer, client, internal repository or person names in code, fixtures, commits or PR text
- [ ] Fixtures are synthetic
