"""Automated pytest suite for Groq AI recommendation service (mocked)."""

import json
from types import SimpleNamespace
from typing import Any, Dict, List
from unittest.mock import MagicMock

import httpx
from groq import APITimeoutError, NotFoundError, RateLimitError
import pytest

import ai_service
from app import create_app


def _make_mock_groq_client(content: str) -> MagicMock:
    """Create a mock Groq client returning the provided message content."""
    client = MagicMock()
    message = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=message)
    client.chat.completions.create.return_value = SimpleNamespace(choices=[choice])
    return client


def _sample_summary(
    transport: float = 5.2,
    food: float = 1.5,
    energy: float = 1.0,
) -> Dict[str, Any]:
    total = round(transport + food + energy, 4)
    return {
        "uid": "secret-uid-123",
        "name": "Safa SecretName",
        "email": "safa@example.com",
        "token": "Bearer secret-firebase-token",
        "date": "2026-12-03",
        "dailyBudgetKg": 12.0,
        "dailyTotalKg": total,
        "breakdown": {
            "transport": transport,
            "food": food,
            "energy": energy,
        },
        "history": [
            {"date": "2026-12-01", "co2Kg": 9.2},
            {"date": "2026-12-03", "co2Kg": total},
        ],
    }


def _valid_ai_payload(saved_kg: Any = 0.0) -> str:
    return json.dumps(
        {
            "recommendations": [
                {
                    "title": "Take the Metro Twice a Week",
                    "description": "Replacing solo car trips with metro rides cuts fuel use and saves commuting cost.",
                    "savedKg": saved_kg,
                    "category": "transport",
                },
                {
                    "title": "Try a Lentil-Based Lunch",
                    "description": "Swapping one meat meal for dal or rajma keeps meals affordable and lower-carbon.",
                    "savedKg": saved_kg,
                    "category": "food",
                },
                {
                    "title": "Use a Ceiling Fan with 25C AC",
                    "description": "Raising your AC thermostat slightly while running a fan reduces electricity draw.",
                    "savedKg": saved_kg,
                    "category": "energy",
                },
            ]
        }
    )


# --- Success, count, and highest category ---


def test_generate_recommendations_success_and_exact_count(monkeypatch):
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-20b")
    mock_client = _make_mock_groq_client(_valid_ai_payload(0.0))

    recs = ai_service.generate_eco_recommendations(_sample_summary(), client=mock_client)

    assert len(recs) == 3
    for rec in recs:
        assert set(rec.keys()) == {"title", "description", "savedKg", "category"}
        assert isinstance(rec["title"], str) and rec["title"]
        assert isinstance(rec["description"], str) and rec["description"]
        assert rec["category"] in {"transport", "food", "energy"}
        assert rec["savedKg"] == 0.0

    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "openai/gpt-oss-20b"
    assert call_kwargs["response_format"] == {"type": "json_object"}


def test_highest_emitting_category_identification():
    assert ai_service._identify_highest_category(
        {"transport": 4.0, "food": 1.2, "energy": 0.8}
    ) == "transport"
    assert ai_service._identify_highest_category(
        {"transport": 1.0, "food": 3.5, "energy": 2.0}
    ) == "food"
    assert ai_service._identify_highest_category(
        {"transport": 0.5, "food": 1.0, "energy": 6.0}
    ) == "energy"
    assert ai_service._identify_highest_category(
        {"transport": 0.0, "food": 0.0, "energy": 0.0}
    ) is None


# --- Privacy & Minimum Context ---


def test_no_personal_or_secret_info_sent_to_groq():
    mock_client = _make_mock_groq_client(_valid_ai_payload())
    summary = _sample_summary()

    ai_service.generate_eco_recommendations(summary, client=mock_client)

    sent_messages = mock_client.chat.completions.create.call_args.kwargs["messages"]
    combined_prompt = "\n".join(msg["content"] for msg in sent_messages)

    assert "secret-uid-123" not in combined_prompt
    assert "Safa SecretName" not in combined_prompt
    assert "safa@example.com" not in combined_prompt
    assert "secret-firebase-token" not in combined_prompt
    assert '"highestCategory": "transport"' in combined_prompt


# --- Missing Activity History ---


def test_missing_activity_history_returns_starter_guidance():
    mock_client = _make_mock_groq_client(_valid_ai_payload())
    empty_summary = {
        "date": "2026-12-03",
        "dailyBudgetKg": 12.0,
        "dailyTotalKg": 0.0,
        "breakdown": {"transport": 0.0, "food": 0.0, "energy": 0.0},
        "history": [],
    }

    recs = ai_service.generate_eco_recommendations(empty_summary, client=mock_client)

    assert len(recs) == 3
    assert mock_client.chat.completions.create.call_count == 0
    for rec in recs:
        assert "zero emissions" not in rec["description"].lower()
        assert rec["savedKg"] == 0.0


# --- Invented / Invalid Carbon Savings Sanitized ---


@pytest.mark.parametrize("invented_value", [4.5, -2.1, "3.0 kg", True, None])
def test_invented_or_invalid_saved_kg_sanitized_to_zero(invented_value):
    mock_client = _make_mock_groq_client(_valid_ai_payload(invented_value))
    recs = ai_service.generate_eco_recommendations(_sample_summary(), client=mock_client)

    assert len(recs) == 3
    assert all(rec["savedKg"] == 0.0 for rec in recs)


# --- Fallback Scenarios ---


