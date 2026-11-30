"""Deck validation: every finding code, plus load/save round-trips."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learnbelt import (LearnBeltError, ValidationError, load_deck, save_deck,
                       validate_deck)

from util import DeckCase, day, make_card, make_deck, run_cli


class CleanDeckTests(DeckCase):
    def test_engine_produced_deck_validates_clean(self):
        self.init_deck()
        self.add_card(front="What is spaced repetition?",
                      back="Reviewing at expanding intervals.",
                      extra=["--tags", "learning, memory",
                             "--source-url", "https://example.com/x"])
        findings = self.findings()
        self.assertEqual(findings, [])

    def test_full_lifecycle_deck_validates_clean(self):
        self.init_deck(name="Lifecycle")
        self.add_bulk([
            {"front": "F1", "back": "B1",
             "source": {"type": "note", "note": "agent-authored with user"}},
            {"front": "F2", "back": "B2",
             "source": {"type": "url", "url": "https://example.com/a",
                        "quote": "quoted line"}},
        ])
        self.review("c0001", 5, on=day(0))
        self.review("c0002", 3, on=day(0))
        self.assertEqual(self.findings(), [])


class SchemaTests(DeckCase):
    def test_unknown_schema_version_is_LB09(self):
        deck = make_deck()
        deck["schema"] = "learnbelt.deck/2"
        self.write_deck(deck)
        codes = [f["code"] for f in self.findings()]
        self.assertIn("LB09", codes)

    def test_missing_deck_keys_are_LB13(self):
        deck = make_deck()
        del deck["created"]
        del deck["total_reviews"]
        self.write_deck(deck)
        codes = [f["code"] for f in self.findings()]
        self.assertIn("LB13", codes)

    def test_unknown_deck_key_is_LB13(self):
        deck = make_deck()
        deck["surprise"] = True
        self.write_deck(deck)
        codes = [f["code"] for f in self.findings()]
        self.assertIn("LB13", codes)

    def test_non_object_root_is_LB00(self):
        with open(self.deck_path, "w", encoding="utf-8") as handle:
            handle.write("[1, 2, 3]")
        codes = [f["code"] for f in self.findings()]
        self.assertIn("LB00", codes)

    def test_boolean_total_reviews_is_LB13(self):
        deck = make_deck()
        deck["total_reviews"] = True
        self.write_deck(deck)
        codes = [f["code"] for f in self.findings()]
        self.assertIn("LB13", codes)


class CardValidationTests(DeckCase):
    def card_with(self, **overrides):
        card = make_card("c0001", source={"type": "note", "note": "ok"})
        card.update(overrides)
        return make_deck([card])

    def test_duplicate_ids_are_LB01(self):
        deck = make_deck([make_card("c0001"), make_card("c0001")])
        self.write_deck(deck)
        codes = [f["code"] for f in self.findings()]
        self.assertIn("LB01", codes)

    def test_empty_front_is_LB02(self):
        self.write_deck(self.card_with(front="   "))
        self.assertIn("LB02", [f["code"] for f in self.findings()])

    def test_empty_back_is_LB02(self):
        self.write_deck(self.card_with(back=""))
        self.assertIn("LB02", [f["code"] for f in self.findings()])

    def test_malformed_id_is_LB08(self):
        self.write_deck(self.card_with(id="card-1"))
        self.assertIn("LB08", [f["code"] for f in self.findings()])

    def test_non_canonical_date_is_LB06(self):
        card = make_card("c0001")
        card["created"] = "2026-1-1"
        self.write_deck(make_deck([card]))
        self.assertIn("LB06", [f["code"] for f in self.findings()])

    def test_impossible_calendar_date_is_LB06(self):
        card = make_card("c0001")
        card["created"] = "2026-13-45"
        self.write_deck(make_deck([card]))
        self.assertIn("LB06", [f["code"] for f in self.findings()])

    def test_due_before_last_review_is_LB05(self):
        card = make_card("c0001", repetitions=2, interval_days=6,
                         last_grade=4, last_review="2026-11-30",
                         due="2026-11-29")
        self.write_deck(make_deck([card]))
        self.assertIn("LB05", [f["code"] for f in self.findings()])

    def test_new_card_with_nonzero_interval_is_LB12(self):
        card = make_card("c0001", interval_days=5)
        self.write_deck(make_deck([card]))
        self.assertIn("LB12", [f["code"] for f in self.findings()])

    def test_reviewed_card_with_zero_interval_is_LB12(self):
        card = make_card("c0001", repetitions=1, interval_days=0,
                         last_grade=4, last_review="2026-11-30",
                         due="2026-12-01")
        self.write_deck(make_deck([card]))
        self.assertIn("LB12", [f["code"] for f in self.findings()])

    def test_passing_grade_with_zero_repetitions_is_LB12(self):
        card = make_card("c0001", repetitions=0, interval_days=1,
                         last_grade=4, last_review="2026-11-30",
                         due="2026-12-01")
        self.write_deck(make_deck([card]))
        self.assertIn("LB12", [f["code"] for f in self.findings()])

    def test_easiness_out_of_range_is_LB11(self):
        card = make_card("c0001", easiness=0.1)
        self.write_deck(make_deck([card]))
        self.assertIn("LB11", [f["code"] for f in self.findings()])
        card = make_card("c0001", easiness=99.0)
        self.write_deck(make_deck([card]))
        self.assertIn("LB11", [f["code"] for f in self.findings()])

    def test_missing_source_is_LB03_warning_only(self):
        card = make_card("c0001", source=None)
        self.write_deck(make_deck([card]))
        findings = self.findings()
        codes = [f["code"] for f in findings]
        self.assertIn("LB03", codes)
        # a warning alone must not make lint fail
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)

    def test_bad_source_type_is_LB13(self):
        card = make_card("c0001", source={"type": "dream", "note": "x"})
        self.write_deck(make_deck([card]))
        self.assertIn("LB13", [f["code"] for f in self.findings()])

    def test_source_url_must_be_http_s(self):
        card = make_card("c0001", source={"type": "url", "url": "ftp://x"})
        self.write_deck(make_deck([card]))
        self.assertIn("LB13", [f["code"] for f in self.findings()])
        card = make_card("c0001", source={"type": "url",
                                         "url": "javascript:alert(1)"})
        self.write_deck(make_deck([card]))
        self.assertIn("LB13", [f["code"] for f in self.findings()])

    def test_source_file_type_needs_path(self):
        card = make_card("c0001", source={"type": "file", "url": "https://x"})
        self.write_deck(make_deck([card]))
        self.assertIn("LB13", [f["code"] for f in self.findings()])

    def test_malformed_tag_is_LB13(self):
        card = make_card("c0001", source=None, tags=["UPPER", "ok"])
        self.write_deck(make_deck([card]))
        self.assertIn("LB13", [f["code"] for f in self.findings()])

    def test_too_many_tags_is_LB13(self):
        card = make_card("c0001", source=None,
                         tags=[f"t{i}" for i in range(11)])
        self.write_deck(make_deck([card]))
        self.assertIn("LB13", [f["code"] for f in self.findings()])


class LoadBehaviorTests(DeckCase):
    def test_load_deck_rejects_error_findings(self):
        self.write_deck(make_deck([make_card("c0001", front="")]))
        with self.assertRaises(ValidationError):
            load_deck(self.deck_path)

    def test_load_deck_accepts_warning_only_decks(self):
        card = make_card("c0001", source=None)
        self.write_deck(make_deck([card]))
        deck = load_deck(self.deck_path)
        self.assertEqual(deck["cards"][0]["id"], "c0001")

    def test_load_missing_file_is_operational_error(self):
        with self.assertRaises(LearnBeltError):
            load_deck(os.path.join(self.dir, "nope.json"))

    def test_load_directory_is_operational_error(self):
        with self.assertRaises(LearnBeltError):
            load_deck(self.dir)

    def test_load_invalid_json_is_operational_error(self):
        with open(self.deck_path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        with self.assertRaises(LearnBeltError):
            load_deck(self.deck_path)

    def test_load_bom_json_is_clean_rejection(self):
        with open(self.deck_path, "wb") as handle:
            handle.write(b"\xef\xbb\xbf" + json.dumps(make_deck()).encode("utf-8"))
        with self.assertRaises(LearnBeltError):
            load_deck(self.deck_path)

    def test_save_and_load_round_trip_is_lossless(self):
        deck = make_deck([make_card("c0001", front="温度?",
                                    back="25度", tags=["chinese"])])
        save_deck(self.deck_path, deck)
        self.assertEqual(load_deck(self.deck_path), deck)

    def test_save_is_atomic_no_temp_files_left_behind(self):
        deck = make_deck()
        save_deck(self.deck_path, deck)
        leftovers = [n for n in os.listdir(self.dir) if n.startswith(".learnbelt-")]
        self.assertEqual(leftovers, [])

    def test_save_failure_leaves_original_file_intact(self):
        deck = make_deck()
        save_deck(self.deck_path, deck)
        ro_dir = os.path.join(self.dir, "ro")
        os.mkdir(ro_dir)
        os.chmod(ro_dir, 0o500)
        try:
            target = os.path.join(ro_dir, "deck.json")
            with self.assertRaises(LearnBeltError):
                save_deck(target, deck)
            self.assertFalse(os.path.exists(target))
            leftovers = [n for n in os.listdir(ro_dir) if n.startswith(".learnbelt-")]
            self.assertEqual(leftovers, [])
        finally:
            os.chmod(ro_dir, 0o700)


if __name__ == "__main__":
    unittest.main()
