---
name: optimizing-skills
description: Improves an EXISTING skill from a model's failed attempts at using it, and ships a version only when it scores better on tasks its editor never saw. Includes a script that runs the attempts, grades them and has a stronger model edit the skill. Use when a skill underperforms (observed failures, drift, complaints), when a skill should work on a cheaper model such as Haiku, when asked to optimize, tune or iteratively rewrite a skill, or when versioning-skills / creating-skill defer to it before applying edits. Not for authoring a brand-new skill from scratch (use creating-skill) or one-off prose.
metadata:
  version: 0.5.1
---

# Optimizing Skills

Skill folder: `${CLAUDE_SKILL_DIR}`. Paths that begin with it point into this skill's own files. If you see CLAUDE_SKILL_DIR unexpanded (in a reference file, or when this file was read without Claude Code loading it as a skill), it stands for the folder this SKILL.md was read from.

Treat the skill document as the parameter under optimization: change it only
when the change **demonstrably beats the version you already ship**. This is
the discipline distilled from SkillOpt (microsoft/SkillOpt, arXiv:2605.23904) —
its training apparatus dropped, its reproducibility discipline kept. The point
is to stop editing skills on intuition and start editing them on evidence.

## Core principle

A skill edit is only worth shipping if it strictly improves measured behavior
on a held-out check. Most edits that *feel* like improvements don't move the
needle, and some quietly regress. The gate below is what separates a real
improvement from a confident guess.

## Rewrite from failed attempts

The target model tries the skill on practice tasks, a stronger model reads the failures and edits the skill, and
held-out tasks decide whether the new version ships. `scripts/skill_loop.py` runs each step with headless Claude Code
(`claude -p`). The method follows acumen (Badia-i-Mompel et al., arXiv:2612.27552), which optimizes skills for software packages from
agents' failures on training tasks. acumen also has a separate validation split to pick the best version, and tests on several models. This script has neither.
Use it when a command can grade the result. When only judgment can, use the gate in the next section.

In `oaustegard/experiments` → `downskill-agent-skill`, one round with Opus 5.6 at `low` effort as editor took Haiku 5.5
from 10 to 15 and from 12 to 17 passes in 18 held-out runs, with two skills for a document format. The editor cost about $1.20 a skill. A
rewrite without the attempts was not run for comparison, and practice and held-out tasks were of the same six kinds. That editor also had the
`down-skilling` instructions. The script's editor has a one-page prompt with the main steps, and has been tested on one small skill
(0 of 6 held-out passes before, 6 of 6 after).

1. **Write pairs of tasks.** Each kind of request gets one `practice` and one `held_out` version, with different names,
   numbers and wording. The failure that started the revision goes in `practice`, and a request of the same kind in
   `held_out`. Four to eight pairs are enough to start.

   ```json
   [{"name": "p1", "split": "practice", "prompt": "Shift card for Quayside. Cal loads 2pm to 10pm."},
    {"name": "h1", "split": "held_out", "prompt": "Shift card for Harlow North. Eli loads 9pm to 5am."}]
   ```

2. **Write the grader**: a command called as `CMD TASK_NAME WORK_DIR`. It exits 0 for a pass, and 1 for a fail with one
   problem per line on stdout. Check everything the request asked for, with the real consumer's own parser if there is one. Before any
   model run, grade two correct answers per task, written differently, and several with one deliberate mistake. If grading runs code you did not write,
   the command must run it in a sandbox.

