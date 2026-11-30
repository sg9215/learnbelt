"""Shared test helpers for the LearnBelt test suite."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "learnbelt.py")


def run_cli(*argv, stdin=None):
    """Run the engine as a subprocess; return (returncode, stdout, stderr)."""
    proc = subprocess.run(
        [sys.executable, ENGINE, *argv],
        input=stdin, capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout, proc.stderr


class DeckCase(unittest.TestCase):
    """Test case with a temp directory and deck helpers."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = self._tmp.name
        self.deck_path = os.path.join(self.dir, "deck.json")

    def tearDown(self):
        self._tmp.cleanup()

    def read_deck(self):
        with open(self.deck_path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    def write_deck(self, data):
        with open(self.deck_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)

    def init_deck(self, name="Test deck", description=None):
        argv = ["init", self.deck_path, "--name", name]
        if description:
            argv += ["--description", description]
        code, out, err = run_cli(*argv)
        assert code == 0, f"init failed: {out} {err}"
        return self.read_deck()

    def add_card(self, front="Question?", back="Answer.",
                 extra=None, expect=0):
        argv = ["add", self.deck_path, "--front", front, "--back", back]
        if extra:
            argv += extra
        code, out, err = run_cli(*argv)
        if expect is not None:
            self.assertEqual(expect, code, f"add exit {code}: {out}{err}")
        return code, out, err

    def add_bulk(self, cards, expect=0):
        payload = json.dumps(cards)
        code, out, err = run_cli("add", self.deck_path, "--from-json", "-",
                                 stdin=payload)
        if expect is not None:
            self.assertEqual(expect, code, f"bulk add exit {code}: {out}{err}")
        return code, out, err

    def review(self, card_id, grade, on=None, expect=0):
        argv = ["review", self.deck_path, "--id", card_id, "--grade", str(grade)]
        if on:
            argv += ["--on", on]
        code, out, err = run_cli(*argv)
        if expect is not None:
            self.assertEqual(expect, code, f"review exit {code}: {out}{err}")
        return code, out, err

    def card(self, card_id):
        deck = self.read_deck()
        return next(c for c in deck["cards"] if c["id"] == card_id)

    def findings(self, deck_path=None):
        code, out, _ = run_cli("lint", deck_path or self.deck_path, "--json")
        self.assertIn(code, (0, 1))
        return json.loads(out)["findings"]


def make_card(card_id, front="F", back="B", created="2026-11-30",
              repetitions=0, interval_days=0, easiness=2.5,
              due="2026-11-30", last_grade=None, last_review=None,
              source=None, tags=None):
    return {
        "id": card_id,
        "front": front,
        "back": back,
        "source": source,
        "tags": tags if tags is not None else [],
        "created": created,
        "scheduling": {
            "repetitions": repetitions,
            "interval_days": interval_days,
            "easiness": easiness,
            "due": due,
            "last_grade": last_grade,
            "last_review": last_review,
        },
    }


def make_deck(cards=None, name="Ref deck", created="2026-11-30",
             updated="2026-11-30", total_reviews=0):
    return {
        "schema": "learnbelt.deck/1",
        "name": name,
        "description": None,
        "created": created,
        "updated": updated,
        "total_reviews": total_reviews,
        "cards": cards if cards is not None else [],
    }


def iso(d):
    return d.isoformat() if isinstance(d, date) else d


# Tests run on any machine on any date: every date is expressed as an
# offset from the real "today" so the suite never goes stale.
TODAY = date.today()


def day(offset=0):
    """ISO date `offset` days from today (negative = past)."""
    return (TODAY + timedelta(days=offset)).isoformat()
