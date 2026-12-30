---
name: instagram-publishing
description: "Trigger: publishing or scheduling Instagram reels, carousels, posts, or stories for a professional account; reactivating a dormant Instagram account and diagnosing why profile visits do not convert; mirroring short-form video from other channels into Instagram with native captions; measuring Instagram pieces and updating the publishing method from results. Operate one professional Instagram account as a measured distribution channel: select and adapt existing pieces, publish only with explicit authorization, measure every piece at 48-72h and 14 days, and improve the method from evidence after each batch."
license: "MIT"
metadata:
  author: "svg153"
  version: "1.0"
---

# Instagram Publishing

Operate one professional Instagram account as a measured distribution channel:
select pieces from an existing content system, adapt them natively, publish only
with explicit authorization, measure every piece, and improve this skill from
evidence after each batch.

This catalog skill is the portable method. Account-specific facts — handle,
baseline metrics, bio decisions, scheduled inventory, design tokens, and the
evidence ledger with real numbers — live in the consumer's private profile,
never in this public catalog. Read that profile before acting; if none exists,
create one from the template in `templates/consumer-profile.md` and treat every
number in it as dated evidence, not as a permanent truth.

## Activation Contract

Use this skill when:

- planning, drafting, scheduling, or publishing Instagram reels, carousels,
  posts, or stories for the account named in the consumer profile;
- reactivating a dormant professional account or auditing why it does not
  convert profile visits into followers, interactions, or link taps;
- mirroring short-form video already produced for other channels into
  Instagram with native captions instead of copy-pasting them;
- measuring published pieces and updating the publishing method from results.

Do not use it for: personal/life content on a professional account, publishing
community pieces as if they were the account owner's own work, direct-message
outreach, buying engagement, or generic social drafting for other platforms
(that is `social-publishing`; this skill is the Instagram operating loop).

## Hard rules

1. **One account, verified.** Confirm the exact destination account and handle
   before every write. Never publish professional pieces to a personal account
   or community pieces to a personal profile, or vice versa.
2. **No publication without explicit authorization.** Drafts, plans, captions,
   and measurement are free to prepare. Publishing or scheduling a piece or a
   batch requires the account owner's explicit go-ahead for that piece or that
   closed batch, in the channel where the work is managed. A handoff from
   another account or agent never substitutes for it. If a consumer profile
   names a stricter autonomy policy, that policy wins.
3. **A closed authorized batch runs whole.** When the owner authorizes a batch
   (pieces, account, dates/times, quantity), execute it end to end, verify by
   read-back, and report once. Do not ask for per-item approval inside it.
4. **Honest evidence.** Never invent growth, reach, best posting times, or
   performance claims. Metrics the API does not return are "no data", not zero.
   Small samples are clues, not formulas; say the sample size and date range.
5. **No self-modification at runtime.** Improvements learned from a batch are
   proposed as a pull request to this skill (and recorded in the consumer
   ledger); the skill never rewrites itself while publishing.
6. **Privacy split.** No credentials, private repository content, client or
   employer-confidential material, or personal-life content enters captions,
   carousels, stories, or the public skill. Aggregated or redacted evidence
   only.

## Baseline first (reactivation diagnosis)

Before planning content, record a dated baseline in the consumer profile:

- followers, following, post count, account type (personal/creator/business),
  bio text and bio links, date of the last published piece;
- account insights for the longest window the API allows (note the real
  window; some APIs cap account insights at ~91 days, so an annual figure may
  simply not exist — say so instead of estimating);
- per-piece history for what exists: format, date, `Views`, `Likes`,
  `Comments`, and `Accounts reached` / `Saves` / `Shares` /
  `Average watch time` only when actually returned;
- which metrics returned no data (commonly `Net followers`,
  `Most active times`, demographics, `Shares`, `Replies` on personal-type
  accounts). "No data" blocks conclusions; it does not license guessing.

A dormant account (no pieces for months, stale bio, profile visits without
`Bio link taps`) is a reactivation problem, not an optimization problem: fix
bio/link conversion first, then create a recent signal with consistent
cadence. A burst followed by abandonment teaches the algorithm and the
audience nothing; constancy beats intensity at small scale.

## Preflight for every piece or batch

1. Inventory what already exists: scheduled/published pieces on every channel,
   clips already produced, editorial packages in flight. Reuse; never
   duplicate a piece or compete with an existing schedule.
2. Verify the target: account, handle, piece identity (clip ID/title, source
   post), format, and that the piece belongs to this account (profile vs
   community vs personal).
3. Estimate cost before spending: generation credits/minutes, editing time,
   and any paid boost. Stay inside the authorized batch cap; ask before
   exceeding it.
4. Freeze the batch before executing: piece list with identifiers, account,
   dates and times in the owner's timezone, caption/template version, cost
   cap, and stop conditions.
5. Execute idempotently: check what is already published/scheduled before each
   item and skip what exists, so a resumed batch never duplicates.
6. Read back after writing: confirm the piece is live/scheduled with the
   intended caption, cover, and time. If a write outcome is uncertain, check
   state before retrying; never blind-retry a publish.
7. On rate limits (HTTP 429) stop all calls to that API for the task and
   report what remains. On repeated server errors, stop that read and state
   how much was read.

## Selecting pieces

Default factory pattern for a technical/professional account that already
produces short video elsewhere:

- **Mirror a selection, not everything:** 3–4 vertical reels per week chosen
  from clips already scheduled on other channels, with captions rewritten for
  Instagram. Instagram is a cheap mirror of an existing system, not a new
  production front.
