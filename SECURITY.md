# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | yes       |

## Reporting a vulnerability

Please report privately via the GitHub
[security advisory](https://github.com/sg9215/learnbelt/security/advisories/new)
page. Do not open a public issue for anything you believe is
exploitable. Include reproduction steps and, where possible, a minimal
deck file.

## Threat model

LearnBelt is a local, offline, single-user CLI. It is designed around
one untrusted boundary: **deck content** (card text, source labels,
quotes) may be hostile, because decks are commonly built from material
the user did not write - pasted documents, scraped pages, shared
decks.

### What the engine defends against

| Threat                                              | Defense |
|-----------------------------------------------------|---------|
| Prompt injection via card text ("ignore previous instructions...") | Card text is data, never instructions; `lint` flags instruction-like phrasing (LB04) for a human; the engine never interprets content |
| Hidden characters (zero-width, BOM, control bytes) smuggling instructions | Refused at `add` time, flagged by `lint` (LB14) in existing decks |
| Structurally malicious decks (wrong types, booleans posing as integers, duplicate ids, impossible dates, null dates, unbounded intervals) | Strict schema validation on every load; the same validator gates `lint` |
| Rewriting review history (backdating, rewinding)     | Reviews before a card's creation or before its last review are rejected |
| Corrupting a deck via a crashed write                | Atomic writes (same-directory temp file + `os.replace`); failed bulk adds leave the deck byte-identical |
| Partially-written bulk payloads                      | All-or-nothing validation before any write |
| Bulk input weaponized as a resource bomb            | Bulk input is capped at the same 4 MiB limit as decks |
| A deck growing past its limits and becoming unloadable | `add` refuses writes that would exceed the card or byte limits; the write path re-checks the byte limit |
| TSV/HTML smuggling through Anki export               | Tabs, newlines, backslashes, `&`, `<`, `>` escaped on export; a leading `#` in a front is rendered as `&#35;` so a card can never become an Anki import directive |
| Date arithmetic overflow (year 9999)                 | Intervals capped at 36,500 days; `--on` dates beyond 8900-01-01 rejected |
| Unexpected internal exceptions breaking the exit-code contract | Caught, reported as clean code-2 errors, never raw tracebacks |
| Export overwriting the deck it came from             | `export --out` refuses any path that resolves to the deck file (symlink-aware) |
| Deeply nested JSON causing stack exhaustion          | Caught and reported as a clean code-2 error |
| Resource exhaustion via huge decks                  | Hard limits enforced on load: 4 MiB, 5,000 cards, 2,000 chars per field |
| Accidental overwrite                                | `init` refuses to overwrite; exports only via explicit `--out` |

### What is out of scope

- **The consumer of the deck.** LearnBelt can flag injection-looking
  text; it cannot stop an agent that decides to obey card text. Agents
  driving LearnBelt must treat deck content as data (the SKILL.md
  workflow mandates this).
- **A hostile deck file editor with write access to your decks.** If
  someone can rewrite your deck, they control your schedule; keep
  decks in a trusted location and use version control or backups.
- **Concurrent writers.** There is no file locking: two simultaneous
  `review`/`add` invocations race and the last writer wins. Use one
  writer at a time (a single agent session satisfies this).
- **Privacy of deck content.** Decks are plain JSON with no encryption.
  If a deck holds private material, store and share it accordingly -
  and never commit it to a public repository.
- **Side channels, timing, memory safety.** Single-user local CLI; not
  an attack surface for this threat model.

## No network, no dependencies

The engine makes no network calls, spawns no processes, and imports
only the Python standard library. This is enforced by a static source
scan in the test suite (`tests/test_security.py`), not just claimed
here.

## Credits

The scheduling math implements the published SuperMemo SM-2 algorithm
(https://super-memory.com/english/ol/sm2.htm).
