# Changelog

## 1.0.0 - 2026-11-30

Initial release.

### Added

- SM-2 scheduling engine (easiness factor with 1.3 floor, interval
  ladder 1 -> 6 -> interval x EF, half-up rounding), faithful to the
  published algorithm with deterministic, explainable behavior.
- Deck format `learnbelt.deck/1`: validated JSON decks with hard limits
  (4 MiB, 5,000 cards, 2,000 chars per field) and strict schema
  enforcement on every load.
- Source-traced cards: `file`, `url` and `note` provenance records with
  optional quotes; untraced cards are lint warnings, never silent.
- Commands: `init`, `add` (single or bulk all-or-nothing `--from-json`),
  `due`, `review`, `stats`, `export` (Anki TSV with escaping, or
  normalized JSON), `lint`, `selfcheck`.
- `--created` for migrating existing decks in with their real history
  (future dates refused).
- Deck maintenance: 15 lint finding codes (LB00-LB14) with fixed
  severities, driven by the exact validator that gates every load.
- Atomic writes (`os.replace` via same-directory temp file), all-or-
  nothing bulk adds, backdate and rewind rejection, init overwrite
  refusal, export-over-deck refusal.
- Security posture: zero dependencies, no network, no dynamic
  execution; instruction-like card text flagged (LB04); invisible
  characters rejected (LB14); Anki export escapes HTML, tabs,
  newlines and leading `#` directive smuggling; bulk input and writes
  size-capped; interval and date arithmetic overflow-proof; unexpected
  internal errors surface as clean code-2 errors.
- 194 unit tests, 22-check selftest, regression tests for every bug
  found during development and the pre-release adversarial audit,
  CI on Python 3.10-3.13.
