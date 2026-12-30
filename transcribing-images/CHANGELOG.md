# transcribing-images - Changelog

All notable changes to the `transcribing-images` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.4.2] - 2026-12-25

### Other

- Fix transcribing-images model and page-range errors (0.4.2)

## [0.4.1] - 2026-12-25

### Other

- Fix transcribing-images --json into a missing folder (0.4.1)

## [0.4.0] - 2026-12-22

### Other

- Remove Haiku 4.5 from nine skills

## [0.3.3] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [0.3.3] - 2026-12-20

### Changed

- Description cut to its trigger phrases (637 to 371 characters).

## [0.3.2] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.3.1] - 2026-11-20

### Other

- transcribing-images 0.3.1: describe the test set, clarify the gemini-3.5-flash name and when to escalate

## [0.3.0] - 2026-11-20

### Other

- transcribing-images 0.3.0: gemini-lite -> 3.5-flash-lite, gemini-flash -> 4-hydrogen (2.5 and 3.5 Flash retired)

## [0.2.1] - 2026-10-11

### Other

- orchestrating-agents renamed orchestrating-chat-agents; old name deprecated

## [0.2.0] - 2026-10-07

### Other

- Migrate hardcoded model defaults to the 5.5 generation

## [0.2.0] - 2026-10-07

### Changed

- Fallback model registry in `transcribe_pages.py` moved to `claude-haiku-5-5` (was
  `claude-haiku-4-5-20251001`) and `claude-opus-5-5` (was `claude-opus-4-7`), matching
  `browsing-bluesky/scripts/image_transcribe.py`. Adaptive thinking on these models
  counts against `--max-tokens` (default 4000); raise it if a page comes back empty.

## [0.1.2] - 2026-09-12

### Other

- Add ocring-pdfs skill; route file-deliverable OCR out of transcribing-images (#796)

## [0.1.2] - 2026-09-12

### Changed

- Route file-deliverable OCR to the new `ocring-pdfs` skill; the tesseract
  engine here stays for loose-text passes on pages already known to be plain
  scans.

## [0.1.1] - 2026-09-09

### Other

- prompt-audit: dated prompting patterns across the skill catalogue (#791)
- Deprecate mapping-codebases; adopt ruff 0.16.0 baseline (#747)

## [0.1.0] - 2026-06-19

### Added

- transcribing-images skill (visual reading of slides/pages) (#703)