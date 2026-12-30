---
name: upstream-contribution
description: "Trigger: send an upstream pull request from a fork; open an upstream issue in someone else's project; answer a maintainer review on my upstream PR; self-review a patch against an external project's contribution rules; split maintainer review findings into fixes and follow-ups. Contribute issues and PRs to open-source projects you don't maintain: turn the project's written rules into a checklist, review untrusted-input and published-output risks (credentials, quoted input, unbounded nesting, silent drops), match the project's gates locally, open small drafts with concrete questions, and answer reviews point by point with one commit and regression test per item."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Upstream Contribution

Contribute an issue or a pull request to a repository you don't maintain, so that the first review is about the design and not about rules the project had already written down.

## Activation Contract

Use when the user wants to propose, build or update a contribution to someone else's open-source project: opening an issue or discussion, sending a pull request from a fork, answering a maintainer's review, or splitting review findings into this PR and follow-ups.

Do not use for reviewing PRs that others send to the user's own repository (use `community-pr-audit`), for bootstrapping the user's own public repository, or for private repositories where the user is a maintainer.

## Hard Rules

- **The project's written rules come first.** Read CONTRIBUTING, the guide for the kind of change, the decision records it links and the acceptance checklist. Turn every normative sentence ("must", "never", "always", "rather than") into a row of `assets/templates/contribution-checklist.md` and check each one against the diff before asking for review. A maintainer pointing out a rule that was already written is a process failure, not a design discussion.
- **Untrusted input, published output.** Code that reads repository files runs on strangers' repositories, and its output often ends up somewhere public (PR comments, artifacts, logs). Before review, run the questions in `references/untrusted-input.md`: credentials and query strings in URLs, file text quoted in messages, unbounded recursion or nesting, globs that match more than intended, silent drops.
- **Issue first, draft early.** Propose new features in an issue that names the source of truth and the scope. Then open a draft PR with something small and concrete, and put the open questions in it. Don't ask what the guide already answers.
- **Match their gates locally.** Run the project's own quick checks, at the toolchain versions it pins, before every push. If the host can't provide those versions, use a container. If you still can't run a gate, say so in the PR.
- **One review item, one commit, one regression test.** Reply point by point with the commit for each item, and move what you defer into a follow-up issue with a short synthetic repro for each case.
- **Nothing private leaves.** No employer, client, internal repository or person names in code, fixtures, commit messages or PR text. Fixtures are synthetic.
- **Confirm before anything public.** Issues, PRs, comments and reviewer requests go out only with the user's OK, and the text is shown first.

## Execution Steps

1. **Map the project.** Read CONTRIBUTING, the guide for this change type, the issue and PR templates, the changelog convention, the file standards (size, complexity, line length, portability) and the CI plan for external PRs. Recent merged PRs from outside contributors show the tone and the speed to expect. Note the toolchain pins.
2. **Fill the checklist** (`assets/templates/contribution-checklist.md`) with the project's rules, then add the generic rows from `references/untrusted-input.md` and `references/review-patterns.md`.
3. **Propose.** Open an issue in the project's own style: problem, proposal, open questions. Answer existing questions and avoid duplicates (search open and closed issues and PRs).
4. **Build small.** Do the first step the maintainer agreed to, shaped the way they described. Make IDs name the thing, not its position. Make unreadable input warn and skip, not fail everything. Report an absent subject as absent, not as empty.
5. **Self-review against the checklist** row by row, with evidence (a test, a golden, a command output). Then run the local gates.
6. **Open the draft PR**, with what is in, what is not, the evidence and the remaining questions. External accounts usually cannot request reviewers, so mention the maintainer instead.
7. **Answer the review.** Triage each item into *fix here*, *follow-up* or *documented limitation*, and agree the split with the user. Commit each fix with its regression test, then post a point-by-point reply and open the follow-up issue.
8. **Learn.** Rules the maintainer had to point out that were already written are checklist rows you missed. Rules that weren't written are lessons for `references/review-patterns.md`.

## Outputs

- The filled checklist, kept in the PR description or next to the work, not committed upstream.
- An issue, a draft PR, and later a point-by-point review reply and a follow-up issue.
- Updated lessons when a review taught something general.
