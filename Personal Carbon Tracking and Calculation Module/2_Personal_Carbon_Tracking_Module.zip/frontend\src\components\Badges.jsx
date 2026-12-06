import React from "react";

const BADGE_DETAILS = [
  {
    name: "First Log",
    icon: "🌱",
    description: "Logged your first activity on EcoTrack.",
  },
  {
    name: "Under Budget Hero",
    icon: "🏆",
    description: "Stayed within your daily carbon budget.",
  },
  {
    name: "3-Day Green Streak",
    icon: "🔥",
    description: "Maintained a three-day green streak.",
  },
  {
    name: "Plant-Powered Day",
    icon: "🥗",
    description: "Logged a vegan food activity.",
  },
];

export default function Badges({ badges = [], newBadges = [] }) {
  const earnedBadges = Array.isArray(badges) ? badges : [];
  const recentlyEarned = Array.isArray(newBadges) ? newBadges : [];

  return (
    <section className="w-full rounded-2xl border border-gray-200 bg-white p-6 shadow-sm">
      <div className="mb-5">
        <h2 className="text-2xl font-bold text-gray-900">
          Your Achievements
        </h2>
        <p className="mt-1 text-sm text-gray-600">
          Every small green action counts!
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {BADGE_DETAILS.map((badge) => {
          const isEarned = earnedBadges.includes(badge.name);
          const isNew = recentlyEarned.includes(badge.name);

          return (
            <div
              key={badge.name}
              className={`rounded-xl border p-4 ${
                isEarned
                  ? "border-green-200 bg-green-50"
                  : "border-gray-200 bg-gray-50"
              }`}
            >
              <div className="mb-2 flex items-center justify-between">
                <span className="text-3xl" aria-hidden="true">
                  {badge.icon}
                </span>

                {isNew ? (
                  <span className="rounded-full bg-green-700 px-2 py-1 text-xs font-semibold text-white">
                    New!
                  </span>
                ) : (
                  <span
                    className={`text-xs font-semibold ${
                      isEarned ? "text-green-700" : "text-gray-500"
                    }`}
                  >
                    {isEarned ? "Earned" : "Locked"}
                  </span>
                )}
              </div>

              <h3 className="font-bold text-gray-900">{badge.name}</h3>
              <p className="mt-1 text-sm text-gray-600">
                {badge.description}
              </p>
            </div>
          );
        })}
      </div>

      <p className="mt-5 text-sm font-medium text-gray-700">
        Badges earned: {earnedBadges.length} / {BADGE_DETAILS.length}
      </p>
    </section>
  );
}
