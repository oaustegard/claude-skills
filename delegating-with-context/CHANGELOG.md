# delegating-with-context - Changelog

## 0.3.1 — 2026-11-27
- Fix: a window over Jev's token limit (HTTP 400 `max_tokens_exceeded`, on both
  transports) was retried six times with backoff and then failed the whole
  delegation after ~90 s, so the subagent got no context. Windows are packed by a
  3.3 chars/token estimate that dense text such as hex or base64 beats. `_call` now
  raises `Blocked`, so the window is bisected like a WAF block. On the delegation
  that exposed it: 92.9 s and failure before, 2.2 s and a full 20k-token context
  after, through the gateway and direct. Other 4xx responses except 408 and 429
  now fail at once instead of after ~90 s, and `Retry-After` is capped at 30 s.
  Found labelling 301 delegations for `oaustegard/experiments` `ane-context-filter`.

## 0.3.0 — 2026-11-02
- Hierarchical selection is the default (`scripts/hierfilter.py`): Jev scores
  segments of the session from digests, keeps the top 40% (at least 3), then
  scores only their chunks at 8x view. Never worse than the flat filter on 52
  delegations from 16 sessions, better on 3, a median 31% fewer Jev tokens.
  `CONTEXT_FILTER_MODE=flat` (hook) or `--mode flat` (`preview.py`) keeps the
  old path. Evidence: `oaustegard/experiments` `subagent-context-filter`.

## 0.2.3 — 2026-11-02
- Fix: `jevfilter._global_state` looped forever on sessions of ~500+ chunks.
  `clip(x, 20)` returns 25 characters, so the exit test (every index entry
  <= 24 chars) never passed once the one-line session index outgrew its 5k-token
  share. The hook then hit its 120 s timeout and the subagent got no context.
  The loop now stops when a pass changes nothing, then thins the index and
  drops the oldest user messages until the global state fits. Found running the
  filter on 498-581-chunk sessions (`oaustegard/experiments`
  `subagent-context-filter`).

## 0.2.1 — 2026-10-02
- "When NOT to use": a relay of fresh subagents that must carry a running
  result needs a model-maintained state file with invariant checks, not
  passed chunks. Evidence line for verbatim extraction over model copying.
  Both from `oaustegard/experiments/clm-relay-needles`.

## 0.2.0 — 2026-09-23
- Covers `create_session`: the hook matches `mcp__*__create_session` and
  labels the appended block as reference data from the parent session and
  repeats the task after it (two probes stalled without that; the third
  answered). `updatedInput` on an MCP
  tool verified with a stub MCP server and on the real remote server.
- Ships as its own plugin (`hooks/hooks.json`, `${CLAUDE_PLUGIN_ROOT}` paths);
  `registry/generate.py` now builds a standalone plugin for any skill with hooks.

## 0.1.0 — 2026-09-23
- New skill. Write only the task when delegating; `scripts/context_hook.py`
  (PreToolUse on Agent) pages the parent transcript through Jev and appends the
  chunks the task needs. `scripts/preview.py` shows the selection before the
  prompt is written. Measured in `oaustegard/experiments/subagent-context-filter`.

## [0.3.4] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.3.3] - 2026-12-25

### Fixed

- script bugs

## [0.3.2] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.3.1] - 2026-11-27

### Other

- delegating-with-context 0.3.1: bisect windows over Jev's token limit
- delegating-with-context: correct the Jev saving to the per-task median (31%)

## [0.3.0] - 2026-11-02

### Other

- delegating-with-context 0.3.0: hierarchical selection by default

## [0.2.3] - 2026-11-02

### Other

- delegating-with-context 0.2.3: fix infinite loop on 500+ chunk sessions

## [0.2.2] - 2026-10-11

### Other

- orchestrating-agents renamed orchestrating-chat-agents; old name deprecated

## [0.2.1] - 2026-10-02

### Other

- delegating-with-context 0.2.1: running-result relays need gated state, not chunks

## [0.1.0] - 2026-09-23

### Other

- delegating-with-context 0.1.0: write only the task, a hook passes the context