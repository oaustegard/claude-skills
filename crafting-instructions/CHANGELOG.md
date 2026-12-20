# crafting-instructions - Changelog

All notable changes to the `crafting-instructions` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.5.1] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [0.5.1] - 2026-12-20

### Changed

- Description cut to its trigger phrases (617 to 388 characters).

## [0.5.0] - 2026-09-09

### Other

- prompt-audit: dated prompting patterns across the skill catalogue (#791)

## [0.4.0] - 2026-08-25

### Added

- add mapping-features skill for behavioral web app documentation (#432)
- add line numbers, markdown ToC, and other files listing
- add code maps and CLAUDE.md integration guidance
- Delete VERSION files, complete migration to frontmatter
- Migrate all 27 skills from VERSION files to frontmatter

### Fixed

- repair broken frontmatter, mark obsolete skills, close registry gaps (#746)
- switch description trigger pattern from "Use for:" to "Use when"
- limit markdown ToC to h1/h2 headings only

### Other

- Applicability boundaries, real failure signals, findable descriptions (#774)
- Remove _MAP.md files, direct agents to tree-sitting for code navigation (#545)