---
name: projection-design
description: "Trigger: design a projection for a repository; visual pull request review with Projections; custom projection renderer from review cases; compare visual approaches for a projection; map visual ideas to Projections technical limits. Design GitHub Next Projections (extractor, rules, renderer) from reviewer questions: classify the repo, list review cases per change type, pick visual idioms from established tools, map them to the sandbox and determinism limits, build diff-first and prove each case with a rendered comparison."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Projection Design

Design a custom [GitHub Next Projections](https://github.com/githubnext/projections) projection (extractor, rules and renderer) starting from the questions a reviewer asks about a pull request, not from the data that happens to be easy to extract.

## Activation Contract

Use when the user wants a new or better projection for a repository: a visual review of what a pull request changes in a design system, a container image, an API contract, infrastructure, dependencies, workflows or any other repository typology; when they want to compare visual approaches before building; or when an existing projection "works" but does not answer what reviewers need.

Do not use for installing or upgrading Projections itself, for adopting a built-in projection unchanged (`projections adopt` is enough), for general dashboards that are not tied to a revision diff, or for UI work outside a projection renderer.

The `projections` skill that `projections init` writes into the repository (the same text `projections help authoring` prints) explains *how* to author: exploring the codebase, aiming for recognition, visual craft, the SDK and kit. This skill adds the review layer on top: *which* reviewer questions the projection must answer, per change type, and the proof that it does. Read both; when they disagree on an API detail, the installed CLI wins.

## Hard Rules

- **Review cases first.** No extractor code before the review-case matrix (`assets/templates/review-cases.md`) exists and every row has a reviewer question.
- **Pin the version.** Record the Projections version in use and re-read `projections help authoring` for it. Limits in `references/technical-limits.md` are dated; verify each one you rely on.
- **Diff mode is the product.** The single-revision view is secondary. Unchanged entities fold away; changed values show before and after.
- **Always a fallback.** Where the PR comment may be drawn by a built-in renderer, the extraction must also read well in a standard schema (for example `graph/v0`).
- **Prove each case.** Every row of the matrix gets one synthetic change, a rendered PNG of the comparison and a restored working tree. A green check is not evidence.
- **Check the CI effect.** After merge, download the extraction artifact and count entities; do not trust the run colour.
- **Public-safe output.** When the projection or this analysis will be shared outside the owning organization, strip internal names, tokens, logos and repository details.

## Decision Gates

| User wants | Run phases |
| --- | --- |
| An opinion on which projection fits a repo | 1–3 |
| A design they can review before code | 1–4 |
| A working projection | 1–6 |
| Replace an existing projection | 1–6, then delete the old one in the same PR |

## Execution Steps

Details and examples for every phase are in `references/method.md`.

1. **Typology.** Classify the repository (design system, container image, API contract, IaC, library, workflows, docs, data). Find the source of truth files and the change types that actually land, from recent merged PRs and bot updates.
2. **Review cases.** Fill `assets/templates/review-cases.md`: change type → reviewer question → evidence needed → risk if missed. Keep 4–8 rows; merge rows with the same question.
3. **Visual idioms.** For each question, pick how established tools show it (`references/visual-idioms.md`): token diffs, contrast badges, font specimens, Storybook/Chromatic baselines, `dive`/`container-diff`, Renovate tables, OpenAPI diff, plan diffs, circle packing. Prefer one strong idiom per question over many weak ones.
4. **Map to limits.** For every idiom, check it against `references/technical-limits.md`: theme-token rule and off-system subtrees, sandbox CSP (`data:` only), extractor determinism and network, entity and size limits, which renderer draws the PR comment. Write the result as a table with a verdict per idiom (fits / fits with workaround / drop).
5. **Build.** Scaffold with `projections init <id> --renderer custom`. Extractor emits the entities the matrix needs plus the fallback schema; rules turn risks into required or advisory checks; renderer implements diff mode first, then the single view. Embed fonts and images as `data:` URLs in the extraction.
6. **Verify.** Follow `references/verification.md`: `projections check`, `projections enforce`, renderer tests, one synthetic change per review case rendered with `projections compare ... --png`, working tree restored, PR opened with the PNGs, post-merge artifact inspected.

## Contributing back

To send a fix, a guide or a built-in to Projections itself, use the `upstream-contribution` skill with `references/contributing-upstream.md`, this project's profile (where its rules live, the gates that catch outsiders, and what the maintainers ask of built-ins).

## Outputs

- `analysis.md` (or the PR description): typology, review-case matrix, idiom choices with references, limit mapping table, known gaps.
- The projection under `.github/projections/<id>/` with extractor, rules and rule tests, renderer source and committed `dist/`.
- One PNG per review case, attached to the PR.

## Gotchas

- Before v0.12.0 the `nested-accents` render check ("change hues never stack") also walked `data-projections-off-system` subtrees, so real brand colours drawn as text on brand fills failed it. From v0.12.0 the marker exempts a subtree from every *look* check and keeps the *behavior* checks (`packages/renderers/testing/off-system.md` lists both groups). On older versions, draw such samples as SVG shapes.
- Some kit labels are fixed English strings (for example the `DataTable` "Change" column); `statusPlacement="heading"` shows the change as an icon instead. Note it as a known gap rather than forking the kit.
- Network in an extractor makes it environmental: pin what you fetch (digests, versioned URLs) so two runs of the same revision agree, and fail loudly on network errors.
- Short CI durations can still be real extractions, and long green runs can be empty: inspect the artifact.
