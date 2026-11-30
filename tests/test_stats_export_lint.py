"""Stats, export (TSV/JSON), lint CLI, and an end-to-end lifecycle arc.

Dates for cards created through the CLI are dynamic offsets from today;
decks built directly via make_deck use fixed past dates where the test
needs a stable, historical deck.
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from util import DeckCase, day, make_card, make_deck, run_cli


class StatsTests(DeckCase):
    def setUp(self):
        super().setUp()
        self.init_deck()
        self.add_bulk([
            {"front": "new1", "back": "a"},
            {"front": "learning1", "back": "b"},
            {"front": "young1", "back": "c"},
            {"front": "mature1", "back": "d"},
        ])

    def test_states_are_counted(self):
        self.review("c0002", 5, on=day(0))    # interval 1   -> learning
        self.review("c0002", 5, on=day(1))   # interval 6   -> learning
        self.review("c0003", 5, on=day(0))
        self.review("c0003", 5, on=day(1))
        self.review("c0003", 5, on=day(7))   # interval 16  -> young
        self.review("c0004", 5, on=day(0))
        self.review("c0004", 5, on=day(1))
        self.review("c0004", 5, on=day(7))
        self.review("c0004", 5, on=day(23))  # interval 45  -> mature
        code, out, _ = run_cli("stats", self.deck_path, "--on", day(25))
        self.assertEqual(code, 0)
        self.assertIn("new 1", out)
        self.assertIn("learning 1", out)
        self.assertIn("young 1", out)
        self.assertIn("mature 1", out)

    def test_json_stats_parse(self):
        code, out, _ = run_cli("stats", self.deck_path, "--on", day(0), "--json")
        data = json.loads(out)
        self.assertEqual(data["cards"], 4)
        self.assertEqual(data["new"], 4)
        self.assertEqual(data["due_today"], 4)
        self.assertEqual(data["total_reviews_ever"], 0)
        self.assertEqual(data["average_easiness"], 2.5)

    def test_empty_deck_stats(self):
        empty = os.path.join(self.dir, "empty.json")
        run_cli("init", empty, "--name", "empty")
        code, out, _ = run_cli("stats", empty, "--on", day(0))
        self.assertEqual(code, 0)
        self.assertIn("cards: 0", out)

    def test_overdue_count(self):
        self.review("c0001", 5, on=day(0))   # due day+1
        code, out, _ = run_cli("stats", self.deck_path, "--on", day(5))
        self.assertIn("overdue: 1", out)

    def test_backlog_warning_only_when_large(self):
        # 30 reviewed long ago (overdue) + 4 fresh cards, on a fixed late date
        reviewed = [make_card(f"c{i:04d}", front=f"q{i}", back="a",
                              created="2026-01-01", repetitions=1,
                              interval_days=1, last_grade=4,
                              last_review="2026-01-01", due="2026-01-02",
                              source={"type": "note", "note": "seed"})
                    for i in range(1, 31)]
        fresh = [make_card(f"c{9_000 + i:04d}", front=f"n{i}", back="a",
                           created="2027-01-01", due="2027-01-01",
                           source={"type": "note", "note": "seed"})
                 for i in range(1, 5)]
        self.write_deck(make_deck(reviewed + fresh, name="backlog"))
        code, out, _ = run_cli("stats", self.deck_path, "--on", "2027-01-05")
        self.assertEqual(code, 0)
        self.assertIn("overdue: 30", out)
        self.assertIn("backlog", out)

    def test_no_backlog_warning_for_small_overdue(self):
        self.add_bulk([{"front": f"q{i}", "back": "a",
                        "source": {"type": "note", "note": "s"}}
                       for i in range(5)])
        self.review("c0001", 5, on=day(0))   # due day+1
        code, out, _ = run_cli("stats", self.deck_path, "--on", day(3))
        self.assertEqual(code, 0)
        self.assertIn("overdue: 1", out)
        self.assertNotIn("backlog", out)


class ExportTests(DeckCase):
    def setUp(self):
        super().setUp()
        self.init_deck()
        self.add_bulk([
            {"front": "plain", "back": "answer", "tags": ["a", "b"]},
            {"front": "has & and <angle> brackets",
             "back": "escaped? yes <b>bold</b>",
             "source": {"type": "note", "note": "n"}},
            {"front": "line\nbreak and\ttab", "back": "multi\nline"},
        ])

    def test_tsv_has_header_directives_and_three_columns(self):
        code, out, _ = run_cli("export", self.deck_path, "--format", "anki-tsv")
        lines = out.splitlines()
        self.assertEqual(lines[0], "#separator:tab")
        self.assertEqual(lines[1], "#html:true")
        self.assertEqual(lines[2], "#tags column:3")
        for line in lines[3:]:
            self.assertEqual(len(line.split("\t")), 3)

    def test_tsv_escapes_html(self):
        code, out, _ = run_cli("export", self.deck_path, "--format", "anki-tsv")
        self.assertIn("has &amp; and &lt;angle&gt; brackets", out)
        self.assertNotIn("<angle>", out)

    def test_tsv_escapes_tabs_and_newlines(self):
        code, out, _ = run_cli("export", self.deck_path, "--format", "anki-tsv")
        self.assertIn("line<br>break", out)  # newline becomes <br>
        self.assertIn("and\\ttab", out)     # tab becomes literal \t
        self.assertIn("multi<br>line", out)
        for line in out.splitlines():
            if line.startswith("#"):
                continue
            self.assertEqual(len(line.split("\t")), 3)

    def _fresh_deck(self, name):
        path = os.path.join(self.dir, name + ".json")
        code, out, err = run_cli("init", path, "--name", name)
        self.assertEqual(code, 0, err)
        return path

    def test_tsv_backslash_is_escaped(self):
        path = self._fresh_deck("bs")
        code, out, err = run_cli("add", path, "--from-json", "-",
                                 stdin=json.dumps(
                                     [{"front": "back\\slash", "back": "x",
                                       "source": {"type": "note", "note": "n"}}]))
        self.assertEqual(code, 0, err)
        code, out, _ = run_cli("export", path, "--format", "anki-tsv")
        self.assertIn("back\\\\slash", out)

    def test_tsv_to_file(self):
        target = os.path.join(self.dir, "out.tsv")
        code, out, _ = run_cli("export", self.deck_path, "--format", "anki-tsv",
                               "--out", target)
        self.assertEqual(code, 0)
        self.assertTrue(os.path.exists(target))
        with open(target, "r", encoding="utf-8") as handle:
            content = handle.read()
        self.assertIn("#separator:tab", content)
        self.assertEqual(len(content.splitlines()), 3 + 3)

    def test_json_export_parses(self):
        code, out, _ = run_cli("export", self.deck_path, "--format", "json")
        data = json.loads(out)
        self.assertEqual(data["schema"], "learnbelt.deck/1")
        self.assertEqual(len(data["cards"]), 3)

    def test_unicode_deck_exports_losslessly(self):
        path = self._fresh_deck("unicode")
        code, out, err = run_cli("add", path, "--from-json", "-",
                                 stdin=json.dumps(
                                     [{"front": "什么是间隔重复？", "back": "在遗忘边缘复习",
                                       "tags": ["chinese"],
                                       "source": {"type": "note", "note": "翻译练习"}}]))
        self.assertEqual(code, 0, err)
        code, out, _ = run_cli("export", path, "--format", "json")
        data = json.loads(out)
        self.assertEqual(data["cards"][0]["front"], "什么是间隔重复？")

    def test_export_to_unwritable_path_is_operational(self):
        target = os.path.join(self.dir, "missing-dir", "out.tsv")
        code, out, err = run_cli("export", self.deck_path, "--out", target)
        self.assertEqual(code, 2)


class LintCliTests(DeckCase):
    def test_clean_deck_exits_zero_with_summary(self):
        self.init_deck()
        self.add_bulk([{"front": "q", "back": "a",
                        "source": {"type": "note", "note": "n"}}])
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)
        self.assertIn("0 error(s)", out)

    def test_error_findings_exit_one(self):
        deck = make_deck([make_card("bad-id", front="q", back="a")])
        self.write_deck(deck)
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 1)
        self.assertIn("LB08", out)

    def test_warning_only_deck_exits_zero(self):
        deck = make_deck([make_card("c0001", front="q", back="a")])
        self.write_deck(deck)
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)
        self.assertIn("1 warning(s)", out)
        self.assertIn("LB03", out)

    def test_missing_file_is_operational(self):
        code, out, err = run_cli("lint", os.path.join(self.dir, "gone.json"))
        self.assertEqual(code, 2)

    def test_tab_newline_deck_gets_info_finding(self):
        self.init_deck()
        self.add_bulk([{"front": "line\ttab", "back": "a",
                        "source": {"type": "note", "note": "n"}}])
        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)
        self.assertIn("LB10", out)

    def test_lint_json_output(self):
        deck = make_deck([make_card("c0001", front="q", back="a")])
        self.write_deck(deck)
        code, out, _ = run_cli("lint", self.deck_path, "--json")
        data = json.loads(out)
        self.assertEqual(data["findings"][0]["code"], "LB03")
        self.assertEqual(data["findings"][0]["severity"], "warn")


class LifecycleTests(DeckCase):
    """A full three-week learning arc, exactly as the SKILL.md workflow runs."""

    def test_three_week_learning_arc(self):
        self.init_deck(name="Rust ownership", description="demo arc")
        self.add_bulk([
            {"front": "Q: three ownership rules?",
             "back": "owner, one owner, drop",
             "tags": ["rust", "ownership"],
             "source": {"type": "note", "note": "user summary after reading"}},
            {"front": "Q: borrow checker?",
             "back": "ensures borrows respect ownership",
             "tags": ["rust"],
             "source": {"type": "note", "note": "user summary"}},
        ])

        # c0001: two solid reviews, one perfect -> interval 15 (EF 2.5 -> 2.6)
        self.review("c0001", 4, on=day(0))
        self.review("c0001", 4, on=day(1))
        self.review("c0001", 5, on=day(7))
        # c0002: lapse on day 0, then climbs back -> interval 12 (EF 2.14)
        self.review("c0002", 2, on=day(0))
        self.review("c0002", 3, on=day(1))
        self.review("c0002", 4, on=day(2))
        self.review("c0002", 5, on=day(8))

        code, out, _ = run_cli("stats", self.deck_path, "--on", day(10))
        self.assertIn("reviews completed: 7", out)

        c1 = self.card("c0001")["scheduling"]
        self.assertEqual(c1["repetitions"], 3)
        self.assertEqual(c1["interval_days"], 15)   # round_half_up(6 * 2.5)
        self.assertEqual(c1["easiness"], 2.6)
        c2 = self.card("c0002")["scheduling"]
        self.assertEqual(c2["repetitions"], 3)
        self.assertEqual(c2["interval_days"], 12)   # round_half_up(6 * 2.04)
        self.assertEqual(c2["easiness"], 2.14)

        code, out, _ = run_cli("lint", self.deck_path)
        self.assertEqual(code, 0)

        # c0001 due day+22, c0002 due day+20: both due on day+22
        code, out, _ = run_cli("due", self.deck_path, "--on", day(22), "--json")
        data = json.loads(out)
        self.assertEqual(data["count"], 2)

    def test_selfcheck_passes(self):
        code, out, _ = run_cli("selfcheck")
        self.assertEqual(code, 0)
        self.assertIn("22/22 passed", out)


if __name__ == "__main__":
    unittest.main()
