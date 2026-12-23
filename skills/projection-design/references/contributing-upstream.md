# Contributing to Projections itself

A project profile for sending issues and pull requests to `githubnext/projections`. Use it with the generic `upstream-contribution` skill. Checked on 2026-12-23 against v0.12.0 and `main`. Re-read the linked files: they change often.

## Where the rules live

| Change | Read first |
| --- | --- |
| Any | `CONTRIBUTING.md` (formatting, invariants, CI plan), `docs/maintainers/file-standards.md`, `changelog.d/README.md` |
| Built-in extractor | `docs/guides/contribute-a-built-in-extractor.md`, especially **Stable IDs**, **Failures, warnings and diagnostics**, **Tests** and the **Acceptance checklist**; `docs/design/built-ins-from-public-parts.md`; `docs/contracts/extractors.md` |
| Renderer or kit | `docs/guides/develop-a-renderer.md`, `packages/renderers/testing/README.md`, `packages/renderers/testing/off-system.md` |
| Docs | Plain Markdown that renders on GitHub, relative links, oxfmt at 80 columns |

## Gates that catch outsiders

| Gate | What trips it | How to run it locally |
| --- | --- | --- |
| `considered` | More than 500 code lines in a file, Markdown included; cyclomatic complexity over 60 | Count non-blank lines; split long files and modules |
| `portability` | Absolute POSIX paths such as `/usr/...`, even in a doc comment | Reword the comment |
| `built-ins` | A `.built-ins/extractors/<id>.yaml` declaration for an extractor the catalog doesn't list | Add the declaration in the same commit as the catalog registration. `check-built-ins.mjs` needs Node ≥ 26.12.1, so use a `node:26` container |
| `format` | Markdown not wrapped by oxfmt | `npx -y oxfmt@<pinned>` on changed files |
| `cargo-fmt`, clippy | Rust style and warnings | The toolchain in `rust-toolchain.toml` (it moves), in a `rust:<pin>` container when the host has no Rust |
| `fragment` | A missing changelog fragment for a user-visible change | `changelog.d/<PR number>.md` with the right `section`, citing `(#<PR>)` |

External PRs need a maintainer to approve each CI run, and an outside account can't request reviewers, so mention the maintainer instead.

## What the maintainers ask for in built-in extractors

- **A thin default pipeline over a public, typed library.** Each stage comes from a public factory with typed options. Recognizers are pure functions from a plain-data model to facts. Inputs are read once into `Options`. Files are read once, in the loader. They want it to be scriptable later.
- **A maintained parser for the format**, tested against the reference tool's corpus. Fixtures stay synthetic, because tests run offline and fixtures can't hold third-party code.
- **No network by default.** Network modes are opt-in and declared, with an offline input. `--trust` guards running repository code, not network access.
- **IDs name the thing:** `image:<registry>/<repository>`, never an index. Per-use details go on relationships.
- **Plural ids** for collections (`kubernetes-resources`, `container-images`).
- **Warn and skip** what can't be read. Report an **absent** extraction when the subject is missing. **Never drop anything silently.**
- **Messages:** use the SDK's `redaction::url_without_credentials` for URLs and drop query strings. Errors name the file and line and never quote content.
- **Bound recursion** before handing input to recursive parsers.

## How they work

- They answer within hours, in long structured comments: answers to your questions, then "before ready", then "also found" with item numbers. Reply with the same numbering.
- They test contributions themselves (for example, running a reference corpus) and report findings by severity.
- They fix what you report quickly and ship it in the next release. Close the loop by testing on that release and saying so in the issue.
