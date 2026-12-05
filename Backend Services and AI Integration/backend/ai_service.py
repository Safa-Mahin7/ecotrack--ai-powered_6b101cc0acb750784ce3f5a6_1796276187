"""Groq AI-powered sustainability recommendation service (Milestone 3, Task 3.3)."""

import json
import logging
import os
from typing import Any, Dict, List, Optional

from groq import Groq

logger = logging.getLogger(__name__)

DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
VALID_CATEGORIES = {"transport", "food", "energy"}
_PLACEHOLDER_API_KEYS = {"", "your_groq_api_key_here"}

SYSTEM_PROMPT = """You are a supportive, practical personal sustainability advisor for EcoTrack users in India.
Given a user's anonymized daily carbon footprint summary, provide exactly 3 distinct, actionable, affordable, and non-judgmental recommendations relevant to transportation, food, or household energy.
Do not assume the user's exact city, income, or living situation.
Do not invent or estimate numerical carbon savings; always set "savedKg" to 0.0.
Respond ONLY with a valid JSON object matching this exact schema:
{
  "recommendations": [
    {
      "title": "Short actionable title",
      "description": "Clear 1-2 sentence practical explanation.",
      "savedKg": 0.0,
      "category": "transport"
    }
  ]
}
Allowed values for "category" are strictly: "transport", "food", "energy"."""

_STARTER_GUIDANCE: List[Dict[str, Any]] = [
    {
        "title": "Start Logging Daily Commutes",
        "description": "Record your regular travel mode and distance to see how daily trips contribute to your footprint and identify easy public transport or walking swaps.",
        "savedKg": 0.0,
        "category": "transport",
    },
    {
        "title": "Track Your Daily Meals",
        "description": "Log your meals over the next few days to spot simple, budget-friendly ways to include more plant-based dishes alongside your usual diet.",
        "savedKg": 0.0,
        "category": "food",
    },
    {
        "title": "Monitor Home Energy Use",
        "description": "Add your household electricity or cooking gas usage to establish a baseline and uncover practical ways to reduce standby power and cooling waste.",
        "savedKg": 0.0,
        "category": "energy",
    },
]

_FALLBACK_BY_CATEGORY: Dict[str, List[Dict[str, Any]]] = {
    "transport": [
        {
            "title": "Use Public Transport for Regular Trips",
            "description": "Where bus or metro routes are convenient, replacing solo car or two-wheeler rides for part of your commute can lower fuel costs and emissions.",
            "savedKg": 0.0,
            "category": "transport",
        },
        {
            "title": "Combine Short Errands into One Trip",
            "description": "Grouping nearby errands into a single route or walking for short distances reduces repeated cold-start fuel use.",
            "savedKg": 0.0,
            "category": "transport",
        },
        {
            "title": "Include More Plant-Forward Meals",
            "description": "Choosing dal, legumes, or seasonal vegetables for a couple of meals each week is an affordable way to keep food emissions low.",
            "savedKg": 0.0,
            "category": "food",
        },
    ],
    "food": [
        {
            "title": "Swap One Meat Meal for Plant Protein",
            "description": "Replacing a meat-based meal with lentils, chickpeas, or paneer-free vegetarian options a few times a week is budget-friendly and lower-carbon.",
            "savedKg": 0.0,
            "category": "food",
        },
        {
            "title": "Choose Local Seasonal Produce",
            "description": "Buying seasonal fruits and vegetables from local markets reduces cold-storage and long-distance transport energy.",
            "savedKg": 0.0,
            "category": "food",
        },
        {
            "title": "Switch Off Unused Appliances at the Wall",
            "description": "Turning off chargers, set-top boxes, and geysers when not needed avoids unnecessary household electricity draw.",
            "savedKg": 0.0,
            "category": "energy",
        },
    ],
    "energy": [
        {
            "title": "Set AC to 24-26 Degrees with a Fan",
            "description": "Using a ceiling fan alongside a moderate air-conditioner temperature keeps rooms comfortable while noticeably cutting electricity consumption.",
            "savedKg": 0.0,
            "category": "energy",
        },
        {
            "title": "Use Pressure Cookers and Covered Lids",
            "description": "Cooking with a pressure cooker or keeping lids on pots shortens cooking time and helps conserve LPG cylinder gas.",
            "savedKg": 0.0,
            "category": "energy",
        },
        {
            "title": "Try Carpooling or Bus Travel Weekly",
            "description": "Sharing a ride or taking a bus even once or twice a week eases traffic stress and trims transport emissions.",
            "savedKg": 0.0,
            "category": "transport",
        },
    ],
}


def _get_groq_api_key() -> Optional[str]:
    """Return configured Groq API key or None if missing/placeholder."""
    key = (os.getenv("GROQ_API_KEY") or "").strip()
    if key in _PLACEHOLDER_API_KEYS:
        return None
    return key


def _get_groq_model() -> str:
    """Return configured Groq model name from environment."""
    model = (os.getenv("GROQ_MODEL") or "").strip()
    return model or DEFAULT_GROQ_MODEL


def _get_groq_client() -> Optional[Groq]:
    """Lazily create a Groq client with timeout and bounded retries."""
    api_key = _get_groq_api_key()
    if not api_key:
        return None
    return Groq(api_key=api_key, timeout=15.0, max_retries=2)


