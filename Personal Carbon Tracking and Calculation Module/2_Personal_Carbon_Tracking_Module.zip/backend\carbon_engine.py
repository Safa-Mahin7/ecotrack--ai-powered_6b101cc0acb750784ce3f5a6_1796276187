"""
EcoTrack - Carbon Calculation Engine

Calculates estimated greenhouse gas emissions from daily activities.

Transport factors:
- Petrol/diesel cars: kg CO2e per vehicle-km.
- Bus/train/domestic flight: kg CO2 per passenger-km.
- Walking/cycling: operational emissions only.

Food factors: kg CO2e per meal.
Electricity: kg CO2 per kWh.
LPG: kg CO2 per kg.
"""

import math


# Documented fallback estimates from emission_factors.md.
EMISSION_FACTORS = {
    "transport": {
        "car_petrol": 0.192,
        "car_diesel": 0.170,
        "bus": 0.015161,
        "train": 0.007837,
        "flight": 0.121,
        "bike_walk": 0.0
    },
    "food": {
        "beef": 10.50,
        "chicken": 1.44,
        "vegetarian": 0.87,
        "vegan": 0.55,
        "dairy": 0.80
    },
    "energy": {
        "electricity": 0.675,
        "lpg_gas": 3.0
    }
}


ACTIVITY_UNITS = {
    "transport": "km",
    "food": "meals",
    "energy": {
        "electricity": "kWh",
        "lpg_gas": "kg"
    }
}


CAR_ACTIVITIES = ("car_petrol", "car_diesel")


def get_activity_unit(category, activity_type):
    """Return the expected input unit for an activity."""

    if not isinstance(category, str):
        raise ValueError("Category must be a string")

    if not isinstance(activity_type, str):
        raise ValueError("Activity type must be a string")

    category = category.strip().lower()
    activity_type = activity_type.strip().lower()

    if category not in EMISSION_FACTORS:
        raise ValueError(f"Invalid category: {category}")

    if activity_type not in EMISSION_FACTORS[category]:
        raise ValueError(f"Unsupported activity: {activity_type}")

    if category == "energy":
        return ACTIVITY_UNITS["energy"][activity_type]

    return ACTIVITY_UNITS[category]


def calculate_co2(
    category,
    activity_type,
    value,
    occupants=1,
    flight_type=None
):
    """
    Calculate estimated emissions for a user's activity.

    Args:
        category (str): transport, food, or energy.
        activity_type (str): Specific activity.
        value (float): Distance, meals, or energy consumed.
        occupants (int): Total people in the car, including the user.
        flight_type (str): domestic or international for flights.

    Returns:
        float: Estimated emissions in kg CO2 or kg CO2e.

    Raises:
        ValueError: If inputs are invalid or an activity is unsupported.
    """

    if not isinstance(category, str):
        raise ValueError("Category must be a string")

    if not isinstance(activity_type, str):
        raise ValueError("Activity type must be a string")

    category = category.strip().lower()
    activity_type = activity_type.strip().lower()

    get_activity_unit(category, activity_type)

    if isinstance(value, bool):
        raise ValueError("Activity value must be a number")

    try:
        value = float(value)
    except (TypeError, ValueError):
        raise ValueError("Activity value must be a number")

    if not math.isfinite(value):
        raise ValueError("Activity value must be finite")

    if value < 0:
        raise ValueError("Activity value cannot be negative")

    if (
        isinstance(occupants, bool)
        or not isinstance(occupants, int)
        or occupants <= 0
    ):
        raise ValueError("Occupants must be a positive integer")

    if category == "transport" and activity_type == "flight":
        if not isinstance(flight_type, str):
            raise ValueError(
                "Flight type is required: domestic or international"
            )

        flight_type = flight_type.strip().lower()

        if flight_type == "international":
            raise ValueError(
                "International flight calculations are not currently supported"
            )

        if flight_type != "domestic":
            raise ValueError(
                "Flight type must be domestic or international"
            )

    elif flight_type is not None:
        raise ValueError(
            "Flight type can only be provided for flight activities"
        )

    emission_factor = EMISSION_FACTORS[category][activity_type]

    if category == "transport" and activity_type in CAR_ACTIVITIES:
        emission_factor = emission_factor / occupants

    co2_kg = value * emission_factor

    return round(co2_kg, 2)


if __name__ == "__main__":
    print("EcoTrack Carbon Engine")
    print("----------------------")

    test_activities = [
        ("transport", "car_petrol", 15),
        ("transport", "car_diesel", 10),
        ("transport", "bus", 20),
        ("transport", "train", 50),
        ("transport", "flight", 100),
        ("transport", "bike_walk", 5),
        ("food", "beef", 2),
        ("food", "chicken", 2),
        ("food", "vegetarian", 2),
        ("food", "vegan", 2),
        ("food", "dairy", 2),
        ("energy", "electricity", 3),
        ("energy", "lpg_gas", 2)
    ]

    for category, activity, value in test_activities:
        if activity == "flight":
            result = calculate_co2(
                category, activity, value, flight_type="domestic"
            )
        else:
            result = calculate_co2(category, activity, value)

        unit = get_activity_unit(category, activity)

        print(
            f"{activity}: {result} kg "
            f"(input: {value} {unit})"
        )
