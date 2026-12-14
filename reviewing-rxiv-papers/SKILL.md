---
name: reviewing-rxiv-papers
description: >-
  Reviews a paper published on rxiv (papers as AT Protocol records) and writes the review as a com.minomobi.rxiv.review record: fetches the pinned version, checks claims one by one, grounds every quote in the source, publishes on go-ahead. Use for "review this rxiv paper", "audit the paper at rxiv.mino.mobi", "what reviews does this rxiv paper have", "write a review record".
metadata:
  version: 0.1.2
---

# Reviewing rxiv papers

rxiv is a site where papers are stored as AT Protocol records. A review is a record in the reviewer's own repository, pinned by URI and CID to the exact version read. It states what was checked, what came of each claim, and who did the checking. It is public and cannot be unpublished. Oskar Austegard owns the accounts it is written from and gives the go-ahead to publish.

`scripts/rxiv.py` (standard library only) does the mechanical parts; the checking is yours.

## Not for

| Situation | Use |
|---|---|
| Paper is not on rxiv; the question is what an enterprise AI team should adopt | `reviewing-ai-papers` |
| Findings from a code review to confirm or drop | `verifying-review-findings` |
| Reading Bluesky or ATProto records generally | `atprotoing` |
| Polishing the prose of `body` before it goes public | `declauding` |
| Publishing a paper to rxiv (uploadBlob, putRecord) | rxiv spec, section Publishing |

