# creating-kb - Changelog

All notable changes to the `creating-kb` skill are documented in this file. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [0.3.3] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.3.2] - 2026-12-25

### Fixed

- script bugs

## [0.3.1] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

### Other

- creating-kb: clarify the append section of SKILL.md

## [0.3.0] - 2026-12-12

### Changed

- lazy-heap top-k ranking instead of full candidate sort (#718)
- drop derivable df map; sort only query-bearing snippet sentences (#717)

### Other

- creating-kb v0.3.0: append files to an existing bundle
- Deprecate mapping-codebases; adopt ruff 0.16.0 baseline (#747)
- creating-kb: warn against polysemous --core terms in query-expansion protocol (#715)

## [0.2.0] - 2026-06-25

### Other

- creating-kb v0.2.0: query-focused passage extraction (#713)

## [0.1.0] - 2026-06-25

### Other

- Add creating-kb skill (portable embedding-free KB builder) (#712)