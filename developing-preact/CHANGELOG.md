# developing-preact - Changelog

All notable changes to the `developing-preact` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [1.5.0] - 2026-12-27

### Other

- developing-preact: check rendered pages for design faults

## [1.5.0] - 2026-12-27

### Added

- `scripts/design_check.cjs`: checks a rendered page for contrast, text size, heading and overflow faults with Impeccable's rule engine

## [1.4.4] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [1.4.3] - 2026-12-25

### Fixed

- script bugs

## [1.4.2] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [1.4.2] - 2026-12-20

### Changed

- Description cut to its trigger phrases (650 to 413 characters).

## [1.4.1] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

### Other

- developing-preact: native elements first, ui-sdk where native falls short
- developing-preact: clarify ui-sdk asset install in SKILL.md

## [1.3.2] - 2026-11-30

### Other

- developing-preact: ship ui-sdk build as one tarball

## [1.3.1] - 2026-11-19

- Release 1.3.1

## [1.3.0] - 2026-11-18

### Added

- vendor ui-sdk's accessible components for Preact 11

## [1.2.1] - 2026-09-09

### Added

- add mapping-features skill for behavioral web app documentation (#432)

### Fixed

- repair broken frontmatter, mark obsolete skills, close registry gaps (#746)

### Other

- prompt-audit: dated prompting patterns across the skill catalogue (#791)
- Remove _MAP.md files, direct agents to tree-sitting for code navigation (#545)
- Add SessionStart hook for automatic Muninn boot

## [1.2.0] - 2026-03-08

### Added

- replace esm.sh CDN with vendored deps + container testing
- add line numbers, markdown ToC, and other files listing
- add code maps and CLAUDE.md integration guidance
- Delete VERSION files, complete migration to frontmatter
- Migrate all 27 skills from VERSION files to frontmatter

### Fixed

- limit markdown ToC to h1/h2 headings only