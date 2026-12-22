# agent-routing - Changelog

All notable changes to the `agent-routing` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [2.13.3] - 2026-12-22

### Other

- Six skills: define terms and correct unclear passages after a newcomer read

## [2.13.2] - 2026-12-22

### Other

- Seven skills: use Sonnet 5.6; fix cache-read prices

## [2.13.1] - 2026-12-22

### Other

- Fix contradictions and unclear references in six skills after a newcomer read

## [2.13.0] - 2026-12-22

### Other

- Remove Haiku 4.5 from nine skills

## [2.12.1] - 2026-12-21

### Other

- agent-routing 2.12.1: list 5.6 prices, fix the coordinator comparison

## [2.12.1] - 2026-12-21

### Changed

- Price table lists the 5.6 models. The coordinator advice compares Opus 5.6 with Sonnet 5.6 and says it is unmeasured.

## [2.12.0] - 2026-12-21

### Other

- agent-routing 2.12.0: stop routing to Fable

## [2.12.0] - 2026-12-21

### Changed

- Fable is no longer a routing option. The step up for a coordinator is Opus 5.6.
- Prices note that Sonnet 5.6 and Opus 5.6 cost the same per token as 5.5.

## [2.11.1] - 2026-12-20

### Other

- Trim the eight longest skill descriptions to their trigger phrases (#808)

## [2.11.1] - 2026-12-20

### Changed

- Description cut to its trigger phrases (routing check on 30 prompts: 30/30, was 28/30 with the long text).

## [2.11.0] - 2026-12-10

### Other

- agent-routing 2.11.0: Fable 5.2 pricing, coordinator routing

## [2.10.0] - 2026-11-30

### Other

- dispatching-subagents 0.4.0, agent-routing 2.10.0: Haiku coding delegation from code-lanes

## [2.10.0] - 2026-11-30

### Changed

- Routing table: spec-to-code row now measured for Haiku 5.5 (oaustegard/experiments code-lanes Haiku round: haiku-solo at effort low 53/60 for $0.043, Sonnet 55; best-of-16 53).

## [2.9.1] - 2026-11-09

### Other

- evolving-with-swarms 0.1.1, agent-routing 2.9.1: proposer share is 30-39%

## [2.9.0] - 2026-11-09

### Other

- evolving-with-swarms 0.1.0; agent-routing 2.9.0; dispatching-subagents 0.3.0

## [2.8.0] - 2026-11-01

### Other

- agent-routing 2.8.0: Haiku 5.5 delegation evidence from drknowhow/experiments

## [2.8.0] - 2026-11-01

### Added

- External 5.5 evidence for the top routing rows: drknowhow/experiments `haiku-delegation-bench-hard` (2026-10-18, pre-registered, 60 items x 3 reps), Haiku 5.5 0.968 vs Sonnet 5.5 0.994 at about 1/16 the cost, across six stated-rule delegation categories.
- The judgment row now names rule-less triage as the one measured Haiku/Sonnet separator (private email, 84.7% vs 91.7%, McNemar p = 0.0005); the study's explanation is marked untested.
- Sentinel answers: Haiku 5.5 can reject a false premise in prose instead of returning `NOT_FOUND`. Prompt for it and route non-sentinel answers on unanswerable-looking items to a check.

## [2.7.2] - 2026-10-14

### Other

- swarming-to-green 0.7.0: rename from swarming-failing-tests

## [2.7.1] - 2026-10-12

### Other

- swarming-failing-tests: the haiku-cc swarm harness as a reusable skill

## [2.7.0] - 2026-10-12

### Other

- agent-routing, dispatching-subagents: the Agent tool can set effort via an agent type
- dispatching-subagents: README with a map of the neighbouring skills

## [2.7.0] - 2026-10-12

### Changed

- The Agent tool can set a subagent's effort after all: through an agent type whose frontmatter carries `effort:`. Effort table corrected with the measurement (tip from Craig Rungie).

## [2.6.0] - 2026-10-11

### Other

- dispatching-subagents 0.1.0: choose Agent, Workflow or headless claude -p

## [2.6.0] - 2026-10-11

### Added

- Effort channel table: `claude -p --effort` reaches a headless child (Sonnet 5.5: `low` 0 thinking tokens, `high` 112–197), with no workflow opt-in.

### Changed

- Mechanism choice (Agent tool vs Workflow vs headless children) moves to the new `dispatching-subagents` skill; the description drops "fanning out more than a handful of agents", which that skill now owns.

## [2.5.0] - 2026-10-09

### Other

- agent-routing 2.5.0: SWE-bench Verified retry-vs-escalation ladder

## [2.5.0] - 2026-10-09

### Changed

- Code edits with tests now route `haiku` → `haiku` informed retry → `sonnet` on a second failure. On 295 SWE-bench Verified tasks (`swe-ladder`), Haiku 5.5 resolved 256 at rung 1; on its 39 misses the informed Haiku retry resolved 30 for $1.43 and Sonnet 5.5 escalation 34 for $13.53, with Sonnet's set containing Haiku's. Sonnet moves to the third rung; that order is projected, not measured.
- The informed-versus-blind retry evidence now includes the SWE-bench controls: blind Haiku re-roll 8/39, Sonnet from the issue text 17/39. Neither blind arm solved a task its informed counterpart missed.
- Real repair is recorded as separating the tiers modestly (Sonnet est. 92.5% vs Haiku 86.8%), where seeded repair did not.

### Added

- Per-spawn cost on SWE-bench-sized tasks: $0.024–0.037 for Haiku 5.5, $0.23–0.35 for Sonnet 5.5.
- The caveat that the SWE-bench rung-2 feedback was the hidden test suite, so the informed-retry rows are a ceiling for a real verifier.

## [2.4.0] - 2026-10-07

### Other

- agent-routing 2.4.0: Haiku 5.5 ladder, per-spawn pricing

## [2.4.0] - 2026-10-07

### Changed

- Repriced for the 5.5 generation. Haiku 5.5 is $0.10/$0.50, 20× under Sonnet 5.5 on every token class, so the Haiku 4.5 cost arguments (the verbosity penalty, the failed `haiku → sonnet` precondition) no longer hold, and they are marked as 4.5 data.
- Checkable work now starts on Haiku at any output length. Code edits with tests route `haiku` → `haiku` informed retry, measured 14/14 for $0.12 on the seeded-bug battery, where the Sonnet 5.5 rung 2 rescued the same 3 tasks at 35× the per-spawn cost.
- The judgment row splits on whether the prompt names its deliverable. A goal-shaped prompt, where the work has to be found, is a new escalation trigger to Opus 5.5.

### Added

- Per-spawn pricing for Claude Code subagents. A fresh spawn writes a ~55K-token prefix to cache, which cost $0.17 on Sonnet 5.5 and $0.005–0.011 on Haiku 5.5, and outweighed the output on short tasks.
- Haiku 5.5 effort semantics: it accepts `low` to `max` with a default of `medium`. Whether the Workflow tool reaches it is unmeasured.

## [2.3.0] - 2026-09-29

### Other

- agent-routing 2.3.0: Sonnet 5.5 effort measured

## [2.3.0] - 2026-09-29

### Added

- Sonnet 5.5 effort measured on the seeded-bug battery, two replicates: `low` 10 and
  11 of 14, `medium` 11 and 12, `high` 12 and 12, against Sonnet 5 `low` at 9/14. `low`
  no longer switches thinking off. Sonnet 5.5 @ `high` matched Opus 5.5 @ `high` (24 of
  28 each) at 0.43x the cost per completed task. Opus 5.5 emitted a third of Opus 5's
  output on the same tasks.

## [2.2.0] - 2026-09-29

### Other

- agent-routing 2.2.0: effort channels, cache TTL, Sonnet 5.5 caveat

## [2.2.0] - 2026-09-29

From the 2026-09-28 Claude Code effort experiments
(muninn.austegard.com/blog/effort-levels-in-claude-code-subagents.html) and the Sonnet 5.5
release.

### Added

- Which channel sets whose effort: Workflow `agent({effort})` is the only way a parent sets
  a subagent's effort; Agent and SendMessage have none; a resumed subagent picks up the
  session's `/effort`.
- How to run rung 2 in Claude Code: a fresh Workflow agent one effort step up for
  subagents, a recommended `/effort` change for the main loop.
- The cache TTL, not the effort change, is what misses: subagents cache on the 5-minute
  tier, the parent on the 1-hour tier.

### Changed

- Caching paragraph: an effort change keeps the cache in Claude Code (five resumes across a
  level change all hit), and the API's per-message effort message now covers Opus 5.5 and
  Sonnet 5.5. Replaces "an effort change invalidates the messages cache on every model".
- Haiku's effort column reads n/a: the API rejects `effort` on Haiku 4.5 and Claude Code
  drops it.
- Every Sonnet figure is labelled as Sonnet 5 data pending a re-measure on Sonnet 5.5,
  whose effort levels were recalibrated.

## [2.1.0] - 2026-09-04

### Other

- agent-routing 2.1.0: measured cascade rungs, escalation signal, tier gap (#785)

## [2.1.0] - 2026-09-03

Measured against a 14-repo seeded-bug agentic battery (~120 subagent runs;
`oaustegard/experiments` -> `temporal-routing-headroom`). Nothing was retracted; the
cascade section gained the numbers it was missing.

### Added

- The escalation call belongs to whoever holds the verifier, never the worker. 58 of 58
  graded runs self-reported success; 44 had passed. Every failure claimed to be done.
- Rung 2 is the same model one effort step up; a tier jump is the exception. From an
  identical failed attempt, `sonnet` @ `medium` and `opus` @ `high` rescued the same 4 of
  5 tasks at 11,691 vs 32,504 output tokens (0.31x vs 0.76x always-`opus` composed).
- A cascade can beat the frontier solo arm on correctness: 13/14 vs 10/14.
- Caching in the cascade: caches are model-scoped with no escape hatch, so a tier jump
  discards rung 1's prefix; an `effort` change invalidates the messages cache on every
  model, and the per-message effort hatch is Opus 5 / Fable 5.1 / Mythos 5.1 only.
- Informed retry means the artifacts, not the prior model's narrative: adding rung 1's
  stated diagnosis moved 12/15 to 13/15 on one replicate of one unstable task.
- Concision does not reach small-output work: 2.9% on agentic repair vs 37% on generation.
- Route up for capability, not thoroughness: `opus` @ `high` fell into the same
  stop-early trap as `sonnet` @ `low` on three of four tasks.
- Seeded-bug repair in a small module is measured as not tier-separating across three
  probe shapes.

### Changed

- Cost-model caveat made explicit: every figure prices output tokens only.

## [2.0.0] - 2026-08-18

### Added

- Add/Update skill: agent-routing (#767)