def _identify_highest_category(breakdown: Dict[str, float]) -> Optional[str]:
    """Return the highest-emitting category if any category is > 0, else None."""
    best_cat: Optional[str] = None
    best_val = 0.0
    for cat in ("transport", "food", "energy"):
        val = float(breakdown.get(cat, 0.0) or 0.0)
        if val > best_val:
            best_val = val
            best_cat = cat
    return best_cat


def _sanitize_context(user_summary: Dict[str, Any]) -> Dict[str, Any]:
    """Extract only the minimum non-PII emission context required by Groq."""
    raw_breakdown = user_summary.get("breakdown") or {}
    breakdown = {
        "transport": round(float(raw_breakdown.get("transport", 0.0) or 0.0), 4),
        "food": round(float(raw_breakdown.get("food", 0.0) or 0.0), 4),
        "energy": round(float(raw_breakdown.get("energy", 0.0) or 0.0), 4),
    }

    raw_history = user_summary.get("history") or []
    history = []
    for item in raw_history[-7:]:
        if isinstance(item, dict) and item.get("date") is not None:
            history.append(
                {
                    "date": str(item["date"]),
                    "co2Kg": round(float(item.get("co2Kg", 0.0) or 0.0), 4),
                }
            )

    daily_total = round(float(user_summary.get("dailyTotalKg", 0.0) or 0.0), 4)
    daily_budget = round(float(user_summary.get("dailyBudgetKg", 0.0) or 0.0), 4)
    highest = _identify_highest_category(breakdown)

    return {
        "date": str(user_summary.get("date", "")),
        "dailyTotalKg": daily_total,
        "dailyBudgetKg": daily_budget,
        "breakdown": breakdown,
        "highestCategory": highest,
        "history": history,
    }


def _validate_and_normalize_recommendations(raw_text: str) -> List[Dict[str, Any]]:
    """Parse JSON response from Groq and enforce strict schema and sentinel savedKg."""
    parsed = json.loads(raw_text)
    if not isinstance(parsed, dict):
        raise ValueError("Groq response must be a JSON object.")

    items = parsed.get("recommendations")
    if not isinstance(items, list) or not items:
        raise ValueError("Groq response missing non-empty 'recommendations' list.")

    validated: List[Dict[str, Any]] = []
    seen_titles = set()

    for item in items:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        description = item.get("description")
        category = item.get("category")

        if not isinstance(title, str) or not title.strip():
            continue
        if not isinstance(description, str) or not description.strip():
            continue
        if not isinstance(category, str) or category not in VALID_CATEGORIES:
            continue

        clean_title = title.strip()
        if clean_title.lower() in seen_titles:
            continue
        seen_titles.add(clean_title.lower())

        # Never trust LLM-invented carbon savings; enforce 0.0 unquantified sentinel
        # until deterministic calculation via carbon_engine.py is integrated.
        validated.append(
            {
                "title": clean_title,
                "description": description.strip(),
                "savedKg": 0.0,
                "category": category,
            }
        )
        if len(validated) == 3:
            break

    if len(validated) < 3:
        raise ValueError("Groq response did not contain 3 distinct valid recommendations.")

    return validated


def _get_fallback_recommendations(highest_category: Optional[str]) -> List[Dict[str, Any]]:
    """Return 3 predefined fallback recommendations tailored to highest category."""
    key = highest_category if highest_category in _FALLBACK_BY_CATEGORY else "transport"
    return [dict(item) for item in _FALLBACK_BY_CATEGORY[key]]


def generate_eco_recommendations_with_meta(
    user_summary: Dict[str, Any],
    client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generate 3 sustainability recommendations and include non-breaking source metadata."""
    summary = user_summary or {}
    context = _sanitize_context(summary)

    # Distinguish truly missing activity records from recorded zero-emission
    # activities (e.g., bike_walk = 0.0 kg) which still appear in history/summary.
    has_recorded_activity = bool(
        summary.get("hasRecordedActivity")
        or context["dailyTotalKg"] > 0.0
        or context["history"]
    )

    if not has_recorded_activity:
        return {
            "recommendations": [dict(item) for item in _STARTER_GUIDANCE],
            "source": "starter_guidance",
        }

    active_client = client if client is not None else _get_groq_client()
    if active_client is None:
        logger.warning("Groq API key not configured; returning fallback recommendations.")
        return {
            "recommendations": _get_fallback_recommendations(context["highestCategory"]),
            "source": "fallback",
        }

    user_prompt = (
        "Generate 3 personalized sustainability recommendations for this recorded "
        "carbon footprint summary (JSON):\n"
        f"{json.dumps(context, ensure_ascii=True)}"
    )

    try:
        completion = active_client.chat.completions.create(
            model=_get_groq_model(),
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.4,
        )
        raw_content = completion.choices[0].message.content or ""
        return {
            "recommendations": _validate_and_normalize_recommendations(raw_content),
            "source": "ai",
        }
    except Exception as exc:
        logger.warning(
            "Groq recommendation request failed (%s); returning fallback recommendations.",
            type(exc).__name__,
        )
        return {
            "recommendations": _get_fallback_recommendations(context["highestCategory"]),
            "source": "fallback",
        }


def generate_eco_recommendations(
    user_summary: Dict[str, Any],
    client: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """Generate 3 sustainability recommendations using Groq JSON Object Mode with fallback."""
    return generate_eco_recommendations_with_meta(user_summary, client=client)[
        "recommendations"
    ]