- **One saveable carousel per week** derived from the canonical long-form
  source (blog/article): a checklist or framework people keep. Saveable
  content attacks the usual zero in `Saves`/`Comments` better than another
  loose reel.
- **Stories for conversation:** a simple poll or open question tied to the
  week's thesis, and a recap at the end of a measurement window. Near-zero
  cost, first conversation signal.

Selection criteria, in order:

1. **Concrete problem with a proper name** beats announcements. A named
   technical problem or failure mode outperforms seasonal/news announcements
   and "new video on YouTube" posts with no idea of their own.
2. **Benefit title** ("make your repos alive…") earns `Likes`/`Saves` even
   when it is not the most viewed; problem titles earn `Views`. Alternate both
   hook types deliberately so the ledger can compare them.
3. The piece must stand alone on Instagram: if the idea only exists behind an
   external link, it is not a piece yet.
4. Attribute collaborators and community work exactly; never present others'
   work, or community pieces, as the account owner's own.

## Templates

### Reel caption

```text
<Hook: the concrete problem or benefit, first line, no preamble>

<2–4 short lines: what happens, what you did/found, the caveat if evidence is
exploratory — say so up front, no benchmark claims without a benchmark>

<A real question the reader can answer from their own experience>

#<3–5 specific hashtags>
```

- First person, plain tone, no pretension or teaching-from-above; a summary
  sounds like a summary, ideas, evolution, and opinion.
- Links are not clickable in captions: point to the bio link ("link in bio")
  and keep the bio link pointing at the canonical source.
- No hashtag walls, no engagement bait, no promises or figures that are not
  sourced.

### Carousel (saveable checklist)

- 4:5 portrait, one idea per slide, readable at phone size, consistent design
  system from the consumer profile (colors, type, contrast AA).
- Slide 1: problem/benefit hook. Middle slides: the checklist steps, each
  with the why in one line. Last slide: caveat/limits, source link in bio,
  and the question.
- Caption follows the reel template; the carousel must be worth saving even
  without the caption.

### Story poll / recap

- One question, two honest options, tied to the week's thesis — not a quiz
  with a rigged answer.
- Recap story at the end of a window: what was published, what was learned,
  one open question. Report only numbers that were actually measured.

### Reel cover

- A frame or designed cover where the hook text is legible in the profile
  grid; the speaker/problem visible, no non-speaker occupying the frame.
  Vertical 9:16 (1080×1920); carousel/post 4:5 (1080×1350) unless the
  consumer profile says otherwise.

## Timing hypothesis

If `Most active times` returns no data, there is no measured optimum: pick
the slot already used for verticals on other channels (factory default
18:30–19:00 in the owner's timezone) and label it a hypothesis. Contrast it
deliberately: keep format and hook type comparable across at least two slots
over a measurement window before moving the default, and record slot per
piece in the ledger so timing is a variable, not folklore.

## Publishing

- Publish/schedule only under Hard rule 2/3. Keep account, media order,
  caption, cover, and scheduled time unchanged through approval.
- Media files live in the workspace before upload; each video needs a cover
  image; captions up to the platform limit (2,200 characters).
- Scheduling support varies by account type/plan: if scheduling is refused,
  report it and do not silently publish immediately instead. If scheduled
  content cannot be listed/edited via API, say so and point to the app.
- After publishing, read back the live piece (URL, caption, cover) and record
  it in the ledger the same day.

## Measurement and improvement loop

This is the point of the skill: it gets better with every publication.

For each published piece, record in the consumer evidence ledger
(`templates/evidence-ledger.md`):

- at **48–72 hours** and again at **14 days**: `Views`, `Accounts reached`,
  `Average watch time`, `Content interactions`, `Likes`, `Comments`,
  `Saves` and `Shares` when returned, plus account-level `Profile visits`,
  `Bio link taps`, and `Net followers` for the window;
- the variables that could explain the result: format, hook type
  (problem/benefit), topic, source piece, day/slot, caption question used;
- "no data" explicitly where the API returns nothing. Never backfill zeros.

After each batch or measurement window:

1. Compare like with like (same format, similar hook) and state n and dates.
   A single piece is an anecdote; do not promote it to a rule.
2. Write what was learned into the ledger: which hook/format/slot/topic
   worked, with the numbers behind the claim.
3. Propose skill updates as a pull request when a pattern repeats (a
   correction or result seen 2–3 times becomes a rule; one-off taste stays
   one-off). Update the consumer profile baseline with the new dated figures.
4. Decide explicitly whether Instagram stays in the standard batch, changes
   cadence, or pauses — with the data, not by drift.

## Decisions that stay with the account owner

Mark these as pending in the consumer profile until the owner decides; never
apply them silently:

- bio text and bio link changes (profile changes are public);
- switching account type (personal → creator/business) to unlock metrics;
- starting, stopping, or changing the cadence/batch;
- new theses, employer/client topics, figures, promises, or anything with
  reputational or contractual risk.

## Final checklist before publishing

- [ ] Exact account and handle verified; piece belongs to this account.
- [ ] Owner authorization covers this piece/batch; batch frozen if applicable.
- [ ] Hook in the first line; real question at the end; 3–5 hashtags.
- [ ] Claims sourced or qualified; exploratory evidence labelled, no invented
      benchmarks, figures, or results.
- [ ] Attribution exact; no private/client/employer-confidential content.
- [ ] Cover legible in grid; format/dimensions right; caption within limit.
- [ ] Bio link points at the canonical source the caption references.
- [ ] Ledger row created; 48–72 h and 14-day measurement scheduled.
- [ ] Read-back planned immediately after publish/schedule.
