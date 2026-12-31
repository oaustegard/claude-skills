---
name: declauding
description: "Load without being asked before writing any deliverable that is prose a person will read (PR description, commit message, README, doc, postmortem, blog post, review comment, report), and check the draft with it before publishing. It teaches plain writing through before-and-after pairs, removes phrasings typical of model-written text and checks the rewrite kept the claims. Also for 'de-claude', 'de-slop', 'humanize this', 'this reads like AI'. Not for fiction, code or quoted text; adversarial review goes to the `challenging` skill."
metadata:
  version: 0.24.0
---

# Declauding

Skill folder: `${CLAUDE_SKILL_DIR}`. Paths that begin with it point into this skill's own files. If you see CLAUDE_SKILL_DIR unexpanded (in a reference file, or when this file was read without Claude Code loading it as a skill), it stands for the folder this SKILL.md was read from.

Turn prose that runs on a language model's stock habits into prose that says
what its author means, plainly enough for the reader to use. The author may be
a person or a model. `references/register.md`, called the register below,
catalogues these habits (tics) in numbered entries, grouped into families. The
reason to change one is what it costs the reader.

The rewrite comes in one of two formats. **Clean** (the default) is the
rewritten text with no marks in it. **Annotated** returns a single-file HTML
artifact: the rewritten text with every changed passage marked, and for each
mark the original, the tic's name and the reason for the change. A toggle hides
the marks so the result can be read straight through.

What you deliver depends on how the skill was called:
- **Pasted text** (default) — the user gives text in the conversation. Return
  the rewrite, plus a short list of what changed if the edit was substantial.
- **File** — the user points at a path. Rewrite the file in place and report a
  summary in the conversation rather than pasting the whole result back. Edit
  prose only: leave code blocks, frontmatter, data, link targets and text
  quoted as an example alone.
- **Embedded** — another skill or agent is calling this as one step of a larger
  job (a PR description, a commit message, a doc). Return the final text and
  nothing else. No preamble, no summary, no tic list.

When you are writing the piece yourself, deliver it the way the task asks.

## Do not invent specifics

The rewrite must not contain a fact, name, number, date, quote or citation that
is not in the source. A register pass is prone to this, because the fix for a
vague sentence is a specific one, and that specific has to come from the source
or from the author.

*Experts believe it plays a crucial role* becomes *the sources here do not say
who studies it*, or gets cut. It does not become *researchers at Lanzhou
University* unless the source says so. When a sentence needs real-world detail
to work, ask for it or write the plain version without it.

Opinions and stance count as voice rather than fact. Keeping the author's
judgment is required (see Overcorrection); adding a factual claim they did not
make is a defect even when the result reads more human.

A limit is a claim too. "I have not tested this", added for modesty when the
author said nothing about testing, is invented. So is a change in certainty:
"might fail" does not become "fails", and a predicted number does not become a
measured one.

## When the draft is your own

When you wrote the draft, or are about to, you are its author, and this skill is
teaching material. Each before-and-after pair in `references/register.md` is a
preference with its reason attached, the in-context counterpart of the
comparisons used in preference training. Learn the reason and apply it to
sentences the entries never list. If you have not started writing, read the
register families that suit the genre first (step 3 of the Workflow lists them
by genre; for anything else, take Staging and Flat certainty) and write that way
from the first draft. That works better than repair: in a test on six blog-post
briefs, with Opus writing several versions of each and Sonnet counting sentences
built for effect, posts written without the skill averaged 2.0, the same posts
after repair 0.4, and posts written with the skill loaded 0.04 (1 sentence in 24
posts).

- What you think stays. Your judgments, preferences, doubts and humour are
  content, in the first person if that is how you hold them. Rewriting "I would
  not ship this" as "shipping is not recommended" loses your claim.
- Write as yourself. Do not borrow a human's biography (a childhood, a commute,
  a former job), and do not flatten the text into nobody's voice.
