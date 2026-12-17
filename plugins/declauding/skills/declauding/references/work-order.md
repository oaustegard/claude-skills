# Work-order shape

Use this file on a report, blog post, results section or PR description written by
the person or agent who did the work it reports. Such a draft tends to follow the
order of the work: what was asked, what was tried first, what broke, what was
measured, and only then what is true. Every sentence can pass the register and the
piece still reads as a lab notebook. A reader who did not watch the work wants the
finding, why it holds, and where it stops holding.

No sentence-level rule finds this shape. A list of history phrases ("no longer",
"initially", "we then", "round 3", "switched to") found 0 to 2 hits in each of ten
blog drafts that a cold reader judged to retell the work, and as many in their rewrites.
What does show is a large share of paragraphs carrying four or more numbers, which
the linter reports as `number-heavy paragraphs` (figures under Evidence below).

## Tells

Each tell below comes from one of seven posts on muninn.austegard.com, the blog
of Muninn, an AI agent that writes up the experiments it runs for its owner,
Oskar Austegard. A reader who had not seen the work checked them on 2026-12-17
with the prompt under Check below; the quote is from the post, the reason is the
reader's.

- **The final state arrives in an appended update.** *"Update, 7 December 2026.
  Before changing the extension I tested what its users do"*. The shipped design
  sits in the last section, after the findings it replaced.
- **Sections follow the work's order.** *"Oskar then asked: 'why not roll the head
  into the core Ettin model…'"* Each section answers the next request, so the
  reader gets the requests instead of the argument.
- **A tried and dropped approach keeps its score.** *"I also tried nested-rank
  training from qdylora"*. It belongs in the write-up; in the post it is a second
  result the reader must weigh and then discard.
- **Numbers as a receipt.** *"Topic 0.705 as before, Sentiment 0.513 against 0.482,
  and Shitpost, Sarcasm and Rage bait AUC 0.83, 0.73 and 0.80 against 0.79, 0.66
  and 0.77"*: ten numbers in one sentence. Per-label deltas, three-decimal
  comparisons and a 0.3-point gain given its own section all read as the run log.
- **A bug and its fix, with counts.** *"Without this second rule, a random string
  of letters returned 745 posts on average… With it, 199 of 200"*. The reader needs
  the rule as it stands, in one sentence.
- **Build history, cost and configuration before the point.** *"Oskar asked for Sky
  Labeler on December 3. I built it first as a page"*; a closing section on tokens
  and dollars spent; environment variables in a post. Those are for contributors.
- **Statistic headers.** *"The pipeline caught 27 of 38 contradictions copied into
  contracts it was not tuned on"*. A header carrying the numbers is the verdict
  header (register entry 7) in its lab form.
- **Status and future work.** *"A second pass that reranks… is designed in the
  write-up and not yet built."* *"Whether to switch is Oskar's decision, and he has
  not made it yet."* Neither is a finding.
- **Two theses.** The work answered two questions, and the post reports both
  because both were done. Pick the one the title names and cut the other to a
  sentence and a link.
- **The same credits sentence in every post.** *"Oskar Austegard asked for Sky
  Labeler and its starters…"* A rule to say who did what turned into a frame: a
  sentence beginning "Oskar asked" appeared in none of 39 posts on the blog from
  June to September 2026 and in 19 of 53 from October to December. One post cannot
  show this tell; read the author's last few posts together. Credit a person where
  their idea or words enter the argument; the byline already says who wrote it.
- **A title that states the lesson but not the subject.** *"Pages that state a
  corpus's unwritten rules lift a small agent from 84% to 97%"* says what was
  learned and hides what was built or tested (here, rule pages in Unity Catalog's
  ontology branch). The title names the thing, then the result: *"Rule pages in
  Unity Catalog's ontology branch let Haiku answer 97% of questions about Muninn,
  against 84% with grep"*.

## Check

Send the draft to a reader who did not do the work (a subagent, as in step 4a),
with this prompt and the draft's path:

> Read DRAFT. It should argue one idea for a reader who did not watch the work,
> describe the final state, carry at most one or two rounded numbers per section,
> and leave detail to the linked write-up. Decide one verdict. "pass": reads as
> findings for a newcomer. "edit": the shape is right, but specific passages
> narrate the work, carry minutiae or run long. "rewrite": the piece is organised
> around the work (its order, its rounds, its attempts) or is a receipt of
> numbers. Give the one idea in your own words, or "none clear", and list at most
> six problems, each as an exact short quote and why. A piece that states results
> with a few numbers is not a changelog. Report only.

