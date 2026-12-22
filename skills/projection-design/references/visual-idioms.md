# Visual idioms by repository typology

Idioms borrowed from tools reviewers already know. Each entry: the question it answers, the idiom, the reference that inspired it, and what the extractor must carry.

## Design system (tokens, fonts, logos, components)

| Question | Idiom | Reference | Extractor carries |
| --- | --- | --- | --- |
| How much does this colour change, and where is it used? | Split swatch (before half / after half), hex values, perceptual distance ΔE in OKLab, resolved alias chain | Token diff generators (added / removed / renamed / changed) | Raw and resolved values per token, alias graph |
| Does text stay readable? | Text/background pairs drawn with the real colours, WCAG 2.2 ratio and AA/AAA badge; flag pairs that cross a threshold | Contrast checkers | Declared pairs, both resolved colours |
| What does the font change look like? | Specimen in a size cascade with the real font; glyph overlay before/after; metrics and licence | Font specimen pages, font inspectors | Font bytes (`data:` URL), family, weights, licence file |
| What changed in a logo? | Before/after on light and dark tiles; provenance and checksum | Image diff 2-up and onion skin | SVG/PNG bytes, declared source and hash |
| How does a component look now? | Component rendered with each revision's CSS, side by side | Storybook stories, visual-regression baselines | Component HTML sample plus the CSS and resolved tokens it uses |
| Who receives the change? | Consumer list | Dependency graphs | Consumer manifest |

A standard input format for tokens is the W3C Design Tokens Community Group JSON; prefer it over ad-hoc CSS parsing when the repository has it.

## Container image

| Question | Idiom | Reference | Extractor carries |
| --- | --- | --- | --- |
| Which tool versions change, and is each one verified? | Supply-chain table: component, from → to, verification (digest, version + checksum, unpinned package, repo file) | Dependency bot PR tables | Parsed `FROM`, downloads with version and checksum, package installs |
| Same version, different hash? | Explicit alarm row | Supply-chain incident reviews | Version and checksum per download, per revision |
| Where does the weight go? | Circle packing by layer and origin, area = bytes, union of both revisions | Layer explorers (`dive`), `container-diff` | Layer sizes from the registry manifest of the pinned digest; download sizes; "not measured" when unknown |
| What enters the image unpinned? | Highlight unpinned packages | Image linters | Package list with pin state |

## API contract

| Question | Idiom | Reference |
| --- | --- | --- |
| Is it breaking for clients? | Operation list grouped by breaking / non-breaking / info | OpenAPI diff tools |
| Which parameters, types or defaults change? | Per-operation parameter table with before → after | Changelog generators for APIs |

## Infrastructure as code

| Question | Idiom | Reference |
| --- | --- | --- |
| What will be created, changed or destroyed? | Resource list grouped by action with counts first | Plan summaries |
| Does it widen access? | Highlight policy, network and identity changes | Policy-as-code reports |

## Dependencies

| Question | Idiom | Reference |
| --- | --- | --- |
| Which versions move and how far? | Table: package, from → to, semver jump, licence change | Dependency bot PR bodies |
| What else does it pull in? | Tree diff, new transitive packages highlighted | Lockfile diff tools |

## Workflows / CI

| Question | Idiom | Reference |
| --- | --- | --- |
| What runs, when, with which permissions? | Job graph with triggers and permission badges | Workflow visualizers |
| Are actions pinned? | Table of `uses:` with pin state | Workflow hardening linters |

## Generic patterns

- **Union layout.** Lay out the union of both revisions, size by the max of both sides, so nothing moves when toggling before/after.
- **Facts strip.** A short list of computed facts at the top ("2 pairs drop below AA", "1 tool changes hash without a version change").
- **Fold unchanged.** Unchanged entities collapse to a count.
- **Textual twin.** Every visual answer has a sentence form for the PR comment fallback and screen readers.
