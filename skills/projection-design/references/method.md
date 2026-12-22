# Method: from reviewer questions to a projection

Six phases. Phases 1–4 produce a document a human can review before any code; phases 5–6 build and prove it. Keep the analysis next to the PR (description or `analysis.md`), not inside the projection folder.

## 1. Typology

Answer three questions from the repository itself, not from memory:

| Question | How to find out |
| --- | --- |
| What kind of repository is it? | File inventory, README, build files. Common typologies: design system, container image, API contract, infrastructure as code, library/SDK, workflow collection, documentation site, data/config. A repository can be two at once; pick the one reviewers argue about. |
| What is the source of truth? | The files a change must touch: `tokens.css` or DTCG JSON, `Containerfile`/`Dockerfile`, `openapi.yaml`, `*.tf`, `package.json`, `.github/workflows/*.yml`. Generated files are evidence, not source. |
| Which changes actually land? | `gh pr list --state merged --limit 50`, bot PRs (Renovate, Dependabot), `git log --stat` on the source of truth. Count by change type. |

Also note what already exists: built-in projections (`projections help authoring`, the built-in extractor list), an existing custom projection, CI that already comments on PRs.

## 2. Review cases

Fill `assets/templates/review-cases.md`. One row per change type that lands at least occasionally:

| Column | Meaning |
| --- | --- |
| Change type | Concrete: "bot bumps a tool version", "token value changes", "new font file". |
| Reviewer question | What the reviewer must decide. Phrase it as a question with a yes/no or "how much" answer. |
| Evidence needed | The minimum facts that answer it: before/after values, a threshold, a hash, a rendered sample. |
| Risk if missed | What ships broken if the reviewer cannot see it. This becomes a rule severity. |
| Today | How reviewers answer it now (raw diff, manual check, nothing). |

Rules of thumb:

- 4–8 rows. More means the projection will try to show everything and show nothing well.
- Merge rows that share a question. Split a row when the same change type needs two different answers.
- A row with no reviewer question is noise: drop it.
- Include the suspicious case, not only the happy one (same version but a different checksum; a contrast pair that silently drops below a threshold; a component that changes because a token it uses changed).

## 3. Visual idioms

For each row pick one idiom from `visual-idioms.md`, or from a tool reviewers already trust. Record the reference so the choice is reviewable. Criteria:

- Answers the question in under five seconds for a changed case.
- Shows magnitude, not only presence (ΔE for colours, bytes for layers, ratio for contrast).
- Survives the union of two revisions: positions do not jump between before and after (use the max size of both sides, stable sort keys).
- Has a textual equivalent for the PR comment fallback and for accessibility.

When two idioms compete, sketch both on the same synthetic change and compare the PNGs side by side before choosing.

## 4. Map to technical limits

Make a table: idiom → limit it touches → verdict (fits / fits with workaround / drop) → workaround. Use `technical-limits.md` as the checklist. Typical outcomes:

| Idiom needs | Usual workaround |
| --- | --- |
| Real colours, fonts, images | Off-system subtree with a reason; bytes embedded as `data:` URLs in the extraction |
| Data from the network (registry sizes, checksums) | Declared environmental determinism, fetch only pinned references, fail loudly |
| A rendered component | Inline `<style>` inside a Shadow DOM root, CSS carried in the extraction |
| The PR comment to show the custom view | Check which renderer draws comments for the version in use; emit a standard schema as fallback |
| Many entities | Aggregate (per layer, per package group) and fold unchanged |

## 5. Build

- Scaffold with `projections init <id> --renderer custom --language <lang>`; delete files the scaffold creates that the repository should not commit (bookmark files).
- Extractor: deterministic order, stable ids, one entity kind per review-case subject, facts the rules need, embedded bytes for off-system content, a standard-schema projection for the fallback.
- Rules: each "risk if missed" becomes a rule. Required when the risk ships something broken; advisory when it needs judgment. Write rule tests with one passing and one failing fixture.
- Renderer: diff mode first. Unchanged items fold; changed values use the kit's value-change component; our own chrome uses kit components and theme tokens; data-driven content lives in marked off-system subtrees. Then the single-revision view. Commit the built bundle.

## 6. Verify

Follow `verification.md`. The phase ends when every review-case row has a PNG that answers its question, the working tree is restored, and the post-merge artifact contains the expected entity count.

## Replacing an existing projection

Treat the old projection as one more input to phase 1: list which of its views reviewers actually used. Delete it in the same PR that adds the replacement so the repository never runs both; say so in the PR description.
