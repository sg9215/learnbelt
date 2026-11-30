# Examples

Everything in this directory was produced by real runs of the engine on
**2026-11-30**. Nothing here is hand-written prose pretending to be output.

| File                   | What it is                                                    |
|------------------------|---------------------------------------------------------------|
| `demo.deck.json`       | A complete 6-card deck with a genuine two-week review history (15 reviews): lapses, the easiness floor, graduated intervals, new cards, an overdue card |
| `demo-anki-export.tsv` | The Anki import file produced from that deck by `export --format anki-tsv` |
| `session-walkthrough.md` | Annotated transcript of every command that produced the above, with the real output of each |

The demo deck is meta by design: it is a deck about spaced repetition
itself, so reading the transcript teaches you how the scheduler behaves
while showing you the exact commands.

To re-verify any claim in the walkthrough:

```console
$ python3 learnbelt.py lint examples/demo.deck.json
$ python3 learnbelt.py stats examples/demo.deck.json
```

Both run offline and read only the file you point them at.
