
import { useState, useEffect, useRef } from "react";
import { onAuthStateChanged, signOut } from "firebase/auth";
import { auth } from "./firebase";
import AuthScreen from "./AuthScreen";
import {
  PieChart, Pie, Cell, Tooltip, Legend,
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid,
} from "recharts";

const menuItems = [
  "Dashboard",
  "Daily Habits",
  "Carbon Footprint",
  "Carbon Budget",
  "Achievements",
  "Reports",
  "Eco Recommendations",
];

const COLORS = ["#16a34a", "#0ea5e9", "#f59e0b", "#a855f7"];

const getLocalDateString = (date = new Date()) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

const CATEGORY_LABELS = {
  transport: "Transport",
  food: "Food",
  energy: "Energy",
  general: "General",
};

const formatCategoryLabel = (category) => {
  if (!category) return "Other";
  const key = String(category).toLowerCase();
  return CATEGORY_LABELS[key] || key.charAt(0).toUpperCase() + key.slice(1);
};

const activityOptions = {
  car_petrol: { label: "Petrol Car", category: "transport", unit: "km" },
  car_diesel: { label: "Diesel Car", category: "transport", unit: "km" },
  bus: { label: "Bus", category: "transport", unit: "km" },
  train: { label: "Train", category: "transport", unit: "km" },
  flight: {
    label: "Flight (Domestic)",
    category: "transport",
    unit: "km",
    flightType: "domestic",
  },
  bike_walk: { label: "Bicycle / Walking", category: "transport", unit: "km" },
  beef: { label: "Beef", category: "food", unit: "meals" },
  chicken: { label: "Chicken", category: "food", unit: "meals" },
  vegetarian: { label: "Vegetarian", category: "food", unit: "meals" },
  vegan: { label: "Vegan", category: "food", unit: "meals" },
  dairy: { label: "Dairy", category: "food", unit: "meals" },
  electricity: { label: "Electricity", category: "energy", unit: "kWh" },
  lpg_gas: { label: "LPG Gas", category: "energy", unit: "kg" },
};

const weeklyData = [
  { day: "Mon", emissions: 3.2 },
  { day: "Tue", emissions: 4.1 },
  { day: "Wed", emissions: 3.5 },
  { day: "Thu", emissions: 2.9 },
  { day: "Fri", emissions: 4.3 },
  { day: "Sat", emissions: 3.1 },
  { day: "Sun", emissions: 3.4 },
];

const achievements = [
  { title: "First Log", icon: "🌱" },
  { title: "Under Budget Hero", icon: "🛡️" },
  { title: "3-Day Green Streak", icon: "🔥" },
  { title: "Plant-Powered Day", icon: "🥗" },
];

function StatCard({ icon, title, value, subtitle }) {
  return (
    <div className="rounded-2xl border border-gray-100 bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <p className="text-sm font-medium text-gray-500">{title}</p>
        <span className="text-2xl">{icon}</span>
      </div>
      <p className="text-2xl font-bold text-gray-800">{value}</p>
      <p className="mt-1 text-xs text-gray-500">{subtitle}</p>
    </div>
  );
}

