---
name: agent-routing
description: "Decides which model, effort level and cascade a subagent gets, routed on measured cost per completed task rather than per-token price, and how to escalate a failed attempt safely. Use when choosing a subagent's model or effort, when choosing between retrying and escalating, or when asked which model a task should get."
compatibility: Designed for Claude Code / Claude Code on the Web — assumes an orchestrator with Agent/Workflow subagent tools. Only the Workflow tool sets a subagent's effort; the Agent tool sets its model. Not applicable to claude.ai chat use.
metadata:
  author: Oskar Austegard and Claude
  version: "2.13.3"
---

# Agent Routing — model, effort, and cascade selection

## Current prices and spawn costs

| model | $/MTok in | out | cache read | one Agent-tool spawn, small seeded repo | one spawn, SWE-bench Verified (real issues) |
|---|---|---|---|---|---|
| Haiku 5.5 | $0.10 | $0.50 | $0.01 | **$0.005–0.011** | **$0.024–0.037** |
| Sonnet 5.6, 5.5 | $2 | $10 | $0.10 | **$0.17** (5.5) | **$0.23–0.35** (5.5) |
| Opus 5.6, 5.5 | $4 | $20 | $0.20 | ~$0.34 (estimate: 2× Sonnet) | — |

Cache writes cost 1.25× the input price for the 5-minute cache and 2× for the 1-hour cache.

The Sonnet spawn costs were measured on Sonnet 5.5, and the Opus one is an estimate. The routing
advice in this skill comes from runs on the 5.5 models, or on the older model a passage names. None
of it has been measured on Sonnet 5.6 or Opus 5.6 (released 2026-12-21), so treat it as a starting
point on them and re-measure before relying on a figure.

