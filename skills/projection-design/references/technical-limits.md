# Technical limits checklist

Verified against Projections **v0.8.0**, and re-checked on **v0.12.0** where noted. Limits move between releases: confirm each one you depend on with `projections help authoring` for the installed version and the release notes.

## Renderer

| Limit | Detail | Consequence for design |
| --- | --- | --- |
| Theme-token rule | Every colour, font size, spacing and radius in the renderer must come from the theme, so the view follows light/dark and host styling | Our chrome uses kit components and tokens only |
| Off-system subtrees | A subtree marked `data-projections-off-system="<reason>"` may use data-driven styles | Real swatches, real fonts, logos and rendered components live there, each with a reason |
| Sandbox CSP | `default-src 'none'; script-src 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; font-src data:; media-src data: blob:; worker-src blob:; connect-src 'none'` | No network and no files from the renderer: images and fonts travel in the extraction as `data:` URLs; `new FontFace(name, 'url(data:font/woff2;base64,...)')` works; inline `<style>` and Shadow DOM work |
| Bundle | Self-contained `dist/index.html`, committed; CI serves it and does not build it | Keep it small (PR artifact pages cap around 4 MiB); rebuild and compare before committing |
| Dependencies | Anything the bundler packs (for example `d3-hierarchy` for circle packing) | Prefer small, tree-shakable libraries |
| Render checks | From v0.12.0 an off-system subtree skips every *look* check (palette, type scale, spacing, change hues, label centring, drawn surfaces) and keeps the *behavior* checks (selection, hover, accessibility, layout stability); before v0.12.0 only `palette`, `type-scale` and `spacing` skipped it. v0.12.0 also adds `status-glyphs` and a stricter `still-controls` | On older versions draw data-driven colour samples as SVG shapes; on any version give off-system images alt text and a stable size |
| Kit text | Some kit labels are fixed English strings; `DataTable`'s `locale` only affects number formatting and sorting | Use `statusPlacement="heading"` or accept the gap |
| Built-in renderers | `file-packing` (alias `treemap`) is a circle pack; `architecture/v0`, `graph/v0` and others exist | Reuse one before writing a custom renderer when it answers the question |

## Extractor

| Limit | Detail | Consequence |
| --- | --- | --- |
| Determinism | Classes `pure` (default), `environmental`, `observed` | Stable ids and sort orders; no timestamps; declare the class honestly |
| Network | Off unless the definition declares `"execution": {"network": true, "determinism": "environmental"}`; built-in live modes need `--trust` and a saved-result offline input | Fetch only pinned references (digests, versioned URLs); exit non-zero on network errors; offer an offline input when you can |
| Output size | About 64 MiB of output | Embedded fonts and images count; subset or downscale |
| Entities | About 50 000 entities | Aggregate and fold |
| Time | 30 s default, raise with `execution.timeoutMs` | Cache nothing between runs; keep fetches few |

## Where the view is seen

| Surface | Which renderer draws it (v0.8.0) | Consequence |
| --- | --- | --- |
| Local viewer, `show`, `compare --png` | The custom renderer | Primary place to review during development |
| PR artifact page | The custom renderer bundle | Size limit applies |
| PR comment | The built-in renderer for the schema; from v0.10.0 the custom renderer, taken from the default branch once merged | Emit a standard schema (for example `graph/v0`) so the comment still reads; a new renderer shows in comments only after its first merge |

## Rules

| Limit | Detail |
| --- | --- |
| Severity | Required rules block, advisory rules inform |
| Tests | Rule test files with passing and failing fixtures run in `projections check` |

## Local tooling

- The CLI may take many seconds to start; close stdin and set a timeout in scripts.
- Renderer tests need Playwright Chromium and the `PROJECTIONS_CLI` path.
- `init` / `adopt` may write local bookmark files that should not be committed.