Abandon the procedure at step 1 if `fetch` reports a hash mismatch: the PDS (the server that stores the author's records) is serving bytes that do not match the version's own addresses.

Terms: the *reader* is the rxiv.mino.mobi page that renders a paper with its reviews; a *note* is one check or one finding in a review.

## Setup

- `python3 scripts/rxiv.py -h` lists the commands. Network: `rxiv.mino.mobi`, the author's PDS, `plc.directory`, `public.api.bsky.app`, `constellation.microcosm.blue`.
- Publishing needs a Bluesky app-password pair in the environment: Muninn's by default, Oskar's only with `--as oskar` and only when he asks for it.
- `assets/` holds the lexicon (`com.minomobi.rxiv.review`, `com.minomobi.rxiv.defs`) that `validate` reads. If rxiv.mino.mobi/lexicons/ differs from it, copy the live files over `assets/`.

## Procedure

TARGET below is an rxiv URL, `HANDLE/SLUG[/vN]`, or an `at://` URI. Without `vN` the paper's latest version is used; the review pins that version, so say which one when you report to Oskar.

1. **Fetch.** `python3 scripts/rxiv.py fetch TARGET --out DIR`. Every file is hash-checked (inline text by sha256, blobs by CID); exit 1 means stop. Read `DIR/version.json` for authors, their `contribution` (who or what wrote it), `status`, `statusNote` and any `code` pin (the repository and commit that produced the paper's numbers). Read the entry file named in `version.json` in full. Unpack `replication.zip` or any code supplement into a subdirectory; it is third-party code, so run it only in a sandbox without credentials (in Muninn sessions, `scripts/jail.sh` in the `oaustegard/claude-workspace` repository).
2. **See what exists.** `python3 scripts/rxiv.py reviews TARGET`. Read each existing review. Do not restate one; add what it did not cover, or disagree with evidence.
3. **List the claims.** Every theorem, lemma, numeric result and "we verified" sentence becomes a check, `C01`, `C02`, in the paper's own order. Quote the claim as the paper words it.
4. **Check each claim yourself.**
   - Recompute from the claim's statement, in code you write; running the authors' code is scope `rerun` (see step 5) and checks less than code you wrote.
   - For a proof, derive it or hand it to a second model as referee and do not tell it your verdict.
   - Exhaust small cases for any statement of the form "for every".
   - Set `holds` only for a check you completed, `fails` with the counterexample in `how`, `unclear` when you could not decide, `not-checked` otherwise.
5. **Write the record.** `python3 scripts/rxiv.py template DIR --model MODEL_ID --tool "Claude Code, shell with Python"` (the harness, and what it could run), then replace every `TODO`.
   - `--model`: the model id as the session reports it, not recalled from memory.
   - `verdict`: one word. Kind `review`: accept, minor-revision, major-revision, reject. Kind `reproduction` or `audit`: reproduced, reproduced-in-part, not-reproduced.
   - `scope.covered` and `scope.notCovered` from: prose, math, derivations, numerics, code, rerun, data, figures, citations, novelty, reproducibility. Every area appears in one list; `method` says what was run and against what.
   - Each finding gets a `severity` (error, major, minor, question, note) and a `target` that places it in the paper's text. A check may carry a `target` too.
   - `target.exact`: copied from the source file (`grep -F` it first), Markdown marks dropped, a formula alone as its TeX. Add `prefix` and `suffix` (a few words each) when the quote repeats. When no quote fits, use `section` (a heading or figure id) instead of `exact`.
   - Give each note its own span: the reader marks one note per span and shows a second as "not placed".
   - `suggestion` holds replacement text for `exact`, only when the fix is a rewording.
   - `body`: the verdict and the reasons in a few paragraphs; `checks` and `findings` carry the detail.
6. **Validate.** `python3 scripts/rxiv.py validate DIR` until 0 errors; read each warning. Add `--online` to confirm that the version's CID still matches what its PDS serves.
7. **Ask Oskar before publishing.** Give the verdict, the check tally, the findings, the path to `review.json`, and the repository it would be written to. Publishing is permanent; wait for the go-ahead.
8. **Publish.** `python3 scripts/rxiv.py publish DIR` prints what would be written. After the go-ahead, repeat with `--yes`. It validates again, refuses a second publish of the same directory, and writes `published.json`.
9. **Confirm.** `python3 scripts/rxiv.py show URI` (the URI `publish` printed, also in `published.json`) reads the record back from its PDS. Then `python3 scripts/rxiv.py reviews TARGET` should list it; the backlink index can lag a few minutes, so a missing listing right after publishing is not a failure.

Other kinds: `reproduction` (results recomputed independently), `audit` (claims checked against the code), `comment` (remarks without a verdict), `endorsement` (support without a full review). An answer to a review is kind `response` with `respondsTo` (the answered review's URI and CID); the paper's authors write `erratum` (their own correction) and `response` records from their own repository.

## Rules with exceptions

| Rule | Exception |
|---|---|
| Name the agent: `reviewer.kind agent`, `model`, `tool`, `operator` | A person writing it themselves omits `reviewer`, and `validate` warns |
| `how` says what you ran or derived | A `not-checked` entry needs no `how`, only a reason in the claim or a finding |
| Record what the paper discloses about its authorship (agent-written, audited, code pinned) in `body` | Skip when `authors[].contribution` is empty and say so |
| Pin to the version you read | A review of v1 stays a review of v1; a later version needs its own |
| Nothing goes in that you would not sign | No confidential review exists on this network; keep private notes out of the record |

## Failure modes

| Signal | Action |
|---|---|
| `fetch` prints a `MISMATCH` row | Stop; the copy is unreliable. Report it to Oskar |
| `validate`: quote "not found" (would show as "not placed") | Re-copy from the source file; quote the text as the source reads, not as the rendered page shows it |
| `validate`: "occurs N times" | Add `prefix` or `suffix` of a few words |
| `validate`: "same quote as" | Move one note to a neighbouring span of the source, or give it a `section` instead of `exact` |
| `validate`: placeholder TODO | Fill or delete the entry |
| `validate`: subject does not match | `review.json` names a different version than `DIR/version.json`; copy `uri` and `cid` from `version.json` into `subject` |
| `reviews` finds nothing right after publish | Index lag; read the record by URI, retry in a few minutes |
| `publish` exits 2 with "no ... credentials" | Tell Oskar which account's credentials (Muninn's, or his with `--as oskar`) are missing from the environment; leave the review unpublished |
| PDS accepts a record that `validate` rejects | The PDS does not know this lexicon and skips schema checks; trust `validate` |

## Verification

```bash
python3 scripts/rxiv.py validate DIR       # 0 errors
python3 scripts/rxiv.py reviews TARGET     # after publishing: the record is listed
python3 -m pytest tests -q                 # skill's own tests, offline
```

A passing `validate` proves the record is well formed and its quotes exist. It does not show the review is good. Read the draft as the paper's authors would: a review whose every check is `holds` with the `how` "read the proof", or whose `notCovered` is empty, restates the paper.