The Agent tool also accepts `fable` (Fable 5.2, $8 in and $40 out). Do not route to it: in
[Anthropic's score-versus-cost charts](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6)
(FrontierCode 2.0, the Artificial Analysis index, computational materials science), Opus 5.6 scores
higher and costs less per task at every effort level.

Haiku 5.5 is **20× under Sonnet 5.5 on input, cache writes and output** and 10× on cache reads, and its
prices hold for prompts up to 100K tokens ($0.50/$2.50 beyond).

The results below use a ladder. Rung 1 is the first attempt; rung 2 runs only when the tests fail.
An informed retry is a rung 2 that is given the failed diff and the failing tests' output.

On 14 small repos with planted bugs, Haiku 5.5 solved 11 at rung 1, the same 11 that Sonnet 5.5
solves at `low` effort. With an informed retry on Haiku it solved **14/14 for $0.12 in total, less than one Sonnet 5.5 spawn**
(`oaustegard/experiments` → `temporal-routing-headroom`, 2026-10-07).

On real issues Haiku is still the cheaper first rung, by a smaller margin. Over 295 SWE-bench Verified tasks
(django and sympy) Haiku 5.5 resolved **256 (86.8%)** at rung 1 for $7.06 in total. On its
39 misses, rung 2 with the failing tests' output resolved **30 retrying Haiku ($1.43) and
34 escalating to Sonnet 5.5 ($13.53)**. Sonnet solved every task the Haiku retry did and 4
more, which is not a significant difference on 39 tasks (p = 0.125) (`oaustegard/experiments` → `swe-ladder`, 2026-10-09). Spawns run longer on real issues, so a Sonnet
spawn costs about 10× a Haiku one on them, against about 20× on small repos.

**In Claude Code, price a subagent per spawn first.** A fresh Agent-tool subagent
writes a ~55K-token prefix (system prompt, tools, skills list) to the 5-minute cache on its
first request. On short repair tasks that prefix outweighed everything the subagent
produced: a Sonnet 5.5 spawn cost $0.17 input-side, 14× the $0.0121 that its output
tokens cost. Same-model spawns in sequence share the
cached prefix (a read costs 0.05× input on Sonnet and Opus, 0.1× on Haiku), so serialise spawns of one model when they can wait,
and count spawns before counting output tokens. Every table further down prices output
tokens only, unless it says it prices spawns. That works for comparing tiers on long outputs, but
it understates what a spawn costs.

## Cost per completed task

**Cost is output tokens × output price, plus the spawn's prefix.** Compare tiers on measured
cost per completed task. The per-token price leaves out how many tokens each tier spends and
how often it has to try again.

On writing code from a spec, Haiku 5.5 wins that comparison. With up to three rounds against
visible tests at `low`, it solved 53 of 60 tasks for $0.043 in total. Those were headless
`claude -p` calls with no tools, which skip the 55K-token prefix of an Agent-tool spawn. Sonnet 5.5 solved 55 for
at most $0.89 (`oaustegard/experiments` → `code-lanes`, 2026-11-29).

For Sonnet against Opus there is an older comparison, measured 2026-08-17 on 14 spec-dense Python
modules graded by hidden tests, at that date's prices (Sonnet 5 $2/$10, Opus 5 $5/$25 per MTok):

| arm | tok/task | pass | $/task | vs opus |
|---|---|---|---|---|
| opus-solo | 3,001 | 14/14 | $0.0774 | 1.00× |
| sonnet-base | 4,687 | 14/14 | $0.0478 | 0.62× |
| sonnet + concision | 2,951 | 13/14 | $0.0305 | 0.42× |
| **sonnet cascade** (below) | — | **14/14** | **$0.0315** | **0.41×** |

## Two questions before spawning

1. **Is the output short or long?** Short = a schema instance, a label, an answer,
   a small patch. Long = a module, a document, a plan, a review.
2. **Is it mechanically checkable, or does it need judgment?**

| | short output | long output |
|---|---|---|
| **checkable** | `haiku` + verifier | `haiku` + verifier, informed retry on `haiku`, then `sonnet` @ `high` |
| **judgment** | `sonnet` @ `medium` | `sonnet` @ `high`, or `opus` when the work must be discovered |

The checkable row starts on Haiku at both lengths. A failed Haiku attempt cost 5 to 10% of
the Sonnet job it preceded on the repair batteries, and Haiku solved nearly as many spec-to-code
tasks as Sonnet. The spec-to-code outputs ran to hundreds of tokens each. Haiku 5.5 has not been
measured on outputs of several thousand tokens, so price one before sending a batch.

The clearest gap measured between Haiku 5.5 and Sonnet 5.5 is on judgment without a
stated rule: triage of real private email, 84.7% against 91.7% (McNemar p = 0.0005), in
an external study (`drknowhow/experiments`) whose two synthetic benchmarks with stated rules did not
separate them. That the missing rule is the cause is the study's hypothesis, not a
measurement. Until someone tests it, treat "the prompt states the rule and the answer
is checkable" as the condition for the checkable row, and route rule-less sorting,
triage and prioritisation to the judgment row.

The judgment row splits on whether the prompt **names its deliverable** or leaves the
work to be found. Sonnet 5.5 finishes a named deliverable well. Given an
audit-and-update goal, it listed findings, raised doubts and stopped to ask, and Oskar
moved that session to Opus 5.5 mid-task (2026-10-07; one session, an observation, not a
measurement).

**For coordinating subagents, start on Sonnet, and move to Opus when Sonnet loses track of the
work**: it drops a subagent's result, repeats a finished task or stops before the goal is met. This
is a guess from general benchmarks, because nobody has measured either 5.6 model at coordinating.
Opus 5.6 leads Sonnet 5.6 on
[Anthropic's published agentic scores](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6)
(AutomationBench 1.5: 63% against 50%; Terminal-Bench 4.1: 73% against 68%). On 5.5, stay on Sonnet:
the Prime Radiant guide (primeradiant.com/model-capabilities, 2026-12-09), which pools public
benchmarks, grades Sonnet 5.5 above Opus 5.5 on both orchestration and long-horizon work.

## Routing table

| Task shape | Model | Effort | Verify with |
|---|---|---|---|
| Extraction, classification, format transforms, schema-bound output | `haiku` | `medium` (its default) | schema / spot-check |
| Closed-form computation, state tracking, multi-hop lookup | `haiku` | `medium` (its default) | deterministic check |
| Constraint-bound generation (exact counts, required tokens, lipograms) | `haiku` | `medium` (its default) | mechanical checker |
| Bulk scans/greps, per-file summaries, fan-out reads | `haiku` | `medium` (its default) | sample audit |
| **Code edits with tests available** | **`haiku` → `haiku` informed retry → `sonnet` on a second failure** | session | run the tests (the orchestrator's, not the worker's) |
| Code generation from a spec; any long structured artifact | `haiku` @ `low` → informed retry → `sonnet` @ `high` on what the retries still fail | `low` | run the tests (code-lanes: Haiku 53/60 vs Sonnet 55, at ~1/20 the cost; best-of-16 sampling added nothing) |
| Judging / scoring another model's output | `sonnet`+ | `medium` | — (judge ≠ worker) |
| Ambiguity resolution, novel synthesis, architecture, taste | `sonnet`/`opus` | `high` | human or panel |
| Long-horizon multi-step agentic work, cross-file reasoning | `sonnet`/`opus` | `high`/`xhigh` | milestone checks |
| Coordinating subagents (the orchestrator loop itself) | `sonnet`; `opus` when Sonnet loses track of the work | `high` | milestone checks |
| **Improving a program against an automatic scorer, small budget** | **`haiku` swarm: proposers + writer** (`evolving-with-swarms`) | proposers `low`, writer `medium` | the scorer, plus a bound it cannot exceed |
| Same, when the last 0.1% matters and $3+ and wall-clock time are both on the table | `sonnet` loop | per problem: measure `medium` and `high` | the scorer |

The best evidence for Haiku on short checkable work is an independent run
(`drknowhow/experiments` → `haiku-delegation-bench-hard`, 2026-10-18, pre-registered, 60 items,
three reps). Across log joins, multi-hop repo navigation, subtle review bugs, multi-file edits,
threads where later messages supersede earlier values, and unanswerable questions with near-miss
distractors, Haiku 5.5 scored 0.968 against Sonnet 5.5's 0.994 and Opus 5.5's 1.000, for about
1/16 of Sonnet's cost. The gap is 0.026 (95% CI 0.006–0.055); five of six categories routed to
plain Haiku and the sixth to Haiku with a check. Every item stated its rule and had one
checkable answer, which is the condition the top rows assume. The six categories do not include
extraction, classification, computation or constraint-bound generation. For those there are only
small tests (`oaustegard/experiments` → `haiku55-gaps`): Haiku 5.5 returned parseable JSON in 40
of 40 runs once told that a program reads it, classified text correctly in 16 of 16 with written
rules, answered 37 of 40 chains of linked facts and hit an exact word count in 30 of 32. It met
stated length ranges in 12 of 12 runs at `medium` and 8 of 12 at `low`, so keep the mechanical
checker on constraint-bound generation. **Do not up-tier short checkable work "to be safe"**: a
Sonnet spawn costs about 10 times a Haiku one on SWE-bench tasks, and more on small ones.

### Search against a scorer: the Haiku swarm wins small budgets, Sonnet catches up by $3

Measured 2026-11-09 (`oaustegard/experiments` → `haiku-swarm-poc`, 48 runs, three seeds
per arm, $3 cap or 60 minutes). Haiku 5.5 swarms (4 swarms per round, 8 proposers each at
`low` writing 45-word ideas, one writer at `medium` per swarm) against stock OpenEvolve
driving Sonnet 5.5, on three construction problems with exact scorers. Dollars until a
program first scored 99% of the reference:

| problem | Haiku swarm | Sonnet loop, best effort | Sonnet @ `low` |
|---|---|---|---|
| circle packing, n=26 | $0.013–0.019 | $0.32–0.44 (`medium`) | $0.36–0.37 |
| hexagon packing, n=11 | $0.035–0.060 | $0.53–0.58 (`high`) | $2.39–2.55, one seed never |
| Heilbronn triangle, n=11 | $0.09–0.50 | $0.77–1.02 (`medium`) | $0.46–1.17, one seed never |

- At $0.25 every swarm seed beat its paired Sonnet seed on all three problems.
- Given $3, Sonnet reached the same finals in 7–42 minutes; the swarm spends about $1 an
  hour, so it is the cheap route, not the fast one.
- **Sonnet 5.5's effort is problem-dependent in search.** No difference on circle
  packing; `medium` alone reached the reference on all three Heilbronn seeds; on hexagon
  `low` never reached 0.999 while `high` did on every seed. Do not carry an effort level
  from one search problem to the next without a seed or two of evidence.
- **The Haiku writer at `low` is a gamble**: better on the easy problem, worse on both
  harder ones.
- Proposers took 30–39% of the swarm's spend, and on one circle-packing seed the
  writer alone nearly tied. Run an N=0 control on a new problem.

## Effort is model-specific — verify per model before reusing a level

On Sonnet 5, `low` nearly switched thinking off (2.9% of output tokens, against 47.7% at
`medium`, 2026-08-17) and the pass rate fell from 14/14 to 10/14. **Sonnet 5.5 is
different.** On the 14-repo seeded-bug battery (2026-09-29, two replicates,
`temporal-routing-headroom`):

| arm | solved (r1, r2) | output tokens, 14 tasks | $/completed |
|---|---|---|---|
| Sonnet 5 @ `low` (2026-09-03) | 9/14 | 16,779 | — |
| Sonnet 5.5 @ `low` | 10, 11 | 11,466 | $0.0104 |
| Sonnet 5.5 @ `medium` | 11, 12 | 10,853 | $0.0090 |
| Sonnet 5.5 @ `high` | 12, 12 | 14,488 | $0.0121 |
| Opus 5.5 @ `high` | 11, 13 | 18,464 | $0.0284 |
| Opus 5 @ `high` (2026-09-03) | 10/14 | 55,674 | $0.1392 |

- `low` and `medium` cost the same on Sonnet 5.5 for this work, and `low` missed only
  trap tasks. Claude Code's `<reasoning_effort>` tag agrees: 4 at `low`, 5 at `medium`.
- `high` bought the paired traps: `lru_ttl` and `wrap_text` went from 0 of 2 at `low` to
  2 of 2 and 1 of 2.
- Sonnet 5.5 @ `high` matched Opus 5.5 @ `high` at 24 of 28 each, for **0.43×** the cost
  per completed task. Seeded repair does not separate tiers, so this says the two are
  close on this family and nothing about harder work.
- The token counts are one replicate (budget deltas from r2); thinking share could not
  be measured, because Claude Code omits thinking text.

**Haiku 5.5 takes effort.** The API accepts `low` through `max` on it, defaults to
`medium`, and thinks adaptively by default; `budget_tokens` and non-default `temperature`
are 400s. Through `claude -p` its thinking cannot be switched off: `MAX_THINKING_TOKENS=0`
and `alwaysThinkingEnabled: false` are ignored, so `--effort low` is the floor; short-idea
calls at `low` thought 0 tokens 65% of the time (mean 95, 2026-11-09). On the `code-lanes` tasks a first attempt solved
51 of 60 at `low` and 54 with Claude Code's default effort, one run each. Whether Claude Code's Workflow
`agent({effort})` reaches a Haiku 5.5 subagent is unmeasured. The 2026-10-07 ladder ran it at
the session's level through the Agent tool.

- **Tune Sonnet with the prompt as well as the knob.** On Sonnet 5, `medium` was the
  working floor and `low` overshot into thinking-off; on Sonnet 5.5 `low` is a usable
  rung 1 and `high` is the rung that caught the traps.
- Buy depth only for judgment-heavy roles; drop triage and formatting roles to `low`
  without touching the expensive role's budget.

### Setting effort — which channel reaches which agent

Measured in Claude Code on 2026-09-28 (muninn.austegard.com/blog/effort-levels-in-claude-code-subagents.html):

| channel | reaches | notes |
|---|---|---|
| Workflow `agent(prompt, {effort})` | one subagent | 24/24 Sonnet and Opus probes ran at the requested level while the session sat elsewhere. **The only way a parent sets a subagent's effort.** |
| Agent tool, SendMessage | nothing directly | No `effort` parameter on the call. A plain subagent runs at the session's level when it starts or resumes. |
| Agent tool with a named agent type | one subagent | Measured 2026-10-12 (tip from Craig Rungie): an agent definition with `effort:` in its frontmatter (`.claude/agents/<name>.md`, or `--agents` JSON) sets the effort of every Agent-tool call to that `subagent_type`; the subagent's transcript records it. With none set the request ran at `medium`. Sonnet 5.5 thinking on a reasoning puzzle, two runs each: low 481/666, medium 567/624, high 676/703 tokens. Keep one agent file per model-effort pair you use, e.g. `sonnet-low.md`, and pass `subagent_type`. Agent files load at session start. |
| `claude -p --effort LEVEL` | one headless child | Measured 2026-10-11 on Sonnet 5.5: `low` gave 0 thinking tokens, `high` gave 112–197 on the same prompt (2 runs each). Needs no workflow opt-in; `dispatching-subagents` runs these children in bulk. |
| Session setting (`/effort`) | main loop, and every subagent at its next turn | A resumed subagent picks up the new level. The model cannot change this itself; it recommends a level and the human sets it. |
| Managed Agents | agent config | Set on the agent, not per session: an `effort` inside a per-session `model` override is silently ignored. If the create response echoes `effort: None`, the org's beta header (`managed-agents-2026-04-01`) doesn't carry the feature and the field was dropped. |

A Workflow run needs the user's opt-in (ultracode, an explicit request, or a user-invoked
skill that names it). Without one, a subagent spawned through the Agent tool gets the
session's level, and the routing table's effort column is advisory, unless the call names
an agent type defined with `effort:` (row above) or the task can run as a headless
`claude -p` child, which takes `--effort` directly.

This skill picks the model and effort. Which mechanism launches the child (Agent tool,
Workflow, or headless children), and what the launching costs the parent, is
`dispatching-subagents`.

## The concision lever, and its limit

Adding one instruction — *this is routine work; do not deliberate at length, do not
enumerate test cases or weigh alternative designs; write it directly* — cut output
**37% on Sonnet 5**, for one task fewer passed (13/14 against 14/14). It composes with effort,
and has not been measured on Haiku 5.5.
Use it on long-output generation spawns on Sonnet, and measure it before using it on Haiku.

**It does not reach work whose output is small.** On agentic bug repair — a patch plus a
paragraph — the same instruction cut Sonnet output **2.9%**, at no quality change either
way. The lever acts on deliberation the model would have written down, so a task that
emits little has little to cut. Measure before carrying it to a new task family; "every
long-output generation spawn" is the scope, and repair work is not in it.

**Do not cut further.** Cutting thinking below a model's natural level saves tokens and loses correct
answers. Sonnet 5 at `low`, with 2.9% of its output spent thinking, fell from 14/14 to 10/14.

## Cascade

**Precondition, checked first: is the cheap tier actually cheaper per task?** The
first rung is never free, so a cascade pays only when the cheap tier's *measured*
cost per completed task is below the destination's. A cheap tier that writes many more
tokens can lose its price discount, and then the cascade costs more than the destination
alone **regardless of `p_fail`**. Compute this before designing the ladder.

Haiku 5.5 passes this precondition. A Haiku 5.5 rung-1 spawn cost $0.0077 against $0.17 for a Sonnet 5.5
spawn, and it solved the same 11 of 14 repairs Sonnet 5.5 solves at `low`. A Haiku first
rung pays even when it fails often. A failed attempt is about 5% of the Sonnet job it
precedes.

**Second precondition: no verifier ⇒ no cascade.** Route by the table instead;
silent cheap-tier errors compound with nothing to catch them.

**The verifier's holder makes the escalation call. Never the worker.** A subagent asked
whether it finished says yes: across 58 graded runs carrying an explicit "did you finish"
field, 58 said yes and 44 had passed the held-out suite. Every one of the 14 failures
self-reported success. The workers were not lying — they had passed the tests they could
see, and those tests stay satisfiable while the task is unfinished. "Try it, and ask for
help if you fail" therefore fails on exactly the tasks that need escalation. Put the
decision wherever the stronger check lives; in a fan-out that is the orchestrator.

The shape that worked (measured, 14/14 at 0.41× Opus):

```
result = sonnet(task, effort=low, concise)          # rung 1: 10/14, $0.0155
if verify(result) fails:
    result = sonnet(task, effort=medium, concise,   # rung 2: fixed 12/12
                    prior=result, failure=test_output)
```

**Haiku 5.5 ladder (measured 2026-10-07, 14 seeded-bug repos, one replicate):**

```
result = haiku(task)                                   # rung 1: 11/14, $0.108 for 14 spawns
if verify(result) fails:                               # the orchestrator's hidden suite
    result = haiku(task, prior=diff, failure=output)   # rung 2: rescued 3/3, $0.015
```

14/14 for $0.123. Sonnet 5.5 at rung 2 rescued the same 3/3 for $0.511, 35× the
per-spawn cost, and bought nothing more. All three rung-1 misses named the second defect
in their own summaries and left it as "outside the reported bug". The informed retry
supplies the evidence that the shortcut was wrong; the tier adds nothing to that.

**On SWE-bench Verified the tier adds a little (measured 2026-10-09, 295 tasks, one sample
per arm):**

| on Haiku's 39 rung-1 misses | resolved | rung cost |
|---|---|---|
| `haiku`, issue text only (blind re-roll) | 8/39 | $1.05 |
| `sonnet`, issue text only | 17/39 | $10.34 |
| `haiku`, prior diff + failing tests' output | **30/39** | **$1.43** |
| `sonnet`, prior diff + failing tests' output | **34/39** | **$13.53** |

Over the whole ladder, `haiku → haiku` resolved 286/295 for $8.49 and `haiku → sonnet`
290/295 for $20.59, so Sonnet's 4 extra tasks cost about $3 each. Sonnet's set contained
the Haiku retry's, so Sonnet belongs at the third rung: `haiku`, `haiku` informed, then
`sonnet` only on what the retry still fails. That sends Sonnet 9 tasks instead of 39. The
three-rung order is a projection, not a measurement: the Sonnet arm started from the
rung-1 diff, not the rung-2 one.

The failing tests' output in that run was SWE-bench's hidden suite, an oracle no deployed
ladder has. Read the informed-retry rows as the ceiling for whatever verifier the
orchestrator holds; the Haiku-versus-Sonnet gap between them is a fair comparison, because
both arms got identical input.

**Between Sonnet and Opus, rung 2 is the same model one effort step up, and a tier jump is the
exception you justify.** This was measured on Sonnet 5 and Opus 5 with seeded bugs. On one
battery (14 seeded-bug repos, 2026-09-03) rung 2 ran from an identical failed attempt at both
settings: `sonnet` @ `medium` and `opus` @ `high` rescued the same 4 of 5 tasks and both missed
the same fifth, at 11,691 against 32,504 output tokens. Composed over the same rung 1, the
same-model cascade cost **0.31×** always-`opus` and the tier jump **0.76×**. The tier jump costs
2.5× and buys nothing.

Those rungs are Sonnet 5. On Sonnet 5.5, `low` and `medium` solved the same tasks at the
same cost, so the step that changes anything is `low` → `high`: `high` is where the
paired traps started getting caught (see the effort table above). A Sonnet-only cascade has
not been run on 5.5.

**A cascade can beat the frontier solo arm on correctness, not only on cost.** In that run
the `sonnet`→`sonnet` cascade solved 13/14 where always-`opus` solved 10/14. `opus`
starting from the issue text fell into the same stop-early trap as `sonnet` on three
tasks; `opus` starting from the failed patch and the failing assertions fixed all three.

**How to run rung 2 in Claude Code.** For a subagent, launch a fresh Workflow `agent()`
one effort step up and pass it the diff and the test output; Agent and SendMessage cannot
change a subagent's effort. For the main loop, recommend the next level and let the human
set `/effort`; the session keeps its cache and carries on.

**Caching pushes the same way.** Caches are model-scoped, so a tier jump discards rung 1's
prefix. An effort change does not: in Claude Code on 2026-09-28, five subagent resumes
across a level change (Low→Medium, High→Extra, Extra→Max) all read their full prefix from
cache, and the parent read 97,839 tokens from cache on its first request after a change.
On the API the per-message effort message (`{"role": "system", "content": [],
"output_config": {"effort": …}}`, beta `mid-conversation-output-config-2026-07-01`) keeps
the cache on Fable 5.2 and 5.1, Mythos 5.2 and 5.1, Opus 5, Opus 5.5 and Sonnet 5.5 with thinking on; a
change to the top-level `effort` still invalidates the messages cache.

**The TTL is what misses.** Every miss in that experiment followed a gap longer than five
minutes. Subagents write only to the 5-minute tier and the parent to the 1-hour tier, so a
subagent resumed after five idle minutes rebuilds its whole prefix (about 54k tokens for a
bare general-purpose agent). Resume a subagent for a quick retry; after a longer gap, start
a fresh one, since same-model agents share a cached prefix (32 of 36 fresh probes read from
cache on their first request).

**Carry the prior attempt and the raw failure output into the retry.** Informed retry
fixed **12/12**; a blind re-attempt fixed **9/12** and failed one task *identically
across all three replicates* — a systematic blind spot re-rolling never escapes. On
SWE-bench Verified the gap is wider: a Haiku retry with the failing tests' output fixed
30/39 of Haiku's misses, a blind Haiku re-roll 8/39, and Sonnet from the issue text alone
17/39. Neither blind arm solved a task its informed counterpart missed. The failure output
moved 22 tasks for Haiku; switching to Sonnet moved 9 without it and 4 with it. The
extra input averaged 866 tokens, **5.9%** of the retry's cost. Input is 1/5 the price
of output, so context is nearly free relative to thinking.

**The artifacts, not the prior model's account of itself.** Adding rung 1's stated
diagnosis on top of the patch and the assertions did nothing: 13/15 against 12/15 over
three replicates, 1% fewer output tokens, and the whole difference was one replicate of
one unstable task. It does not help and it does not anchor — SWE-Router (arXiv
2607.00053) restarts its strong model from the task description to avoid an anchoring
effect that is not there. Pass the diff and the test output; skip the rationale.

**Don't pay a frontier model to write guidance.** An Opus diagnosis added zero over
raw test output in two independent tests, at ~$0.15/task. The failing test already
says what the orchestrator would say.

**Verify content, not envelope.** Strip fences, preambles, and trailing commentary
before checking; hard-fail only on semantic content and log envelope deviations as
soft. Asked plainly for JSON, Haiku 5.5 added a code fence or prose in 40 of 40 runs
(`oaustegard/experiments` → `haiku55-gaps`). A verifier keying on `raw.startswith('{')` escalates
all of those, whatever the fields say. One sentence in the prompt saying that a program parses
the reply gave raw JSON in 40 of 40.

**Check sentinel answers for premise rejection.** When the contract says to return a
sentinel such as `NOT_FOUND` for an unanswerable question, Haiku 5.5 sometimes answers
in prose that rejects the question's premise instead ("A canary never pages at any p99
latency"). In `haiku-delegation-bench-hard`, that one item produced all three of Haiku's
inventions and Sonnet's single one; no reply stated a fact the source lacked. A verifier
that tests `answer == "NOT_FOUND"` scores these as confident answers, and code that
branches on the sentinel takes the wrong branch. Say in the prompt that a false premise
also gets the sentinel, and have the verifier send any non-sentinel answer to an
unanswerable-looking question to a check rather than straight to escalation.

**Mechanical checks pass bad judgment.** Word count, prose form and internal arithmetic can all
be right in an analysis that rejects the wrong conclusion and still misses a confound. This is
why judgment rows route up rather than cascade.

## Context handoff — routing picks the tier; the prompt carries the context

Subagents inherit nothing: not the conversation, not loaded skills, not the existence
of artifacts already on disk. Every index, scan output, artifact path, or tool recipe
must be serialized into the prompt (or a file the prompt points at). Otherwise the
agent falls back to blind rediscovery and the tier premium is spent on crawling. **A
Sonnet with no handoff wastes more than a Haiku with a good procedure.**

Per spawn: (1) artifact paths + how to query them, (2) tool commands verbatim,
interpreter path included — subagents don't know your venv, (3) explicit
anti-patterns ("no `ls`/glob discovery"), (4) an output spec.

Evidence: 2026-07-16, four Sonnet Explore agents launched onto a 2,300-file repo
without the handoff opened with `ls` crawls despite a full tree-sitter symbol index
sitting on disk; relaunched with per-agent index slices, the verbatim command, and
anti-crawl rules, discovery cost dropped to ~zero.

To convert a judgment-shaped task into a cheap-tier-executable one (explicit
procedures, n-shot examples), use the sibling `down-skilling` skill. This skill
decides the routing; that one engineers the prompt.

**Shared-prefix caching cuts the fan-out multiplier** (unmeasured, conditional). When
N subagents share a byte-stable prefix — the *fixed* handoff, not the per-agent
slices — prefix caching can pull that portion toward a read-discount rate *where the
orchestration surface exposes it*. Keep per-agent content at the tail. Verify your
surface caches subagent prefixes before relying on it.

## Loop discipline

Never blind-loop. Re-applying a prompt to a model's own output gives it no new information, and
without an outside check nothing tells you whether a changed answer is better or worse.

1. **Loop only with an out-of-band evaluator** — ground truth, mechanical checker, or
   an up-tier judge scoring every iteration.
2. **Select, don't trust the last:** `final = argmax_r eval(answer_r)`.
3. **Stop on first regression.** If `eval(r) < eval(r-1)`, stop
   and keep the earlier answer.
4. **Loop for diversity, not depth.** Vary the angle per iteration; an
   identical prompt gives the model no reason to answer differently.
5. **"Improve this" with no headroom is the danger zone.** It pressures the model to
   change something; without a selector, that change ships.

## Judge rules

- Judge model ≠ worker model; judge at least one tier up. Same-model self-assessment
  is untested.
- Prefer mechanical checkers wherever a spec can be executed (counts, schemas, tests,
  regex): free, deterministic, zero judge tokens.
- Judges are for rubric quality, not arithmetic — don't ask a model to verify a sum a
  Python one-liner can check.

## Escalation triggers (route up despite the table)

- The prompt names a goal rather than a deliverable (audit-and-update, follow-through
  across repos, "find what's outdated and fix it"). Sonnet 5.5 tends to stop and ask
  where Opus 5.5 carries on (observed 2026-10-07).

- The verifier fails twice at the same tier. **Route up for capability, not for
  thoroughness** — `opus` @ `high` fell into the same stop-early trap as `sonnet` @ `low`
  on three of four tasks built to reward a second look. A verifier catches that; a bigger
  model does not.
- The task requires weighing trade-offs with no checkable ground truth.
- Output ships verbatim to a human without review.
- The subagent must plan its own multi-step tool strategy over many turns.
- The task spans multiple sources that may disagree and must be reconciled.

**Not a trigger: a tail of failures the harness made.** In a long test-fixing swarm,
tests parked after failed attempts look like a capability gap. On 2026-10-12 (haiku-cc,
54 clusters over three runs) cold Sonnet 5.5 solved 2 clusters cold Haiku 5.5 did not,
at about 7x the cost per solve, and Haiku's own retry ladder (notes, feature budget,
effort step) fixed both later; the tail the swarm abandoned was harness-made and Haiku
solved it cold once un-parked. Fix the harness and retry before escalating the tier.
Procedure and measurements: `swarming-to-green` ("Which model").

