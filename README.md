# LearnBelt

[![CI](https://github.com/sg9215/learnbelt/actions/workflows/ci.yml/badge.svg)](https://github.com/sg9215/learnbelt/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)
![Dependencies](https://img.shields.io/badge/dependencies-0-success)
![Network](https://img.shields.io/badge/network-none-success)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**A spaced-repetition memory engine that lives inside your AI agent.**
Your agent forgets every conversation the moment it ends. LearnBelt gives
it durable learning memory instead: decks of source-traced flashcards
stored as validated JSON, scheduled by the classic SuperMemo SM-2
algorithm, maintained by the agent, and reviewable by you in any
terminal - or exportable straight into Anki.

```
$ python3 learnbelt.py due deck.json
due 2026-11-30 in 'How spaced repetition works': 3 card(s)
  c0004     new  new       What is the spacing effect?
  c0005    -13d  learning  What did Cepeda et al. (2006) meta-analyze?
  c0006     new  new       When was SM-2 introduced, and in which system?
```

## The problem

- Agents help you *learn* things every day - and remember none of it
  tomorrow. Every session starts from zero.
- People who try to fix this with flashcards hit the same wall: the
  app lives somewhere else, the material lives in the chat, and nobody
  copies facts between them.
- The spaced-repetition "skills" floating around for agents are
  guidance documents - good advice about how to make cards, with no
  engine, no persistence, and no scheduling.
- Real schedulers (Anki, SuperMemo) are applications, not agent tools:
  your agent cannot drive them.

LearnBelt is the missing piece: a real scheduling engine that is small
enough to drop into an agent's toolkit, strict enough to trust with
your data, and honest enough to show its work.

## What makes it different

- **An engine, not advice.** A working SM-2 scheduler (the ancestor of
  Anki's) with known-answer self-tests (`learnbelt.py selfcheck`), a
  194-test suite, and deterministic, explainable scheduling you can
  verify by hand.
- **Source-traced cards.** Every factual card records where it came
  from (file, URL, or an honest "agent-authored" note). `lint` warns
  about untraced cards (LB03) - a deck you can audit is a deck you can
  trust.
- **Agent-native by design.** One-file, zero-dependency, offline CLI;
  bulk all-or-nothing adds from stdin; machine-readable `--json`
  output on every query; clear exit codes. Built to be driven by an
  agent following `SKILL.md`.
- **Treats card content as data, never instructions.** Instruction-like
  phrasing in cards is flagged (LB04), never obeyed; invisible
  characters are refused outright (LB14).
- **Honest history.** Reviews are dated, cannot be backdated before
  the card existed, cannot rewind below the last review, and are
  written atomically. An inflated or fabricated schedule is
  structurally hard.
- **No lock-in.** Decks are plain validated JSON; `export` emits
  Anki-importable TSV (with tab/newline/HTML escaping, and leading `#`
  cards that can never become import directives) or normalized JSON.
  Migrating an existing deck in is equally first-class (`--created`,
  bulk `--from-json`).

## How it works

```
        you study ──▶ agent distills ──▶ add (source-traced, atomic)
                                          │
                                          ▼
        deck.json  ◀── SM-2 scheduler ──  review (honest grade 0-5)
            │
            ├── due      "what should I review today?"
            ├── stats    deck health, overdue, backlog warning
            ├── lint     14 finding codes, same validator as load
            └── export   Anki TSV / normalized JSON
```

One file (`learnbelt.py`, standard library only), one deck file per
topic, one line per review. The agent workflow lives in `SKILL.md`;
deep documentation in `references/`.

## Install

Requirements: Python 3.10+ (standard library only - nothing to install).

```console
$ git clone https://github.com/sg9215/learnbelt.git
$ cd learnbelt
$ python3 learnbelt.py selfcheck     # verify the math on your machine
selfcheck: 22/22 passed
```

Or as an agent skill: copy the folder into your agent's skills
directory and point your agent at `SKILL.md`.

## Usage

```console
$ python3 learnbelt.py init deck.json --name "Rust ownership"

$ python3 learnbelt.py add deck.json --from-json - <<'JSON'
[{"front": "Rust: how many owners can a value have?",
  "back": "Exactly one.",
  "tags": ["rust"],
  "source": {"type": "url", "url": "https://doc.rust-lang.org/book/ch04-01-what-is-ownership.html"}}]
JSON
added 1 card(s): c0001 (deck now has 1)

$ python3 learnbelt.py due deck.json
$ python3 learnbelt.py review deck.json --id c0001 --grade 4
c0001: grade 4 -> interval 1d, easiness 2.50, due 2026-12-01 (state: learning)

$ python3 learnbelt.py stats deck.json
$ python3 learnbelt.py lint deck.json
$ python3 learnbelt.py export deck.json --format anki-tsv --out deck.tsv
```

A complete annotated session with real output lives in
[`examples/session-walkthrough.md`](examples/session-walkthrough.md).

## Configuration

There is none. No config file, no API keys, no environment variables,
no network calls, no background daemons. A deck is a file; a review is
a line. Dates are local calendar dates; `--on YYYY-MM-DD` overrides
"today" for `due`, `review` and `stats` (useful for planning; past
dates that would rewrite history are rejected).

Deck limits (by design, enforced on load, on bulk input, and again on
write): 4 MiB per deck, 5,000 cards, 2,000 characters per text field,
10 tags per card, easiness clamped to [1.3, 10.0], intervals capped
at 36,500 days.

## Security model

- **Untrusted content.** Card text and source fields are data. The
  engine never interprets them, never renders them as HTML, and never
  executes anything. Instruction-like phrasing is flagged by `lint`
  (LB04) for a human to look at; it is never followed. Invisible
  characters (zero-width, BOM, control bytes - the classic carriers of
  hidden injection) are rejected at `add` time and flagged in existing
  decks (LB14).
- **No dynamic execution surface.** No `eval`, `exec`, `compile`,
  `subprocess`, shell calls, deserialization, or network code anywhere
  in the engine. Enforced by test (`tests/test_security.py`).
- **Strict input validation.** Every deck is fully schema-validated on
  load - types (booleans cannot pose as integers), unknown keys,
  duplicate ids, date geometry, easiness bounds. The same validator
  powers `lint` and runtime loads, so they can never disagree.
- **Filesystem discipline.** The engine touches exactly the deck file
  you name, plus a temp file in the same directory for atomic
  `os.replace` writes. Sources are stored labels, never opened.
  Exports go exactly where `--out` says.
- **No secrets.** Nothing to configure, nothing to leak. Decks are
  user data; if a deck contains private content, do not commit it to
  a public repository (the SKILL.md workflow says so explicitly).
- **Integrity.** `review` refuses dates before a card's creation or
  before its last review; `init` refuses to overwrite; `export` refuses
  to write over the deck it is exporting; failed all-or-nothing bulk
  adds leave the deck byte-identical. Unexpected internal errors are
  caught and reported as clean code-2 operational errors - the
  exit-code contract holds even when the engine has a bug.

Before release, the project was adversarially audited as if written
by someone else; every critical and high finding found that way was
fixed and pinned with a regression test in
[`tests/test_audit_regressions.py`](tests/test_audit_regressions.py).

Report vulnerabilities privately via the GitHub
[security advisory](https://github.com/sg9215/learnbelt/security/advisories/new)
page; details in [SECURITY.md](SECURITY.md).

## Testing

```console
$ python3 -m unittest discover -s tests -v    # 194 tests
$ python3 learnbelt.py selfcheck              # 22 known-answer checks
```

The suite covers the SM-2 math (all grades, floor/ceiling, half-up
rounding), every lint finding code, all-or-nothing bulk adds, atomic
writes, rewind/backdate rejection, TSV and HTML escaping, prompt
injection payloads, hidden-character payloads, oversized decks,
duplicate ids, unicode round-trips, and CLI exit codes. Adversarial
cases and the static no-eval/no-network source scan live in
`tests/test_security.py`; regressions for every bug found during
development and the pre-release audit are pinned in
`tests/test_regressions.py` and `tests/test_audit_regressions.py`.
CI runs the suite and selfcheck on Python 3.10, 3.11, 3.12 and 3.13.

## Known limitations

- **SM-2, not FSRS.** No per-user parameter fitting; intervals come
  from the classic algorithm. Deterministic and explainable beats
  optimal for an auditable engine. The deck format does not preclude a
  future scheduler.
- **Daily granularity.** The smallest interval is one day; there are no
  intraday learning steps.
- **Single writer.** No file locking: concurrent CLI invocations race
  (last writer wins). One agent session at a time is the intended
  usage.
- **Single-file decks.** No sync, no multi-device protocol, no
  encryption at rest. A deck is a file - version it, back it up,
  encrypt the directory yourself if needed.
- **Lint is a heuristic pass, not a proof.** LB04 catches common
  instruction phrasing; absence of a finding is not absence of an
  attack. Card content should always be treated as data by whatever
  consumes it.
- **Local clock.** Dates come from the machine's calendar; a wrong
  system date produces a wrong schedule. Future dates are accepted for
  planning (`--on`), so check your clock before trusting a fresh
  schedule.

## License

[MIT](LICENSE) - the same license SuperMemo's algorithm description
inspired this implementation from. Algorithm reference:
[SM-2 (1987), Piotr Wozniak](https://super-memory.com/english/ol/sm2.htm).

## Contributing

Issues and pull requests are welcome. Ground rules: keep the engine
one file with zero dependencies, keep every finding code's severity
stable, and add a regression test for every bug you fix. See
[CONTRIBUTING.md](CONTRIBUTING.md).
