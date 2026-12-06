"""
EcoTrack - Gamification Engine

Handles carbon budget progress, green streaks, and achievement badges.
"""

from datetime import date, datetime, timedelta
import math


def _parse_date(value):
    """Convert a date or YYYY-MM-DD string into a date object."""
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    if not isinstance(value, str):
        raise ValueError("Date must be a YYYY-MM-DD string or date object")

    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError("Date must use YYYY-MM-DD format")


def calculate_streak(daily_summaries, as_of_date):
    """
    Calculate consecutive green days through as_of_date.

    Each summary must contain:
        date
        totalKg
        dailyBudgetKg
        logCount

    A green day requires at least one log and emissions within budget.
    The current day is provisional.
    """
    if not isinstance(daily_summaries, list):
        raise ValueError("Daily summaries must be a list")

    as_of_date = _parse_date(as_of_date)
    summaries = {}

    for summary in daily_summaries:
        if not isinstance(summary, dict):
            raise ValueError("Each daily summary must be a dictionary")

        required = ("date", "totalKg", "dailyBudgetKg", "logCount")

        if any(field not in summary for field in required):
            raise ValueError("Daily summary is missing required fields")

        summary_date = _parse_date(summary["date"])

        if summary_date > as_of_date:
            continue

        if isinstance(summary["totalKg"], bool):
            raise ValueError("Daily emissions must be numeric")
        total = float(summary["totalKg"])
        if isinstance(summary["dailyBudgetKg"], bool):
            raise ValueError("Daily budget must be numeric")
        budget = float(summary["dailyBudgetKg"])
        log_count = summary["logCount"]

        if not math.isfinite(total) or total < 0:
            raise ValueError("Daily emissions must be finite and non-negative")

        if not math.isfinite(budget) or budget <= 0:
            raise ValueError("Daily budget must be finite and greater than zero")

        if (
            isinstance(log_count, bool)
            or not isinstance(log_count, int)
            or log_count < 0
        ):
            raise ValueError("Log count must be a non-negative integer")

        if summary_date in summaries:
            raise ValueError("Duplicate daily summary date found")

        summaries[summary_date] = {
            "total": total,
            "budget": budget,
            "log_count": log_count
        }

    today = summaries.get(as_of_date)

    if today and today["log_count"] > 0:
        if today["total"] > today["budget"]:
            return 0

        streak = 1
    else:
        streak = 0

    current_date = as_of_date - timedelta(days=1)

    while current_date in summaries:
        day = summaries[current_date]

        if day["log_count"] == 0 or day["total"] > day["budget"]:
            break

        streak += 1
        current_date -= timedelta(days=1)

    return streak


def evaluate_progress(
    user_data,
    today_total_kg,
    activity_date=None,
    daily_summaries=None,
    as_of_date=None
):
    """
    Evaluate budget progress, streaks, and badges.

    today_total_kg:
        Updated emissions total for activity_date.

    user_data:
        dailyBudgetKg (legacy fallback)
        streak
        badges
        todayLogCount (legacy fallback)
        veganMealCount (for activity_date)

    When daily_summaries is provided, the matching activity-date
    summary supplies its applicable budget and activity count.
    """

    if not isinstance(user_data, dict):
        raise ValueError("User data must be a dictionary")

    if as_of_date is None:
        as_of_date = date.today()

    as_of_date = _parse_date(as_of_date)

    if activity_date is None:
        activity_date = as_of_date
    else:
        activity_date = _parse_date(activity_date)

    if activity_date > as_of_date:
        raise ValueError("Activity date cannot be in the future")

    if isinstance(today_total_kg, bool):
        raise ValueError("Emissions must be numeric")

    today_total_kg = float(today_total_kg)

    if not math.isfinite(today_total_kg) or today_total_kg < 0:
        raise ValueError("Emissions must be finite and non-negative")

    existing_badges = user_data.get("badges", [])
    vegan_meal_count = user_data.get("veganMealCount", 0)

    if not isinstance(existing_badges, list):
        raise ValueError("Badges must be a list")

    if (
        isinstance(vegan_meal_count, bool)
        or not isinstance(vegan_meal_count, int)
        or vegan_meal_count < 0
    ):
        raise ValueError("Vegan meal count must be a non-negative integer")

    if daily_summaries is not None:
        current_streak = calculate_streak(daily_summaries, as_of_date)

        activity_summary = next(
            (
                summary
                for summary in daily_summaries
                if _parse_date(summary["date"]) == activity_date
            ),
            None
        )

        if activity_summary is None:
            raise ValueError(
                "Daily summary for activity_date is required"
            )

        if isinstance(activity_summary["dailyBudgetKg"], bool):
            raise ValueError("Daily budget must be numeric")
        summary_total = float(activity_summary["totalKg"])
        if not math.isclose(today_total_kg, summary_total, rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("Activity total does not match daily summary")
        daily_budget = float(activity_summary["dailyBudgetKg"])
        activity_log_count = activity_summary["logCount"]

    else:
        daily_budget = float(user_data.get("dailyBudgetKg", 12.0))
        activity_log_count = user_data.get("todayLogCount", 0)

        current_streak = user_data.get("streak", 0)

        if (
            isinstance(current_streak, bool)
            or not isinstance(current_streak, int)
            or current_streak < 0
        ):
            raise ValueError("Streak must be a non-negative integer")

    if not math.isfinite(daily_budget) or daily_budget <= 0:
        raise ValueError("Daily budget must be finite and greater than zero")

    if (
        isinstance(activity_log_count, bool)
        or not isinstance(activity_log_count, int)
        or activity_log_count < 0
    ):
        raise ValueError("Activity log count must be a non-negative integer")

    is_under_budget = today_total_kg <= daily_budget
    has_logged_activity = activity_log_count > 0

    new_badges = []

    if has_logged_activity and "First Log" not in existing_badges:
        new_badges.append("First Log")

    if (
        has_logged_activity
        and is_under_budget
        and "Under Budget Hero" not in existing_badges
    ):
        new_badges.append("Under Budget Hero")

    if (
        current_streak >= 3
        and "3-Day Green Streak" not in existing_badges
    ):
        new_badges.append("3-Day Green Streak")

    if (
        has_logged_activity
        and vegan_meal_count > 0
        and "Plant-Powered Day" not in existing_badges
    ):
        new_badges.append("Plant-Powered Day")

    return {
        "dailyBudgetKg": round(daily_budget, 2),
        "todayTotalKg": round(today_total_kg, 2),
        "remainingBudgetKg": round(max(daily_budget - today_total_kg, 0), 2),
        "isUnderBudget": is_under_budget,
        "streak": current_streak,
        "newBadges": new_badges,
        "badges": existing_badges + new_badges
    }