## Observing the fan-out — you can't govern what you can't watch

Stop-on-regression and "verifier failed twice" assume you can see a subagent's work
*while it runs*. By default you can't: the session stream previews only the primary
thread, and a subagent's output lands only after its whole turn buffers.

Attach one stream per thread. Read the session stream for the coordinator; on every
`session.thread_created` (carrying `session_thread_id` and `agent_name`), attach a
watcher to `GET /v1/sessions/{id}/threads/{thread_id}/stream` with `event_deltas`.

- **Preview is a scratch buffer; the buffered event is the record.** Deltas are
  best-effort and shed under load, so concatenated deltas are a *prefix* of the final
  text. Reconcile by a single replace when the buffered `agent.message` arrives; the
  SDK's `accumulate_managed_agents_event` folds start/delta/record into one snapshot.
  One accumulator per connection. (The same trap appears offline: per-message usage
  records in transcripts include streaming partials — take the **max** per message
  id, or you undercount tokens ~2×.)
- **No replay.** A stream opened after a request started gets no deltas for it, and
  reconnects never replay — attach on `thread_created` or miss the first response.
- **Coordination events live on the primary thread** — `session.thread_created`,
  `agent.thread_message_sent`, `agent.thread_message_received`. Child tool calls
  cross-posted to the primary carry `session_thread_id`; skip them.
