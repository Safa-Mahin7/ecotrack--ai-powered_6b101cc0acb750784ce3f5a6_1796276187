import unittest
from backend.gamification import calculate_streak, evaluate_progress


def summary(day, total, budget=12, logs=1):
    return {
        "date": day,
        "totalKg": total,
        "dailyBudgetKg": budget,
        "logCount": logs
    }


class TestCalculateStreak(unittest.TestCase):

    def test_three_consecutive_green_days(self):
        days = [
            summary("2026-12-02", 8),
            summary("2026-12-03", 9),
            summary("2026-12-04", 10)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 3)

    def test_missed_day_breaks_streak(self):
        days = [
            summary("2026-12-02", 8),
            summary("2026-12-04", 9)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 1)

    def test_multiple_logs_same_day_count_as_one_green_day(self):
        days = [
            summary("2026-12-04", 8, logs=5)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 1)

    def test_over_budget_previous_day_breaks_streak(self):
        days = [
            summary("2026-12-02", 8),
            summary("2026-12-03", 15),
            summary("2026-12-04", 9)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 1)

    def test_no_activity_today_preserves_previous_streak(self):
        days = [
            summary("2026-12-02", 8),
            summary("2026-12-03", 9)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 2)

    def test_today_over_budget_resets_streak(self):
        days = [
            summary("2026-12-03", 8),
            summary("2026-12-04", 15)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 0)

    def test_future_summaries_are_ignored(self):
        days = [
            summary("2026-12-04", 8),
            summary("2026-12-05", 8)
        ]
        self.assertEqual(calculate_streak(days, "2026-12-04"), 1)

    def test_duplicate_dates_are_rejected(self):
        days = [
            summary("2026-12-04", 8),
            summary("2026-12-04", 9)
        ]
        with self.assertRaises(ValueError):
            calculate_streak(days, "2026-12-04")

    def test_boolean_emissions_are_rejected(self):
        days = [summary("2026-12-04", True)]
        with self.assertRaises(ValueError):
            calculate_streak(days, "2026-12-04")

    def test_boolean_budget_is_rejected(self):
        days = [summary("2026-12-04", 8, budget=True)]
        with self.assertRaises(ValueError):
            calculate_streak(days, "2026-12-04")

    def test_negative_emissions_are_rejected(self):
        days = [summary("2026-12-04", -1)]
        with self.assertRaises(ValueError):
            calculate_streak(days, "2026-12-04")


class TestEvaluateProgress(unittest.TestCase):

    def test_first_log_and_under_budget_badges(self):
        result = evaluate_progress(
            {"badges": [], "veganMealCount": 0},
            8,
            activity_date="2026-12-04",
            daily_summaries=[summary("2026-12-04", 8)],
            as_of_date="2026-12-04"
        )
        self.assertEqual(
            result["newBadges"],
            ["First Log", "Under Budget Hero"]
        )

    def test_over_budget_does_not_award_under_budget_badge(self):
        result = evaluate_progress(
            {"badges": []},
            15,
            activity_date="2026-12-04",
            daily_summaries=[summary("2026-12-04", 15)],
            as_of_date="2026-12-04"
        )
        self.assertFalse(result["isUnderBudget"])
        self.assertEqual(result["newBadges"], ["First Log"])

    def test_vegan_meal_awards_plant_powered_badge(self):
        result = evaluate_progress(
            {"badges": [], "veganMealCount": 1},
            8,
            activity_date="2026-12-04",
            daily_summaries=[summary("2026-12-04", 8)],
            as_of_date="2026-12-04"
        )
        self.assertIn("Plant-Powered Day", result["newBadges"])

    def test_zero_vegan_meals_do_not_award_badge(self):
        result = evaluate_progress(
            {"badges": [], "veganMealCount": 0},
            8,
            activity_date="2026-12-04",
            daily_summaries=[summary("2026-12-04", 8)],
            as_of_date="2026-12-04"
        )
        self.assertNotIn("Plant-Powered Day", result["newBadges"])

    def test_existing_badges_are_preserved(self):
        existing = ["First Log"]
        result = evaluate_progress(
            {"badges": existing},
            8,
            activity_date="2026-12-04",
            daily_summaries=[summary("2026-12-04", 8)],
            as_of_date="2026-12-04"
        )
        self.assertEqual(result["badges"][0], "First Log")
        self.assertEqual(result["badges"].count("First Log"), 1)

    def test_backdated_activity_uses_historical_budget(self):
        days = [
            summary("2026-12-02", 8, budget=10),
            summary("2026-12-03", 9, budget=12),
            summary("2026-12-04", 9, budget=12)
        ]
        result = evaluate_progress(
            {"badges": []},
            8,
            activity_date="2026-12-02",
            daily_summaries=days,
            as_of_date="2026-12-04"
        )
        self.assertEqual(result["dailyBudgetKg"], 10)
        self.assertEqual(result["remainingBudgetKg"], 2)
        self.assertTrue(result["isUnderBudget"])

    def test_backdated_over_budget_change_recalculates_streak(self):
        days = [
            summary("2026-12-02", 11, budget=10),
            summary("2026-12-03", 9, budget=12),
            summary("2026-12-04", 9, budget=12)
        ]
        result = evaluate_progress(
            {"badges": []},
            11,
            activity_date="2026-12-02",
            daily_summaries=days,
            as_of_date="2026-12-04"
        )
        self.assertEqual(result["streak"], 2)
        self.assertFalse(result["isUnderBudget"])

    def test_mismatched_activity_total_is_rejected(self):
        days = [summary("2026-12-04", 8)]
        with self.assertRaises(ValueError):
            evaluate_progress(
                {"badges": []},
                9,
                activity_date="2026-12-04",
                daily_summaries=days,
                as_of_date="2026-12-04"
            )

    def test_future_activity_date_is_rejected(self):
        with self.assertRaises(ValueError):
            evaluate_progress(
                {"badges": []},
                8,
                activity_date="2026-12-05",
                as_of_date="2026-12-04"
            )

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_streak([], "invalid-date")

    def test_walking_with_zero_emissions_counts_as_activity(self):
        result = evaluate_progress(
            {"dailyBudgetKg": 12, "badges": [], "todayLogCount": 1},
            0
        )
        self.assertIn("First Log", result["newBadges"])
        self.assertTrue(result["isUnderBudget"])

    def test_legacy_call_remains_supported(self):
        result = evaluate_progress(
            {
                "dailyBudgetKg": 12,
                "streak": 1,
                "badges": [],
                "todayLogCount": 1
            },
            8
        )
        self.assertEqual(result["dailyBudgetKg"], 12)
        self.assertEqual(result["todayTotalKg"], 8)
        self.assertTrue(result["isUnderBudget"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
