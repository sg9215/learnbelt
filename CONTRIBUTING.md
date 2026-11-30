# Contributing

Thanks for wanting to improve LearnBelt. Before you open a PR, read
the ground rules - they exist so the engine stays trustworthy.

## Ground rules

1. **One file, zero dependencies.** `learnbelt.py` stays a single file
   using only the Python standard library (3.10+). A new feature that
   needs a package almost certainly does not belong in the engine.
2. **Finding severities are frozen.** A code that is an error today is
   an error tomorrow. If behavior must change, add a new code; never
   silently re-severity an existing one.
3. **Every bug fix ships with a regression test.** Pin the exact
   failure you fixed in `tests/test_regressions.py` (see the R1/R2
   pattern).
4. **Validator and runtime must agree.** If it is a validation error,
   it is a finding code; if it is a finding code, `load_deck` enforces
   it too. Never fork the two.
5. **Determinism over cleverness.** Half-up rounding, exact decimals,
   ISO dates, no wall-clock tricks. A schedule must be reproducible.

## Development

```console
$ git clone https://github.com/sg9215/learnbelt.git
$ cd learnbelt
$ python3 learnbelt.py selfcheck          # 22 known-answer checks
$ python3 -m unittest discover -s tests -v  # 170 tests
```

CI runs both on Python 3.10, 3.11, 3.12 and 3.13. Both must pass
before review.

## What makes a good contribution

- A new finding code for a real integrity gap, with tests and docs in
  `references/finding-codes.md`.
- Scheduler improvements that stay explainable and deterministic.
- Test coverage for a failure mode not yet exercised.
- Documentation fixes that match actual behavior (verify by running
  the command first).

## What will not be accepted

- Network calls, subprocesses, or dynamic evaluation in the engine.
- Config files, plugins, or feature creep beyond the deck lifecycle.
- Severity changes to existing finding codes.
- Changes that make `lint` and runtime validation disagree.

## Reporting bugs and security issues

Bugs: open an issue with the exact command, the deck file (sanitized),
and the real output. Security: see [SECURITY.md](SECURITY.md) - report
privately, not in a public issue.

## License

By contributing you agree your contribution is licensed under the
[MIT license](LICENSE).
