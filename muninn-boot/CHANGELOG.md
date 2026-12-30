# muninn-boot - Changelog

All notable changes to the `muninn-boot` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [2.0.2] - 2026-12-25

### Fixed

- muninn-boot, mapping-documents, mapping-webapp script bugs

## [2.0.1] - 2026-09-20

### Other

- muninn-boot 2.0.1: document multi-part MCP boot, sync-replacement guard; CLAUDE.md boot sequence to 2.0.0

## [2.0.0] - 2026-09-19

### Other

- muninn-boot 2.0.0 (mirror of muninn-utilities): clone-and-run; no Turso.env, no boot(), no skills sideload
- Revert erroneous duplicate: muninn-boot is canonical in muninn-utilities (moved in 7f800866), not here. Remove muninn-boot/scripts/boot.sh
- Revert erroneous duplicate: muninn-boot is canonical in muninn-utilities (moved in 7f800866), not here. Remove muninn-boot/SKILL.md
- Revert erroneous duplicate: muninn-boot is canonical in muninn-utilities (moved in 7f800866), not here. Remove muninn-boot/CHANGELOG.md
- muninn-boot: bump CLAUDE_SKILLS_SHA pin to b1a227a9 (includes muninn-boot 1.1.0)
- muninn-boot 1.1.0: warm-container sentinel fast path; repo home; exclude remembering stub from fetch (boot.sh)
- muninn-boot 1.1.0: warm-container sentinel fast path; repo home; exclude remembering stub from fetch (CHANGELOG.md)
- muninn-boot 1.1.0: warm-container sentinel fast path; repo home; exclude remembering stub from fetch (SKILL.md)