def test_missing_api_key_uses_fallback(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    recs = ai_service.generate_eco_recommendations(_sample_summary(food=6.0, transport=1.0))

    assert len(recs) == 3
    assert recs[0]["category"] == "food"
    assert all(rec["savedKg"] == 0.0 for rec in recs)


def test_network_timeout_uses_fallback():
    mock_client = MagicMock()
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    mock_client.chat.completions.create.side_effect = APITimeoutError(request=req)

    recs = ai_service.generate_eco_recommendations(
        _sample_summary(energy=8.0, transport=1.0), client=mock_client
    )
    assert len(recs) == 3
    assert recs[0]["category"] == "energy"


def test_rate_limit_uses_fallback():
    mock_client = MagicMock()
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(429, request=req)
    mock_client.chat.completions.create.side_effect = RateLimitError(
        "Rate limit exceeded", response=resp, body=None
    )

    recs = ai_service.generate_eco_recommendations(_sample_summary(), client=mock_client)
    assert len(recs) == 3
    assert recs[0]["category"] == "transport"


def test_model_unavailable_uses_fallback():
    mock_client = MagicMock()
    req = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")
    resp = httpx.Response(404, request=req)
    mock_client.chat.completions.create.side_effect = NotFoundError(
        "Model not found", response=resp, body=None
    )

    recs = ai_service.generate_eco_recommendations(_sample_summary(), client=mock_client)
    assert len(recs) == 3


@pytest.mark.parametrize(
    "bad_output",
    [
        "not json at all",
        json.dumps({"wrong_key": []}),
        json.dumps({"recommendations": []}),
        json.dumps(
            {
                "recommendations": [
                    {
                        "title": "Only One",
                        "description": "Not enough items.",
                        "savedKg": 0.0,
                        "category": "transport",
                    }
                ]
            }
        ),
        json.dumps(
            {
                "recommendations": [
                    {
                        "title": "",
                        "description": "Missing title.",
                        "savedKg": 0.0,
                        "category": "transport",
                    },
                    {
                        "title": "Unsupported",
                        "description": "Bad category.",
                        "savedKg": 0.0,
                        "category": "shopping",
                    },
                    {
                        "title": "No Desc",
                        "description": "   ",
                        "savedKg": 0.0,
                        "category": "food",
                    },
                ]
            }
        ),
    ],
)
def test_invalid_json_or_schema_uses_fallback(bad_output):
    mock_client = _make_mock_groq_client(bad_output)
    recs = ai_service.generate_eco_recommendations(_sample_summary(), client=mock_client)

    assert len(recs) == 3
    for rec in recs:
        assert rec["category"] in {"transport", "food", "energy"}
        assert rec["savedKg"] == 0.0


# --- Flask POST /api/recommendations Integration ---


def test_flask_recommendations_endpoint_with_ai_service(monkeypatch):
    mock_client = _make_mock_groq_client(_valid_ai_payload(3.5))
    monkeypatch.setattr(ai_service, "_get_groq_client", lambda: mock_client)

    fake_db = MagicMock()
    fake_db.get_user_profile.return_value = {
        "uid": "uid-1",
        "name": "Safa Private",
        "dailyBudgetKg": 12.0,
    }
    fake_db.get_dashboard_data.return_value = {
        "dailyTotalKg": 6.5,
        "breakdown": {"transport": 4.0, "food": 1.5, "energy": 1.0},
        "history": [{"date": "2026-12-03", "co2Kg": 6.5}],
    }

    app = create_app(
        services={
            "verify_token": lambda _t: {"uid": "uid-1", "email": "safa@example.com"},
            "get_db": lambda: fake_db,
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    resp = c.post(
        "/api/recommendations",
        headers={"Authorization": "Bearer valid.token"},
        json={"date": "2026-12-03"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "recommendations" in body
    assert len(body["recommendations"]) == 3
    assert all(item["savedKg"] == 0.0 for item in body["recommendations"])

    # Ensure PII from user profile was never sent to Groq
    sent_messages = json.dumps(
        mock_client.chat.completions.create.call_args.kwargs["messages"]
    )
    assert "Safa Private" not in sent_messages
    assert "uid-1" not in sent_messages
    assert "safa@example.com" not in sent_messages


def test_recorded_zero_emission_activity_not_treated_as_missing():
    mock_client = _make_mock_groq_client(_valid_ai_payload())
    zero_emission_summary = {
        "date": "2026-12-03",
        "dailyBudgetKg": 12.0,
        "dailyTotalKg": 0.0,
        "breakdown": {"transport": 0.0, "food": 0.0, "energy": 0.0},
        "history": [{"date": "2026-12-03", "co2Kg": 0.0}],
        "hasRecordedActivity": True,
    }

    result = ai_service.generate_eco_recommendations_with_meta(
        zero_emission_summary, client=mock_client
    )
    assert result["source"] == "ai"
    assert len(result["recommendations"]) == 3
    assert mock_client.chat.completions.create.call_count == 1


def test_duplicate_ai_recommendations_filtered_triggers_fallback():
    dup_payload = json.dumps(
        {
            "recommendations": [
                {
                    "title": "Use Public Transport",
                    "description": "Take a bus or metro.",
                    "savedKg": 0.0,
                    "category": "transport",
                },
                {
                    "title": "use public transport",
                    "description": "Duplicate title with different case.",
                    "savedKg": 0.0,
                    "category": "transport",
                },
                {
                    "title": "Save Electricity",
                    "description": "Turn off unused lights.",
                    "savedKg": 0.0,
                    "category": "energy",
                },
            ]
        }
    )
    mock_client = _make_mock_groq_client(dup_payload)
    result = ai_service.generate_eco_recommendations_with_meta(
        _sample_summary(), client=mock_client
    )
    assert result["source"] == "fallback"
    assert len(result["recommendations"]) == 3
