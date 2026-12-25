# Changelog

## 0.1.1 (2026-06-19)

- Added `README.md` as the GitHub-facing front door (thin pointer to SKILL.md,
  not a duplicate of the routing table).
- Documented the `md → jira` heading-anchor gotcha (`h1. {anchor:slug}Title`)
  and the `-auto_identifiers` suppression. Both directions of jira markup
  (import and export) confirmed working on pandoc 3.1.3.

## 0.1.0 (2026-06-19)

Initial release. Dispatcher (`scripts/convert.py`) over the four conversion
engines present in the Claude.ai container: pandoc 3.1.3, LibreOffice 24.2
(headless), ImageMagick 6.9 (`convert`), ffmpeg 6.1.

Routing by (source-family → target-family), with the cross-engine cases that a
pandoc-only or single-engine approach gets wrong:
- Office → PDF routed to LibreOffice (layout fidelity), not pandoc.
- markup → Office/PDF routed to pandoc (cleaner from markup).
- legacy binary Office (.doc/.ppt/.xls) routed to LibreOffice (pandoc can't read).
- gif split by source family: png→gif = ImageMagick, mp4→gif = ffmpeg.

Verified live across all four engines: md↔docx roundtrip, md→html, docx→pdf
(LibreOffice rename path), png→jpg, wav→mp3, plus plan-only routing for
gif/legacy/video pairs.

Motivated by a request to wrap VERT (vert.sh) as a skill. VERT is a browser
WASM app over these same engines — no importable CLI/lib, and strictly weaker
than the container's native binaries for programmatic use. Built the native
equivalent instead.

Known fix during build: initial audio/video routing compared the *family*
string against extension sets (`df in AUDIO` where `df=="audio"`), so wav→mp3
returned NO ROUTE. Corrected to compare families to families and extensions to
extensions.

## [0.1.5] - 2026-12-25

### Fixed

- leftover script bugs and newcomer-unclear doc wording

## [0.1.4] - 2026-12-25

### Fixed

- script bugs

## [0.1.3] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)

## [0.1.3] - 2026-12-20

### Changed

- Description cut to its trigger phrases (536 to 450 characters).

## [0.1.2] - 2026-12-15

### Fixed

- make plugin-installed skills find their own and each other's files

## [0.1.1] - 2026-06-20

### Other

- converting-files: add README + bump to 0.1.1 (missing from #704 merge) (#706)