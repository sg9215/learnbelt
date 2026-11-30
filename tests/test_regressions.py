"""Regression tests for bugs found during development and adversarial
testing. Each test pins the exact failure that was observed.

R1  Impossible-but-regex-valid dates crashed the validator with an
    uncaught ValueError instead of producing an LB06 finding.
    (found by tests/test_deck_validation.py, 2026-11-30)
R2  `due --json` emitted structurally broken JSON (a missing closing
    brace) that crashed json.loads on the caller's side.
    (found by compile check, 2026-11-30)
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learnbelt import validate_deck

from util import DeckCase, make_card, make_deck, run_cli


class R1ImpossibleDateTests(DeckCase):
    """A date like 2026-13-45 passes the ISO regex but is not a real date."""

    def test_impossible_card_created_is_LB06_not_a_crash(self):
        card = make_card("c0001")
        card["created"] = "2026-13-45"
        deck = make_deck([card])
        findings = validate_deck(deck)
        codes = [code for code, _ in findings]
        self.assertIn("LB06", codes)

    def test_impossible_due_is_LB06_not_a_crash(self):
        card = make_card("c0001", due="2026-02-30")
        findings = validate_deck(make_deck([card]))
        self.assertIn("LB06", [code for code, _ in findings])

    def test_impossible_deck_created_is_LB06_not_a_crash(self):
        deck = make_deck()
        deck["created"] = "2026-13-45"
        findings = validate_deck(deck)
        self.assertIn("LB06", [code for code, _ in findings])

    def test_lint_cli_survives_impossible_dates(self):
        card = make_card("c0001")
        card["created"] = "2026-13-45"
        self.write_deck(make_deck([card]))
        code, out, err = run_cli("lint", self.deck_path, "--json")
        self.assertEqual(code, 1)
        data = json.loads(out)  # must still emit valid JSON
        self.assertIn("LB06", [f["code"] for f in data["findings"]])

    def test_cross_field_checks_skip_impossible_dates_safely(self):
        card = make_card("c0001", created="2026-13-45",
                         repetitions=2, interval_days=6, last_grade=4,
                         last_review="2026-99-99", due="2026-01-01")
        # no exception: findings (whatever they are) must come back as a list
        findings = validate_deck(make_deck([card]))
        self.assertIsInstance(findings, list)


class R2DueJsonStructureTests(DeckCase):
    """`due --json` output must always be a single parseable JSON object."""

    def test_due_json_parses_with_all_keys(self):
        self.init_deck()
        self.add_bulk([{"front": "q1", "back": "a1"},
                       {"front": "q2", "back": "a2"}])
        code, out, _ = run_cli("due", self.deck_path, "--json")
        self.assertEqual(code, 0)
        data = json.loads(out)  # R2: this call raised before the fix
        self.assertEqual(set(data), {"on", "deck", "count", "cards"})
        self.assertEqual(data["count"], 2)
        self.assertEqual(len(data["cards"]), 2)
        self.assertEqual(set(data["cards"][0]),
                         {"id", "front", "back", "tags", "state",
                          "due", "interval_days"})

    def test_due_json_empty_deck_still_parses(self):
        self.init_deck()
        code, out, _ = run_cli("due", self.deck_path, "--json")
        data = json.loads(out)
        self.assertEqual(data["count"], 0)
        self.assertEqual(data["cards"], [])


if __name__ == "__main__":
    unittest.main()