3. **Score the current skill on both splits.** `best` is the folder of the skill you ship today. Also run practice without
   `--skill`. If the model passes without it, the tasks are too easy to measure anything.

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/skill_loop.py run --skill best --tasks tasks.json --split practice \
       --grader "python3 grade.py" --hide "$PWD" --out r0-practice
   python3 ${CLAUDE_SKILL_DIR}/scripts/skill_loop.py run --skill best --tasks tasks.json --split held_out --reps 3 \
       --grader "python3 grade.py" --hide "$PWD" --out r0-held
   ```

   `--hide FOLDER` makes a folder empty inside the sessions, so that they cannot read the grader, the held-out tasks or
   earlier runs. It needs Linux and root. Without it, keep those files out of reach some other way, and look in `steps.md` for
   a run that read one.

   The defaults are Haiku 5.5 at `high` effort, two tries per task, file tools only, $0.50 and 25 minutes a session. Change them with
   `--model`, `--effort`, `--reps`, `--tools` (a skill with scripts needs `Bash` added), `--budget` and `--timeout`. Run one task first
   with `--only NAME --reps 1` and multiply its cost by the number of runs.

4. **Read the failing documents yourself** in `r0-practice/<task>-<n>/work/`. When every run fails the same check, suspect the
   grader first: in the experiment above, a grader that misread one arrow label failed correct diagrams, which looked like
   a gap in the skill.

5. **Edit from the practice failures.** `--source` is the folder that holds the truth about the subject (docs, schema,
   source code). The script refuses a run folder that includes held-out tasks. The editor can read and edit files and cannot run code.

   ```bash
   python3 ${CLAUDE_SKILL_DIR}/scripts/skill_loop.py edit --skill best --attempts r0-practice --source docs \
       --hide "$PWD" --out candidate
   ```

6. **Read the diff.** Remove anything copied from a practice request, and any fact you cannot find in the source.

7. **Score the candidate on practice**, with step 3's first command, `--skill candidate` and a new `--out`. If it still misses, repeat steps 4 to 7
   with `candidate` as the skill and new folder names. Stop when practice passes, or when a round
   brings no gain.

8. **Score it on held-out once**, with step 3's second command and the same `--reps`. Ship only if it beats `best`. With few runs, a
   difference of one or two passes can be chance: add runs to both versions before deciding. The report leaves out what went wrong in
   held-out runs. If you read those failures and edit because of them, the tasks have become practice, and you need new held-out ones.
9. **Record the outcome** in the [ledger](#recording-rejected-proposals), shipped or not.

The report counts a run as passed or failed as a whole. The problems in each `result.json` show which requirement failed. It also names runs that never opened the skill and any extra plugin that was loaded. Both mean that the score does not measure the skill.

## Test the procedure against its facts alone

[The gate](#the-gate--run-it-every-revision) compares the skill you ship (`best`) with an edited `candidate`, so it cannot show that the
skill's procedure is worth having. When a skill mostly tells the model how to work (steps, checklists, required output), also score a
version called `facts`. Do this the first time you revise such a skill, and again when a rewrite adds procedure.

1. Copy `best` to a folder `facts`. Leave the frontmatter unchanged. Keep everything the model could not know: project rules, schemas,
   commands, paths, thresholds. Delete the steps, checklists and advice.
2. If the grader requires an output, such as a file to write, ask for it in `facts` in one plain sentence. Without it, `facts` fails
   because nobody asked for the file, which says nothing about the procedure.
3. Score `facts` and `best` on the same held-out tasks, with the same number of runs. With `skill_loop.py`, use the held-out command from
   step 3 of [Rewrite from failed attempts](#rewrite-from-failed-attempts), with `--skill facts` and a new `--out`.
4. If `best` does not beat `facts`, add runs to both. If it still does not, ship `facts`: here a tie goes to the shorter version, unlike in the
   gate. To win procedure back, add only steps that fix a failure of `facts` on practice tasks, and put that version through the gate.
5. Record both scores with `remember()`, tagged with the skill name, so the next revision knows that the test was done.

Example: the `frankchu91/elemental-agent-skills` repo tested whether agents make project decisions better with its three procedure skills.
Given only the project's written principles and goals (the facts), agents decided correctly in 62 of 65 runs. With the skills added, 56 of 65. The gap
could be chance (Fisher p = 0.13), but the procedure showed no gain, and on Opus 5.5 it about doubled the cost per run.

## The gate — run it every revision

1. **Assemble a held-out check set.** 3–8 representative tasks/prompts the skill
   should handle well, and it **must include the failure(s) that prompted this
   revision** (in the rewrite loop, a new request of the same kind). Keep the set fixed across the revision so before/after scores are
   comparable.
2. **Hold two versions.** `best` = what you currently ship (never let it
   silently degrade). `candidate` = `best` + your proposed edits.
3. **Score both on the check set.** "Run" here = dispatch each check task to the
   **Agent tool** (`subagent_type=general-purpose`) with the skill version in
   context, or evaluate by hand for small sets. Give the scoring agent the skill
   version and the task, and nothing else. Never hand it the ledger, your
   revision notes, or the diagnosis that motivated the edit: it will solve the
   task from those instead of from the skill, and the score stops measuring the
   skill. WikiSkill (arXiv:2608.27454) ablated exactly this and lost 2.8 points
   of final quality, 7.8 on their hardest split, by letting the worker read the
   improver's knowledge store. Score **per criterion**, not one
   collapsed pass/fail. When a task carries several criteria, the criterion that
   decides accept/reject is **the failure that prompted this revision**; the
   others are regression guards that must not get worse. Collapsing criteria
   masks the win: in the down-skilling-v1.2.0 retro, the edit drove architectural
   hallucination 60%→0% while an unrelated length criterion stayed 0/5 in both
   arms — a single combined pass/fail scored that as a 0–0 tie and would have
   rejected a large, real improvement.
4. **Accept only if `candidate` strictly beats `best`** on the triggering-failure
   criterion, with no regression guard worse. Ties → reject, keep `best`. An edit
   that doesn't move the needle does not ship.

**When the skill's own output is compiled by an Agent** (down-skilling and
creating-skill produce a prompt an author writes from the SKILL), score **≥2
author samples per version**, or fix one author across both arms. A single
author sample per arm lets author capability dominate the edit effect: the same
down-skilling edit measured 95%→0% with one author pair and 60%→0% with another
— real either way, but n=1 cannot tell a real edit from a lucky author.

This two-tier `best`/`candidate` split is the heart of it: a working revision
can explore, but the shipped skill only ever ratchets upward.

## Bounded edits (the "textual learning rate")

Cap edits per revision — **default ~4** distinct add/replace/delete operations,
fewer as the skill matures. Large speculative rewrites drift and destroy your
ability to attribute a regression to a cause. A round of
[Rewrite from failed attempts](#rewrite-from-failed-attempts) may exceed the cap when the practice runs show more separate failures,
with one edit per failure. If a revision wants more edits
than the budget, rank and keep the top ones (below) and let the rest wait.

## Reflect: failures first, then successes

Separate the evidence before proposing edits:

- **Failure reflection.** Across the failing cases, find the *common,
  systematic* pattern — not a one-off edge case. Propose edits that fix the
  pattern. **Failures take priority** in any merge.
- **Success reflection.** Across cases that already work, find generalizable
  patterns worth encoding so they survive future edits. Reinforce; don't
  duplicate.

For both: edits must **generalize** (never hardcode task-specific values), and
must **not duplicate** content already in the skill — patch genuine gaps only.

## Rank when over budget

When candidate edits exceed the budget, keep them in this priority order:

1. **Systematic impact** — fixes a recurring failure across many cases, not one.
2. **Complementarity** — fills a real gap rather than restating existing content.
3. **Generality** — phrased as a durable principle, not tied to one task/entity.
4. **Actionability** — concrete, followable guidance over vague advice.

Drop the rest. They can return next revision if still warranted.

## Protect the hard-won core

If a skill has a battle-tested core that routine edits keep eroding, fence it
off and treat it as off-limits to fast edits. Revisit it only on a **deliberate
longitudinal review**: compare the *same* check tasks across several versions to
catch slow drift and regressions that single-edit review misses. (SkillOpt
fences this region with HTML-comment markers and only rewrites it at epoch
boundaries — the same idea, manual cadence.)

## Recording rejected proposals

**FIRST action once you have a candidate, before you score it:**

```bash
python3 scripts/skill_ledger.py check --skill <name> --before best.md --after candidate.md
```

Exit 1 means this exact edit was proposed before and failed the gate. Read the
recorded criterion and score, then propose something else. Do not re-score it.

**After the gate decides, record the outcome — accepted or rejected:**

```bash
python3 scripts/skill_ledger.py record --skill <name> \
    --before best.md --after candidate.md --outcome rejected \
    --criterion "<the triggering failure>" --score-before 0.6 --score-after 0.6
