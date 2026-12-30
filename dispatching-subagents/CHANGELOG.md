# dispatching-subagents - Changelog

All notable changes to the `dispatching-subagents` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.4.5] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.4.4] - 2026-12-25

### Fixed

- script bugs

## [0.4.3] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [0.4.3] - 2026-12-20

### Changed

- Description cut to its trigger phrases (727 to 377 characters).

## [0.4.2] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.4.1] - 2026-11-30

### Other

- dispatching-subagents 0.4.1: measured Haiku map-step recall (182/232 vs Jev 217)

## [0.4.1] - 2026-11-30

### Changed

- Map-step note now cites measured Haiku extraction recall (transcript-lanes Haiku round).

## [0.4.0] - 2026-11-30

### Other

- dispatching-subagents 0.4.0, agent-routing 2.10.0: Haiku coding delegation from code-lanes

## [0.4.0] - 2026-11-30

### Added

- "Fan out across tasks, not across samples of one task": code-lanes Haiku round (one Haiku attempt with test retry = best-of-16 at 1/15 the cost), first-passer selection loss, transcript-lanes chunk-map result.

## [0.3.0] - 2026-11-09

### Other

- evolving-with-swarms 0.1.0; agent-routing 2.9.0; dispatching-subagents 0.3.0

## [0.2.2] - 2026-10-14

### Other

- swarming-to-green 0.7.0: rename from swarming-failing-tests

## [0.2.1] - 2026-10-13

### Other

- swarming-failing-tests 0.2.1, dispatching-subagents 0.2.1: lenient result JSON

## [0.2.1] - 2026-10-13

### Other

- dispatching-subagents 0.2.1: accept raw control characters inside JSON strings in out files

## [0.2.0] - 2026-10-13

### Other

- swarming-failing-tests 0.2.0, dispatching-subagents 0.2.0: worker deny rules, one_stage_ok

## [0.2.0] - 2026-10-13

### Other

- dispatching-subagents 0.2.0: task `deny` / `--deny` rules passed as --disallowedTools

## [0.1.3] - 2026-10-12

### Other

- swarming-failing-tests: the haiku-cc swarm harness as a reusable skill

## [0.1.2] - 2026-10-12

### Other

- agent-routing, dispatching-subagents: the Agent tool can set effort via an agent type

## [0.1.1] - 2026-10-11

### Other

- orchestrating-agents renamed orchestrating-chat-agents; old name deprecated
- dispatching-subagents: README with a map of the neighbouring skills

## [0.1.0] - 2026-10-11

### Other

- dispatching-subagents 0.1.0: choose Agent, Workflow or headless claude -p