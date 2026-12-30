# Review patterns from real contributions

Lessons from maintainer reviews, written in general terms. Add a row whenever a review teaches something that would apply to another project.

## Identity and modelling

| Lesson | Example |
| --- | --- |
| IDs name the thing, never its position, version or line | An unnamed build stage keyed by its index changes ID when a stage is added above it |
| Model the shared thing once and put per-use details on the relationship | One `image:<registry>/<repository>` entity; the tag, digest and pin go on each stage's `builds-on` |
| Names follow the project's naming family | Plural kind names, like the project's other built-ins (`container-images` beside `kubernetes-resources`) |
| Match the reference tool's semantics, including case rules | Stage names compared case-insensitively, as the build tool does |

## Process

| Lesson | Example |
| --- | --- |
| Don't ask what the guide answers | "Fail or warn on a syntax error?" was already "warn and skip" in the guide |
| A good draft is small and shaped as asked | The library/entry split the maintainer described, one recognizer family, and questions at the end |
| Ask about trade-offs the guide doesn't settle | Dependency weight and MSRV of a parser, the ID scheme, schema shape |
| Gates fail on things code review won't catch | File length, cyclomatic complexity, a path in a comment read as non-portable, a declaration that needs a registry entry |
| Maintainers may test more than you did | They ran a reference corpus through the reader and reported findings by severity: fix the ones that lose data silently first |
| Keep the reply point by point | Each item: done (commit), follow-up (issue link) or limitation (docs line) |
| External PRs need a maintainer to approve CI | Push fixes in batches; expect a delay before checks run |
| External accounts can't request reviewers | Mention the maintainer in the PR body |

## Self-review prompts

- Which sentences in the guide say "never", "must", "rather than"? Is each one true of my diff?
- Is there a helper in the project for this (redaction, warnings, absent results, ID prefixes) that I re-implemented or skipped?
- What happens with 0 files, 1 broken file, 2 files with the same key, a file 10,000 levels deep, a token in a URL?
- Would the reference implementation read this input the same way?