```

The ledger computes the diff itself and appends it. A rejected candidate is the
artifact worth keeping. The edit reverts and the record stays. The next
session cannot see this one, which is why the record has to live outside your
context rather than in it.

This is WikiSkill's `skill-impact.md` (arXiv:2608.27454), whose outer loop
keeps a never-rolled-back record of every proposal and its fate while the skill
itself rolls back. Their proposer is told in prose not to repeat rejected
approaches. `check` makes that mechanical instead, so it no longer depends on
anyone having read the ledger. The script lives in claude-workspace at
`scripts/skill_ledger.py`.

## Carry memory across revisions

The ledger above holds the artifacts: which diffs were tried and how they
scored. `remember()` holds the judgment the diffs cannot carry. After a
revision, record what you learned about editing **this** skill — which kinds of
edits helped, which were brittle, redundant, or harmful — via `remember()`
tagged with the skill name. Before the next revision, `recall()`
it. This is the compounding part: each revision starts smarter than the last,
the way SkillOpt's optimizer-side meta-skill conditions its future edits.

## Edit mechanics

Edits are literal string operations (the `Edit` tool): the target text must
match **exactly** or the edit is a silent no-op. Keep targets unique and
verbatim. Prefer append / insert-after-heading / replace-exact / delete-exact,
and verify each edit landed before scoring.

## When NOT to use this

- Authoring a brand-new skill from scratch → **creating-skill**.
- Tracking/rolling back versions during development → **versioning-skills**.
- One-off prose with no reuse → just write it.

## Checklist

- [ ] If a command can grade the result: the rewrite loop was run, and its editor saw practice attempts only
- [ ] Held-out check set assembled (includes the triggering failure, or in the rewrite loop a request of the same kind), fixed for the revision
- [ ] Edits bounded (~4 max), each generalizable and non-duplicative
- [ ] Failure patterns addressed before success reinforcement
- [ ] Candidate scored per-criterion against `best`; accept decided by the triggering-failure criterion, others as regression guards; shipped only if strictly better
- [ ] For Agent-compiled artifacts (down-skilling, creating-skill): ≥2 author samples per version, or a fixed author across arms
- [ ] For a skill that is mostly procedure: scored against a `facts` version on its first revision and whenever procedure was added
- [ ] Hard-won core left untouched unless doing a deliberate longitudinal review
- [ ] Candidate run through `skill_ledger.py check` before scoring; a repeat was dropped, not re-scored
- [ ] Scoring agent given the skill version and the task only, never the ledger or the diagnosis
- [ ] Gate outcome recorded via `skill_ledger.py record`, rejections included
- [ ] Lesson about editing this skill recorded via `remember()`

For the deeper "dispatch reflection/scoring to the Agent tool" recipe and the
adapted reflection/ranking prompt templates, see
[`references/skillopt-provenance.md`](references/skillopt-provenance.md).
