# mapping-webapp - Changelog

All notable changes to the `mapping-webapp` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.5.5] - 2026-12-25

### Fixed

- remaining reproduced bugs in the G-O skills, and composing-html --out

## [0.5.4] - 2026-12-25

### Fixed

- muninn-boot, mapping-documents, mapping-webapp script bugs

## [0.5.3] - 2026-12-22

### Other

- Six skills: define terms and correct unclear passages after a newcomer read

## [0.5.2] - 2026-12-22

### Other

- Seven skills: use Sonnet 5.6; fix cache-read prices

## [0.5.1] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.5.0] - 2026-10-07

### Other

- Migrate hardcoded model defaults to the 5.5 generation

## [0.5.0] - 2026-10-07

### Changed

- Default model `claude-sonnet-4-6` -> `claude-sonnet-5-5` in `analyze.py`, `describe.py`,
  `verify.py`, `featuremap.py` and the `--model` docs. The scripts already join `text`
  blocks and send no sampling parameters, so no other change was needed.

## [0.4.1] - 2026-09-09

### Other

- prompt-audit: dated prompting patterns across the skill catalogue (#791)

## [0.3.0] - 2026-03-24

### Other

- Rename mapping-features to mapping-webapp for accuracy

## [0.2.0] - 2026-03-22

### Added

- routes flag, incremental descriptions, redirect gating, proxy API

## [0.1.0] - 2026-03-22

### Added

- add mapping-webapp skill for behavioral web app documentation (#432)
## 0.4.0 — 2026-07-26

- Structure now comes from tree-sitting at runtime instead of committed `_MAP.md`
  files (mapping-codebases is deprecated). New `scripts/codecontext.py` wraps the
  scan; `analyze.py`, `describe.py`, `discover.py`, and `featuremap.py` delegate to it.
- `featuremap.py` no longer aborts when `_MAP.md` is absent; it checks that
  tree-sitting is installed instead.
- Page discovery reads the scanned file list directly rather than regex-scraping
  HTML references out of a root `_MAP.md`.