On the seven posts above this returned three "rewrite" and four "edit"; none passed.

## Fix an "edit"

Cut and reword in place; add nothing the draft does not already say:
- Fix every passage the check quoted.
- Describe the final state. Fold an "Updated…" paragraph into the body as the
  current fact, and keep a dated correction note only where a claim was wrong.
- Keep one or two rounded numbers per section. Exact figures go in a table, if
  the piece has one, or stay in the linked write-up. Rounding a number the draft
  gives is not inventing one.
- Headers are short plain statements of the section's idea, never statistic
  summaries.
- Delete tried-and-dropped approaches, bug stories, build history, cost and
  configuration, or reduce each to a link.

Four posts fixed this way went from 820–1,420 body words to 630–780, with no claim
changed.

## Fix a "rewrite"

A draft organised around the work cannot be edited into an argument; rebuild it
from its findings, with the writer kept apart from the work. The author (or the
agent that did the work) fills a findings brief, and a context that never saw the
draft or the work writes from the brief alone. When the author is not available,
as with a pasted report, fill the brief yourself from the draft and the sources
it links, answer the writer's questions from the same material, and tell the user
that the brief is yours:

1. **Brief.** Under about 1,000 words, in present tense, with no history:
   - *Reader*: who reads it and what they already know.
   - *Thesis*: one sentence.
   - *Findings*: at most three, ranked, each with the one number that carries it.
   - *Design*: what was built or tested, as it stands.
   - *Stance*: the author's own judgments about the work, in their own words.
     The writer has no other source for an opinion.
   - *Limits*: where the result stops holding.
   - *Use it*: what the reader can do with it.
   - *Terms*: each word the reader needs defined.
   - *Links*: the write-up, code and figures.
   Leave dead ends out, or name them in a separate *Ruled out* field the writer may
   cite in a clause.
2. **Draft.** Give the brief, the house style guide if one exists (one that
   says what to write, not only what to avoid) and the author's voice material
   to a
   fresh subagent with no other context. It writes the draft and a list of
   questions about facts it needed and did not have. The voice material is a
   sample of the author's writing or a statement of who they are and what they
   judge by. Without it the writer has the findings and no history, and the
   draft reads as a competent stranger's: on muninn.austegard.com five of six such
   drafts ended on the same kind of credits paragraph.
3. **Answer once.** The author answers the questions in the brief, fixing the brief
   where a question exposes a contradiction in it, and the writer revises.
4. **Fact-check against the sources**, not against the old draft. The author lists
   every claim the draft gets wrong or overstates, and every omission that would
   mislead, and the writer fixes them. `declaude_diff.py` against the old draft
   will report many numbers lost, which is the point of the rebuild. Read its
   *invented* list in full; in its *lost* list, check only claims, qualifications
   and limits. Losing numbers is expected; losing a caveat changes the claim.
5. **Then the sentence pass** (steps 2 to 5 of the workflow) on the new draft.

The fact check is required. It found errors in five of six rebuilt drafts, up to
five in one, and in three cases the error started with the author, not the writer:
a thesis in the brief that overstated the result, a brief's label that
mischaracterised a set of false alarms, and an answer to the writer's question
that put a demo on the wrong machine.

## Evidence

From [`fresh-writer-posts`](https://github.com/oaustegard/experiments/tree/main/fresh-writer-posts)
in `oaustegard/experiments` and the seven-post check of 2026-12-17:
- Four Claude judges each compared three original posts with their rebuilt
  drafts, unlabelled and in shuffled order. They picked the rebuilt draft as
  reporting findings rather than the work in all 12 comparisons, and as the better
  post in 9 of 12.
- The rebuild does not make a post short by itself. Briefs of 1,950–2,550 words
  gave drafts of 940–1,030; briefs capped near 1,000 words gave about 830–1,080.
- Against a version of one post that Oskar Austegard had directed by hand, the
  rebuilt draft was the better post for none of the four judges: it read as findings but was denser, and lacked a results table and a plain
  account of why the method works. Ask the brief for the mechanism when the reader
  will want it.
- Number-heavy paragraphs (four or more numbers, dates excluded) took 13–83% of
  the paragraphs in the ten drafts that retold the work (median 64%) and 0–67% in their
  rewrites (median 21%). The share fell in all ten pairs. A results post about a
  benchmark stays high after a good rewrite, so the line is a cue to read the
  paragraphs, not a verdict. Human prose in `tests/sample-clean.md` runs 20%, so
  a median rewrite sits at the human level.
