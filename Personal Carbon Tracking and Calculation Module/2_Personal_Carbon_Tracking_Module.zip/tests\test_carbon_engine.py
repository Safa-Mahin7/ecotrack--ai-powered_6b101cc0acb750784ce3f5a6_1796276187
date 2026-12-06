import unittest

from backend.carbon_engine import calculate_co2, get_activity_unit


class TestCarbonCalculations(unittest.TestCase):

    def test_petrol_car(self):
        self.assertEqual(calculate_co2("transport", "car_petrol", 15), 2.88)

    def test_diesel_car(self):
        self.assertEqual(calculate_co2("transport", "car_diesel", 10), 1.70)

    def test_bus(self):
        self.assertEqual(calculate_co2("transport", "bus", 20), 0.30)

    def test_train(self):
        self.assertEqual(calculate_co2("transport", "train", 50), 0.39)

    def test_domestic_flight(self):
        self.assertEqual(
            calculate_co2("transport", "flight", 100, flight_type="domestic"),
            12.10
        )

    def test_walking(self):
        self.assertEqual(calculate_co2("transport", "bike_walk", 5), 0.0)

    def test_all_food_factors(self):
        expected = {
            "beef": 21.00,
            "chicken": 2.88,
            "vegetarian": 1.74,
            "vegan": 1.10,
            "dairy": 1.60
        }
        for activity, result in expected.items():
            with self.subTest(activity=activity):
                self.assertEqual(calculate_co2("food", activity, 2), result)

    def test_electricity(self):
        self.assertEqual(calculate_co2("energy", "electricity", 3), 2.03)

    def test_lpg(self):
        self.assertEqual(calculate_co2("energy", "lpg_gas", 2), 6.00)

    def test_car_occupancy(self):
        self.assertEqual(
            calculate_co2("transport", "car_petrol", 15, occupants=2),
            1.44
        )
        self.assertEqual(
            calculate_co2("transport", "car_petrol", 15, occupants=4),
            0.72
        )

    def test_occupancy_does_not_change_bus_emissions(self):
        self.assertEqual(
            calculate_co2("transport", "bus", 20, occupants=4),
            0.30
        )

    def test_activity_names_are_case_and_whitespace_tolerant(self):
        self.assertEqual(calculate_co2(" FOOD ", " VEGAN ", 2), 1.10)

    def test_activity_units(self):
        self.assertEqual(get_activity_unit("transport", "bus"), "km")
        self.assertEqual(get_activity_unit("food", "vegan"), "meals")
        self.assertEqual(get_activity_unit("energy", "electricity"), "kWh")
        self.assertEqual(get_activity_unit("energy", "lpg_gas"), "kg")

    def test_zero_value_is_allowed(self):
        self.assertEqual(calculate_co2("food", "vegan", 0), 0.0)

    def test_invalid_category_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("invalid", "car_petrol", 10)

    def test_unknown_activity_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("transport", "unknown", 10)

    def test_non_string_category_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2(None, "car_petrol", 10)

    def test_non_string_activity_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("transport", None, 10)

    def test_negative_value_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("food", "beef", -2)

    def test_non_numeric_value_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("food", "beef", "hello")

    def test_boolean_value_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("food", "beef", True)

    def test_non_finite_values_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    calculate_co2("food", "beef", value)

    def test_invalid_occupants_are_rejected(self):
        for occupants in (0, -1, 1.5, True):
            with self.subTest(occupants=occupants):
                with self.assertRaises(ValueError):
                    calculate_co2(
                        "transport", "car_petrol", 10,
                        occupants=occupants
                    )

    def test_missing_flight_type_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2("transport", "flight", 100)

    def test_international_flight_is_unsupported(self):
        with self.assertRaises(ValueError):
            calculate_co2(
                "transport", "flight", 100,
                flight_type="international"
            )

    def test_invalid_flight_type_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2(
                "transport", "flight", 100,
                flight_type="regional"
            )

    def test_flight_type_on_non_flight_activity_is_rejected(self):
        with self.assertRaises(ValueError):
            calculate_co2(
                "transport", "bus", 20,
                flight_type="domestic"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
