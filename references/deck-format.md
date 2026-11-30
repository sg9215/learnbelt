# Deck format and limits

A deck is one UTF-8 JSON file. LearnBelt validates every deck on load
against this exact shape and refuses error-severity deviations, so a
hand-edited deck can never crash a command: every deviation the engine
would choke on (missing or null dates, unbounded intervals, wrong
types) is an error finding.

## Top-level object

| Key            | Type   | Meaning                                            |
|----------------|--------|----------------------------------------------------|
| `schema`       | string | always `learnbelt.deck/1` (LB09 on anything else)  |
| `name`         | string | human-readable deck name, 1-200 chars             |
| `description`  | string | optional, at most 200 chars                        |
| `created`      | string | ISO date the deck was created                      |
| `updated`      | string | ISO date of the last mutation                      |
| `total_reviews`| int    | lifetime count of recorded reviews, >= 0          |
| `cards`        | array  | the cards, at most 5000 (LB07)                     |

Unknown keys are rejected (LB13) - typos must never pass silently.

## Card object

| Key          | Type          | Meaning                                          |
|--------------|---------------|--------------------------------------------------|
| `id`         | string        | `c` + 4 or more digits, unique (LB01, LB08)      |
| `front`      | string        | the question, 1-2000 chars, non-empty (LB02)     |
| `back`       | string        | the answer, 1-2000 chars, non-empty (LB02)      |
| `source`     | object or null| provenance record (below) or LB03 warning       |
| `tags`       | array[string] | 0-10 tags, each <= 40 chars, `[a-z0-9][a-z0-9+/._-]*` |
| `created`    | string        | required, ISO date, never null (LB06)            |
| `scheduling` | object        | SM-2 state (below)                               |

## Source object (provenance)

| Type   | Required key | Meaning                                    |
|--------|--------------|--------------------------------------------|
| `file` | `path`       | path/label of the file the fact came from  |
| `url`  | `url`        | http(s) URL the fact came from             |
| `note` | `note`       | free-text origin note ("agent-authored...")|

Any type may add an optional `quote` (a short passage from the source).
Sources are **records, not handles**: the engine stores them, validates
their shape, and never opens, fetches, or dereferences them. A
`file` path is a label for a human, not a file access.

## Scheduling object

| Key             | Type          | Meaning                                       |
|-----------------|---------------|-----------------------------------------------|
| `repetitions`   | int >= 0      | consecutive passing reviews                   |
| `interval_days` | int 0-36500   | current interval (0 only for never-reviewed)   |
| `easiness`      | number        | SM-2 easiness factor, clamped to [1.3, 10.0]  |
| `due`           | ISO date      | required, never null; next review date (>= last_review, LB05) |
| `last_grade`    | int 0-5/null  | grade of the most recent review (null on a never-reviewed card) |
| `last_review`   | ISO date/null | date of the most recent review                  |

Cross-field invariants (LB12): a never-reviewed card has
`repetitions = 0`, `interval_days = 0` and `last_grade = null`; a
reviewed card has `interval_days >= 1`; `repetitions = 0` with a
passing `last_grade` is impossible. A lapse (grade < 3) legitimately
produces `repetitions = 0, interval_days = 1, last_grade < 3`.

## Card states (derived, not stored)

| State     | Condition                                  |
|-----------|--------------------------------------------|
| `new`     | never reviewed (`last_review` is null)     |
| `learning`| reviewed, `interval_days <= 6`             |
| `young`   | `6 < interval_days < 21`                   |
| `mature`  | `interval_days >= 21`                      |

A never-reviewed card is due from its creation date onward.

## Hard limits

| Limit                 | Value  |
|-----------------------|--------|
| deck file size        | 4 MiB (checked on load, on bulk input, and again on write) |
| cards per deck        | 5,000 (an add that would exceed it is rejected) |
| front/back/quote/note | 2,000 chars each |
| deck name/description | 200 chars |
| tags per card         | 10     |
| easiness              | [1.3, 10.0] |
| interval_days         | <= 36,500 (100 years) |
| `--on` planning dates | up to 8900-01-01 |

## Character policy

Card text may contain any letters, marks, numbers, punctuation,
symbols, spaces, CJK, emoji - plus `\n` and `\t` inside `back`/`front`.
It must not contain: other control characters (Cc), format characters
(zero-width joiners, BOM, soft hyphen - Cf), line/paragraph separators
(Zl/Zp), surrogates (Cs) or private-use code points (Co). `add` rejects
them; `lint` flags them as LB14 in existing decks. These categories are
the classic carriers of hidden-injection tricks, and have no honest use
in flashcard content.

## Bulk add format

`add --from-json -` reads a JSON array from stdin (capped at the same
4 MiB limit as decks). Each item may have `front` and `back`
(required), plus `id`, `tags`, `source`, `created` (ISO date, not in
the future - for migrating existing decks). Unknown keys are rejected.
The whole batch is validated before anything is written: one bad card
means zero cards written, and an add that would push the deck past the
card or byte limits is refused before any write.

## Exit codes

| Code | Meaning                                              |
|------|------------------------------------------------------|
| 0    | success (for `lint`: no error-severity findings)     |
| 1    | validation error or lint errors - the message says what |
| 2    | operational error (missing file, bad JSON, unwritable path, input too large, internal bug) or CLI usage error |

Unexpected internal exceptions are caught and reported as clean
code-2 operational errors - the exit-code contract holds even when
the engine itself has a bug. `export` also refuses to write over the
deck file it is exporting.

## Writes are atomic

Every mutation is written to a temp file in the deck's directory and
renamed over the target (`os.replace`). A crash mid-write can never
leave a half-written deck, and a failed write leaves the previous deck
byte-identical.
