"""SM-2 scheduling math - known-answer tests against the published algorithm.

Reference: https://super-memory.com/english/ol/sm2.htm
"""
import unittest
from datetime import date

from learnbelt import (MAX_EASINESS, MIN_EASINESS, ValidationError,
                       new_scheduling, round_half_up, sm2_easiness, sm2_next)

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class EasinessTests(unittest.TestCase):
    def test_q5_increases_by_one_tenth(self):
        self.assertEqual(sm2_easiness(2.5, 5), 2.6)

    def test_q4_leaves_unchanged(self):
        self.assertEqual(sm2_easiness(2.5, 4), 2.5)
        self.assertEqual(sm2_easiness(1.9, 4), 1.9)

    def test_q3_subtracts_14_hundredths(self):
        self.assertEqual(sm2_easiness(2.5, 3), 2.36)

    def test_q2_subtracts_32_hundredths(self):
        self.assertEqual(sm2_easiness(2.5, 2), 2.18)

    def test_q1_subtracts_54_hundredths(self):
        self.assertEqual(sm2_easiness(2.5, 1), 1.96)

    def test_q0_subtracts_8_tenths(self):
        self.assertEqual(sm2_easiness(2.5, 0), 1.7)

    def test_floor_is_1_3(self):
        self.assertEqual(sm2_easiness(1.4, 0), MIN_EASINESS)
        self.assertEqual(sm2_easiness(MIN_EASINESS, 0), MIN_EASINESS)

    def test_ceiling_is_10(self):
        self.assertEqual(sm2_easiness(MAX_EASINESS, 5), MAX_EASINESS)

    def test_lapse_can_never_breach_the_floor_over_many_fails(self):
        easiness = 2.5
        for _ in range(100):
            easiness = sm2_easiness(easiness, 0)
        self.assertEqual(easiness, MIN_EASINESS)

    def test_perfect_reviews_can_never_breach_the_ceiling(self):
        easiness = 2.5
        for _ in range(500):
            easiness = sm2_easiness(easiness, 5)
        self.assertEqual(easiness, MAX_EASINESS)


class IntervalTests(unittest.TestCase):
    def test_interval_ladder_1_then_6_then_ef_multiple(self):
        sched = new_scheduling(date(2026, 11, 30))
        first = sm2_next(sched, 5, date(2026, 11, 30))
        self.assertEqual((first["repetitions"], first["interval_days"]), (1, 1))
        second = sm2_next(first, 5, date(2026, 12, 1))
        self.assertEqual((second["repetitions"], second["interval_days"]), (2, 6))
        third = sm2_next(second, 5, date(2026, 12, 7))
        # EF after two perfect reviews is 2.7: round_half_up(6 * 2.7) = 16
        self.assertEqual((third["repetitions"], third["interval_days"]), (3, 16))
        fourth = sm2_next(third, 5, date(2026, 12, 23))
        # EF now 2.8: round_half_up(16 * 2.8) = 45 (44.8 rounds up)
        self.assertEqual(fourth["interval_days"], 45)

    def test_failing_grade_resets_repetitions_and_interval(self):
        sched = new_scheduling(date(2026, 11, 30))
        grown = sm2_next(sm2_next(sched, 5, date(2026, 11, 30)), 5, date(2026, 12, 1))
        lapsed = sm2_next(grown, 2, date(2026, 12, 2))
        self.assertEqual((lapsed["repetitions"], lapsed["interval_days"]), (0, 1))
        self.assertEqual(lapsed["last_grade"], 2)
        self.assertEqual(lapsed["due"], "2026-12-03")

    def test_after_lapse_the_ladder_restarts_at_1(self):
        sched = new_scheduling(date(2026, 11, 30))
        lapsed = sm2_next(sched, 0, date(2026, 11, 30))
        restarted = sm2_next(lapsed, 3, date(2026, 12, 1))
        self.assertEqual((restarted["repetitions"], restarted["interval_days"]), (1, 1))

    def test_due_is_review_date_plus_interval(self):
        sched = new_scheduling(date(2026, 11, 30))
        result = sm2_next(sched, 3, date(2026, 11, 30))
        self.assertEqual(result["due"], "2026-12-01")
        self.assertEqual(result["last_review"], "2026-11-30")

    def test_hard_but_correct_still_advances(self):
        sched = new_scheduling(date(2026, 11, 30))
        first = sm2_next(sched, 3, date(2026, 11, 30))
        self.assertEqual(first["repetitions"], 1)
        self.assertEqual(first["easiness"], 2.36)

    def test_easiness_is_stored_at_four_decimals(self):
        sched = new_scheduling(date(2026, 11, 30))
        result = sm2_next(sched, 3, date(2026, 11, 30))
        self.assertEqual(result["easiness"], round(result["easiness"], 4))
        # 2.5 - 0.14 = 2.36 exactly, no float dust like 2.3599999...
        self.assertEqual(result["easiness"], 2.36)


class GradeValidationTests(unittest.TestCase):
    def setUp(self):
        self.sched = new_scheduling(date(2026, 11, 30))

    def test_all_valid_grades_accepted(self):
        for grade in range(6):
            sm2_next(self.sched, grade, date(2026, 11, 30))

    def test_negative_grade_rejected(self):
        with self.assertRaises(ValidationError):
            sm2_next(self.sched, -1, date(2026, 11, 30))

    def test_grade_above_5_rejected(self):
        with self.assertRaises(ValidationError):
            sm2_next(self.sched, 6, date(2026, 11, 30))

    def test_string_grade_rejected(self):
        with self.assertRaises(ValidationError):
            sm2_next(self.sched, "4", date(2026, 11, 30))

    def test_float_grade_rejected(self):
        with self.assertRaises(ValidationError):
            sm2_next(self.sched, 3.5, date(2026, 11, 30))

    def test_none_grade_rejected(self):
        with self.assertRaises(ValidationError):
            sm2_next(self.sched, None, date(2026, 11, 30))

    def test_bool_grade_rejected(self):
        with self.assertRaises(ValidationError):
            sm2_next(self.sched, True, date(2026, 11, 30))


class RoundingTests(unittest.TestCase):
    def test_half_up_not_bankers_rounding(self):
        self.assertEqual(round_half_up(2.5), 3)
        self.assertEqual(round_half_up(3.5), 4)
        self.assertEqual(round_half_up(0.5), 1)
        self.assertEqual(round_half_up(-0.5), 0)

    def test_interval_uses_half_up(self):
        # EF 1.3 with interval 5: 6.5 must become 7, not 6 (banker's)
        sched = {"repetitions": 2, "interval_days": 5, "easiness": 1.3,
                 "due": "2026-11-30", "last_grade": 4, "last_review": "2026-11-29"}
        result = sm2_next(sched, 4, date(2026, 11, 29))
        self.assertEqual(result["interval_days"], 7)


if __name__ == "__main__":
    unittest.main()
