import csv
import os
import tempfile
import unittest
from datetime import date

from habits import (
    add_habit,
    check,
    export_history,
    longest_streak,
    remove_habit,
    rename_habit,
    streak,
)


class HabitTests(unittest.TestCase):
    def test_add_habit(self):
        habits = add_habit([], "read")
        self.assertEqual(habits[0]["name"], "read")
        self.assertEqual(habits[0]["checks"], [])

    def test_add_habit_rejects_blank_name(self):
        with self.assertRaises(ValueError):
            add_habit([], "  ")

    def test_check_is_idempotent_per_day(self):
        habits = add_habit([], "run")
        check(habits, "run", date(2026, 11, 10))
        check(habits, "run", date(2026, 11, 10))
        self.assertEqual(len(habits[0]["checks"]), 1)

    def test_streak_counts_consecutive_days(self):
        habits = add_habit([], "read")
        for day in (8, 9, 10):
            check(habits, "read", date(2026, 11, day))
        self.assertEqual(streak(habits, "read", date(2026, 11, 10)), 3)

    def test_streak_stops_at_gap(self):
        habits = add_habit([], "read")
        for day in (8, 10):
            check(habits, "read", date(2026, 11, day))
        self.assertEqual(streak(habits, "read", date(2026, 11, 10)), 1)

    def test_unknown_habit_raises(self):
        with self.assertRaises(KeyError):
            check([], "swim")


class RemoveHabitTests(unittest.TestCase):
    def test_remove_habit_deletes_by_name(self):
        habits = add_habit(add_habit([], "read"), "run")
        result = remove_habit(habits, "read")
        self.assertEqual([habit["name"] for habit in result], ["run"])

    def test_remove_unknown_habit_raises(self):
        with self.assertRaises(KeyError):
            remove_habit(add_habit([], "read"), "swim")

    def test_remove_habit_keeps_other_habits_intact(self):
        habits = add_habit(add_habit(add_habit([], "read"), "run"), "write")
        check(habits, "write", date(2026, 11, 10))
        remove_habit(habits, "run")
        self.assertEqual(
            [(habit["name"], habit["checks"]) for habit in habits],
            [("read", []), ("write", ["2026-11-10"])],
        )


class RenameHabitTests(unittest.TestCase):
    def test_rename_updates_name_and_keeps_checks(self):
        habits = add_habit(add_habit([], "read"), "run")
        check(habits, "read", date(2026, 11, 10))
        result = rename_habit(habits, "read", "study")
        self.assertEqual([habit["name"] for habit in result], ["study", "run"])
        self.assertEqual(habits[0]["checks"], ["2026-11-10"])

    def test_rename_unknown_habit_raises(self):
        with self.assertRaises(KeyError):
            rename_habit(add_habit([], "read"), "swim", "study")

    def test_rename_to_existing_name_raises(self):
        habits = add_habit(add_habit([], "read"), "run")
        with self.assertRaises(ValueError):
            rename_habit(habits, "read", "run")
        self.assertEqual([habit["name"] for habit in habits], ["read", "run"])

    def test_rename_rejects_blank_name(self):
        habits = add_habit([], "read")
        with self.assertRaises(ValueError):
            rename_habit(habits, "read", "   ")


class LongestStreakTests(unittest.TestCase):
    def test_single_run(self):
        habits = add_habit([], "read")
        for day in (8, 9, 10):
            check(habits, "read", date(2026, 11, day))
        self.assertEqual(longest_streak(habits, "read"), 3)

    def test_gap_separated_runs_returns_longest(self):
        habits = add_habit([], "read")
        for day in (1, 2, 3, 6, 7):
            check(habits, "read", date(2026, 11, day))
        self.assertEqual(longest_streak(habits, "read"), 3)

    def test_empty_checks_returns_zero(self):
        habits = add_habit([], "read")
        self.assertEqual(longest_streak(habits, "read"), 0)

    def test_unknown_habit_raises(self):
        with self.assertRaises(KeyError):
            longest_streak([], "swim")


class ExportHistoryTests(unittest.TestCase):
    def test_rows_written_correctly(self):
        habits = add_habit([], "read")
        check(habits, "read", date(2026, 11, 10))
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "history.csv")
            result = export_history(habits, path)
            with open(path, encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(result, path)
        self.assertEqual(rows, [["habit", "date"], ["read", "2026-11-10"]])

    def test_multiple_habits_and_dates_sorted(self):
        habits = add_habit(add_habit([], "read"), "run")
        check(habits, "run", date(2026, 11, 11))
        check(habits, "read", date(2026, 11, 10))
        check(habits, "read", date(2026, 11, 11))
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "history.csv")
            export_history(habits, path)
            with open(path, encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(
            rows,
            [
                ["habit", "date"],
                ["read", "2026-11-10"],
                ["read", "2026-11-11"],
                ["run", "2026-11-11"],
            ],
        )

    def test_empty_habits_writes_header_only(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "history.csv")
            export_history([], path)
            with open(path, encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(rows, [["habit", "date"]])


class WeeklySummaryTests(unittest.TestCase):
    def test_weekly_summary_counts_last_seven_days(self):
        from habits import weekly_summary

        habits = add_habit(add_habit([], "read"), "run")
        for day in (4, 5, 10, 11):
            check(habits, "read", date(2026, 11, day))
        check(habits, "run", date(2026, 11, 11))
        summary = weekly_summary(habits, date(2026, 11, 11))
        self.assertEqual(summary, {"read": 3, "run": 1})


class MonthlySummaryTests(unittest.TestCase):
    def test_counts_only_in_month_checks(self):
        from habits import monthly_summary

        habits = add_habit([], "read")
        for day in (date(2026, 10, 31), date(2026, 11, 1), date(2026, 11, 30)):
            check(habits, "read", day)
        self.assertEqual(monthly_summary(habits, "2026-11"), {"read": 2})

    def test_default_month_uses_today(self):
        from habits import monthly_summary

        habits = add_habit([], "run")
        check(habits, "run", date(2026, 11, 10))
        check(habits, "run", date(2026, 12, 1))
        self.assertEqual(
            monthly_summary(habits, today=date(2026, 11, 15)), {"run": 1}
        )

    def test_invalid_month_strings(self):
        from habits import monthly_summary

        for month in ("November", "2026-13", "2026-1", "2026/11"):
            with self.assertRaises(ValueError):
                monthly_summary([], month)

    def test_multiple_habits(self):
        from habits import monthly_summary

        habits = add_habit(add_habit([], "read"), "run")
        check(habits, "read", date(2026, 11, 1))
        check(habits, "read", date(2026, 11, 2))
        check(habits, "run", date(2026, 11, 3))
        self.assertEqual(
            monthly_summary(habits, "2026-11"), {"read": 2, "run": 1}
        )


class CompletionRateTests(unittest.TestCase):
    def test_rate_over_window(self):
        from datetime import date

        from habits import add_habit, check, completion_rate

        habits = add_habit([], "run")
        for day in ("2026-11-10", "2026-11-11", "2026-11-12"):
            check(habits, "run", date.fromisoformat(day))
        rate = completion_rate(habits, "run", days=7, today=date(2026, 11, 16))
        self.assertEqual(rate, 42.9)

    def test_rejects_bad_window(self):
        from habits import add_habit, completion_rate

        with self.assertRaises(ValueError):
            completion_rate(add_habit([], "run"), "run", days=0)


if __name__ == "__main__":
    unittest.main()
