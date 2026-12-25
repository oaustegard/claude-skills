# Changelog

## 0.2.2 — 2026-11-16

Two bugs found by a model-based property test (`oaustegard/experiments` `bm25-proptest/`):

- The session cache served a stale index after the corpus changed: the key hashed the path and filters only, so an edited file returned its old text, a deleted file was still returned and a new file was never seen. The key now also hashes each discovered file's path and content. Files are read once and handed to `build`.
- A corpus with no indexable terms (empty directory, or only one-character tokens) crashed with `ValueError: max() iterable argument is empty` from `bm25s.BM25.index`. It now returns zero-score hits up to `min(k, N)`, matching how a normal corpus pads to k, and is not cached.

Regressions in `tests/test_regressions.py`.

## 0.1.2 — 2026-05-18

Added a session-local disk cache at `/home/claude/.bm25-cache/<key>/`. Across `bash_tool` invocations the in-memory retriever evaporates at process exit, so repeat queries against the same corpus would otherwise rebuild from scratch. The cache key hashes the resolved corpus path plus the include/exclude globs plus max-file-bytes, so any input change invalidates naturally. Verified on Django (1,962 files): 1.5s rebuild → 40ms load. `--no-cache` bypasses both load and save for the rare "I mutated the corpus mid-session" case.

The cache lives in `/home/claude/`, which is ephemeral, so it expires at the session boundary — same lifetime as the corpus state itself, no cross-session staleness problem.

## 0.1.1 — 2026-05-18

Setup uses `uv pip install --system --break-system-packages bm25s` instead of plain pip. Matches the convention across sibling skills (tree-sitting, container-layer, etc.); sub-second install on a warm uv cache. Updated SKILL.md, README, and the script's missing-dependency error message accordingly. No behavior change.

## 0.1.0 — 2026-05-18

Initial release. Stateless BM25 search wrapper around xhluca/bm25s.

- CLI `bm25.py` with corpus types: local dir, `uploads`, `project`, `github.com/owner/repo[@ref]`
- Filters: `--include`, `--exclude` (glob), `--max-file-bytes`
- Output: human-readable with snippet context (`--snippet-lines`), or `--json`
- `--interactive` REPL for ad-hoc querying within one session
- Default text-extension allowlist; standard noise dirs (`.git`, `node_modules`, `__pycache__`, etc.) always skipped
- No persistence — every invocation rebuilds. See README for rationale.

Empirical basis: [Fly 2026-05-18 — Where AST Helps BM25 (and Where It Doesn't)](https://muninn.austegard.com/perch/fly-2026-05-18-where-ast-helps-bm25-and-where-it-doesnt.html). Token-stream filtering was tested on a Django sample and gave near-identical rankings to plain text indexing, so it isn't worth the complexity in v0.1.

## [0.2.6] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.2.5] - 2026-12-25

### Fixed

- script bugs

## [0.2.4] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [0.2.4] - 2026-12-20

### Changed

- Description cut to its trigger phrases (729 to 595 characters).

## [0.2.3] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.2.2] - 2026-11-16

### Fixed

- invalidate cache on corpus edits; survive empty vocabulary (0.2.2)

## [0.2.1] - 2026-09-09

### Other

- prompt-audit: dated prompting patterns across the skill catalogue (#791)

## [0.2.0] - 2026-08-25

### Other

- top skills: separate by omission, and correct the guidance that said otherwise (#777)
- Deprecate mapping-codebases; adopt ruff 0.16.0 baseline (#747)

## [0.1.2] - 2026-05-20

### Other

- bm25 v0.1.2: session-local disk cache at /home/claude/.bm25-cache/ (#660)

## [0.1.1] - 2026-05-20

### Other

- bm25 v0.1.1: use uv pip for install (#658)

## [0.1.0] - 2026-05-20

### Other

- Add bm25 skill: stateless BM25 search over any corpus