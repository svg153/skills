# Untrusted input, published output

Tools that read a repository (extractors, linters, generators, CI actions) run on code nobody vetted. Their output often ends up in public places: PR comments, artifacts, logs and caches. Ask every question below before review. Each "yes" needs a fix and a test.

| Question | Typical case | Fix |
| --- | --- | --- |
| Can a credential reach the output? | `https://${TOKEN}@host/...`, `?token=...`, `user:pass@` in a URL read from a file | Use the project's redaction helper if it has one; otherwise strip userinfo and query strings. Test with a fake token |
| Do messages quote input text? | A parser error that prints the offending line | Name the file and line only; never echo content, a tool's raw output or paths from the environment |
| Is recursion or nesting bounded? | Thousands of nested brackets, deep YAML anchors, huge heredocs | Count depth or size before handing input to a recursive parser; warn and skip past the limit |
| Do globs match more than intended? | `Dockerfile.*` matching `Dockerfile.dockerignore` | Exclude known look-alikes and add a fixture for each |
| Is anything dropped silently? | Two items with the same key, a statement the parser rejects | Warn, naming what was skipped; never keep only the first without saying so |
| Does one bad file fail everything? | A grammar error in one of twenty files | Warn and skip that file, unless the project's contract says to fail |
| Is "nothing here" distinguished from "empty"? | All files excluded | Use the project's absent or not-applicable result, not an empty success |
| Is an unresolved value treated as a known one? | `FROM ${REGISTRY}/app` counted as the default registry | Keep unresolved values as written, and never let them pass an allow-list |
| Are option values mistaken for operands? | `--proxy http://...` read as a download, `--default-release x` read as a package | Parse each command's options with their arity |
| Does it match the reference implementation? | Line continuations, escape directives, case-insensitive names | Test against the reference tool's own test files locally, even when they can't be vendored, and keep synthetic fixtures for the repository |

## Why these get missed

- **Our fixtures share our assumptions.** We write fixtures for the cases we thought of. The reference implementation's corpus and the maintainer's fuzzing find the others, so run a corpus or a differential test before review.
- **"It's only metadata" is wrong.** Once output is published, anything in it is published.
- **Happy-path ergonomics.** Failing loudly feels safe, but in a tool that reads many files it turns one bad file into no output at all. Projects that run on many repositories usually prefer warn-and-skip, and say so in their guides.
