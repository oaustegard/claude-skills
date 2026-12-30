# Changelog

## 0.2.0 — 2026-06-07

Pivot: from a claim-comment DSL to an agent-driven review.

The v0.1 model stapled a `<!-- claim: ... -->` comment beside prose and checked
the comment against the code. That left the prose — the half humans actually
read — unverified, and was out-engineered on both flanks (Gherkin binds
executable scenarios; Lean's Verso transcludes facts; TDD couples code to
tests). v0.2 fills the remaining slot — free-prose documentation — by having the
agent read the prose's meaning and compare it to the code and the tests
directly. No DSL, no shadow copy.

- Removed: `scripts/verify_claims.py` (the comment parser + signature/
  command-output resolvers), `assets/verify-claims.yml`, `assets/
  test_verify_claims.py`, `references/example-spec.md`. The CI/pytest forcing
  functions belonged to the DSL approach; the deterministic gate now lives where
  it should — the project's own test suite (TDD).
- Added: `scripts/gather_context.py` — deterministic input bundler (document +
  ast-parsed API surface + test inventory), no imports, no execution.
- Added verdict `UNSUPPORTED` — claim matches code but no test backs it (a
  missing test, surfaced as such).
- Reframed as a triggered review, not a merge gate; the division of labor with
  TDD is now explicit in SKILL.md.

## 0.1.0 — 2026-06-06

Initial skill (working title "verso"). Claim-comment DSL with `signature` and
`command-output` resolvers, `--watch`, import allowlist, and CI/pytest
integration templates. Superseded by 0.2.0.

## [0.2.3] - 2026-12-25

### Other

- Include defs under top-level if/try in verifying-claims (0.2.3)

## [0.2.2] - 2026-12-25

### Other

- Fix 5 verifying-claims bugs (0.2.2)

## [0.2.1] - 2026-12-20

### Other

- Trim 36 more skill descriptions to their trigger phrases (tranche 2)
- Deprecate mapping-codebases; adopt ruff 0.16.0 baseline (#747)

## [0.2.1] - 2026-12-20

### Changed

- Description cut to its trigger phrases (678 to 350 characters).

## [0.2.0] - 2026-06-13

### Fixed

- valid YAML frontmatter — colon-space in description broke parsing (#692)

### Other

- verifying-claims v0.2: pivot from claim-DSL to agent-driven doc/code/test review (#691)