function EcoTrackDashboard({ user, onLogout }) {
  const [activePage, setActivePage] = useState("Dashboard");
  const [activities, setActivities] = useState([]);
  const [completedRecommendations, setCompletedRecommendations] = useState([]);
  const [recommendationFilter, setRecommendationFilter] = useState("All");
  const [apiRecommendations, setApiRecommendations] = useState([]);
  const [recommendationsLoading, setRecommendationsLoading] = useState(false);
  const [recommendationsError, setRecommendationsError] = useState(null);
  const [recommendationsReloadTick, setRecommendationsReloadTick] = useState(0);

  const [apiReady, setApiReady] = useState(false);
  const [profileLoading, setProfileLoading] = useState(false);
  const [profileError, setProfileError] = useState(null);
  const [profileReloadTick, setProfileReloadTick] = useState(0);

  const [dashboardData, setDashboardData] = useState(null);
  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [dashboardError, setDashboardError] = useState(null);
  const [dashboardReloadTick, setDashboardReloadTick] = useState(0);

  const [logFilterFrom, setLogFilterFrom] = useState("");
  const [logFilterTo, setLogFilterTo] = useState("");
  const [logsError, setLogsError] = useState(null);

  const [budgetInput, setBudgetInput] = useState("");
  const [budgetSaving, setBudgetSaving] = useState(false);
  const [budgetMessage, setBudgetMessage] = useState(null);

  const [activitySubmitting, setActivitySubmitting] = useState(false);
  const idempotencyKeyRef = useRef(null);

  useEffect(() => {
    const initializeProfile = async () => {
      setProfileLoading(true);
      setProfileError(null);

      try {
        const token = await user.getIdToken();
        const baseUrl = import.meta.env.VITE_API_BASE_URL;

        const headers = {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        };

        const today = getLocalDateString();

        const checkResponse = await fetch(
          `${baseUrl}/api/dashboard?date=${today}`,
          { headers }
        );

        if (checkResponse.status === 404) {
          const setupResponse = await fetch(
            `${baseUrl}/api/user/setup`,
            {
              method: "POST",
              headers,
              body: JSON.stringify({
                name: user.displayName || "EcoTrack User",
                dailyBudgetKg: 5,
              }),
            }
          );

          if (!setupResponse.ok) {
            throw new Error("Could not create your EcoTrack profile.");
          }
        } else if (!checkResponse.ok) {
          throw new Error("Could not load your EcoTrack profile.");
        }

        setApiReady(true);
        console.log("EcoTrack profile is ready.");
      } catch (error) {
        console.error("Profile initialization failed:", error);
        setProfileError(error.message || "Could not load your EcoTrack profile.");
      } finally {
        setProfileLoading(false);
      }
    };

    initializeProfile();
  }, [user, profileReloadTick]);

  useEffect(() => {
    if (!apiReady || !user) return;

    const loadActivities = async () => {
      setDashboardLoading(true);
      setDashboardError(null);
      setLogsError(null);

      try {
        const token = await user.getIdToken();
        const baseUrl = import.meta.env.VITE_API_BASE_URL;
        const today = getLocalDateString();

        const logsParams = new URLSearchParams();
        if (logFilterFrom) logsParams.set("from", logFilterFrom);
        if (logFilterTo) logsParams.set("to", logFilterTo);
        const logsQuery = logsParams.toString();
        const logsUrl = `${baseUrl}/api/logs${logsQuery ? `?${logsQuery}` : ""}`;

        const [dashboardResponse, logsResponse] = await Promise.all([
          fetch(`${baseUrl}/api/dashboard?date=${today}`, {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }),
          fetch(logsUrl, {
            headers: {
              Authorization: `Bearer ${token}`,
            },
          }),
        ]);

        if (!dashboardResponse.ok) {
          throw new Error("Could not load dashboard data.");
        }

        const dashboardResult = await dashboardResponse.json();
        setDashboardData(dashboardResult);
        setBudgetInput((previous) =>
          previous === "" && dashboardResult.dailyBudgetKg !== undefined
            ? String(dashboardResult.dailyBudgetKg)
            : previous
        );

        if (!logsResponse.ok) {
          const logsErrorData = await logsResponse.json().catch(() => ({}));
          throw new Error(
            logsErrorData.error || "Could not load activity history."
          );
        }

        const logsResult = await logsResponse.json();
        const mappedLogs = (Array.isArray(logsResult.logs) ? logsResult.logs : []).map(
          (item) => {
            const recordId = item.logId || item.id;
            return {
              id: recordId,
              logId: recordId,
              activityType: item.activityType,
              activity:
                activityOptions[item.activityType]?.label || item.activityType,
              category: formatCategoryLabel(item.category),
              rawCategory: item.category,
              quantity: item.value,
              value: item.value,
              unit: item.unit,
              date: item.date,
              co2Kg: item.co2Kg,
              ...(item.occupants !== undefined
                ? { occupants: item.occupants }
                : {}),
              ...(item.flight_type !== undefined
                ? { flight_type: item.flight_type }
                : {}),
            };
          }
        );

        setActivities(mappedLogs);
      } catch (error) {
        console.error("Activity history loading failed:", error);
        setDashboardError(
          error.message || "Could not load dashboard and activity data."
        );
        setLogsError(error.message || "Could not load activity history.");
      } finally {
        setDashboardLoading(false);
      }
    };

    loadActivities();
  }, [apiReady, user, dashboardReloadTick, logFilterFrom, logFilterTo]);

  useEffect(() => {
    if (!apiReady || !user) return;

    const loadRecommendations = async () => {
      setRecommendationsLoading(true);
      setRecommendationsError(null);

      try {
        const token = await user.getIdToken();

        const response = await fetch(
          `${import.meta.env.VITE_API_BASE_URL}/api/recommendations`,
          {
            method: "POST",
            headers: {
              Authorization: `Bearer ${token}`,
              "Content-Type": "application/json",
            },
            body: JSON.stringify({
              date: getLocalDateString(),
            }),
          }
        );

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.error || "Could not load recommendations.");
        }

        setApiRecommendations(
          (data.recommendations || []).map((item, index) => {
            const categoryKey = String(item.category || "general").toLowerCase();
            return {
              ...item,
              category: formatCategoryLabel(categoryKey),
              id: item.id || `${categoryKey}-${item.title || index}`,
              icon:
                categoryKey === "transport" ? "🚌" :
                categoryKey === "energy" ? "💡" :
                categoryKey === "food" ? "🥗" : "🌱",
              impact: item.impact || "Medium",
              savings:
                item.savedKg > 0
                  ? `~${Number(item.savedKg).toFixed(2)} kg CO₂e`
                  : "Personalized estimate unavailable",
            };
          })
        );
      } catch (error) {
        console.error("Recommendation loading failed:", error);
        setRecommendationsError(error.message || "Could not load recommendations.");
        setApiRecommendations([]);
      } finally {
        setRecommendationsLoading(false);
      }
    };

    loadRecommendations();
  }, [apiReady, user, recommendationsReloadTick]);

  const [formData, setFormData] = useState({
    activityType: "bus",
    quantity: "",
    date: getLocalDateString(),
    occupants: "",
  });

  const selectedActivity = activityOptions[formData.activityType];
  const isCarActivity =
    formData.activityType === "car_petrol" ||
    formData.activityType === "car_diesel";

  const handleInputChange = (event) => {
    const { name, value } = event.target;
    idempotencyKeyRef.current = null;

    if (name === "activityType") {
      const nextIsCar = value === "car_petrol" || value === "car_diesel";
      setFormData((previous) => ({
        ...previous,
        activityType: value,
        occupants: nextIsCar ? previous.occupants : "",
      }));
      return;
    }

    setFormData((previous) => ({ ...previous, [name]: value }));
  };

  const addActivity = async (event) => {
    event.preventDefault();

    if (activitySubmitting) return;

    if (!formData.quantity || Number(formData.quantity) <= 0) {
      alert("Please enter a valid quantity.");
      return;
    }

    const trimmedOccupants = String(formData.occupants ?? "").trim();
    if (isCarActivity && trimmedOccupants !== "") {
      const parsedOccupants = Number(trimmedOccupants);
      if (!Number.isInteger(parsedOccupants) || parsedOccupants < 1) {
        alert("Occupants must be a whole number of 1 or more.");
        return;
      }
    }

    if (!apiReady) {
      alert("Your EcoTrack profile is not ready. Please try again.");
      return;
    }

    const activityDate = formData.date;
    const today = getLocalDateString();

    if (!idempotencyKeyRef.current) {
      idempotencyKeyRef.current =
        typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
          ? crypto.randomUUID()
          : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
    }

    setActivitySubmitting(true);

    try {
      const token = await user.getIdToken();

      const payload = {
        category: selectedActivity.category,
        activityType: formData.activityType,
        value: Number(formData.quantity),
        unit: selectedActivity.unit,
        date: activityDate,
      };

      if (isCarActivity && trimmedOccupants !== "") {
        payload.occupants = Number(trimmedOccupants);
      }

      if (selectedActivity.flightType) {
        payload.flight_type = selectedActivity.flightType;
      }

      const response = await fetch(
        `${import.meta.env.VITE_API_BASE_URL}/api/logs`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
            "Idempotency-Key": idempotencyKeyRef.current,
          },
          body: JSON.stringify(payload),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.error || data.message || "Could not save activity."
        );
      }

      idempotencyKeyRef.current = null;

      const newActivity = {
        id: data.logId,
        logId: data.logId,
        activityType: formData.activityType,
        activity: selectedActivity.label,
        category: formatCategoryLabel(selectedActivity.category),
        rawCategory: selectedActivity.category,
        quantity: Number(formData.quantity),
        value: Number(formData.quantity),
        unit: selectedActivity.unit,
        date: activityDate,
        co2Kg: data.co2Kg,
        ...(payload.occupants !== undefined
          ? { occupants: payload.occupants }
          : {}),
        ...(payload.flight_type !== undefined
          ? { flight_type: payload.flight_type }
          : {}),
      };

      setActivities((previous) => [newActivity, ...previous]);

      if (activityDate === today) {
        setDashboardData((previous) => {
          const prevBreakdown = previous?.breakdown || {};
          const updatedCategoryTotal =
            Number(prevBreakdown[selectedActivity.category] || 0) +
            Number(data.co2Kg || 0);

          return {
            ...(previous || {}),
            dailyTotalKg: Number(
              data.dailyTotalKg ?? previous?.dailyTotalKg ?? 0
            ),
            dailyBudgetKg: Number(
              data.dailyBudgetKg ?? previous?.dailyBudgetKg ?? 0
            ),
            streak: Number(data.streak ?? previous?.streak ?? 0),
            breakdown: {
              ...prevBreakdown,
              [selectedActivity.category]: Number(
                updatedCategoryTotal.toFixed(4)
              ),
            },
            history: [
              {
                id: data.logId,
                logId: data.logId,
                category: selectedActivity.category,
                activityType: formData.activityType,
                value: Number(formData.quantity),
                unit: selectedActivity.unit,
                date: activityDate,
                co2Kg: data.co2Kg,
                ...(payload.occupants !== undefined
                  ? { occupants: payload.occupants }
                  : {}),
                ...(payload.flight_type !== undefined
                  ? { flight_type: payload.flight_type }
                  : {}),
              },
              ...(previous?.history || []),
            ],
            badges:
              Array.isArray(data.newBadges) && data.newBadges.length > 0
                ? [...(previous?.badges || []), ...data.newBadges]
                : previous?.badges || [],
          };
        });

        setRecommendationsReloadTick((tick) => tick + 1);
      }

      setDashboardReloadTick((tick) => tick + 1);

      setFormData({
        activityType: "bus",
        quantity: "",
        date: getLocalDateString(),
        occupants: "",
      });

      alert(
        `Activity saved! CO₂ emitted: ${Number(data.co2Kg).toFixed(2)} kg`
      );
    } catch (error) {
      console.error("Activity save failed:", error);
      alert(error.message);
    } finally {
      setActivitySubmitting(false);
    }
  };

  const updateDailyBudget = async (event) => {
    event.preventDefault();
    setBudgetMessage(null);

    const parsedBudget = Number(budgetInput);
    if (!Number.isFinite(parsedBudget) || parsedBudget <= 0 || parsedBudget > 1000) {
      setBudgetMessage({
        type: "error",
        text: "Please enter a valid daily budget between 0.01 and 1000 kg.",
      });
      return;
    }

    if (!apiReady) {
      setBudgetMessage({
        type: "error",
        text: "Your EcoTrack profile is not ready yet. Please try again.",
      });
      return;
    }

    setBudgetSaving(true);

    try {
      const token = await user.getIdToken();
      const response = await fetch(
        `${import.meta.env.VITE_API_BASE_URL}/api/user/setup`,
        {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            name: dashboardData?.name || user.displayName || "EcoTrack User",
            dailyBudgetKg: parsedBudget,
          }),
        }
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.error || data.message || "Could not update daily carbon budget."
        );
      }

      const updatedBudget = Number(
        data.user?.dailyBudgetKg ?? data.dailyBudgetKg ?? parsedBudget
      );

      setDashboardData((previous) => ({
        ...(previous || {
          dailyTotalKg: 0,
          streak: 0,
          breakdown: {},
          history: [],
          badges: [],
        }),
        ...(data.user?.name ? { name: data.user.name } : {}),
        dailyBudgetKg: updatedBudget,
      }));
      setBudgetInput(String(updatedBudget));
      setBudgetMessage({
        type: "success",
        text: `Daily carbon budget updated to ${updatedBudget.toFixed(2)} kg CO₂e.`,
      });
    } catch (error) {
      console.error("Daily budget update failed:", error);
      setBudgetMessage({
        type: "error",
        text: error.message || "Could not update daily carbon budget.",
      });
    } finally {
      setBudgetSaving(false);
    }
  };


  const toggleRecommendation = (id) => {
    setCompletedRecommendations((previous) =>
      previous.includes(id)
        ? previous.filter((item) => item !== id)
        : [...previous, id]
    );
  };

  const actualCategoryData = Object.values(
    activities.reduce((result, activity) => {
      const category = formatCategoryLabel(activity.category);

      if (!result[category]) {
        result[category] = { name: category, value: 0 };
      }

      result[category].value += Number(activity.co2Kg || 0);

      return result;
    }, {})
  ).map((item) => ({
    ...item,
    value: Number(item.value.toFixed(2)),
  }));

  const actualTotalEmissions = actualCategoryData.reduce(
    (sum, item) => sum + item.value,
    0
  );

  const recordedDaysCount = new Set(
    activities.map((item) => item.date).filter(Boolean)
  ).size;

  const actualDailyAverage =
    recordedDaysCount > 0 ? actualTotalEmissions / recordedDaysCount : 0;

  const highestCategory =
    actualCategoryData.length > 0
      ? actualCategoryData.reduce((highest, item) =>
          item.value > highest.value ? item : highest
        )
      : null;

  const actualDailySummary = Object.values(
    activities.reduce((result, activity) => {
      const activityDate = activity.date || "Unknown";

      if (!result[activityDate]) {
        result[activityDate] = { date: activityDate, emissions: 0 };
      }

      result[activityDate].emissions += Number(activity.co2Kg || 0);

      return result;
    }, {})
  ).map((item) => ({
    ...item,
    emissions: Number(item.emissions.toFixed(2)),
  }));

  const downloadReport = () => {
    const rows = [
      ["EcoTrack Report"],
      ["Total Emissions (kg CO2e)", actualTotalEmissions.toFixed(2)],
      [],
      ["Category Summary"],
      ["Category", "Emissions (kg CO2e)"],
      ...(actualCategoryData.length > 0
        ? actualCategoryData.map((item) => [item.name, item.value.toFixed(2)])
        : [["No recorded activities", "0.00"]]),
      [],
      ["Daily Emissions Summary"],
      ["Date", "Emissions (kg CO2e)"],
      ...(actualDailySummary.length > 0
        ? actualDailySummary.map((item) => [
            item.date,
            item.emissions.toFixed(2),
          ])
        : [["No recorded activities", "0.00"]]),
      [],
      ["Recorded Activities"],
      [
        "Category",
        "Activity",
        "Quantity",
        "Unit",
        "Emissions (kg CO2e)",
        "Date",
        "Occupants",
        "Flight Type",
      ],
      ...activities.map((item) => [
        item.category,
        item.activity,
        item.quantity,
        item.unit,
        Number(item.co2Kg ?? 0).toFixed(2),
        item.date,
        item.occupants ?? "",
        item.flight_type ?? "",
      ]),
    ];

    const csvContent = rows
      .map((row) =>
        row.map((value) => `"${String(value ?? "").replace(/"/g, '""')}"`).join(",")
      )
      .join("\n");

    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "EcoTrack_Report.csv";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const dailyTotalKg = Number(dashboardData?.dailyTotalKg ?? 0);
  const dailyBudgetKg = Number(dashboardData?.dailyBudgetKg ?? 0);
  const dailyRemainingKg = Math.max(0, dailyBudgetKg - dailyTotalKg);
  const dailyUsageRatio =
    dailyBudgetKg > 0 ? (dailyTotalKg / dailyBudgetKg) * 100 : 0;
  const dailyUsagePercent = Math.min(100, dailyUsageRatio);
  const isOverBudget = dailyBudgetKg > 0 && dailyTotalKg > dailyBudgetKg;

  const renderDashboard = () => (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-800">Welcome to EcoTrack! 🌱</h2>
        <p className="mt-1 text-gray-500">Monitor your environmental impact and build greener habits.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          icon="🌍"
          title="Daily Emissions"
          value={dashboardData ? `${dailyTotalKg.toFixed(2)} kg` : "—"}
          subtitle="Today's actual carbon emissions"
        />
        <StatCard
          icon="🎯"
          title="Carbon Budget"
          value={dashboardData ? `${dailyBudgetKg.toFixed(2)} kg` : "—"}
          subtitle="Your daily carbon budget"
        />
        <StatCard
          icon="🔥"
          title="Green Streak"
          value={dashboardData ? `${dashboardData.streak ?? 0} days` : "—"}
          subtitle="Your current green streak"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl bg-white p-6 shadow-sm">
          <h3 className="mb-4 text-lg font-semibold text-gray-800">Carbon Budget Progress</h3>
          <div className="mb-2 flex justify-between text-sm">
            <span className="text-gray-500">Daily usage</span>
            <span
              className={`font-semibold ${
                isOverBudget ? "text-red-600" : "text-green-700"
              }`}
            >
              {dailyBudgetKg > 0 ? `${dailyUsageRatio.toFixed(1)}%` : "0.0%"}
            </span>
          </div>
          <div className="h-3 overflow-hidden rounded-full bg-gray-100">
            <div
              className={`h-full rounded-full ${
                isOverBudget ? "bg-red-500" : "bg-green-600"
              }`}
              style={{ width: `${dailyUsagePercent}%` }}
            />
          </div>
          <p
            className={`mt-3 text-sm ${
              isOverBudget ? "font-medium text-red-600" : "text-gray-500"
            }`}
          >
            {!dashboardData
              ? "Loading your daily carbon budget..."
              : dailyBudgetKg <= 0
                ? "No daily carbon budget configured yet. Set one in Carbon Budget."
                : isOverBudget
                  ? `Warning: You have exceeded your daily carbon budget by ${(
                      dailyTotalKg - dailyBudgetKg
                    ).toFixed(2)} kg CO₂e.`
                  : `You are within your daily carbon budget (${dailyRemainingKg.toFixed(
                      2
                    )} kg CO₂e remaining). Keep going!`}
          </p>
        </div>

        <div className="rounded-2xl bg-white p-6 shadow-sm">
          <h3 className="mb-4 text-lg font-semibold text-gray-800">Quick Actions</h3>
          <div className="grid grid-cols-2 gap-3">
            {[
              ["➕", "Add Activity", "Daily Habits"],
              ["📊", "View Footprint", "Carbon Footprint"],
              ["🏆", "Achievements", "Achievements"],
              ["💡", "Get Tips", "Eco Recommendations"],
            ].map(([icon, label, page]) => (
              <button
                key={label}
                onClick={() => setActivePage(page)}
                className="rounded-xl border border-gray-100 p-4 text-left transition hover:border-green-300 hover:bg-green-50"
              >
                <span className="text-xl">{icon}</span>
                <p className="mt-2 text-sm font-semibold text-gray-700">{label}</p>
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-2xl bg-green-50 p-6">
        <h3 className="font-semibold text-green-900">🌿 Small steps make a big difference</h3>
        <p className="mt-2 text-sm text-green-800">
          Track your daily activities, understand your carbon footprint and try simple actions to live more sustainably.
        </p>
      </div>
    </div>
  );

  const renderDailyHabits = () => (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-800">Daily Habits</h2>
        <p className="mt-1 text-gray-500">Record your daily activities.</p>
      </div>

      <form onSubmit={addActivity} className="rounded-2xl bg-white p-6 shadow-sm">
        <h3 className="mb-5 text-lg font-semibold text-gray-800">Add New Activity</h3>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="text-sm font-medium text-gray-700">
            Activity Type
            <select
              name="activityType"
              value={formData.activityType}
              onChange={handleInputChange}
              className="mt-2 w-full rounded-lg border border-gray-200 p-3 outline-none focus:border-green-500"
            >
              {Object.entries(activityOptions).map(([key, item]) => (
                <option key={key} value={key}>{item.label}</option>
              ))}
            </select>
          </label>

          <div className="text-sm font-medium text-gray-700">
            Category and Unit
            <div className="mt-2 rounded-lg border border-gray-200 bg-gray-50 p-3">
              {formatCategoryLabel(selectedActivity.category)} · {selectedActivity.unit}
            </div>
          </div>

          <label className="text-sm font-medium text-gray-700">
            Quantity ({selectedActivity.unit})
            <input
              name="quantity"
              type="number"
              min="0.01"
              step="any"
              value={formData.quantity}
              onChange={handleInputChange}
              placeholder="Enter quantity"
              className="mt-2 w-full rounded-lg border border-gray-200 p-3 outline-none focus:border-green-500"
            />
          </label>

          <label className="text-sm font-medium text-gray-700">
            Date
            <input
              name="date"
              type="date"
              value={formData.date}
              onChange={handleInputChange}
              className="mt-2 w-full rounded-lg border border-gray-200 p-3 outline-none focus:border-green-500"
            />
          </label>

          {isCarActivity && (
            <label className="text-sm font-medium text-gray-700">
              Occupants (optional)
              <input
                name="occupants"
                type="number"
                min="1"
                step="1"
                value={formData.occupants}
                onChange={handleInputChange}
                placeholder="Default: 1"
                className="mt-2 w-full rounded-lg border border-gray-200 p-3 outline-none focus:border-green-500"
              />
            </label>
          )}
        </div>

        {selectedActivity.flightType && (
          <p className="mt-3 text-xs text-gray-500">
            Domestic flights only (international flights are unsupported).
          </p>
        )}

        <button
          type="submit"
          disabled={activitySubmitting || !apiReady}
          className="mt-5 rounded-lg bg-green-600 px-6 py-3 font-semibold text-white transition hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {activitySubmitting ? "Saving..." : "+ Add Activity"}
        </button>
      </form>

      <div className="rounded-2xl bg-white p-6 shadow-sm">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h3 className="text-lg font-semibold text-gray-800">Activity History</h3>
            <p className="text-xs text-gray-500">
              Individual recorded activities from your EcoTrack account.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="text-xs text-gray-600">
              From
              <input
                type="date"
                value={logFilterFrom}
                onChange={(event) => setLogFilterFrom(event.target.value)}
                className="ml-2 rounded-lg border border-gray-200 px-2 py-1.5 text-xs outline-none focus:border-green-500"
              />
            </label>
            <label className="text-xs text-gray-600">
              To
              <input
                type="date"
                value={logFilterTo}
                onChange={(event) => setLogFilterTo(event.target.value)}
                className="ml-2 rounded-lg border border-gray-200 px-2 py-1.5 text-xs outline-none focus:border-green-500"
              />
            </label>
            {(logFilterFrom || logFilterTo) && (
              <button
                type="button"
                onClick={() => {
                  setLogFilterFrom("");
                  setLogFilterTo("");
                }}
                className="rounded-lg border border-gray-200 px-3 py-1.5 text-xs font-medium text-gray-600 hover:bg-gray-50"
              >
                Clear
              </button>
            )}
          </div>
        </div>

        {logsError ? (
          <p className="text-sm text-red-600">{logsError}</p>
        ) : activities.length === 0 ? (
          <p className="text-sm text-gray-500">
            {dashboardLoading
              ? "Loading activity history..."
              : "No recorded activities found."}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b bg-gray-50 text-gray-500">
                <tr>
                  <th className="p-3">Date</th>
                  <th className="p-3">Category</th>
                  <th className="p-3">Activity</th>
                  <th className="p-3">Quantity</th>
                  <th className="p-3">Details</th>
                  <th className="p-3">Emissions</th>
                </tr>
              </thead>
              <tbody>
                {activities.map((item) => {
                  const details = [
                    item.occupants !== undefined
                      ? `${item.occupants} occupant${Number(item.occupants) === 1 ? "" : "s"}`
                      : null,
                    item.flight_type ? `${item.flight_type} flight` : null,
                  ]
                    .filter(Boolean)
                    .join(" · ");

                  return (
                    <tr
                      key={item.logId || item.id}
                      className="border-b last:border-0"
                    >
                      <td className="p-3 text-gray-600">{item.date}</td>
                      <td className="p-3 text-gray-700">{item.category}</td>
                      <td className="p-3 font-medium text-gray-800">{item.activity}</td>
                      <td className="p-3 text-gray-600">
                        {item.value ?? item.quantity} {item.unit}
                      </td>
                      <td className="p-3 text-xs text-gray-500">
                        {details || "—"}
                      </td>
                      <td className="p-3 font-medium text-gray-700">
                        {Number(item.co2Kg ?? 0).toFixed(2)} kg CO₂e
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <p className="text-xs text-gray-400">
        Activities are saved to your EcoTrack account in Firestore and included in your daily emissions summary.
      </p>
    </div>
  );

  const renderCarbonFootprint = () => (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-800">Carbon Footprint</h2>
        <p className="mt-1 text-gray-500">Explore the breakdown of your recorded carbon emissions.</p>
      </div>
      <div className="rounded-2xl bg-white p-6 shadow-sm">
        <h3 className="mb-4 text-lg font-semibold text-gray-800">Carbon Budget Progress</h3>

        <div className="mb-2 flex justify-between text-sm">
          <span className="text-gray-500">Daily usage</span>
          <span
            className={`font-semibold ${
              isOverBudget ? "text-red-600" : "text-green-700"
            }`}
          >
            {dailyBudgetKg > 0 ? `${dailyUsageRatio.toFixed(1)}%` : "0.0%"}
          </span>
        </div>

        <div className="h-3 overflow-hidden rounded-full bg-gray-100">
          <div
            className={`h-full rounded-full ${
              isOverBudget ? "bg-red-500" : "bg-green-600"
            }`}
            style={{ width: `${dailyUsagePercent}%` }}
          />
        </div>

        <p
          className={`mt-3 text-sm ${
            isOverBudget ? "font-medium text-red-600" : "text-gray-500"
          }`}
        >
          {!dashboardData
            ? "Loading your daily carbon budget..."
            : dailyBudgetKg <= 0
              ? "No daily carbon budget configured yet. Set one in Carbon Budget."
              : isOverBudget
                ? `Warning: You have exceeded your daily carbon budget by ${(
                    dailyTotalKg - dailyBudgetKg
                  ).toFixed(2)} kg CO₂e.`
                : "You are within your daily carbon budget. Keep going!"}
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          icon="🌍"
          title="Total Emissions"
          value={`${actualTotalEmissions.toFixed(1)} kg`}
          subtitle="Actual recorded emissions"
        />
        <StatCard
          icon="📅"
          title="Daily Average"
          value={`${actualDailyAverage.toFixed(1)} kg`}
          subtitle={
            recordedDaysCount > 0
              ? `Across ${recordedDaysCount} recorded day${recordedDaysCount > 1 ? "s" : ""}`
              : "No activities recorded"
          }
        />
        <StatCard
          icon="📈"
          title="Highest Category"
          value={highestCategory ? highestCategory.name : "—"}
          subtitle={
            highestCategory
              ? `${highestCategory.value.toFixed(2)} kg CO₂e`
              : "No activities recorded"
          }
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800">Emissions by Category</h3>
          {actualCategoryData.length === 0 || actualTotalEmissions === 0 ? (
            <div className="flex h-72 flex-col items-center justify-center text-center text-gray-500">
              <span className="text-3xl">🌱</span>
              <p className="mt-2 text-sm font-medium text-gray-600">
                {activities.length === 0
                  ? "No activities recorded yet."
                  : "0.0 kg CO₂e recorded so far."}
              </p>
              <p className="mt-1 text-xs text-gray-400">
                Log your daily activities in Daily Habits to see your category breakdown.
              </p>
            </div>
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={actualCategoryData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={90}
                    label
                  >
                    {actualCategoryData.map((entry, index) => (
                      <Cell key={entry.name} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-2xl bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800">Weekly Emissions</h3>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="day" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="emissions" name="Emissions (kg)" fill="#16a34a" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
      <p className="text-xs text-gray-400">Category totals reflect your recorded activities; weekly chart values are illustrative.</p>
    </div>
  );

  const renderCarbonBudget = () => (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-800">Carbon Budget</h2>
        <p className="mt-1 text-gray-500">Track and manage your daily carbon budget.</p>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          icon="🎯"
          title="Daily Budget"
          value={dashboardData ? `${dailyBudgetKg.toFixed(2)} kg` : "—"}
          subtitle="Your daily carbon target"
        />
        <StatCard
          icon="🌍"
          title="Daily Usage"
          value={dashboardData ? `${dailyTotalKg.toFixed(2)} kg` : "—"}
          subtitle="Today's recorded emissions"
        />
        <StatCard
          icon="✅"
          title="Remaining"
          value={dashboardData ? `${dailyRemainingKg.toFixed(2)} kg` : "—"}
          subtitle={
            !dashboardData
              ? "Loading budget..."
              : isOverBudget
                ? `Exceeded by ${(dailyTotalKg - dailyBudgetKg).toFixed(2)} kg`
                : "Available daily budget"
          }
        />
      </div>

      <div className="rounded-2xl bg-white p-6 shadow-sm">
        <div className="flex flex-wrap justify-between gap-2">
          <h3 className="font-semibold text-gray-800">Daily Budget Usage</h3>
          <span
            className={`font-semibold ${
              isOverBudget ? "text-red-600" : "text-green-700"
            }`}
          >
            {dailyBudgetKg > 0 ? `${dailyUsageRatio.toFixed(1)}% used` : "0.0% used"}
          </span>
        </div>
        <div className="mt-4 h-4 overflow-hidden rounded-full bg-gray-100">
          <div
            className={`h-full rounded-full ${
              isOverBudget ? "bg-red-500" : "bg-green-600"
            }`}
            style={{ width: `${dailyUsagePercent}%` }}
          />
        </div>
        <p
          className={`mt-3 text-sm ${
            isOverBudget ? "font-medium text-red-600" : "text-gray-500"
          }`}
        >
          {!dashboardData
            ? "Loading your daily carbon budget..."
            : dailyBudgetKg <= 0
              ? "No daily carbon budget set. Enter a target below to start tracking."
              : isOverBudget
                ? `Warning: You have exceeded your daily carbon budget by ${(
                    dailyTotalKg - dailyBudgetKg
                  ).toFixed(2)} kg CO₂e.`
                : `You have ${dailyRemainingKg.toFixed(
                    2
                  )} kg CO₂e remaining in your daily budget.`}
        </p>
      </div>

      <form onSubmit={updateDailyBudget} className="rounded-2xl bg-white p-6 shadow-sm">
        <h3 className="font-semibold text-gray-800">Update Daily Carbon Budget</h3>
        <p className="mt-1 text-sm text-gray-500">
          Set your daily CO₂e limit (between 0.01 and 1000 kg).
        </p>
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <input
            type="number"
            min="0.01"
            max="1000"
            step="any"
            value={budgetInput}
            onChange={(event) => setBudgetInput(event.target.value)}
            placeholder={dailyBudgetKg > 0 ? String(dailyBudgetKg) : "Enter daily budget (kg)"}
            className="w-full rounded-lg border border-gray-200 p-3 text-sm outline-none focus:border-green-500 sm:w-64"
          />
          <button
            type="submit"
            disabled={budgetSaving || !apiReady}
            className="rounded-lg bg-green-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-green-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {budgetSaving ? "Saving..." : "Save Daily Budget"}
          </button>
        </div>
        {budgetMessage && (
          <p
            className={`mt-3 text-sm ${
              budgetMessage.type === "error" ? "text-red-600" : "text-green-700"
            }`}
          >
            {budgetMessage.text}
          </p>
        )}
      </form>

      <div className="rounded-2xl bg-white p-6 shadow-sm">
        <h3 className="mb-4 font-semibold text-gray-800">Category-wise Recorded Usage</h3>
        {actualCategoryData.length === 0 ? (
          <p className="text-sm text-gray-500">
            No activities recorded yet. Log activities in Daily Habits to see category-wise usage.
          </p>
        ) : (
          actualCategoryData.map((item) => {
            const denominator =
              dailyBudgetKg > 0
                ? dailyBudgetKg
                : actualTotalEmissions > 0
                  ? actualTotalEmissions
                  : 1;
            const barPercent = Math.min(100, (item.value / denominator) * 100);

            return (
              <div key={item.name} className="mb-5 last:mb-0">
                <div className="mb-2 flex justify-between text-sm">
                  <span className="text-gray-700">{item.name}</span>
                  <span className="font-medium text-gray-700">
                    {item.value.toFixed(2)} kg
                  </span>
                </div>
                <div className="h-2 rounded-full bg-gray-100">
                  <div
                    className="h-2 rounded-full bg-green-500"
                    style={{ width: `${barPercent}%` }}
                  />
                </div>
              </div>
            );
          })
        )}
      </div>

      <div className="rounded-2xl bg-green-50 p-5">
        <h3 className="font-semibold text-green-900">Weekly Budget</h3>
        <p className="mt-2 text-sm text-green-800">
          {dailyBudgetKg > 0
            ? `Estimated weekly allowance: ${(dailyBudgetKg * 7).toFixed(2)} kg CO₂e (7 × daily budget). `
            : ""}
          Weekly usage statistics are awaiting backend multi-day history data.
        </p>
      </div>
    </div>
  );

  const renderAchievements = () => {
    const backendBadges = Array.isArray(dashboardData?.badges)
      ? dashboardData.badges
      : [];

    const earnedBadges = achievements.reduce((result, item) => {
      const matchedBadge = backendBadges.find((badge) => {
        if (typeof badge === "string") {
          return badge.trim() === item.title;
        }
        if (badge && typeof badge === "object" && badge.unlocked !== false) {
          return (
            badge.title === item.title ||
            badge.name === item.title ||
            badge.badge === item.title
          );
        }
        return false;
      });

      if (matchedBadge) {
        result.push({
          ...item,
          detail:
            typeof matchedBadge === "object" && matchedBadge !== null
              ? matchedBadge.description ||
                (matchedBadge.earnedAt ? `Earned on ${matchedBadge.earnedAt}` : "Earned badge")
              : "Earned badge",
        });
      }

      return result;
    }, []);

    const unlockedCount = earnedBadges.length;
    const rewardProgress =
      achievements.length > 0
        ? Math.round((unlockedCount / achievements.length) * 100)
        : 0;

    return (
      <div className="space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-800">Achievements 🏆</h2>
          <p className="mt-1 text-gray-500">Celebrate your progress towards greener habits.</p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <StatCard
            icon="🔥"
            title="Green Streak"
            value={dashboardData ? `${dashboardData.streak ?? 0} days` : "—"}
            subtitle="Consecutive active days"
          />
          <StatCard
            icon="🏅"
            title="Badges Unlocked"
            value={
              dashboardData
                ? `${unlockedCount} / ${achievements.length}`
                : "—"
            }
            subtitle="Earned badges"
          />
        </div>

        <div className="rounded-2xl bg-white p-6 shadow-sm">
          <div className="flex justify-between text-sm">
            <span className="font-semibold text-gray-700">Badge collection progress</span>
            <span className="font-semibold text-green-700">{rewardProgress}%</span>
          </div>
          <div className="mt-3 h-3 rounded-full bg-gray-100">
            <div
              className="h-3 rounded-full bg-green-600"
              style={{ width: `${rewardProgress}%` }}
            />
          </div>
        </div>

        {earnedBadges.length === 0 ? (
          <div className="rounded-2xl bg-white p-8 text-center shadow-sm">
            <span className="text-3xl">🏅</span>
            <p className="mt-2 font-medium text-gray-700">
              {dashboardLoading && !dashboardData
                ? "Loading your badges..."
                : "No badges earned yet."}
            </p>
            <p className="mt-1 text-sm text-gray-500">
              Log your daily activities and build sustainable habits to unlock badges.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2">
            {earnedBadges.map((item) => (
              <div key={item.title} className="rounded-2xl border border-green-200 bg-white p-5 shadow-sm">
                <div className="flex items-center justify-between">
                  <span className="text-4xl">{item.icon}</span>
                  <span className="rounded-full bg-green-100 px-3 py-1 text-xs font-semibold text-green-700">
                    Unlocked
                  </span>
                </div>
                <h3 className="mt-4 font-semibold text-gray-800">{item.title}</h3>
                <p className="mt-1 text-sm text-gray-500">{item.detail}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  };

  const renderReports = () => (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-gray-800">Reports</h2>
          <p className="mt-1 text-gray-500">Review and export your environmental report.</p>
        </div>
        <button onClick={downloadReport} className="rounded-lg bg-green-600 px-5 py-3 text-sm font-semibold text-white hover:bg-green-700">
          ⬇ Download CSV Report
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard
          icon="🌍"
          title="Total Emissions"
          value={`${actualTotalEmissions.toFixed(1)} kg`}
          subtitle="Actual recorded emissions"
        />
        <StatCard
          icon="📊"
          title="Daily Average"
          value={`${actualDailyAverage.toFixed(1)} kg`}
          subtitle={
            recordedDaysCount > 0
              ? `Across ${recordedDaysCount} recorded day${recordedDaysCount > 1 ? "s" : ""}`
              : "No activities recorded"
          }
        />
        <StatCard
          icon="📝"
          title="Recorded Activities"
          value={activities.length}
          subtitle="Saved activity logs"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800">Category Summary</h3>
          {actualCategoryData.length === 0 || actualTotalEmissions === 0 ? (
            <div className="flex h-64 flex-col items-center justify-center text-center text-gray-500">
              <span className="text-3xl">📊</span>
              <p className="mt-2 text-sm font-medium text-gray-600">
                {activities.length === 0
                  ? "No activities recorded yet."
                  : "0.0 kg CO₂e recorded so far."}
              </p>
              <p className="mt-1 text-xs text-gray-400">
                Record activities in Daily Habits to populate your category report.
              </p>
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={actualCategoryData}
                    dataKey="value"
                    nameKey="name"
                    cx="50%"
                    cy="50%"
                    outerRadius={80}
                    label
                  >
                    {actualCategoryData.map((entry, index) => (
                      <Cell
                        key={entry.name}
                        fill={COLORS[index % COLORS.length]}
                      />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="rounded-2xl bg-white p-5 shadow-sm">
          <h3 className="font-semibold text-gray-800">Weekly Summary</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={weeklyData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="day" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="emissions" name="Emissions (kg)" fill="#16a34a" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="rounded-2xl bg-white p-6 shadow-sm">
        <h3 className="mb-4 font-semibold text-gray-800">Category Details</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b bg-gray-50 text-gray-500">
              <tr><th className="p-3">Category</th><th className="p-3">Emissions</th></tr>
            </thead>
            <tbody>
              {actualCategoryData.length === 0 ? (
                <tr>
                  <td colSpan={2} className="p-4 text-center text-gray-500">
                    No recorded activities yet.
                  </td>
                </tr>
              ) : (
                actualCategoryData.map((item) => (
                  <tr key={item.name} className="border-b last:border-0">
                    <td className="p-3 font-medium text-gray-700">{item.name}</td>
                    <td className="p-3 text-gray-600">{item.value.toFixed(2)} kg CO₂e</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <p className="text-xs text-gray-400">Category figures and CSV exports use your recorded activities and calculated emissions; weekly summary chart values are illustrative.</p>
    </div>
  );

  const renderEcoRecommendations = () => {
    const currentRecommendations = apiRecommendations;
    const completedCount = currentRecommendations.filter((item) =>
      completedRecommendations.includes(item.id)
    ).length;
    const progressPercentage =
      currentRecommendations.length > 0
        ? Math.round((completedCount / currentRecommendations.length) * 100)
        : 0;

    const filteredRecommendations =
      recommendationFilter === "All"
        ? currentRecommendations
        : currentRecommendations.filter(
            (item) =>
              item.category?.toLowerCase() ===
              recommendationFilter.toLowerCase()
          );

    return (
      <div className="space-y-6">
        <div>
          <h2 className="text-2xl font-bold text-gray-800">Eco Recommendations 💡</h2>
          <p className="mt-1 text-gray-500">Simple actions to help reduce your environmental impact.</p>
        </div>

        <div className="grid gap-4 sm:grid-cols-3">
          <StatCard
            icon="💡"
            title="Available Suggestions"
            value={currentRecommendations.length}
            subtitle="Based on your activity"
          />
          <StatCard
            icon="✅"
            title="Completed Actions"
            value={completedCount}
            subtitle="Your completed suggestions"
          />
          <StatCard
            icon="🎯"
            title="Your Progress"
            value={`${progressPercentage}%`}
            subtitle="Suggestions completed"
          />
        </div>

        <div className="rounded-2xl bg-green-50 p-5">
          <h3 className="font-semibold text-green-900">🌱 Every action counts!</h3>
          <p className="mt-2 text-sm text-green-800">
            Choose practical actions that fit your daily routine. Mark a suggestion as completed when you have tried it.
          </p>
        </div>

        <div>
          <h3 className="mb-3 font-semibold text-gray-800">Filter by Category</h3>
          <div className="flex flex-wrap gap-2">
            {["All", "Transport", "Energy", "Food", "General"].map((category) => (
              <button
                key={category}
                onClick={() => setRecommendationFilter(category)}
                className={`rounded-full px-4 py-2 text-sm font-medium transition ${
                  recommendationFilter === category
                    ? "bg-green-600 text-white"
                    : "border border-gray-200 bg-white text-gray-600 hover:bg-green-50"
                }`}
              >
                {category}
              </button>
            ))}
          </div>
        </div>

        {recommendationsLoading ? (
          <div className="rounded-2xl bg-white p-8 text-center shadow-sm">
            <p className="text-sm font-medium text-green-700">
              Loading personalized eco recommendations...
            </p>
          </div>
        ) : recommendationsError ? (
          <div className="rounded-2xl border border-red-200 bg-red-50 p-6 text-center">
            <p className="font-semibold text-red-700">
              Unable to load recommendations
            </p>
            <p className="mt-1 text-sm text-red-600">{recommendationsError}</p>
            <button
              onClick={() => setRecommendationsReloadTick((tick) => tick + 1)}
              className="mt-4 rounded-lg bg-red-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-red-700"
            >
              Try Again
            </button>
          </div>
        ) : currentRecommendations.length === 0 ? (
          <div className="rounded-2xl bg-white p-8 text-center shadow-sm">
            <p className="font-medium text-gray-700">
              No recommendations available yet.
            </p>
            <p className="mt-1 text-sm text-gray-500">
              Record your daily activities to receive personalized eco recommendations.
            </p>
          </div>
        ) : filteredRecommendations.length === 0 ? (
          <p className="rounded-xl bg-white p-6 text-center text-gray-500">
            No recommendations found for {recommendationFilter}.
          </p>
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            {filteredRecommendations.map((item) => {
              const isCompleted = completedRecommendations.includes(item.id);

              return (
                <div key={item.id} className={`rounded-2xl border bg-white p-5 shadow-sm ${isCompleted ? "border-green-300" : "border-gray-100"}`}>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <span className="rounded-xl bg-green-50 p-3 text-2xl">{item.icon}</span>
                      <div>
                        <span className="text-xs font-semibold uppercase tracking-wide text-green-700">{item.category}</span>
                        <h3 className="mt-1 font-semibold text-gray-800">{item.title}</h3>
                      </div>
                    </div>
                    {isCompleted && <span className="text-xl text-green-600">✓</span>}
                  </div>

                  <p className="mt-4 text-sm leading-6 text-gray-600">{item.description}</p>

                  <div className="mt-4 flex flex-wrap gap-2">
                    <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
                      {item.impact} impact
                    </span>
                    <span className="rounded-full bg-green-50 px-3 py-1 text-xs font-medium text-green-700">
                      Potential savings: {item.savings}
                    </span>
                  </div>

                  <button
                    onClick={() => toggleRecommendation(item.id)}
                    className={`mt-5 w-full rounded-lg px-4 py-3 text-sm font-semibold transition ${
                      isCompleted
                        ? "border border-gray-200 bg-white text-gray-600 hover:bg-gray-50"
                        : "bg-green-600 text-white hover:bg-green-700"
                    }`}
                  >
                    {isCompleted ? "Undo Completed" : "✓ Mark as Completed"}
                  </button>
                </div>
              );
            })}
          </div>
        )}

        <p className="text-xs text-gray-400">
          Recommendations are generated from your recorded activity breakdown. Potential savings estimates are shown only when available.
        </p>
      </div>
    );
  };

  const renderPage = () => {
    switch (activePage) {
      case "Dashboard": return renderDashboard();
      case "Daily Habits": return renderDailyHabits();
      case "Carbon Footprint": return renderCarbonFootprint();
      case "Carbon Budget": return renderCarbonBudget();
      case "Achievements": return renderAchievements();
      case "Reports": return renderReports();
      case "Eco Recommendations": return renderEcoRecommendations();
      default: return renderDashboard();
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 md:flex">
      <aside className="hidden w-64 shrink-0 bg-white p-5 shadow-sm md:flex md:flex-col">
        <div className="mb-8">
          <h1 className="text-2xl font-bold text-green-700">🌱 EcoTrack</h1>
          <p className="mt-1 text-xs text-gray-400">Build a greener tomorrow</p>
        </div>

        <nav className="space-y-2">
          {menuItems.map((item, index) => (
            <button
              key={item}
              onClick={() => setActivePage(item)}
              className={`w-full rounded-xl px-4 py-3 text-left text-sm font-medium transition ${
                activePage === item
                  ? "bg-green-100 text-green-800"
                  : "text-gray-600 hover:bg-gray-100"
              }`}
            >
              <span className="mr-3">
                {["🏠", "📝", "🌍", "🎯", "🏆", "📊", "💡"][index]}
              </span>
              {item}
            </button>
          ))}
        </nav>

        <div className="mt-auto rounded-xl bg-green-50 p-4">
          <p className="text-sm font-semibold text-green-800">Go Green 🌿</p>
          <p className="mt-1 text-xs text-green-700">Small changes can create a better future.</p>
        </div>
      </aside>

      <main className="min-w-0 flex-1">
        <header className="sticky top-0 z-10 border-b border-gray-100 bg-white px-4 py-4 sm:px-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-lg font-bold text-gray-800">EcoTrack</h1>
              <p className="text-xs text-gray-400">Environmental Impact Monitor</p>
            </div>
            <div className="flex items-center gap-3">
              <span className="hidden text-sm text-gray-600 sm:inline">
                {user?.displayName || user?.email}
              </span>
              <button
                onClick={onLogout}
                className="rounded-lg border border-red-200 px-3 py-2 text-xs font-semibold text-red-600 hover:bg-red-50"
              >
                Logout
              </button>
            </div>
          </div>

          <nav className="mt-4 flex gap-2 overflow-x-auto pb-1 md:hidden">
            {menuItems.map((item) => (
              <button
                key={item}
                onClick={() => setActivePage(item)}
                className={`shrink-0 rounded-full px-3 py-2 text-xs font-medium ${
                  activePage === item
                    ? "bg-green-600 text-white"
                    : "bg-gray-100 text-gray-600"
                }`}
              >
                {item}
              </button>
            ))}
          </nav>
        </header>

        <div className="mx-auto max-w-7xl p-4 sm:p-6 lg:p-8">
          {profileError ? (
            <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              <div>
                <p className="font-semibold">Unable to initialize your EcoTrack profile</p>
                <p className="mt-0.5 text-red-600">{profileError}</p>
              </div>
              <button
                onClick={() => setProfileReloadTick((tick) => tick + 1)}
                className="rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-red-700"
              >
                Retry
              </button>
            </div>
          ) : dashboardError ? (
            <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              <div>
                <p className="font-semibold">Unable to load dashboard and activity data</p>
                <p className="mt-0.5 text-red-600">{dashboardError}</p>
              </div>
              <button
                onClick={() => setDashboardReloadTick((tick) => tick + 1)}
                className="rounded-lg bg-red-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-red-700"
              >
                Retry
              </button>
            </div>
          ) : (profileLoading || (dashboardLoading && !dashboardData)) && (
            <div className="mb-6 rounded-2xl border border-green-100 bg-green-50 p-4 text-sm font-medium text-green-700">
              Loading your EcoTrack profile and activity data...
            </div>
          )}
          {renderPage()}
        </div>

        <footer className="px-6 pb-6 text-center text-xs text-gray-400">
          © 2026 EcoTrack · Building sustainable habits together 🌱
        </footer>
      </main>
    </div>
  );
}


function App() {
  const [user, setUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    const unsubscribe = onAuthStateChanged(auth, (currentUser) => {
      setUser(currentUser);
      setAuthLoading(false);
    });

    return unsubscribe;
  }, []);

  const handleLogout = async () => {
    try {
      await signOut(auth);
    } catch (error) {
      console.error("Logout failed:", error);
      alert("Unable to log out. Please try again.");
    }
  };

  if (authLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-green-50">
        <p className="text-lg font-semibold text-green-700">
          Loading EcoTrack...
        </p>
      </div>
    );
  }

  if (!user) return <AuthScreen />;

  return <EcoTrackDashboard user={user} onLogout={handleLogout} />;
}

export default App;
