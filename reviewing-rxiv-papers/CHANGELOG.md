## 0.1.2 — 2026-12-14

- `show AT_URI` command: reads one record from its author's PDS, so step 9 has a
  command for the read-back.
- SKILL.md: defines rxiv, the reader, a note and `section`; splits the target
  rules in step 5; names where `getRecord`'s URI comes from; gives the
  subject-mismatch row a repair that does not overwrite the draft. From a read
  of the skill by an agent that had not seen it.

## 0.1.1 — 2026-12-14

- `validate` warns when two checks or findings quote the same span. First live
  publish (circular-differences review, 2026-12-14): the reader marked the span
  once and showed the second note, F03, as "not placed" although its quote
  occurs in the source; the 0.1.0 validator saw nothing wrong. Read back with
  Playwright on rxiv.mino.mobi: 6 of 7 notes placed.
- Published review: at://did:plc:tc43adcqjhjmtnncm723ztvv/com.minomobi.rxiv.review/3n4lnhrpwsl2u
  (listed by `reviews` within 20 s of the write).

## 0.1.0 — 2026-12-14

- First version. Reviews on rxiv (rxiv.mino.mobi, papers as `com.minomobi.rxiv.*`
  records) are `com.minomobi.rxiv.review` records in the reviewer's own repository,
  pinned to a version by URI and CID. The lexicon and spec were read from
  rxiv.mino.mobi/lexicons/ and /spec/SPEC.md on 2026-12-14.
- `scripts/rxiv.py`: `fetch` (hash-checks every file; blob CIDs computed locally
  and matched against live blobs), `reviews` (Constellation backlinks on `.paper`
  and `.subject.uri`, then getRecord from each reviewer's PDS), `template`,
  `validate`, `publish` (dry run unless `--yes`, one publish per directory).
- `validate` walks the vendored lexicon (limits in bytes and approximate
  graphemes, required fields, ids), refuses leftover `TODO`s, requires
  model/tool/operator for an agent reviewer, and checks that every `target.exact`
  occurs in the source file with Markdown marks dropped, since the reader marks
  an unmatched quote "not placed". The PDS cannot do this: it skips schema
  validation for a lexicon it does not know.
- Exercised on `circular-differences` (funferall.bsky.social): fetch verified all
  four files, a drafted review validated clean and a dry-run publish succeeded.
  No review record existed on the network for any rxiv paper when written, so
  `reviews` was checked against Constellation's response shape using version
  backlinks, not against a live review.
- Why a skill: the Muninn `bsky` tool has no generic create-record operation, and
  the quote and length rules are easy to get wrong without a validator.

## [0.1.4] - 2026-12-25

### Other

- Fix reviewing-rxiv-papers bare reader URL and non-JSON reply (0.1.4)

## [0.1.3] - 2026-12-25

### Other

- Fix 4 reviewing-rxiv-papers bugs (0.1.3)

## [0.1.2] - 2026-12-14

### Fixed

- define terms, add show command

## [0.1.1] - 2026-12-14

### Fixed

- warn when two notes quote the same span

## [0.1.0] - 2026-12-14

### Added

- write com.minomobi.rxiv.review records for rxiv papers