"""Due listing, review recording, and schedule integrity.

All dates are dynamic offsets from today so the suite stays valid on any
machine and date (cards created via the CLI get created = today).
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from util import DeckCase, day, run_cli


class DueTests(DeckCase):
    def setUp(self):
        super().setUp()
        self.init_deck()
        self.add_card(front="Alpha?", back="A", extra=["--id", "c0001"])
        self.add_card(front="Beta?", back="B", extra=["--id", "c0002"])

    def test_new_cards_are_due_the_day_they_were_created(self):
        code, out, _ = run_cli("due", self.deck_path, "--on", day(0))
        self.assertEqual(code, 0)
        self.assertIn("2 card(s)", out)
        self.assertIn("c0001", out)
        self.assertIn("c0002", out)

    def test_new_cards_not_due_before_creation(self):
        code, out, _ = run_cli("due", self.deck_path, "--on", day(-1))
        self.assertEqual(code, 0)
        self.assertIn("0 card(s)", out)

    def test_no_new_excludes_unreviewed_cards(self):
        code, out, _ = run_cli("due", self.deck_path, "--on", day(0), "--no-new")
        self.assertEqual(code, 0)
        self.assertIn("0 card(s)", out)

    def test_reviewed_card_appears_on_its_due_date(self):
        self.review("c0001", 5, on=day(0))       # due day+1
        code, out, _ = run_cli("due", self.deck_path, "--on", day(1), "--no-new")
        self.assertIn("c0001", out)
        code, out, _ = run_cli("due", self.deck_path, "--on", day(5), "--no-new")
        self.assertIn("c0001", out)  # overdue is still due
        code, out, _ = run_cli("due", self.deck_path, "--on", day(0), "--no-new")
        self.assertNotIn("c0001", out)

    def test_limit_caps_the_listing(self):
        code, out, _ = run_cli("due", self.deck_path, "--on", day(0), "--limit", "1")
        self.assertIn("1 card(s)", out)

    def test_negative_limit_is_rejected(self):
        code, out, err = run_cli("due", self.deck_path, "--on", day(0),
                                 "--limit", "-1")
        self.assertEqual(code, 1)

    def test_invalid_date_is_rejected(self):
        code, out, err = run_cli("due", self.deck_path, "--on", "tomorrow")
        self.assertEqual(code, 1)
        code, out, err = run_cli("due", self.deck_path, "--on", "2026-02-30")
        self.assertEqual(code, 1)

    def test_json_output_is_valid_and_complete(self):
        code, out, _ = run_cli("due", self.deck_path, "--on", day(0), "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["count"], 2)
        self.assertEqual(data["on"], day(0))
        self.assertEqual([c["id"] for c in data["cards"]], ["c0001", "c0002"])
        self.assertEqual(data["cards"][0]["state"], "new")

    def test_due_sorts_by_due_date_then_id(self):
        self.review("c0002", 3, on=day(0))            # due day+1
        self.review("c0001", 3, on=day(0))            # due day+1
        self.review("c0001", 3, on=day(1))            # due day+7
        code, out, _ = run_cli("due", self.deck_path, "--on", day(7), "--no-new")
        self.assertLess(out.index("c0002"), out.index("c0001"))

    def test_due_on_missing_deck_is_operational(self):
        code, out, err = run_cli("due", os.path.join(self.dir, "gone.json"))
        self.assertEqual(code, 2)


class ReviewTests(DeckCase):
    def setUp(self):
        super().setUp()
        self.init_deck()
        self.add_card(front="Q", back="A", extra=["--id", "c0001"])

    def test_review_updates_the_schedule(self):
        code, out, _ = self.review("c0001", 4, on=day(0))
        self.assertIn("interval 1d", out)
        self.assertIn("due", out)
        sched = self.card("c0001")["scheduling"]
        self.assertEqual(sched["repetitions"], 1)
        self.assertEqual(sched["last_grade"], 4)
        self.assertEqual(sched["last_review"], day(0))
        self.assertEqual(sched["due"], day(1))
        self.assertEqual(self.read_deck()["total_reviews"], 1)

    def test_review_unknown_id_is_rejected(self):
        code, out, err = self.review("c9999", 4, on=day(0), expect=1)
        self.assertIn("no card with id", err)

    def test_grade_bounds_enforced_by_cli(self):
        for bad in ("6", "-1"):
            code, out, err = run_cli("review", self.deck_path, "--id", "c0001",
                                     "--grade", bad, "--on", day(0))
            self.assertEqual(code, 1, f"grade {bad} should fail: {err}")

    def test_grade_must_be_an_integer(self):
        code, out, err = run_cli("review", self.deck_path, "--id", "c0001",
                                 "--grade", "four", "--on", day(0))
        self.assertEqual(code, 2)  # argparse rejects non-integers (usage error)

    def test_cannot_review_before_card_creation(self):
        code, out, err = self.review("c0001", 4, on=day(-1), expect=1)
        self.assertIn("creation date", err)

    def test_cannot_rewind_below_last_review(self):
        self.review("c0001", 4, on=day(0))
        self.review("c0001", 4, on=day(1))
        # day(0) is after creation but before the last review -> rewind
        code, out, err = self.review("c0001", 4, on=day(0), expect=1)
        self.assertIn("rewind", err)
        self.assertEqual(self.card("c0001")["scheduling"]["last_review"], day(1))

    def test_same_day_second_review_is_allowed_and_recorded(self):
        self.review("c0001", 4, on=day(0))
        self.review("c0001", 5, on=day(0))  # second exposure the same day
        sched = self.card("c0001")["scheduling"]
        self.assertEqual(sched["repetitions"], 2)
        self.assertEqual(sched["interval_days"], 6)
        self.assertEqual(sched["last_grade"], 5)
        self.assertEqual(self.read_deck()["total_reviews"], 2)

    def test_future_review_dates_are_allowed_for_planning(self):
        code, out, _ = self.review("c0001", 4, on=day(15))
        self.assertEqual(self.card("c0001")["scheduling"]["due"], day(16))

    def test_review_is_persisted_atomically(self):
        self.review("c0001", 5, on=day(0))
        data = self.read_deck()
        self.assertEqual(data["cards"][0]["scheduling"]["easiness"], 2.6)
        leftovers = [n for n in os.listdir(self.dir) if n.startswith(".learnbelt-")]
        self.assertEqual(leftovers, [])

    def test_review_missing_deck_is_operational(self):
        code, out, err = run_cli("review", os.path.join(self.dir, "gone.json"),
                                 "--id", "c0001", "--grade", "4")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
