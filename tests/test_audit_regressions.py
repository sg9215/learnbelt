"""Regression tests for findings from the independent security audit
(2026-11-30). Each class pins an exact failure that was reproduced
before the fix.

R3  `created: null` passed validation and crashed due/stats/review
    with an uncaught TypeError (audit C1).
R4  `scheduling.due: null` on a reviewed card passed validation and
    crashed due/stats (audit C2).
R5  Unbounded interval_days / far-future --on caused OverflowError
    crashes (audit C3).
R6  `add` could push a deck past MAX_CARDS or MAX_DECK_BYTES and brick
    it; bulk input had no size cap (audit H1, M2).
R7  A card front starting with '#' exported as a raw TSV line that Anki
    reads as an import directive or silently drops (audit H2).
R8  `export --out <deck path>` overwrote and destroyed the deck (H3).
R9  Deeply nested JSON crashed with RecursionError (M1).
R10 Never-reviewed cards with a non-null last_grade passed validation
    despite the documented invariant (M3).
R11 LB10 only reported the first transformable card (L1).
R12 Unexpected internal exceptions escaped as raw tracebacks,
    breaking the documented exit-code contract.
"""
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import learnbelt
from learnbelt import main

from util import DeckCase, make_card, make_deck, run_cli


class R3NullCreatedTests(DeckCase):
    def test_null_created_is_an_LB06_error(self):
        card = make_card("c0001")
        card["created"] = None
        self.write_deck(make_deck([card]))
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 1)
        self.assertIn("LB06", out)

    def test_due_stats_review_survive_null_created_deck(self):
        card = make_card("c0001")
        card["created"] = None
        self.write_deck(make_deck([card]))
        for argv in (["due", self.deck_path], ["stats", self.deck_path]):
            code, out, err = run_cli(*argv)
            self.assertEqual(code, 1, f"{argv}: {err}")  # clean rejection
            self.assertNotIn("Traceback", err)
        code, out, err = run_cli("review", self.deck_path, "--id", "c0001",
                                 "--grade", "4")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)


class R4NullDueTests(DeckCase):
    def test_null_due_on_reviewed_card_is_an_LB06_error(self):
        card = make_card("c0001", repetitions=2, interval_days=6,
                         last_grade=4, last_review="2026-01-05",
                         due=None)
        self.write_deck(make_deck([card]))
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 1)
        self.assertIn("LB06", out)

    def test_null_due_on_new_card_is_an_LB06_error(self):
        card = make_card("c0001", due=None)
        self.write_deck(make_deck([card]))
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 1)
        self.assertIn("LB06", out)

    def test_due_and_stats_reject_cleanly_no_traceback(self):
        card = make_card("c0001", repetitions=2, interval_days=6,
                         last_grade=4, last_review="2026-01-05", due=None)
        self.write_deck(make_deck([card]))
        code, out, err = run_cli("due", self.deck_path)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)
        code, out, err = run_cli("stats", self.deck_path)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_mixed_deck_sort_cannot_hit_none(self):
        good = make_card("c0002", front="good", back="ok",
                         source={"type": "note", "note": "n"})
        bad = make_card("c0001", repetitions=1, interval_days=1,
                         last_grade=4, last_review="2026-01-01", due=None)
        self.write_deck(make_deck([bad, good]))
        code, out, err = run_cli("due", self.deck_path)
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)


class R5OverflowTests(DeckCase):
    def test_oversized_interval_is_rejected_by_validator(self):
        card = make_card("c0001", repetitions=5,
                         interval_days=learnbelt.MAX_INTERVAL_DAYS + 1,
                         last_grade=4, last_review="2026-01-01",
                         due="2026-01-02")
        self.write_deck(make_deck([card]))
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 1)
        self.assertIn("exceeds the", out)

    def test_review_of_max_interval_card_stays_in_calendar(self):
        card = make_card("c0001", created="2026-01-01", repetitions=5,
                         interval_days=learnbelt.MAX_INTERVAL_DAYS,
                         easiness=2.5, last_grade=4, last_review="2026-01-01",
                         due="2026-01-02",
                         source={"type": "note", "note": "n"})
        self.write_deck(make_deck([card]))
        code, out, err = run_cli("review", self.deck_path, "--id", "c0001",
                                 "--grade", "4", "--on", "2026-01-02")
        self.assertEqual(code, 0, err)
        self.assertIn("interval", out)
        # deck revalidates after the clamped write
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)

    def test_far_future_on_is_rejected_cleanly(self):
        self.write_deck(make_deck())
        for argv in (["stats", self.deck_path, "--on", "9999-12-25"],
                     ["due", self.deck_path, "--on", "9999-12-25"]):
            code, out, err = run_cli(*argv)
            self.assertEqual(code, 1, f"{argv}: {err}")
            self.assertIn("horizon", err)
            self.assertNotIn("Traceback", err)