- **Terminate cleanly.** Watchers exit on `session.thread_status_idle`; the main loop
  on `session.status_idle` — print the stop reason when it isn't `end_turn`, and
  break on terminated-status events.

Operational, not calibrated. Source: Anthropic Managed Agents notebook
`CMA_watch_subagents_live` (beta `managed-agents-2026-04-01`); contract in
[events and streaming](https://platform.claude.com/docs/en/managed-agents/events-and-streaming#event-deltas).

## Measure before trusting this

Most figures above come from four batteries: a 14-task hidden-test coding suite (2026-08-17,
~190 subagent runs, Sonnet 5 and Opus 5), a 60-task spec-to-code suite (2026-11-29,
`oaustegard/experiments` → `code-lanes`), a 14-repo seeded-bug agentic battery (2026-09-03, ~120 subagent
runs, `oaustegard/experiments` → `temporal-routing-headroom`) that measured the cascade
rungs, the escalation signal, and the tier gap against each other, rerun on 2026-10-07
with Haiku 5.5 at both rungs and priced per spawn from the subagent transcripts
(`harness/subagent_cost.py` there), and 295 SWE-bench Verified django and sympy tasks
graded Docker-free (2026-10-09, ~530 subagent runs, `oaustegard/experiments` →
`swe-ladder`). Re-measure when:

- **A model or price revision lands.** Token counts per task and the cost tables above can
  both change. Haiku 5.5 is measured here on the seeded-bug battery, SWE-bench Verified and
  the spec-to-code suite, and externally on six stated-rule delegation categories
  (`haiku-delegation-bench-hard`). That study found Haiku 5.5 thinking about twice as many
  tokens per call as Sonnet 5.5 (540 against 261) on short structured answers while
  still finishing faster. Sonnet 5.5's effort levels are measured above on the seeded-bug
  battery only. The concision figures and the 14-task suite's costs are Sonnet 5 and Opus 5
  data and have not been re-run on a later generation.
- **The task family is off all four batteries.** Seeded-bug
  repair in a small module does not separate the tiers: three probe shapes
  aimed at thoroughness, at ambiguity the tests underdetermine, and at a repo with no test
  suite at all, and `sonnet` @ `low` solved all six cells against `opus` @ `high`. Real
  repair separates the tiers modestly: on SWE-bench Verified, Sonnet 5.5 alone is
  estimated at 92.5% against Haiku 5.5's 86.8%, with all of the gap on the tasks Haiku
  misses (Sonnet solved 50/50 sampled Haiku successes).
- **Output length differs materially** from what was measured. The whole cost model
  keys on token volume; a 10× longer artifact re-opens the tier question.
- **You need pass-rate differences of 1–2 tasks.** Run-to-run variance swamps them:
  two runs of the same model on the same 14 tasks produced disjoint failure sets and
  a 23% token gap. Token deltas are trustworthy; small pass-rate deltas are not.
