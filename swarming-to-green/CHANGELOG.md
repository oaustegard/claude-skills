# swarming-to-green - Changelog

All notable changes to the `swarming-failing-tests` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.7.5] - 2026-12-25

### Other

- Fix swarming-to-green compare run and missing-file errors (0.7.5)

## [0.7.4] - 2026-12-25

### Other

- Fix 8 swarming-to-green bugs (0.7.4)

## [0.7.3] - 2026-12-20

### Other

- Trim the eight longest skill descriptions to their trigger phrases (#808)

## [0.7.3] - 2026-12-20

### Changed

- Description cut to its trigger phrases (routing check on 30 prompts: 30/30, was 28/30 with the long text).

## [0.7.2] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.7.1] - 2026-11-09

### Other

- evolving-with-swarms 0.1.0; agent-routing 2.9.0; dispatching-subagents 0.3.0

## [0.7.0] - 2026-10-14

### Other

- swarming-to-green 0.7.0: rename from swarming-failing-tests

## [0.6.0] - 2026-10-14

### Other

- swarming-failing-tests 0.6.0: near-hold for rebase tasks
- swarming-failing-tests: scaling-out points at the push-namespace manifest and its probe

## [0.5.1] - 2026-10-13

### Other

- swarming-failing-tests 0.5.1: decompilation effort-rung prices; catalogue final

## [0.5.1] - 2026-10-13

### Other

- swarming-failing-tests 0.5.1: the decompilation run's effort-rung prices in Which model; catalogue items 12-13 and final numbers

## [0.5.0] - 2026-10-13

### Other

- swarming-failing-tests 0.5.0: rotating post-merge sweep and dispatcher base check

## [0.4.1] - 2026-10-13

### Other

- swarming-failing-tests 0.4.1: LAUNCH lines name any effort level

## [0.4.1] - 2026-10-13

### Other

- swarming-failing-tests 0.4.1: LAUNCH log lines name any effort (xhigh, max), not only high

## [0.4.0] - 2026-10-13

### Other

- swarming-failing-tests 0.4.0: configurable effort ladder up to xhigh and max

## [0.4.0] - 2026-10-13

### Other

- swarming-failing-tests 0.4.0: configurable effort ladder (`worker.effort_ladder`, `worker.feature_effort`) reaching xhigh and max; rung counted per test over all time

## [0.3.1] - 2026-10-13

### Other

- swarming-failing-tests 0.3.1: --max-usd counts in-flight workers; decomp run catalogue

## [0.3.1] - 2026-10-13

### Other

- swarming-failing-tests 0.3.1: `--max-usd` counts in-flight workers (`run.projected_spend`); references/run-2026-10-13.md (decompilation run catalogue)

## [0.3.0] - 2026-10-13

### Other

- swarming-failing-tests 0.3.0: partial-credit gate mode

## [0.3.0] - 2026-10-13

### Other

- swarming-failing-tests 0.3.0: partial-credit gate mode (`gate.partial_credit`, `partial_min_gain`) for tests that can get closer without passing

## [0.2.1] - 2026-10-13

### Other

- swarming-failing-tests 0.2.1, dispatching-subagents 0.2.1: lenient result JSON

## [0.2.1] - 2026-10-13

### Other

- swarming-failing-tests 0.2.1: read worker result JSON with strict=False (a raw newline in notes discarded finished work)

## [0.2.0] - 2026-10-13

### Other

- swarming-failing-tests 0.2.0, dispatching-subagents 0.2.0: worker deny rules, one_stage_ok

## [0.2.0] - 2026-10-13

### Other

- swarming-failing-tests 0.2.0: `worker.deny` (claude --disallowedTools) and `tests.one_stage_ok`, from the swarm-decomp run

## [0.1.6] - 2026-10-13

### Other

- swarming-failing-tests 0.1.6: catalogue item 51 (a suite outside every partition is never re-measured)

## [0.1.5] - 2026-10-13

### Other

- swarming-failing-tests 0.1.5: 'stale' worker status; fan out the final measurement

## [0.1.4] - 2026-10-12

### Other

- swarming-failing-tests 0.1.4: full refresh when the queue drains with unrefreshed merges

## [0.1.3] - 2026-10-12

### Other

- swarming-failing-tests 0.1.3: federation state commit chains onto the fetched remote tip

## [0.1.2] - 2026-10-12

### Other

- swarming-failing-tests 0.1.2: tiered quick refresh (quick suites every 25 merges, bisect only over those merges)

## [0.1.1] - 2026-10-12

### Other

- swarming-failing-tests 0.1.1: reap deletes Claude Code's per-worker temp dir (a runaway worker's task output reached 4.3 GB)

## [0.1.0] - 2026-10-12

### Other

- swarming-failing-tests: the haiku-cc swarm harness as a reusable skill