# LearnBelt session walkthrough

Everything below is a real transcript. The demo deck
(`examples/demo.deck.json`) and the export
(`examples/demo-anki-export.tsv`) in this repository are the exact files
these commands produced, run on **2026-11-30**.

The deck used here is deliberately meta: it is a deck about spaced
repetition itself, so reading the transcript also teaches you how the
scheduler behaves.

## 1. Create a deck

```console
$ python3 learnbelt.py init demo.deck.json \
    --name "How spaced repetition works" \
    --description "LearnBelt demo deck: a deck that teaches the system that runs it"
created deck demo.deck.json (name: How spaced repetition works)
```

## 2. Seed cards (bulk, all-or-nothing, source-traced)

Cards are added in bulk from stdin. Every factual card carries a
`source`, so a human can always check where the answer came from. The
deck was seeded as if it had been started two weeks earlier, using
`--created 2026-11-16` (the same flag you would use when migrating an
old deck).

```console
$ python3 learnbelt.py add demo.deck.json --created 2026-11-16 --from-json - <<'JSON'
[
  {"id": "c0001",
   "front": "SM-2: what interval follows the first passing review of a new card?",
   "back": "1 day (the ladder is 1, 6, then interval x easiness)",
   "tags": ["sm-2", "algorithm"],
   "source": {"type": "url", "url": "https://super-memory.com/english/ol/sm2.htm"}},
  ...
  {"id": "c0006",
   "front": "When was SM-2 introduced, and in which system?",
   "back": "1987, in SuperMemo (Piotr Wozniak)",
   "tags": ["sm-2", "history"],
   "created": "2026-11-28",
   "source": {"type": "url", "url": "https://super-memory.com/english/ol/sm2.htm"}}
]
JSON
added 6 card(s): c0001, c0002, c0003, c0004, c0005, c0006 (deck now has 6)
```

(Full input in `demo.deck.json`; elided here for brevity.)

## 3. Two weeks of reviews, as they happened

A review is one line: which card, how well recalled (0-5), on which
date. Watch the scheduler react -

```console
$ python3 learnbelt.py review demo.deck.json --id c0001 --grade 4 --on 2026-11-16
c0001: grade 4 -> interval 1d, easiness 2.50, due 2026-11-17 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0002 --grade 3 --on 2026-11-16
c0002: grade 3 -> interval 1d, easiness 2.36, due 2026-11-17 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0003 --grade 1 --on 2026-11-16
c0003: grade 1 -> interval 1d, easiness 1.96, due 2026-11-17 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0005 --grade 5 --on 2026-11-16
c0005: grade 5 -> interval 1d, easiness 2.60, due 2026-11-17 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0001 --grade 4 --on 2026-11-17
c0001: grade 4 -> interval 6d, easiness 2.50, due 2026-11-23 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0002 --grade 4 --on 2026-11-17
c0002: grade 4 -> interval 6d, easiness 2.36, due 2026-11-23 (state: learning)
```

`c0003` is the interesting one: it was failed twice, hit the 1.3
easiness floor, and then climbed the ladder again -

```console
$ python3 learnbelt.py review demo.deck.json --id c0003 --grade 0 --on 2026-11-17
c0003: grade 0 -> interval 1d, easiness 1.30, due 2026-11-18 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0003 --grade 3 --on 2026-11-18
c0003: grade 3 -> interval 1d, easiness 1.30, due 2026-11-19 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0003 --grade 4 --on 2026-11-19
c0003: grade 4 -> interval 6d, easiness 1.30, due 2026-11-25 (state: learning)
```

A week later the passing cards graduate from the fixed ladder onto
easiness-scaled intervals (15 = 6 x 2.5 rounded half-up; 14 = 6 x 2.36;
8 = 6 x 1.30) -

```console
$ python3 learnbelt.py review demo.deck.json --id c0001 --grade 5 --on 2026-11-23
c0001: grade 5 -> interval 15d, easiness 2.60, due 2026-12-08 (state: young)
$ python3 learnbelt.py review demo.deck.json --id c0002 --grade 5 --on 2026-11-23
c0002: grade 5 -> interval 14d, easiness 2.46, due 2026-12-07 (state: young)
$ python3 learnbelt.py review demo.deck.json --id c0003 --grade 4 --on 2026-11-25
c0003: grade 4 -> interval 8d, easiness 1.30, due 2026-12-03 (state: young)
```

## 4. Session warm-up: what is due today?

This is the command an agent runs at the start of every session. Notice
`c0005` is 13 days overdue - the scheduler never hides overdue work, and
`c0004`/`c0006` are new cards (never reviewed, due the day they were
created):

```console
$ python3 learnbelt.py stats demo.deck.json
deck: How spaced repetition works (learnbelt.deck/1)
cards: 6  (new 2, learning 1, young 3, mature 0)
due on 2026-11-30: 3  (overdue: 1, due within 7 days: 5)
average easiness: 2.33   reviews completed: 12

$ python3 learnbelt.py due demo.deck.json
due 2026-11-30 in 'How spaced repetition works': 3 card(s)
  c0004     new  new       What is the spacing effect?
  c0005    -13d  learning  What did Cepeda et al. (2006) meta-analyze?
  c0006     new  new       When was SM-2 introduced, and in which system?
```

## 5. Today's reviews

The user answers, honestly grades their recall, and the engine moves
the cards:

```console
$ python3 learnbelt.py review demo.deck.json --id c0004 --grade 4
c0004: grade 4 -> interval 1d, easiness 2.50, due 2026-12-01 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0005 --grade 3
c0005: grade 3 -> interval 6d, easiness 2.46, due 2026-12-06 (state: learning)
$ python3 learnbelt.py review demo.deck.json --id c0006 --grade 5
c0006: grade 5 -> interval 1d, easiness 2.60, due 2026-12-01 (state: learning)
```

## 6. Health check after the session

```console
$ python3 learnbelt.py stats demo.deck.json
deck: How spaced repetition works (learnbelt.deck/1)
cards: 6  (new 0, learning 3, young 3, mature 0)
due on 2026-11-30: 0  (overdue: 0, due within 7 days: 5)
average easiness: 2.32   reviews completed: 15

$ python3 learnbelt.py lint demo.deck.json
[LB10] info  cards[3]: Anki export will transform tab/newline (escaped / <br>)
lint demo.deck.json: 0 error(s), 0 warning(s), 1 info
```

Exit code 0: the single finding is informational - card `c0004` has a
two-line answer, and the exporter will render the line break as `<br>`
in Anki. That is exactly what happens:

## 7. Export to Anki

```console
$ python3 learnbelt.py export demo.deck.json --format anki-tsv --out demo-anki-export.tsv
exported 6 card(s) to demo-anki-export.tsv (anki-tsv)
```

The resulting file (see `demo-anki-export.tsv`) imports directly into
Anki via *File > Import*:

```
#separator:tab
#html:true
#tags column:3
SM-2: what interval follows the first passing review of a new card?     1 day (the ladder is 1, 6, then interval x easiness)    sm-2 algorithm
...
What is the spacing effect?     Distributed (spaced) practice produces better long-term retention than the same time spent massed.<br>Cepeda et al. (2006) confirmed it across verbal recall tasks.     memory papers
...
```

## What this transcript demonstrates

- Source-traced cards: every card names where its answer came from.
- The SM-2 ladder in action: 1 -> 6 -> interval x easiness.
- Lapse handling: `c0003` fell to the 1.3 easiness floor and recovered.
- Overdue cards stay visible; overdue never silently disappears.
- All-or-nothing bulk adds, atomic writes, honest lint findings.
- A complete 15-review history with deterministic, reproducible dates.