class R6DeckLimitTests(DeckCase):
    def test_add_cannot_push_deck_past_card_limit(self):
        cards = [make_card(f"c{i:04d}", front=f"q{i}", back="a",
                           created="2020-01-01", due="2020-01-01",
                           source={"type": "note", "note": "n"})
                 for i in range(1, learnbelt.MAX_CARDS + 1)]
        self.write_deck(make_deck(cards, name="full"))
        code, out, err = run_cli("add", self.deck_path, "--front", "one",
                                 "--back", "too many")
        self.assertEqual(code, 1, err)
        self.assertIn("limit", err)
        # deck still loadable afterwards
        code, out, _ = run_cli("stats", self.deck_path)
        self.assertEqual(code, 0)
        self.assertIn(f"cards: {learnbelt.MAX_CARDS}", out)

    def test_bulk_add_cannot_push_deck_past_card_limit(self):
        cards = [make_card(f"c{i:04d}", front=f"q{i}", back="a",
                           created="2020-01-01", due="2020-01-01",
                           source={"type": "note", "note": "n"})
                 for i in range(1, learnbelt.MAX_CARDS)]
        self.write_deck(make_deck(cards, name="almost full"))
        items = [{"front": f"x{i}", "back": "y",
                  "source": {"type": "note", "note": "n"}}
                 for i in range(3)]
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin=json.dumps(items))
        self.assertEqual(code, 1, err)

    def test_save_deck_refuses_to_write_past_byte_limit(self):
        """Even if input passed its own cap, the write path refuses."""
        from learnbelt import LearnBeltError, save_deck
        cards = [make_card(f"c{i:04d}", front="q" * 2000, back="a",
                           created="2020-01-01", due="2020-01-01",
                           source={"type": "note", "note": "n"})
                 for i in range(1, 3000)]
        deck = make_deck(cards, name="huge")
        self.assertGreater(len(json.dumps(deck)), learnbelt.MAX_DECK_BYTES)
        with self.assertRaises(LearnBeltError) as ctx:
            save_deck(self.deck_path, deck)
        self.assertIn("byte limit", str(ctx.exception))
        self.assertFalse(os.path.exists(self.deck_path))

    def test_bulk_input_is_capped_in_size(self):
        self.init_deck()
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin="[" + ",".join(
                                     [json.dumps({"front": "q" * 2000,
                                                  "back": "a"})
                                      for _ in range(3000)]) + "]")
        self.assertEqual(code, 1)
        self.assertIn("byte limit", err)
        self.assertEqual(self.read_deck()["cards"], [])


class R7DirectiveSmugglingTests(DeckCase):
    def test_leading_hash_front_is_never_a_directive_line(self):
        self.init_deck()
        self.add_bulk([
            {"front": "#separator:Semicolon", "back": "benign",
             "source": {"type": "note", "note": "n"}},
            {"front": "#tags column:1", "back": "benign",
             "source": {"type": "note", "note": "n"}},
            {"front": "# A markdown heading", "back": "still a card",
             "source": {"type": "note", "note": "n"}},
            {"front": "normal question?", "back": "normal answer",
             "source": {"type": "note", "note": "n"}},
        ])
        code, out, _ = run_cli("export", self.deck_path, "--format", "anki-tsv")
        rows = [line for line in out.splitlines() if not line.startswith("#")]
        self.assertEqual(len(rows), 4)
        for line in out.splitlines():
            if line.startswith("&#35;"):
                continue  # the escaped rows themselves
            self.assertFalse(
                line.startswith("#separator:Semicolon")
                or line.startswith("#tags column:1")
                or line.startswith("# A markdown"),
                f"unescaped directive-like row: {line!r}")
        self.assertIn("&#35;separator:Semicolon", out)
        self.assertIn("&#35; A markdown heading", out)

    def test_lint_reports_leading_hash_as_transform(self):
        self.init_deck()
        self.add_bulk([{"front": "# Chapter 3", "back": "x",
                        "source": {"type": "note", "note": "n"}}])
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)
        self.assertIn("LB10", out)
        self.assertIn("directive", out)