- You can overrule an entry. Keep a sentence that matches one when it says what
  you mean better than the entry's fix does, and give the reason in one line
  when you report to the user (when embedded, keep it without comment). "It
  sounds better" is the habit speaking; name what the reader would lose. You
  cannot overrule the rules against inventing specifics and dropping claims.
- When an entry is wrong in general, say so to the user and propose the change
  (see Extending). Bring the sentence it got wrong and what the fix cost it.

## The generative test

Most entries in `references/register.md` (the staging, flat-certainty and
confiding families) describe one habit: building a sentence so the reader feels
a finding arrive, instead of stating the finding.

Apply one test to each sentence: is it saying the thing, or performing having
had the thought? Rewrite the second kind so that it says the thing.

The register has five families. Read the one the draft needs first. Entries
are numbered in the order they joined the register, so a family can span
ranges that are not adjacent.

| Entries | Family | Mechanism |
|---|---|---|
| 1–23, 37–42 | Staging | The sentence performs a finding arriving: reveals, verdict headers, aphoristic closers, welded epigrams |
| 24–36, 59–62 | Encyclopedic and chatbot | Nothing is staged; the writing runs on defaults: copula avoidance, participle tails, forced triads, chatbot residue, brochure copy, build-and-test detail in a user's document, a consequence tacked on with ", which means", the user's prompts quoted back at the reader. 59 and 60 from [write-for-humans](https://tangled.org/apex.atproto.ceo/write-for-humans-skill); 61 from Tauber's [Model Register](https://jtauber.github.io/model-register/) |
| 43–47 | Flat certainty | What a draft tends to become once its staging is removed. An adverb, compound or absolute negative stands in for evidence: `plainly`, `quietly`, `refusal`, `re-derived`, `byte-identical`, `nothing` |
| 48–52 | Confiding essayist | Staging aimed at the reader's trust: announced honesty, stranded auxiliaries, obituary headlines. From Simon Willison's [llm-cliche-highlighter](https://github.com/simonw/tools/blob/main/llm-cliche-highlighter.html) as of 2026-08-27 |
| 53–58 | Compressed syntax | Nothing is staged; a claim is packed into fewer words than a reader can parse: noun stacks, verbed nouns, dropped *that*, a subject waiting behind a list for its verb, an arrow for a verb, a coined term never introduced. The fix makes the sentence longer. From [arXiv 2610.29162](https://arxiv.org/abs/2610.29162); 57 and 58 from [write-for-humans](https://tangled.org/apex.atproto.ceo/write-for-humans-skill) |

A clean pass tends to land in the flat-certainty register, which is also the
register of a cluster of GitHub pull request descriptions that grew from 0.70%
of those written in early 2025 to 39.5% of those written in August 2026
(`references/corpus.md`). Its version of the test
asks whether a sentence states the finding or performs having settled it. Fix
it by checking that each adverb, compound or negative has evidence behind it.
Do not put the staging back.

## Model profiles

When you know which model wrote the draft, read its file in
`references/models/` (the table below gives paths within that folder) before
the mechanical scan in step 2. When you know which model you are, read your
own file too. Each file has two sections: what to look for in that model's
drafts, and what to check in your own rewrite when you are that model.

| Model | File | Where its tics sit |
|---|---|---|
| Opus 5, Opus 5.5 | `models/opus-5.md` | Headers and paragraph closers; the linter misses most of them |
| Opus 4.6, 4.8 | `models/opus-4.md` | Closers, em dashes, one metaphor reused across paragraphs |
| Sonnet 4.6, 5 | `models/sonnet.md` | Em dashes and negation-first reversals |
| Haiku 5.5 | `models/haiku.md` | Contents-list openings, "What we…" headers and bolded leads |
| Sonnet 5.5, Sonnet 5.6, Opus 5.6 | not yet profiled | Use the same tier's file as a prior and expect drift. Sonnet 5.5 writes ", which means" tails at the rate of the other Claude models (entry 61) |
| Fable 5.1 | `models/fable.md` | Bolded list leads and takeaways |

When you are cleaning your own draft, your file covers both sections; run step
2b in a subagent or separate context. When the author is unknown or human, skip
the author's profile; your own file still applies to your rewrite.

On any model's draft, check the opening for a contents-list standfirst (entry
42): *here's what happened, and what we should have measured*.

## Author's writing sample

If the user supplies a sample of their writing, read it before editing and match
its habits: sentence lengths, paragraph openings, punctuation, recurring
phrases, vocabulary level. Do not upgrade casual words, regularize deliberate
quirks, or apply a register rule the sample contradicts.

The sample wins over every rule here, including the em-dash density guard in
entry 16. If the author uses em dashes at three per hundred words, that is their
voice, and scrubbing the tell would make the text less like them and no more
human. Without a sample, the author's published work serves the same purpose
when it is available.

## Workflow

Script paths below are relative to this skill's directory. From any other
working directory, prefix them with `${CLAUDE_SKILL_DIR}/`.

**1. Read the whole piece before editing anything.** Tics carry factual errors.
A sentence written to sound important is disproportionately likely to be wrong,
because it was built for shape rather than for accuracy. Designations of the form
*the X that answers the real question* frequently designate the wrong X, and the
draft itself often contradicts them a paragraph later. Note contradictions now;
they are the most valuable thing this pass produces. Check two kinds of number
while reading. A count must match what it labels: a table described as "six
rows of one kind" where one of the six was a control of another kind. A number
must say whether it was measured or predicted: a message reporting "~48 B" per
chunk, where 48 bytes was the prediction and the measured size, over 19 runs,
was 327 bytes.

**1a. Find the point before fixing sentences.** Write, in one sentence of your
own, the thing the draft wants the reader to come away knowing. If you cannot,
or the draft spends most of its length on material that does not bear on that
sentence, the problem is above the sentence level and the sentence pass will not
fix it: every sentence can be locally fine while the piece says little. In
that case, say so, get the point from the author when it is
theirs to supply, write that sentence first, and rebuild from it, keeping only
the material that supports it. Rewriting from the point is cheaper than
sentence-by-sentence repair on a draft like this. On a draft whose point is clear, this step takes one
sentence and moves on. Name the reader in the same pass: who reads this, what
they are trying to do, and what they already know. Detail that serves none of
the three goes, however true it is (entry 60). When you run the newcomer read
(step 4a, below), add the stated point after the read's prompt, so that the newcomer read also checks that a
reader who does not share your context can find it. For a long argument, hand
the text to a reader who has not seen it (a subagent, as in step 4a, whether or
not 4a applies), have them draw the argument's outline from the prose alone,
and compare it with the outline the author meant. A missing branch or a misplaced claim shows where the text
reads well sentence by sentence and does not hold together as an argument.

**1b. When the draft reports work its author did, check its order.** This is
the most common case of the rebuild in step 1a. A results
post, report or experiment PR written by the person or agent who did the work
tends to follow the order of the work: requests, attempts, bugs, rounds, then the
result, often in an appended update. Sentence passes do not touch that shape. Read
`references/work-order.md`: it lists the tells with real specimens and gives the
check, a prompt for a reader who did not do the work, which returns pass, edit or
rewrite. An "edit" is cut in place until it describes the thing as it now stands.
A "rewrite" is rebuilt from a findings brief (thesis, ranked findings, limits, in
under about 1,000 words) by a context that never saw the draft, then fact-checked
against the sources. Finish it before step 2: sentence work on a draft you will
replace is wasted.

**2. Run the mechanical scan** on the draft:

```
python3 scripts/declaude_lint.py DRAFT.md
python3 scripts/declaude_lint.py DRAFT.html               # HTML is flattened automatically
python3 scripts/declaude_lint.py DRAFT.md --skip-quoted   # if the draft quotes bad prose
python3 scripts/declaude_lint.py POST.md --statement-headers  # skip the verdict-header rule where house style writes headers as findings (entry 7)
```

It flags greppable tells with line numbers and categories, plus four shapes that
are not lexical: forced triads in both their comma-list and anaphora forms,
one-line-paragraph beats, fragment runs, and constructions the document uses more
than once. Outside code fences it also finds arrow chains, bold lines used as
headings, layout trees and test-matrix tables, repeated words and mixed spelling. Its `number-heavy paragraphs` line counts paragraphs
carrying four or more numbers, a cue for step 1b. The `reuse` block, which lists each construction the draft uses more than once, is the cheapest signal it produces, because a
construction used twice is a habit and counting is free.

The scan makes no judgments, so everything it flags still needs the
sentence-level test. What it misses takes the most effort to find by hand:
staged paragraph shape, staged closers, dressed metaphor and every earned
exception. Step 2b covers part of that, and the rest is yours. A clean report is
not evidence that the draft is clean. Expect a clean report on Opus 5 drafts, which stage heavily in
shapes the scan cannot see.

Use `--skip-quoted` on any draft that quotes bad prose as a specimen. Without it
the scan reports the draft's own examples as tics.

HTML input is flattened before scanning: `<h1>`–`<h6>` become headings so the
header rules see them, and a `.subtitle`, `.eyebrow` or `.post-meta` element is
treated as a heading too, because a reader takes a subtitle as a header. Force with `--html`, disable with `--no-html`. Reported line numbers
refer to the flattened view.

The `corpus-register` density line counts words from the flat-certainty
vocabulary (entries 43 to 47) per 100 words of the draft. It locates a register
and does not identify an author. Above roughly 1.0 per 100 words the draft sits in the flat-certainty register,
and a person who chooses that register scores there too, so the line is a cue to
read entries 43 to 47 and never a licence to cut `nothing` or `measured` on
sight. `references/corpus.md` has the figures.

Lint every string that reaches the reader, not only the body file. Page titles,
subtitles and deck headers are prose. When a build script takes them as
command-line arguments, they are not in the file and this scan does not see
them, so lint them separately.

**2a. Optionally, rank the sentences** with the embedding ranker:

```
python3 scripts/declaude_rank.py DRAFT.md --top 15
```

Sorts sentences by how staged they look, using a fitted direction in embedding
space: the mean of `embed(was) - embed(now)` over the register's before/after
pairs, which the register labels *was* and *now*. It shortlists and decides nothing, and it cannot score whole
documents. It needs torch and transformers; every other stage uses the standard
library only. `references/preservation.md` has what it was measured on.

**2b. Run the structural review** on the same draft:

```
python3 scripts/declaude_review.py DRAFT.md
```

This stage covers part of what the scan misses. It extracts the slots that regex
cannot judge and sends only those to a model, along with the structural entries
from `references/register.md`. The slots are every header, the opening sentence,
each closing sentence and each isolated one-sentence paragraph. The script
calls Gemini when `GEMINI_API_KEY` is set, and otherwise Claude when
`ANTHROPIC_API_KEY` is. With neither key, or with `--emit-prompt`, it prints the prompt for an
agent to answer instead. `--slots` prints the extraction alone.

The scan and the review catch different things. The scan finds a verdict header
(entry 7) deterministically, and its comma-in-a-header rule over-flags, including
headers whose comma belongs to a citation. The review reads a comma in context and finds the aphoristic closer, which
no regex reaches. Run both.

Run step 2b in a context that did not write the draft. A model reviewing its own
prose is the actor that chose the words. With `--emit-prompt`: if you did not
write the draft, answer the prompt yourself; if you did, hand it to a subagent.
If you wrote it and cannot spawn one, answer it anyway and say in your report
that the review was not independent.

For a full-document register review against a named voice signature, use the
`challenging` skill's `prose-register` profile instead. It checks for positive
markers of the voice, drift across the piece and an imposter test, and costs
more to run than this script.

**3. Sentence pass.** For every sentence, in order: stating or staging? Load
`references/register.md` for the catalogue of tells and their fixes, and
`references/exceptions.md` before deleting any flagged shape — it lists when
each shape carries a claim. Start with the family the draft needs: the author
model's profile in `references/models/` names it; on a draft this skill or another model already
cleaned, read 43 to 47 first; on a personal essay, a launch post, or anything
addressed to the reader as a confidant, read 48 to 52 first; on a chat reply or a
coding-session report, read 53 to 58 first; on a README, user doc or release
note, read 57 to 60 first.

**4. Structure pass.** Check the shape of the piece:
- Headers: is each a label or a verdict?
- Paragraph breaks: is an isolated line a real pivot or a drum roll? Look for
  fragment runs and rhetorical questions too.
- The closer: does the last paragraph paraphrase the subtext of what preceded
  it? Delete it.
- On a README or other doc, check that it describes the thing as it is now. Readers come to a README for
  the current snapshot and rarely open the history (entry 34). How a section or
  feature came to be, what an earlier version did and what was measured before a
  change belong in the changelog. Where there is none, they go in the commit
  message or in a section headed Log at the end of the document.
- A sentence announcing that the thing does what any reader would assume (a
  page for Tesseract, the OCR engine, "using Tesseract's own layout", "its own word lists", "end to
  end"). It reads as news only to someone who knew an alternative was tried.
  Delete it, and delete any mention of an approach that was tried and dropped.
- How the thing was built and checked: test matrices, pass counts, verification
  history and repository-layout trees belong to contributors (entry 60).
- Tables and lists. Keep a table when readers look up one cell at a time, and
  move a cell that carries a qualification or a cause into prose beside the
  table. A bulleted list that restates the paragraph above it is a closer
  (entry 12) in list form.
- The title names the thing that was built, tested or described, then the
  result. A title that states only the general lesson hides what the piece is
  about (`references/work-order.md`).
- Numbers in a report or post: one or two rounded numbers per claim in prose,
  exact figures in a table or the linked write-up. The scan's `number-heavy
  paragraphs` line counts paragraphs that carry four or more.
- Spelling: one standard per document. The author's sample or the document's
  existing spelling decides, and product, API and quoted names keep theirs.

Then read for the connections between sentences, which no entry in the
register flags because each sentence can be fine on its own:
- Two true statements next to each other with the causal link missing. Write
  the link ("so", "because", "even if"). Numbered steps and "then" give the
  order without the reason.
- A known exception in a flat sentence after the claim. Concede in the same
  sentence, with "although" or "even if".
- Several paragraphs that split one topic, with nothing announcing the split.
  One sentence giving their shape lets the reader see a structure and not a
  list. Start a new paragraph where the speaker or the claim changes.
- "First... Second..." with no noun the items belong to. Name it.
- A mechanism described by what it would do, with no word on what it has done
  so far. Put the track record in the same paragraph.
- A list of features in a text meant to make the reader care. One situation
  where the thing matters does more.
- A sentence that opens on new information. Starting with what the reader
  already holds links it to the one before, though when the two conflict,
  putting a real actor in the subject slot (entry 4) comes first.
- In instructions a reader follows while working, such as a runbook, a sentence
  past about 20 words; in a report, past about 25. It usually holds two ideas.
  This is a check on the longest sentences, not a target for all of them (see
  Overcorrection).

**4a. Newcomer read, when the draft describes something that just changed.**
Run this step on a README, doc, page or results section written or revised right
after a change to the thing it describes. The failure it catches: text that
leans on a version the reader never saw, because it was written with the
change in mind. No sentence-level pass sees it. A bad example: a game's
start-screen step reading *pick your options here, upright*, written after the
options moved off a sideways screen. *Here* and *upright* only mean something
to a reader who saw that screen; the step a newcomer needs is *lock rotation in
portrait, then choose your options below*. The same failure shows as a README
that explains how a bug was fixed where the reader needs to know how the
feature behaves, or as one section updated while another still describes the
old behaviour. Words like *now* and *no longer* are rarely present, and when a
phrase list and models scoring each change were tested on real commits, neither caught it
(`references/fresh-eyes.md`). A reader who never
saw the old version catches it. You cannot be that reader for your own text, so
hand the text to one:

```
python3 scripts/fresh_eyes.py packet README.md docs/setup.md
```

Pass every reader-facing file the work touched. The script writes the packet, a
single Markdown file holding those files' text as it stands (all of each Markdown
file and the visible text of each HTML file, down to any Log or Changelog
heading), and
prints its path and a prompt. Send the prompt
verbatim to a subagent that has not seen this conversation; anything you add,
such as step 1a's stated point, goes after it. The subagent reads the packet
from disk and lists what a newcomer would stumble on, section by section. Fix
each point or say why it stands; the step is done when a read of the final text
comes back with nothing you have not answered. Where no
subagent tool exists, read the packet yourself top to bottom, with nothing else
open, list every phrase that leans on something the packet never says, and
report that the read was not independent.

Installed as a Claude Code plugin (`/plugin marketplace add
oaustegard/claude-skills`, then `/plugin install
declauding@oaustegard-claude-skills`), the skill adds a Stop hook that enforces
the step: a turn that changed visible prose in a `.md` or `.html` file cannot
end until a subagent has been sent the prompt after the last edit to those
files. The hook cannot tell whether an edit followed a change to the thing
described, so it asks for a read after any such edit, and its packet holds only
the changed sections. It skips changelogs, sections under a Log or Changelog
heading, generated text (`_site/`, `feed.xml`, regions marked `<!--gen:NAME-->`)
and edits under 20 characters of prose. Each run appends a line to
`~/.claude/fresh-eyes-log.jsonl`; an empty log means the hook is not firing in
that environment.

**5. Check what the edit did** with the diff script:

```
python3 scripts/declaude_diff.py SOURCE.md REWRITE.md
python3 scripts/declaude_diff.py --git path/to/draft.html --ref HEAD
```

Run this before reporting the pass done. It compares source against rewrite for
numbers, names, quotations, code and link targets by presence, and for
superlative, scope, negation and hedge constructions by count, and reports what
the edit lost and what it invented. It counts constructions rather than tokens
because rewriting "the format that most invites staged reveals" as "more than
most formats do" keeps the word and drops the ranking.

`references/preservation.md` explains why the check is lexical and not an
embedding similarity.

The script guards claims and ignores voice, so treat each finding as a question
to answer. For a rephrasing it cannot see through, pass `--waive STRING` with the string the report flagged, and repeat the flag
for each string. Then check
the rewrite for five failure modes:
- Content lost. Ask it as a question and answer it claim by claim, not paragraph
  by paragraph: *does the rewrite drop a claim the source made?* A dropped
  superlative leaves the paragraph looking intact, which is why the
  read-through misses it. Every fact, number, caveat and hedge-with-content must
  survive. Keep a real qualification even when a tic wraps it.
  See Earned exceptions for what hides inside a watched phrase (a phrase the
  register flags). You may change
  the structure: merge or split paragraphs, compress the dull parts, and dwell
  where the author would. When keeping the information and mirroring the
  original's shape pull against each other, keep the information.
- Claims changed. Rewriting "the drop is largest where chains are longest" into
  "long chains cause the drop" is an edit that invents a finding. Change the register, never the claim.
- Caveats moved. For each caveat, condition, "this" and "it" in the source, name
  the claim it attaches to, then confirm that it attaches to the same claim in
  the rewrite. Merging, splitting and reordering sentences can move one. If "I
  measured this on one laptop" followed the cache result and now follows the
  parser result, both claims have changed although every word survives. The diff
  script cannot see this.
- Facts invented. Ask it directly: does the rewrite state any name, number, date
  or citation that is not in the source? See "Do not invent specifics" above.
- Mush. See Overcorrection below.

Then proofread what the editing itself produced: a repeated word where a
replacement kept both halves, a phrase half-rewritten, a sentence joined to the
next without its full stop, two spelling standards, and a later sentence whose
antecedent the smoothing removed ("that run" with no run left to point at). A
paraphrased question keeps the asker's lean: "Is this not just X?" and "Is
this just X?" expect different answers. The linter's `proofread`
category finds the repeated word and the mixed spelling; read for the rest.

**6. Report factual problems separately.** Never silently fix a contradiction
found while editing. The author needs to know their draft disagreed with
itself, and only they can say which version is true.

**7. Design pass, when the deliverable is an HTML page, artifact, slide deck or
UI mock.** See Design pass below.

## Overcorrection

The failure mode of this skill is prose stripped of confidence, rhythm and
personality until every sentence is the same length and the writer has no
opinions. That is worse than the tics.

- Do not compress what is left. A rewrite that cuts staging tends to stack three
  nouns where a phrase stood, drop *that* from a long clause, or press a noun
  into service as a verb. If the rewrite is shorter and takes longer to parse,
  it is worse (entries 53 to 56).
- Keep the certainty. "Class imbalance breaks the metric before overfitting
  does" is flat *and* certain. Aim for prose that is plain and still sure of
  itself.
- Do not delete first-person judgment. "I did not expect the overlap to survive
  a 3x range in bits per weight" is exactly right — specific, falsifiable,
  personal. Good technical writers state preferences and surprise directly, and
  so can you when the draft is yours.
- Do not enforce uniform sentence length. Short for facts, compound for
  dependencies and caveats. Variation carries information; monotony is its own
  tell.
- Do not delete metaphor. Delete metaphor that is *doing significance work*
  where a plain noun fits. A metaphor that is the clearest available description
  stays.
- Keep digression, asides and mild informality. Cut symmetry, antithesis and
  balanced parallel clauses.
- Do not perform humanness. "Humanize this" asks for prose a reader can use,
  not prose that evades a detector. Adding slang, fragments, typos, jokes or
  irregular punctuation that the author's voice does not have is a tic of its
  own.

## Signs of an author

These show that someone in particular wrote the text and meant it. Editing them
out is how an editing pass makes a draft worse, and each one is easier to
destroy than to put back. In your own draft, keep the ones that are true of you
and add none for effect.

- **Specific, hard-to-fabricate detail.** A street name, an odd quote, "the guy
  who used to run the build before he left". Models tend to round specifics off,
  and people tend to keep them.
- **Mixed feelings and unresolved tension.** *I think this is mostly right and it
  still bothers me and I cannot say why.* Clean takes are the model default.
- **Genuine self-interruption.** A parenthesis that corrects the sentence it sits
  in, an aside that goes nowhere. Models rarely interrupt themselves.
- **Repetition of a word** where a synonym would be worse. That is entry 27, elegant variation, read
  in the right direction.
- **Uneven depth.** Three paragraphs on the part the author cares about and one
  line on the part they do not is how people write.
- **Dated and subcultural references.** Slang or in-jokes pinned to a year.

Things that are not tells on their own, and should not be edited on their own:
polished grammar, formal vocabulary, a mixed casual-and-formal register, curly
quotes, a single em dash, one short emphatic sentence, an unsourced claim, a
salutation or sign-off. Look for clusters. A single em dash is punctuation. Em
dashes together with a forced triad, *vibrant tapestry* and a Conclusion section
are strong evidence of model text.

Do not edit a watched phrase inside a quotation, a title, a proper name, or an
example where the phrase is being discussed rather than used. The linter's
`--skip-quoted` does this mechanically; do it by eye too.

## Earned exceptions

Every entry fires on a shape, and a shape sometimes carries a claim. Cutting it
then removes content while looking like it removed only style, and the result
reads fluently, so a read-through does not catch it. `references/exceptions.md`
has a banned-when and earned-when row for each shape that has an earned case;
check the row before
deleting. Two common cases: "X rather than Y" is earned when the reader was
already holding Y, and a short closer is earned when it states a fact
("Default retries are back to 3.") rather than a moral.

Modifiers inside a watched phrase carry content. "The single most important
new build" ranks that item against every other item; "the important new build"
ranks nothing. "Simultaneously X, Y and Z" claims the three hold at once; "X, Y
and Z" does not. Superlatives, rankings, simultaneity, scope words, and the
condition attached to a hedge all live inside phrasings this skill cuts.

## Design pass

Run it on any HTML page, artifact, slide deck or UI mock that a person will
look at, after the prose pass. Read `references/design.md`. It catalogues the
visual devices that mark a page as model-built (D1 to D18), with what each is
for, when it is worth using and a budget for it. Most of them became clichés
through stacking and overuse, and each still works once, where it fits.

The test mirrors the prose one: does an element tell the reader something about
the content, or perform "polished product page"? Spend the page's strongest
device on the one thing each screen must show, cut the rest to the budgets, and
remove or label any device that claims a fact the page cannot back: a status
dot wired to nothing, an unsourced counter, a logo or testimonial nobody gave.
Invented social proof falls under "Do not invent specifics" and has no budget.
Finish by rendering the page and looking at it.

## Annotated mode

Read `references/annotating.md`. It specifies the artifact: markup for changed
spans and edit notes, the toggle, the tic-tally table, and how to handle
passages deliberately left alone.

Rules that make the annotation useful rather than decorative:
- Quote the original verbatim in every note, so the reader can check the edit.
- Name the tic using the register's vocabulary so the reader accumulates a
  vocabulary rather than 40 unrelated opinions.
- Say why *this instance* is a tic. Explaining the category teaches nothing
  about the text in front of the reader.
- Mark what was kept and why, so the reader learns what works as well as what
  fails.
- Bundle stacked tics into one note per passage. Do not split a sentence into
  four notes to inflate the count.

## Calibration

When a draft's register is unclear, read real prose in the target
genre before editing — the author's own earlier writing, or a well-known human
writer in that domain. Human technical prose runs on, digresses, states
preferences without justifying them, and repeats a word rather than reaching for
elegant variation. Its sentence length follows what each sentence has to say.

## Scope

Applies to: blog posts, READMEs, PR and commit descriptions, reports,
documentation, essays, release notes, technical explainers. The design pass
applies to HTML pages, artifacts, slide decks and UI mocks.

Do not apply to: fiction and poetry (different register entirely), direct
quotations, other people's text being quoted, marketing copy where the client
wants the staging, or anything where the "tic" is the author's established
voice. Ask before running this on someone else's writing rather than a draft.

## Extending

The register is a working document, not a standard. Adding to it:

1. Add the specimen to `tests/sample-tics.md`, verbatim from real prose.
2. Add a register entry: tell, why, fix, and the real before/after. Entries
   without a before/after get argued about instead of applied.
3. If the tell is lexical, add a rule to `scripts/declaude_lint.py` and confirm
   `tests/sample-clean.md` still reports zero. That file is human-written prose,
   so a rule that fires on it is a bad rule. Holding the false-positive budget
   keeps the linter worth running.
4. Bump `metadata.version`.

To add a model profile, sample that model with no voice instruction and score
it as `oaustegard/experiments` `model-register-drift/` did. Write the file as
instructions: where to look, what to cut, with one specimen per rule. Leave the
scores in the experiment; the file gets one evidence line. Add a row to the
Model profiles table.

Promote a phrase to its own register entry only after it appears in two real
drafts. An entry written from one sighting matches that phrase and misses its
paraphrases.
