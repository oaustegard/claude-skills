# declauding

declauding is a skill that finds the stock habits of model-written prose in a
draft and rewrites them so that the text says plainly what its author means. For
example, *It is not a wrong answer. It is a non-answer.* becomes *It is a
non-answer rather than a wrong answer*. Before handing the text back, it checks
the rewrite against the draft for any number, name, quotation, hedge or ranking
that the edit dropped or added.

Install it like any skill in
[oaustegard/claude-skills](https://github.com/oaustegard/claude-skills), by
copying this directory into the agent's skills folder.

It works on a piece the agent is about to write as well as on a finished draft,
and works better there: the skill holds a catalogue of habits with
before-and-after examples, and reading it first shapes the first draft. An agent
writing its own piece keeps its judgments and voice, and can go against the
catalogue when it can say what the reader would lose. The agent also runs the
skill on a finished draft of prose that someone else will read, and when asked
to "declaude", "de-slop" or "humanize" a text. It returns the rewritten text,
or, if you ask for the annotated version, an HTML file that marks each edit with
the original and the reason for it.

In Claude Code the skill is also a plugin (`/plugin marketplace add
oaustegard/claude-skills`, then `/plugin install
declauding@oaustegard-claude-skills`). The plugin adds a Stop hook: after a
turn that changes reader-facing prose, the agent must have a subagent read the
changed text as a newcomer before it can finish.

## The register

"Register" means the style a piece of prose is written in.
[`references/register.md`](references/register.md) catalogues 61 tics that mark
prose as model-written. Each entry gives the tell (the surface pattern to look
for), why it marks model prose, the fix, and a before-and-after from real text. They fall into five families:

| Entries | Family | Example |
|---|---|---|
| 1–23, 37–42 | **Staging:** the sentence is built so the reader feels a finding arrive instead of being told it | *It is not a wrong answer. It is a non-answer.* |
| 24–36, 59–61 | **Encyclopedic and chatbot:** stock phrasing with nothing staged: inflated verbs, participle tails, forced triads, chatbot sign-offs, brochure copy, test matrices in a user's README | *Gallery 825 serves as the exhibition space and boasts 3,000 square feet.* |
| 43–47 | **Flat certainty:** an adverb or absolute negative stands in for evidence | *The retry is provably safe.* |
| 48–52 | **Confiding essayist:** staging aimed at the reader's trust | *Let's be honest: I won't pretend the first run was clean.* |
| 53–58 | **Compressed syntax:** a claim packed into fewer words than a reader can parse, including an arrow standing in for a verb and a coined term never introduced | *the others check behaviour the old code never reached* (dropped *that*) |

Some of the staging entries:

| # | Tic | Example |
|---|---|---|
| 2 | Negation-first reveal | *It is not a wrong answer. It is a non-answer.* |
| 3 | Significance designation | *It is the leg that answers the actual question.* |
| 4 | Abstraction agency | *Median hides it.* / *The table shows it.* |
| 5 | Deferred noun | *Five of those six rows are one cluster. The sixth is not.* |
| 7 | Coy or thesis-shaped header | *What "exhausted" means* / *The one gap that does clear the bar* |
| 11 | Straw-man knockdown | *"It thinks twice as long" is the obvious reading, and it is wrong.* |
| 12 | Aphoristic closer | *It is the kind of number that looks like evidence and is not.* |
| 15 | Fragment cadence | *Six legs. One GPU, one server build, one sampler, one question set.* |
| 37 | Dressed metaphor | *That is information loss wearing the costume of a style fix.* |

## Work-order shape

A report or post written by whoever did the work tends to retell the work in
order (requests, attempts, bugs, rounds) and reach the result last.
[`references/work-order.md`](references/work-order.md) lists the tells with
specimens from real posts. It gives a check, a prompt for a reader who did not do
the work, and two fixes: cut the draft in place, or rebuild it from a findings
brief by a writer that never saw the work, then fact-check it against the
sources. The linter adds one signal for this shape, the share of paragraphs that
carry four or more numbers.

## The design register

[`references/design.md`](references/design.md) catalogues the visual tells of
model-built HTML pages, artifacts and slide decks. Its 18 devices are drawn from
Mike Lacher's parody kit [Slopstrap](https://slopstrap.mikelacher.com/agents/):
purple-to-cyan
gradients, frosted glass cards, pulsing status dots, italic serif emphasis
words, emoji icon boxes, bento grids, logo marquees and the rest. Each entry
says what the device is for, when it is worth using, and a budget for it, since
most of them are fine once on a page and a tell when stacked. Invented content
(a status dot wired to nothing, a made-up testimonial) has no budget.

## Workflow

[`SKILL.md`](SKILL.md) has the full procedure. In short, with its step numbers:

- Read the whole draft first, and note where it contradicts itself (step 1).
- State the draft's point in one sentence. If it has none, get one from the
  author and rebuild around it (1a).
- Run the linter, then the structural review in a subagent or fresh session
  that did not write the draft (2, 2b).
- Ask of each sentence whether it states a finding or stages one, then check
  headers, paragraph breaks and closers (3, 4).
- If the draft describes something that just changed, hand it to a subagent
  that has not seen the old version, and fix whatever it trips over (4a).
- Run the diff script (`declaude_diff.py`), and report contradictions to the author instead of
  fixing them (5, 6).
- On an HTML page or slide deck, run the design pass (7).

## Scripts

Run these from the skill's directory.

```sh
python3 scripts/declaude_lint.py DRAFT.md                  # tells, line by line
python3 scripts/declaude_review.py DRAFT.md                # headers, openers, closers
python3 scripts/declaude_rank.py DRAFT.md --top 15         # most staged sentences first
python3 scripts/declaude_diff.py SOURCE.md REWRITE.md      # what the edit lost or added
python3 scripts/fresh_eyes.py packet README.md             # packet and prompt for a newcomer read
```

The linter reads Markdown, plain text and HTML, and needs only the standard
library and Python 3.9 or later. It exits 1 when it finds candidates, so it can run as a pre-commit hook.
Each hit still needs a reader's judgment, and no regex reaches a staged paragraph
or closer, so a clean report does not mean the draft is clean. `--skip-quoted`
ignores blockquotes, table rows, code and italic spans, where a document like
this one quotes bad prose as examples.

The structural review sends only the headers, the opening and closing sentences
and any isolated one-line paragraphs to a model: Gemini with `GEMINI_API_KEY`,
Claude with `ANTHROPIC_API_KEY`, and with neither it prints the prompt for an
agent to answer. The ranker needs torch and transformers. The diff counts
constructions rather than words: rewriting "the format that most invites staged
reveals" as "more than most formats do" keeps the word *most* and loses the
ranking.

When adding a lint rule, check that it reports zero on `tests/sample-clean.md`,
which is human-written prose. [`references/corpus.md`](references/corpus.md) and
[`references/preservation.md`](references/preservation.md) have the measurements
behind the diff, the ranker, and the linter's `corpus-register` line, which
measures how much of a draft uses the vocabulary of the flat-certainty family.
Above about 1.0 per 100 words, read entries 43 to 47. A high score locates the
register and does not mean a model wrote the draft.

## Overcorrection

Prose stripped of confidence, rhythm and opinion is worse than the tics. The
skill keeps certainty that has evidence behind it, first-person judgment, varied
sentence length, digression and the author's own habits. It does not compress
what remains: a rewrite that is shorter and harder to parse fails entries 53 to
56. A flagged shape sometimes carries a claim, and
[`references/exceptions.md`](references/exceptions.md) lists when each one is
earned.

The rewrite never adds a name, number, date, quote or citation that the source
or the author did not supply. When the author provides a sample of their writing,
the sample overrides the rules.

## Model profiles

[`references/models/`](references/models/) says what drafts from Opus 4.6 to 5.5,
Sonnet 4.6 and 5, Haiku 5.5 and Fable 5.1 tend to carry, and how each model goes wrong when it runs
the pass itself.

## Sources

Entries 1 to 23 come from an editing pass on a published benchmark post, and 37
to 42 from passes on drafts and a reference page in this repository. The other
families draw on
[blader/humanizer](https://github.com/blader/humanizer) and the Wikipedia AI
Cleanup project's [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
(24–36), Louis Abraham's [load-bearing](https://github.com/louisabraham/load-bearing),
which clusters GitHub pull request descriptions by vocabulary (43–47), Simon Willison's
[llm-cliche-highlighter](https://github.com/simonw/tools/blob/main/llm-cliche-highlighter.html)
(48–52), Clark, Martin and Mahowald,
[arXiv 2610.29162](https://arxiv.org/abs/2610.29162) (53–56), and the
[write-for-humans](https://tangled.org/apex.atproto.ceo/write-for-humans-skill)
skill (57–60, and several linter rules). The
[claudisms list](https://github.com/apchat-agent/claudisms-skill) supplied
variants folded into the matching entries, the checks in SKILL.md on how
sentences connect, and several linter rules.
[`CHANGELOG.md`](CHANGELOG.md) has the history of each addition.

Related skills: [challenging](../challenging) runs an adversarial review of a
draft's voice and returns findings rather than text;
[crafting-instructions](../crafting-instructions) covers prompts, which have a
different target register.