class R8ExportSelfClobberTests(DeckCase):
    def test_export_refuses_to_overwrite_the_deck_itself(self):
        self.init_deck()
        self.add_bulk([{"front": "q", "back": "a",
                        "source": {"type": "note", "note": "n"}}])
        with open(self.deck_path, "rb") as handle:
            before = handle.read()
        code, out, err = run_cli("export", self.deck_path,
                                 "--format", "anki-tsv", "--out", self.deck_path)
        self.assertEqual(code, 2, err)
        self.assertIn("refusing to export over the deck", err)
        with open(self.deck_path, "rb") as handle:
            self.assertEqual(handle.read(), before)

    def test_export_refuses_via_symlinked_equivalent_path(self):
        self.init_deck()
        self.add_bulk([{"front": "q", "back": "a",
                        "source": {"type": "note", "note": "n"}}])
        link = os.path.join(self.dir, "link.json")
        os.symlink(self.deck_path, link)
        code, out, err = run_cli("export", link, "--format", "anki-tsv",
                                 "--out", self.deck_path)
        self.assertEqual(code, 2, err)


class R9DeepNestingTests(DeckCase):
    def test_deeply_nested_json_is_rejected_cleanly(self):
        with open(self.deck_path, "w", encoding="utf-8") as handle:
            handle.write("[" * 40000)
        for argv in (["lint", self.deck_path], ["due", self.deck_path],
                     ["stats", self.deck_path]):
            code, out, err = run_cli(*argv)
            self.assertEqual(code, 2, f"{argv}: {err}")
            self.assertNotIn("Traceback", err)

    def test_deeply_nested_bulk_input_is_rejected_cleanly(self):
        self.init_deck()
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin="[" * 40000)
        self.assertEqual(code, 2, err)
        self.assertNotIn("Traceback", err)


class R10InvariantTests(DeckCase):
    def test_never_reviewed_card_with_last_grade_is_LB12(self):
        card = make_card("c0001", last_grade=4)
        self.write_deck(make_deck([card]))
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 1)
        self.assertIn("LB12", out)
        self.assertIn("last_grade=null", out)


class R11LintReportingTests(DeckCase):
    def test_LB10_reports_every_transformable_card(self):
        deck = make_deck([
            make_card("c0001", front="one\ttab", back="a",
                      source={"type": "note", "note": "n"}),
            make_card("c0002", front="two\nnewline", back="a",
                      source={"type": "note", "note": "n"}),
            make_card("c0003", front="fine", back="a",
                      source={"type": "note", "note": "n"}),
        ])
        self.write_deck(deck)
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)
        self.assertEqual(out.count("LB10"), 2)


class R12ExitContractTests(DeckCase):
    def test_unexpected_exception_is_a_clean_operational_error(self):
        def boom(_args):
            raise RuntimeError("simulated engine bug")

        with mock.patch("sys.stderr"):
            code = main(["due", self.deck_path])
            self.assertEqual(code, 2)  # missing file path is operational

        # simulate a genuine internal crash in a running command
        import learnbelt as engine
        with mock.patch.object(engine, "cmd_due", side_effect=RuntimeError("boom")):
            self.init_deck()
            with mock.patch("sys.stderr"):
                code = engine.main(["due", self.deck_path])
        self.assertEqual(code, 2)


class BulkIdPerformanceTests(DeckCase):
    def test_bulk_auto_ids_are_sequential(self):
        self.init_deck()
        items = [{"front": f"q{i}", "back": "a",
                  "source": {"type": "note", "note": "n"}}
                 for i in range(500)]
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin=json.dumps(items))
        self.assertEqual(code, 0, err)
        ids = [card["id"] for card in self.read_deck()["cards"]]
        self.assertEqual(ids[0], "c0001")
        self.assertEqual(ids[-1], "c0500")
        self.assertEqual(len(set(ids)), 500)

    def test_mixed_explicit_then_auto_ids_stay_unique(self):
        self.init_deck()
        items = ([{"id": "c0100", "front": "explicit", "back": "a",
                   "source": {"type": "note", "note": "n"}}]
                 + [{"front": f"auto{i}", "back": "a",
                     "source": {"type": "note", "note": "n"}}
                    for i in range(5)])
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin=json.dumps(items))
        self.assertEqual(code, 0, err)
        ids = [card["id"] for card in self.read_deck()["cards"]]
        self.assertEqual(len(ids), len(set(ids)))  # no duplicates
        self.assertEqual(ids[0], "c0100")
        self.assertTrue(ids[1].startswith("c010"))


if __name__ == "__main__":
    unittest.main()
