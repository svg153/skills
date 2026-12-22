# Verification

A projection is done when each review case is proven with a rendered comparison, not when CI is green.

## Static checks

```bash
projections check -p <id> --trust          # extractor, rules and renderer checks
projections check -p <id> --trust --no-render   # faster loop while editing extractor/rules
projections enforce                         # rule results as CI will see them
npm test --prefix .github/projections/<id>/renderer   # needs Playwright Chromium and PROJECTIONS_CLI
```

The CLI can take many seconds to start; run it with stdin closed (`< /dev/null`) and a timeout in scripts.

## One synthetic change per review case

For each row of the review-case matrix:

1. Make the smallest working-tree change that represents the case (bump a version, change a token, swap a font file, change a checksum but not the version).
2. Render the comparison:

   ```bash
   projections compare HEAD --trust -p <id> --definition-revision working-tree --png case-<n>.png
   ```

3. Look at the PNG and answer the row's reviewer question from it alone. If you cannot, the idiom or the extraction is wrong: fix it and repeat.
4. Restore the working tree (`git restore` / `git checkout -- <files>`) and confirm `git status` is clean except for the projection itself.

Also render the single-revision view (`projections show -p <id> --trust --png show.png`).

## Rebuild check

Rebuild the renderer and confirm the committed bundle is identical; CI usually serves the committed bundle and does not build it.

## Pull request

- Attach the PNGs, one per review case, with the question each answers.
- State which renderer will draw the PR comment for the version in use and what the fallback shows.
- List known gaps honestly.

## After merge

- Find the push run that extracted on the default branch.
- Download the extraction artifact and check the projection file exists and the entity count matches expectations.
- Short runs can be real and long green runs can be empty: the artifact is the evidence.
