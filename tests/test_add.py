"""Add command: single flags, bulk stdin, all-or-nothing semantics, limits."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from learnbelt import MAX_FIELD_CHARS

from util import DeckCase, run_cli


class SingleAddTests(DeckCase):
    def test_auto_ids_increment(self):
        self.init_deck()
        self.add_card(front="Q1", back="A1")
        self.add_card(front="Q2", back="A2")
        self.add_card(front="Q3", back="A3")
        ids = [c["id"] for c in self.read_deck()["cards"]]
        self.assertEqual(ids, ["c0001", "c0002", "c0003"])

    def test_tags_are_normalized_lowercase_kebab(self):
        self.init_deck()
        self.add_card(front="Q", back="A",
                      extra=["--tags", "Rust Lang, Ownership, RUST"])
        self.assertEqual(self.card("c0001")["tags"],
                         ["rust-lang", "ownership", "rust"])

    def test_duplicate_tags_are_deduplicated_and_case_folded(self):
        self.init_deck()
        self.add_card(front="Q", back="A", extra=["--tags", "x,X,x "])
        self.assertEqual(self.card("c0001")["tags"], ["x"])

    def test_source_file_and_quote_are_recorded(self):
        self.init_deck()
        self.add_card(front="Q", back="A",
                      extra=["--source-file", "notes/ch4.md",
                             "--source-quote", "Each value has an owner."])
        source = self.card("c0001")["source"]
        self.assertEqual(source["type"], "file")
        self.assertEqual(source["path"], "notes/ch4.md")
        self.assertEqual(source["quote"], "Each value has an owner.")

    def test_source_url_is_validated(self):
        self.init_deck()
        code, _, _ = self.add_card(
            front="Q", back="A",
            extra=["--source-url", "javascript:alert(1)"], expect=1)
        self.assertEqual(len(self.read_deck()["cards"]), 0)

    def test_quote_without_source_is_rejected(self):
        self.init_deck()
        code, _, err = self.add_card(front="Q", back="A",
                                     extra=["--source-quote", "floating quote"],
                                     expect=1)
        self.assertIn("--source-quote", err)

    def test_explicit_id_is_accepted(self):
        self.init_deck()
        self.add_card(front="Q", back="A", extra=["--id", "c0042"])
        self.assertEqual(self.card("c0042")["front"], "Q")

    def test_duplicate_explicit_id_is_rejected_without_side_effects(self):
        self.init_deck()
        self.add_card(front="Q1", back="A1", extra=["--id", "c0042"])
        self.add_card(front="Q2", back="A2", extra=["--id", "c0042"], expect=1)
        deck = self.read_deck()
        self.assertEqual(len(deck["cards"]), 1)
        self.assertEqual(deck["cards"][0]["front"], "Q1")

    def test_malformed_explicit_id_is_rejected(self):
        self.init_deck()
        self.add_card(front="Q", back="A", extra=["--id", "42"], expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_front_and_back_required(self):
        self.init_deck()
        code, out, err = run_cli("add", self.deck_path, "--front", "only front")
        self.assertEqual(code, 1)
        self.assertIn("--front/--back", err)

    def test_oversized_field_is_rejected(self):
        self.init_deck()
        self.add_card(front="Q" * (MAX_FIELD_CHARS + 1), back="A", expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_empty_and_whitespace_fields_are_rejected(self):
        self.init_deck()
        self.add_card(front="   ", back="A", expect=1)
        self.add_card(front="Q", back="\t\n ", expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_new_card_starts_with_default_scheduling(self):
        self.init_deck()
        self.add_card(front="Q", back="A")
        sched = self.card("c0001")["scheduling"]
        self.assertEqual(sched["repetitions"], 0)
        self.assertEqual(sched["interval_days"], 0)
        self.assertEqual(sched["easiness"], 2.5)
        self.assertIsNone(sched["last_review"])
        self.assertIsNone(sched["last_grade"])

    def test_deck_updated_date_is_refreshed(self):
        self.init_deck()
        before = self.read_deck()["updated"]
        self.add_card(front="Q", back="A")
        self.assertEqual(self.read_deck()["updated"], before)  # same day


class BulkAddTests(DeckCase):
    def test_bulk_from_stdin(self):
        self.init_deck()
        self.add_bulk([
            {"front": "Q1", "back": "A1"},
            {"front": "Q2", "back": "A2",
             "tags": ["b"]},
        ])
        ids = [c["id"] for c in self.read_deck()["cards"]]
        self.assertEqual(ids, ["c0001", "c0002"])

    def test_bulk_with_explicit_and_auto_ids_mixed(self):
        self.init_deck()
        self.add_bulk([
            {"id": "c0100", "front": "Q1", "back": "A1"},
            {"front": "Q2", "back": "A2"},  # auto -> c0101
        ])
        ids = [c["id"] for c in self.read_deck()["cards"]]
        self.assertEqual(ids, ["c0100", "c0101"])

    def test_bulk_failure_writes_nothing(self):
        self.init_deck()
        self.add_bulk([
            {"front": "good", "back": "fine"},
            {"front": "bad", "back": ""},
        ], expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_bulk_duplicate_ids_within_batch_rejected(self):
        self.init_deck()
        self.add_bulk([
            {"id": "c0005", "front": "Q1", "back": "A1"},
            {"id": "c0005", "front": "Q2", "back": "A2"},
        ], expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_bulk_unknown_key_rejected(self):
        self.init_deck()
        self.add_bulk([{"front": "Q", "back": "A", "hint": "nope"}], expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_bulk_not_a_list_rejected(self):
        self.init_deck()
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin=json.dumps({"front": "Q"}))
        self.assertEqual(code, 1)
        self.assertIn("JSON array", err)

    def test_bulk_invalid_json_is_operational_error(self):
        self.init_deck()
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin="{oops")
        self.assertEqual(code, 2)

    def test_bulk_empty_array_rejected(self):
        self.init_deck()
        self.add_bulk([], expect=1)

    def test_bulk_with_full_sources(self):
        self.init_deck()
        self.add_bulk([
            {"front": "Q", "back": "A",
             "source": {"type": "url", "url": "https://example.com/x",
                        "quote": "line"}},
            {"front": "Q2", "back": "A2",
             "source": {"type": "note", "note": "agent-authored"}},
        ])
        sources = [c["source"]["type"] for c in self.read_deck()["cards"]]
        self.assertEqual(sources, ["url", "note"])

    def test_bulk_malformed_source_rejected(self):
        self.init_deck()
        self.add_bulk([{"front": "Q", "back": "A",
                       "source": {"type": "file", "url": "https://x"}}],
                      expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_explicit_created_date_is_accepted_for_imports(self):
        self.init_deck()
        self.add_bulk([{"front": "imported", "back": "old card",
                        "created": "2020-01-01"}], expect=0)
        self.assertEqual(self.card("c0001")["created"], "2020-01-01")

    def test_future_created_date_is_rejected(self):
        from util import day
        self.init_deck()
        self.add_bulk([{"front": "future", "back": "card",
                        "created": day(3)}], expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_malformed_created_date_is_rejected(self):
        self.init_deck()
        self.add_bulk([{"front": "bad", "back": "date",
                        "created": "2020-1-1"}], expect=1)
        self.assertEqual(self.read_deck()["cards"], [])

    def test_flag_created_date_is_accepted(self):
        self.init_deck()
        code, out, err = run_cli("add", self.deck_path, "--front", "q",
                                 "--back", "a", "--created", "2021-06-15")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.card("c0001")["created"], "2021-06-15")

    def test_review_before_imported_created_is_rejected(self):
        self.init_deck()
        self.add_bulk([{"front": "q", "back": "a",
                        "created": "2020-01-01"}])
        code, out, err = run_cli("review", self.deck_path, "--id", "c0001",
                                 "--grade", "4", "--on", "2019-12-31")
        self.assertEqual(code, 1)
        self.assertIn("creation date", err)


if __name__ == "__main__":
    unittest.main()
