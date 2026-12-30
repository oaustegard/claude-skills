# charting-vega-lite - Changelog

All notable changes to the `charting-vega-lite` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.1.3] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.1.2] - 2026-12-25

### Fixed

- valid JSON from data scripts, design_system starter spec builds

## [0.1.1] - 2026-12-15

### Added

- add mapping-features skill for behavioral web app documentation (#432)
- add line numbers, markdown ToC, and other files listing
- add code maps and CLAUDE.md integration guidance
- Delete VERSION files, complete migration to frontmatter
- Migrate all 27 skills from VERSION files to frontmatter

### Fixed

- make plugin-installed skills find their own and each other's files
- limit markdown ToC to h1/h2 headings only

### Other

- Deprecate mapping-codebases; adopt ruff 0.16.0 baseline (#747)
- Remove _MAP.md files, direct agents to tree-sitting for code navigation (#545)