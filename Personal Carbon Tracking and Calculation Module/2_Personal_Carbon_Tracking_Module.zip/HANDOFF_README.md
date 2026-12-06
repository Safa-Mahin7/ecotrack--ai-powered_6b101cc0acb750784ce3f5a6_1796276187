# EcoTrack Backend Handoff

## 1. Included files

- backend/carbon_engine.py
- backend/gamification.py
- backend/emission_factors.md
- tests/test_carbon_engine.py
- tests/test_gamification.py
- test_results.txt

## 2. Requirements

- Python 3.10 or later recommended.
- No additional Python packages are required.
- Both modules use Python standard-library functionality only.
- No environment variables are currently required.
- No API credentials are included or required for local calculations.

Tested in the development environment using Python 3.14.3.

## 3. Carbon calculation contract

    calculate_co2(category, activity_type, value, occupants=1, flight_type=None)

Successful return:
- float
- Rounded to two decimal places.
- Represents estimated kg CO2 or kg CO2e, depending on the documented factor.

Input units:
- Transport: km
- Food: meals
- Electricity: kWh
- LPG: kg

Car occupancy:
- Petrol and diesel car emissions are divided by the total occupants.
- Occupants must be a positive integer, including the user.
- Bus, train and flight factors are already passenger-based.

Flight support:
- Domestic flights are supported.
- International flights are currently unsupported.
- flight_type is required for flight activities.

Errors:
- Invalid inputs and unsupported activities raise ValueError.
- The function does not currently return structured error objects.

## 4. Carbon Interface status

Carbon Interface API integration is NOT implemented in this module.

Current behaviour:
- All calculations use local EMISSION_FACTORS.
- The local factors are documented in emission_factors.md.
- There is no API request, API key, source metadata or automatic API fallback.
- calculate_co2 returns only a numeric float.

Therefore, the calculation source is currently local emission factors for every successful calculation. The function does not communicate a source field to its caller.

Carbon Interface integration, source metadata and API-error fallback remain future integration work.

## 5. Streak calculation contract

    calculate_streak(daily_summaries, as_of_date)

Return:
- Integer representing the current consecutive green-day streak.

Each daily summary must contain:
- date
- totalKg
- dailyBudgetKg
- logCount

Rules:
- A green day requires at least one activity and totalKg <= dailyBudgetKg.
- Multiple logs on the same date count as one day.
- A missed day or over-budget day breaks the streak.
- Future summaries are ignored.
- If today has no activity, the previous consecutive streak is preserved provisionally.
- If today's total exceeds its budget, the streak is zero.

## 6. Progress evaluation contract

    evaluate_progress(
        user_data,
        today_total_kg,
        activity_date=None,
        daily_summaries=None,
        as_of_date=None
    )

Return dictionary:

{
    "dailyBudgetKg": float,
    "todayTotalKg": float,
    "remainingBudgetKg": float,
    "isUnderBudget": bool,
    "streak": int,
    "newBadges": list,
    "badges": list
}

Input expectations:
- activity_date: date being evaluated.
- as_of_date: current local date, supplied by the backend.
- today_total_kg: updated total for activity_date.
- daily_summaries: historical daily summaries, including the updated activity-date summary.
- user_data.veganMealCount: vegan meal count for activity_date.
- user_data.badges: previously earned badges.

When daily_summaries is supplied:
- The matching activity-date summary is required.
- Its totalKg must match today_total_kg.
- Its dailyBudgetKg is used as the applicable historical budget.
- Its logCount is used to determine whether activity was logged.
- Streak is recalculated from the daily summaries.

lastActivityDate:
- The current implementation does not read lastActivityDate.
- Streak calculation uses daily_summaries and as_of_date instead.

Timezone:
- The backend should provide as_of_date using Asia/Kolkata local time.
- If omitted, the function defaults to the Python host's date.today(), which should not be relied upon for production timezone handling.

Badges:
- First Log
- Under Budget Hero
- 3-Day Green Streak
- Plant-Powered Day

Previously earned badges are preserved.

Errors:
- Invalid or inconsistent inputs raise ValueError.
- The function returns a dictionary on success, not a structured error object.

## 7. Backward compatibility

evaluate_progress retains a legacy fallback when daily_summaries is not supplied. In that mode it uses user_data.dailyBudgetKg, user_data.todayLogCount and user_data.streak.

The recommended integration contract is to supply daily_summaries and as_of_date explicitly.

## 8. Test instructions

From the package root:

    python -m unittest discover -s tests -v

Test coverage:
- Carbon engine: 27 tests.
- Gamification: 23 tests.
- Total: 50 tests.

## 9. Important integration notes

- Carbon Interface integration is pending.
- Local carbon factors are the current calculation method.
- International flight calculations are unsupported.
- Backend should supply updated historical summaries and the Asia/Kolkata as_of_date.
- No private credentials or virtual environment are included.
