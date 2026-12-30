# creating-video - Changelog

All notable changes to the `creating-video` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.2.4] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.2.3] - 2026-12-25

### Fixed

- script bugs

## [0.2.2] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)
- Deprecate mapping-codebases; adopt ruff 0.16.0 baseline (#747)

## [0.2.2] - 2026-12-20

### Changed

- Description cut to its trigger phrases (789 to 397 characters).

## [0.2.1] - 2026-07-22

### Fixed

- --keep-audio was a no-op — port audio crossfade from the stale branch (#742)

## [0.2.1] - 2026-07-21

### Fixed

- `assemble.py`: `--keep-audio` was a no-op — trimmed clips kept audio but the
  stitch stage mapped only video, so the flag silently produced a silent film.
  Adds the `acrossfade` chain, `afade` out, and explicit `[k:v]`/`[k:a]` stream
  specifiers; pads the held tail with `apad` so A/V stay equal length.

## [0.2.0] - 2026-07-21

### Other

- creating-video: default to Gemini Omni Flash (#739)

## [0.1.0] - 2026-07-18

### Other

- Add creating-video skill; extend parsing-video for editing review (#735)