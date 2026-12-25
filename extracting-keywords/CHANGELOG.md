# extracting-keywords - Changelog

All notable changes to the `extracting-keywords` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.2.4] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.2.3] - 2026-12-25

### Fixed

- script bugs

## [0.2.2] - 2026-12-15

### Added

- add line numbers, markdown ToC, and other files listing
- Delete VERSION files, complete migration to frontmatter
- Migrate all 27 skills from VERSION files to frontmatter

### Fixed

- make plugin-installed skills find their own and each other's files
- repair broken frontmatter, mark obsolete skills, close registry gaps (#746)
- limit markdown ToC to h1/h2 headings only

### Other

- Remove _MAP.md files, direct agents to tree-sitting for code navigation (#545)