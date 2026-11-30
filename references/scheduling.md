# The scheduler: SM-2, states, and time semantics

## Why SM-2

SM-2 (SuperMemo 2, 1987, Piotr Wozniak - https://super-memory.com/english/ol/sm2.htm)
is the algorithm that made spaced repetition practical software and is
the direct ancestor of Anki's scheduler. It is deliberately chosen
here because it is:

- **Deterministic** - identical inputs always produce identical
  schedules; the whole engine is regression-tested against known
  answers.
- **Explainable** - a user can compute their next interval by hand.
- **Zero-dependency** - a few lines of arithmetic, no training data,
  no model weights, no network.

Modern schedulers (FSRS) can outperform SM-2 with per-user training
data, but they need that data and heavier machinery. For an engine
that must be auditable and run anywhere with just Python, SM-2 is the
right trade-off. Swapping algorithms later is possible without
touching the deck format (scheduling state is namespaced per card).

## The algorithm

Per card, the engine stores an easiness factor `EF` (start 2.5, floor
1.3), an interval `I` in days, and a repetition counter `n`.

**Grade scale (rubric for the user's self-assessment):**

| Grade | Meaning                                            |
|-------|----------------------------------------------------|
| 5     | perfect recall, no hesitation                      |
| 4     | correct after a hesitation                         |
| 3     | correct with serious difficulty                    |
| 2     | wrong, but the answer felt easy to remember         |
| 1     | wrong, the answer felt familiar                    |
| 0     | complete blackout                                  |

**After a review graded `q`:**

```
EF' = EF + (0.1 - (5-q) * (0.08 + (5-q) * 0.02))     # clamped to [1.3, 10.0], stored at 4 decimals

if q >= 3:            # pass
    n == 0:  I' = 1
    n == 1:  I' = 6
    n >= 2:  I' = round_half_up(I * EF)     # EF as it was BEFORE this review's update
    n' = n + 1
else:                 # lapse
    I' = 1
    n' = 0

I' = min(I', 36500)   # the 100-year interval cap
due = review_date + I' days
```

The interval uses the easiness **before** this review's update (the
canonical SM-2 pseudocode order: schedule with the current EF, then
update EF). Reference table for the easiness update at EF = 2.5: q5
+0.10, q4 +0.00, q3 -0.14, q2 -0.32, q1 -0.54, q0 -0.80.

**Rounding.** Intervals use half-up rounding (`floor(x + 0.5)`), not
Python's banker's rounding, so 6 x 2.5 is always 15 and behavior is
identical on every platform.

**Same-day reviews.** The engine allows a second review on the same date
and the last review wins. This is intentional (it also enables
what-if planning with `--on`), but in normal use one review per card
per day is the honest protocol.

## What a schedule looks like over time

A card graded 4, 4, 5 on three consecutive review days:

```
review 1 (grade 4): n=1, I=1, EF=2.50, due +1 day
review 2 (grade 4): n=2, I=6, EF=2.50, due +6 days
review 3 (grade 5): n=3, I=15 (6 x 2.5 - the PRE-update EF), EF=2.60, due +15 days
```

A failed card does not get a "worse" interval - it restarts the ladder
from 1 day with a lowered easiness, which slows its long-run growth.

## Time semantics

- All dates are **local calendar dates** (`YYYY-MM-DD`), stored as
  plain strings; no times, no timezones. When the user travels across
  time zones, "today" is whatever their machine says.
- `--on <date>` overrides "today" for `due`, `review`, and `stats`.
  Dates in the future are allowed (planning) up to **8900-01-01**,
  beyond the supported planning horizon; dates before a card's creation
  or before its last review are rejected - history cannot be
  rewritten to inflate a schedule. Intervals are capped at 36,500
  days so date arithmetic can never overflow.
- New cards are due the day they are created.
- Overdue cards are never hidden or forgiven: they stay due until
  reviewed. The stats command counts them and warns when the backlog
  is large (more than 20 overdue cards AND more than 10% of the deck),
  because backlogs are the number-one reason people abandon
  spaced repetition.

## What this scheduler does not do

- No per-user parameter fitting (SM-15, FSRS territory).
- No intraday learning steps (Anki's minutes-based steps); the smallest
  unit is one day.
- No fuzzing of due dates to spread load; the schedule is exactly
  reproducible, which is a feature for an auditable memory.
