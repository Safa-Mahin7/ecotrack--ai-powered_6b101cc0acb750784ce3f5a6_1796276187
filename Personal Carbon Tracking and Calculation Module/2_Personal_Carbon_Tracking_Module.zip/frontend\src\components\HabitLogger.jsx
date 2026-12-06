import React, { useState } from "react";

const ACTIVITY_OPTIONS = {
  transport: [
    { value: "car_petrol", label: "Petrol Car", unit: "km" },
    { value: "car_diesel", label: "Diesel Car", unit: "km" },
    { value: "bus", label: "Bus", unit: "km" },
    { value: "train", label: "Train", unit: "km" },
    { value: "flight", label: "Flight", unit: "km" },
    { value: "bike_walk", label: "Walking / Cycling", unit: "km" },
  ],
  food: [
    { value: "beef", label: "Beef", unit: "meals" },
    { value: "chicken", label: "Chicken", unit: "meals" },
    { value: "vegetarian", label: "Vegetarian", unit: "meals" },
    { value: "vegan", label: "Vegan", unit: "meals" },
    { value: "dairy", label: "Dairy-based", unit: "meals" },
  ],
  energy: [
    { value: "electricity", label: "Electricity", unit: "kWh" },
    { value: "lpg_gas", label: "LPG Gas", unit: "kg" },
  ],
};

const CATEGORIES = [
  { value: "transport", label: "Transport" },
  { value: "food", label: "Food" },
  { value: "energy", label: "Energy" },
];

function getTodayDate() {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, "0");
  const day = String(today.getDate()).padStart(2, "0");

  return `${year}-${month}-${day}`;
}

export default function HabitLogger({ onSubmit, loading = false }) {
  const [category, setCategory] = useState("transport");
  const [activityType, setActivityType] = useState("car_petrol");
  const [value, setValue] = useState("");
  const [date, setDate] = useState(getTodayDate());
  const [error, setError] = useState("");

  const selectedActivity = ACTIVITY_OPTIONS[category].find(
    (activity) => activity.value === activityType
  );

  const handleCategoryChange = (event) => {
    const selectedCategory = event.target.value;

    setCategory(selectedCategory);
    setActivityType(ACTIVITY_OPTIONS[selectedCategory][0].value);
    setValue("");
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError("");

    const numericValue = Number(value);

    if (!value.trim() || !Number.isFinite(numericValue) || numericValue <= 0) {
      setError("Please enter a valid value greater than zero.");
      return;
    }

    if (!date) {
      setError("Please select a date.");
      return;
    }

    const formData = {
      category,
      activityType,
      value: numericValue,
      unit: selectedActivity.unit,
      date,
    };

    try {
      if (typeof onSubmit !== "function") {
        throw new Error("The onSubmit handler is not configured.");
      }

      await onSubmit(formData);

      setValue("");
    } catch (submitError) {
      setError(submitError.message || "Unable to save your activity.");
    }
  };

  return (
    <section className="w-full max-w-xl rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">
      <div className="mb-6">
        <h2 className="text-2xl font-bold text-gray-900">
          Log Your Daily Habit
        </h2>
        <p className="mt-1 text-sm text-gray-600">
          Record your activity and track its carbon footprint.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        <div>
          <label
            htmlFor="category"
            className="mb-2 block text-sm font-medium text-gray-800"
          >
            Activity Category
          </label>

          <select
            id="category"
            value={category}
            onChange={handleCategoryChange}
            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-3 text-gray-900 outline-none focus:border-green-600 focus:ring-2 focus:ring-green-100"
          >
            {CATEGORIES.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="activityType"
            className="mb-2 block text-sm font-medium text-gray-800"
          >
            Specific Activity
          </label>

          <select
            id="activityType"
            value={activityType}
            onChange={(event) => {
              setActivityType(event.target.value);
              setValue("");
              setError("");
            }}
            className="w-full rounded-lg border border-gray-300 bg-white px-3 py-3 text-gray-900 outline-none focus:border-green-600 focus:ring-2 focus:ring-green-100"
          >
            {ACTIVITY_OPTIONS[category].map((activity) => (
              <option key={activity.value} value={activity.value}>
                {activity.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="value"
            className="mb-2 block text-sm font-medium text-gray-800"
          >
            Amount ({selectedActivity.unit})
          </label>

          <input
            id="value"
            type="number"
            min="0"
            step="any"
            value={value}
            onChange={(event) => setValue(event.target.value)}
            placeholder={`Enter amount in ${selectedActivity.unit}`}
            className="w-full rounded-lg border border-gray-300 px-3 py-3 text-gray-900 outline-none focus:border-green-600 focus:ring-2 focus:ring-green-100"
          />
        </div>

        <div>
          <label
            htmlFor="date"
            className="mb-2 block text-sm font-medium text-gray-800"
          >
            Activity Date
          </label>

          <input
            id="date"
            type="date"
            value={date}
            max={getTodayDate()}
            onChange={(event) => setDate(event.target.value)}
            className="w-full rounded-lg border border-gray-300 px-3 py-3 text-gray-900 outline-none focus:border-green-600 focus:ring-2 focus:ring-green-100"
          />
        </div>

        {error && (
          <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={loading}
          className="w-full rounded-lg bg-green-700 px-4 py-3 font-semibold text-white transition hover:bg-green-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? "Saving Activity..." : "Log Activity"}
        </button>
      </form>
    </section>
  );
}
