"""Automated pytest suite for EcoTrack Flask REST API (Phase 2, mocked services)."""

from typing import Any, Dict, List

import pytest

from app import ServiceUnavailableError, create_app


class MockDatabase:
    """In-memory mock database isolated to the test suite."""

    def __init__(self) -> None:
        self.users: Dict[str, Dict[str, Any]] = {}
        self.logs: Dict[str, List[Dict[str, Any]]] = {}

    def upsert_user_profile(
        self, uid: str, name: str, daily_budget_kg: float
    ) -> Dict[str, Any]:
        existing = self.users.get(uid)
        if existing:
            existing["name"] = name
            existing["dailyBudgetKg"] = daily_budget_kg
            return dict(existing)

        profile = {
            "uid": uid,
            "name": name,
            "dailyBudgetKg": daily_budget_kg,
            "streak": 0,
            "badges": [],
        }
        self.users[uid] = profile
        self.logs.setdefault(uid, [])
        return dict(profile)

    def get_user_profile(self, uid: str) -> Dict[str, Any] | None:
        user = self.users.get(uid)
        return dict(user) if user else None

    def add_activity_log(
        self,
        uid: str,
        date_str: str,
        category: str,
        activity_type: str,
        value: float,
        unit: str,
        co2_kg: float,
    ) -> float:
        entry = {
            "date": date_str,
            "category": category,
            "activityType": activity_type,
            "value": value,
            "unit": unit,
            "co2Kg": co2_kg,
        }
        self.logs.setdefault(uid, []).append(entry)
        return sum(
            item["co2Kg"]
            for item in self.logs[uid]
            if item["date"] == date_str
        )

    def update_user_progress(
        self, uid: str, streak: int, new_badges: List[str]
    ) -> None:
        user = self.users[uid]
        user["streak"] = streak
        for badge in new_badges:
            if badge not in user["badges"]:
                user["badges"].append(badge)

    def get_dashboard_data(self, uid: str, date_str: str) -> Dict[str, Any]:
        user_logs = self.logs.get(uid, [])
        breakdown = {"transport": 0.0, "food": 0.0, "energy": 0.0}
        daily_total = 0.0
        history_totals: Dict[str, float] = {}

        for item in user_logs:
            item_date = item["date"]
            history_totals[item_date] = round(
                history_totals.get(item_date, 0.0) + item["co2Kg"], 4
            )
            if item_date == date_str:
                daily_total = round(daily_total + item["co2Kg"], 4)
                breakdown[item["category"]] = round(
                    breakdown[item["category"]] + item["co2Kg"], 4
                )

        # Only include dates that actually have logged activity.
        history = [
            {"date": d, "co2Kg": total}
            for d, total in sorted(history_totals.items())
        ]
        return {
            "dailyTotalKg": daily_total,
            "breakdown": breakdown,
            "history": history,
        }


def _mock_verify_token(token: str) -> Dict[str, Any]:
    valid_tokens = {
        "token-safa": {"uid": "user-safa", "email": "safa@example.com"},
        "token-arjun": {"uid": "user-arjun", "email": "arjun@example.com"},
    }
    if token not in valid_tokens:
        raise ValueError("Invalid token")
    return valid_tokens[token]


def _mock_calculate_co2(category: str, activity_type: str, value: float) -> float:
    factors = {
        ("transport", "car_petrol"): 0.192,
        ("transport", "bus"): 0.089,
        ("food", "chicken"): 1.52,
        ("food", "vegetarian"): 0.75,
        ("energy", "electricity"): 0.5,
        ("energy", "lpg_gas"): 2.98,
    }
    return round(factors[(category, activity_type)] * value, 4)


def _mock_evaluate_progress(
    user_data: Dict[str, Any], today_total_kg: float
) -> Dict[str, Any]:
    new_badges = ["First Step"] if "First Step" not in user_data.get("badges", []) else []
    return {"streak": 3, "newBadges": new_badges}


def _mock_generate_recommendations(user_summary: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {
            "title": "Switch to Metro",
            "description": "Consider using public transportation where available.",
            "savedKg": 2.1,
            "category": "transport",
        }
    ]


def _auth_header(token: str = "token-safa") -> Dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def mock_db() -> MockDatabase:
    return MockDatabase()


@pytest.fixture()
def client(mock_db: MockDatabase):
    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": _mock_calculate_co2,
            "evaluate_progress": _mock_evaluate_progress,
            "generate_recommendations": _mock_generate_recommendations,
        }
    )
    app.config["TESTING"] = True
    return app.test_client()


# --- Health & CORS ---


def test_health_endpoint(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok", "service": "ecotrack-backend"}


@pytest.mark.parametrize("origin", ["http://localhost:5173", "http://localhost:3000"])
def test_cors_allowed_origins(client, origin):
    resp = client.get("/api/health", headers={"Origin": origin})
    assert resp.status_code == 200
    assert resp.headers.get("Access-Control-Allow-Origin") == origin

    preflight = client.options(
        "/api/logs",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization, Content-Type",
        },
    )
    assert preflight.status_code in (200, 204)
    assert preflight.headers.get("Access-Control-Allow-Origin") == origin


def test_cors_disallowed_origin(client):
    resp = client.get("/api/health", headers={"Origin": "http://evil.example.com"})
    assert resp.status_code == 200
    assert resp.headers.get("Access-Control-Allow-Origin") is None


# --- Authentication ---


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("POST", "/api/user/setup", {"name": "Safa", "dailyBudgetKg": 12.0}),
        (
            "POST",
            "/api/logs",
            {
                "category": "transport",
                "activityType": "car_petrol",
                "value": 15,
                "unit": "km",
                "date": "2026-12-03",
            },
        ),
        ("GET", "/api/dashboard?date=2026-12-03", None),
        ("POST", "/api/recommendations", {"date": "2026-12-03"}),
    ],
)
def test_missing_or_invalid_auth_rejected(client, method, path, body):
    # Missing header
    r1 = client.open(path, method=method, json=body)
    assert r1.status_code == 401
    assert "error" in r1.get_json()

    # Wrong scheme
    r2 = client.open(
        path, method=method, json=body, headers={"Authorization": "Basic abc"}
    )
    assert r2.status_code == 401

    # Invalid token
    r3 = client.open(
        path, method=method, json=body, headers=_auth_header("bad-token")
    )
    assert r3.status_code == 401


# --- POST /api/user/setup ---


def test_user_setup_and_preserve_existing_data(client):
    setup_resp = client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    assert setup_resp.status_code == 200
    data = setup_resp.get_json()
    assert data["status"] == "success"
    assert data["user"]["name"] == "Safa"
    assert data["user"]["dailyBudgetKg"] == 12.0

    # Log an activity so user has history, streak, and badges
    log_resp = client.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "car_petrol",
            "value": 15,
            "unit": "km",
            "date": "2026-12-03",
        },
    )
    assert log_resp.status_code == 201

    # Repeated setup updates profile without erasing activity history/badges
    repeat_resp = client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa K.", "dailyBudgetKg": 10.5},
    )
    assert repeat_resp.status_code == 200
    assert repeat_resp.get_json()["user"]["name"] == "Safa K."
    assert repeat_resp.get_json()["user"]["dailyBudgetKg"] == 10.5

    dash = client.get(
        "/api/dashboard?date=2026-12-03", headers=_auth_header()
    ).get_json()
    assert dash["dailyTotalKg"] == 2.88
    assert dash["dailyBudgetKg"] == 10.5
    assert dash["badges"] == ["First Step"]


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"name": "   ", "dailyBudgetKg": 12.0},
        {"name": "Safa", "dailyBudgetKg": 0},
        {"name": "Safa", "dailyBudgetKg": -5},
        {"name": "Safa", "dailyBudgetKg": True},
        {"name": "Safa", "dailyBudgetKg": float("nan")},
        {"name": "Safa", "dailyBudgetKg": float("inf")},
    ],
)
def test_user_setup_validation_errors(client, payload):
    resp = client.post("/api/user/setup", headers=_auth_header(), json=payload)
    assert resp.status_code == 400
    assert "error" in resp.get_json()


# --- POST /api/logs ---


def test_create_log_success_and_structure(client):
    client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    resp1 = client.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "car_petrol",
            "value": 15,
            "unit": "km",
            "date": "2026-12-03",
        },
    )
    assert resp1.status_code == 201
    body1 = resp1.get_json()
    assert body1 == {
        "co2Kg": 2.88,
        "dailyTotalKg": 2.88,
        "dailyBudgetKg": 12.0,
        "streak": 3,
        "newBadges": ["First Step"],
    }

    resp2 = client.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "food",
            "activityType": "chicken",
            "value": 1,
            "unit": "meals",
            "date": "2026-12-03",
        },
    )
    assert resp2.status_code == 201
    assert resp2.get_json()["dailyTotalKg"] == 4.4
    assert resp2.get_json()["newBadges"] == []


@pytest.mark.parametrize(
    "payload",
    [
        # Unsupported category
        {
            "category": "shopping",
            "activityType": "clothes",
            "value": 2,
            "unit": "items",
            "date": "2026-12-03",
        },
        # Unsupported activityType for transport
        {
            "category": "transport",
            "activityType": "rocket",
            "value": 10,
            "unit": "km",
            "date": "2026-12-03",
        },
        # Wrong unit for transport
        {
            "category": "transport",
            "activityType": "car_petrol",
            "value": 15,
            "unit": "miles",
            "date": "2026-12-03",
        },
        # Wrong unit for lpg_gas (expects kg, not kWh)
        {
            "category": "energy",
            "activityType": "lpg_gas",
            "value": 2,
            "unit": "kWh",
            "date": "2026-12-03",
        },
        # Non-positive value
        {
            "category": "energy",
            "activityType": "electricity",
            "value": 0,
            "unit": "kWh",
            "date": "2026-12-03",
        },
        # Boolean value
        {
            "category": "energy",
            "activityType": "electricity",
            "value": True,
            "unit": "kWh",
            "date": "2026-12-03",
        },
        # Invalid date format
        {
            "category": "food",
            "activityType": "vegan",
            "value": 1,
            "unit": "meals",
            "date": "2026-12-3",
        },
        {
            "category": "food",
            "activityType": "vegan",
            "value": 1,
            "unit": "meals",
            "date": "2026-02-30",
        },
    ],
)
def test_create_log_validation_errors(client, payload):
    client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    resp = client.post("/api/logs", headers=_auth_header(), json=payload)
    assert resp.status_code == 400
    assert "error" in resp.get_json()


@pytest.mark.parametrize(
    "invalid_co2",
    [-1.5, -0.0001, "2.5", None, {"co2": 1.0}, True, False, float("nan"), float("inf"), float("-inf")],
)
def test_invalid_calculate_co2_rejected_without_db_writes(mock_db, invalid_co2):
    """Invalid calculate_co2() outputs must return 503 and never write to the DB."""
    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": lambda _c, _a, _v: invalid_co2,
            "evaluate_progress": _mock_evaluate_progress,
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    resp = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "car_petrol",
            "value": 10,
            "unit": "km",
            "date": "2026-12-03",
        },
    )
    assert resp.status_code == 503
    assert resp.get_json() == {"error": "Carbon calculation service returned invalid data."}
    assert mock_db.logs.get("user-safa", []) == []


@pytest.mark.parametrize("zero_co2", [0, 0.0])
def test_zero_emission_calculate_co2_allowed(mock_db, zero_co2):
    """Legitimate zero-emission results (e.g. bike_walk) must be accepted and stored."""
    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": lambda _c, _a, _v: zero_co2,
            "evaluate_progress": _mock_evaluate_progress,
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    resp = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "bike_walk",
            "value": 5,
            "unit": "km",
            "date": "2026-12-03",
        },
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["co2Kg"] == 0.0
    assert body["dailyTotalKg"] == 0.0
    assert len(mock_db.logs["user-safa"]) == 1


@pytest.mark.parametrize(
    "bad_occupants",
    [0, -1, True, False, 2.5, "2", None],
)
def test_car_invalid_occupants_rejected(client, bad_occupants):
    client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    resp = client.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "car_petrol",
            "value": 10,
            "unit": "km",
            "date": "2026-12-03",
            "occupants": bad_occupants,
        },
    )
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_occupants_rejected_for_non_car_activity(client):
    client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    resp = client.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "bus",
            "value": 10,
            "unit": "km",
            "date": "2026-12-03",
            "occupants": 2,
        },
    )
    assert resp.status_code == 400


def test_car_default_and_explicit_occupants_forwarded_to_calculate_co2(mock_db):
    calls = []

    def _calc(category, activity_type, value, occupants=1, flight_type=None):
        calls.append((category, activity_type, value, occupants, flight_type))
        return round(0.192 * value / occupants, 4)

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": _calc,
            "evaluate_progress": _mock_evaluate_progress,
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()
    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    # Default occupants = 1 when omitted
    r1 = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "car_petrol",
            "value": 10,
            "unit": "km",
            "date": "2026-12-03",
        },
    )
    assert r1.status_code == 201
    assert calls[-1] == ("transport", "car_petrol", 10.0, 1, None)

    # Explicit occupants = 3 for car_diesel
    r2 = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "car_diesel",
            "value": 15,
            "unit": "km",
            "date": "2026-12-03",
            "occupants": 3,
        },
    )
    assert r2.status_code == 201
    assert calls[-1] == ("transport", "car_diesel", 15.0, 3, None)


@pytest.mark.parametrize("bad_flight_type", [None, "", "regional", "private", 123])
def test_flight_missing_or_invalid_flight_type_rejected(client, bad_flight_type):
    client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    payload: Dict[str, Any] = {
        "category": "transport",
        "activityType": "flight",
        "value": 500,
        "unit": "km",
        "date": "2026-12-03",
    }
    if bad_flight_type is not None:
        payload["flight_type"] = bad_flight_type

    resp = client.post("/api/logs", headers=_auth_header(), json=payload)
    assert resp.status_code == 400


def test_international_flight_rejected_without_calculation_or_db_write(mock_db):
    calc_called = {"count": 0}

    def _calc(*_args, **_kwargs):
        calc_called["count"] += 1
        return 10.0

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": _calc,
            "evaluate_progress": _mock_evaluate_progress,
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()
    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    resp = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "flight",
            "value": 1200,
            "unit": "km",
            "date": "2026-12-03",
            "flight_type": "international",
        },
    )
    assert resp.status_code == 400
    assert "international" in resp.get_json()["error"].lower()
    assert calc_called["count"] == 0
    assert mock_db.logs.get("user-safa", []) == []


def test_domestic_flight_forwards_flight_type_to_calculate_co2(mock_db):
    calls = []

    def _calc(category, activity_type, value, occupants=1, flight_type=None):
        calls.append((category, activity_type, value, occupants, flight_type))
        return 45.0

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": _calc,
            "evaluate_progress": _mock_evaluate_progress,
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()
    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    resp = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "flight",
            "value": 300,
            "unit": "km",
            "date": "2026-12-03",
            "flight_type": "domestic",
        },
    )
    assert resp.status_code == 201
    assert calls[-1] == ("transport", "flight", 300.0, 1, "domestic")


def test_future_activity_date_rejected_using_kolkata_as_of_date(mock_db):
    from app import get_current_kolkata_date

    # Verify Asia/Kolkata helper returns a valid YYYY-MM-DD string
    ist_today = get_current_kolkata_date()
    assert len(ist_today) == 10 and ist_today[4] == "-" and ist_today[7] == "-"

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "calculate_co2": _mock_calculate_co2,
            "evaluate_progress": _mock_evaluate_progress,
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()
    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    resp = c.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "bus",
            "value": 5,
            "unit": "km",
            "date": "2026-12-05",
        },
    )
    assert resp.status_code == 400
    assert "future" in resp.get_json()["error"].lower()


def test_dashboard_evaluates_live_streak_relative_to_as_of_date():
    fake_db = type(
        "DashDB",
        (),
        {
            "get_user_profile": lambda _self, _uid: {
                "uid": "user-safa",
                "name": "Safa",
                "dailyBudgetKg": 12.0,
                "streak": 5,  # stale stored streak
                "badges": ["First Step"],
            },
            "get_dashboard_data": lambda _self, uid, date_str: {
                "dailyTotalKg": 0.0,
                "breakdown": {"transport": 0.0, "food": 0.0, "energy": 0.0},
                "history": [{"date": "2026-12-01", "co2Kg": 4.0}],
                "dailySummaries": [
                    {
                        "date": "2026-12-01",
                        "totalKg": 4.0,
                        "dailyBudgetKg": 12.0,
                        "logCount": 1,
                    }
                ],
            },
        },
    )()

    streak_calls = []

    def _calc_streak(summaries, as_of_date):
        streak_calls.append((summaries, as_of_date))
        return 0  # streak reset after missed days

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: fake_db,
            "calculate_streak": _calc_streak,
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    resp = c.get("/api/dashboard?date=2026-12-04", headers=_auth_header())
    assert resp.status_code == 200
    assert resp.get_json()["streak"] == 0
    assert streak_calls == [
        (
            [
                {
                    "date": "2026-12-01",
                    "totalKg": 4.0,
                    "dailyBudgetKg": 12.0,
                    "logCount": 1,
                }
            ],
            "2026-12-04",
        )
    ]


def test_malformed_json_returns_400(client):
    resp = client.post(
        "/api/user/setup",
        headers={**_auth_header(), "Content-Type": "application/json"},
        data="{not-valid-json",
    )
    assert resp.status_code == 400
    assert "error" in resp.get_json()


def test_missing_user_profile_returns_404(client):
    r_log = client.post(
        "/api/logs",
        headers=_auth_header(),
        json={
            "category": "transport",
            "activityType": "bus",
            "value": 10,
            "unit": "km",
            "date": "2026-12-03",
        },
    )
    assert r_log.status_code == 404

    r_dash = client.get("/api/dashboard?date=2026-12-03", headers=_auth_header())
    assert r_dash.status_code == 404

    r_rec = client.post(
        "/api/recommendations",
        headers=_auth_header(),
        json={"date": "2026-12-03"},
    )
    assert r_rec.status_code == 404


# --- GET /api/dashboard ---


def test_dashboard_missing_history_and_user_isolation(client):
    # Setup User A (Safa) and User B (Arjun)
    client.post(
        "/api/user/setup",
        headers=_auth_header("token-safa"),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    client.post(
        "/api/user/setup",
        headers=_auth_header("token-arjun"),
        json={"name": "Arjun", "dailyBudgetKg": 15.0},
    )

    # Safa logs only on 2026-12-01 and 2026-12-03 (gap on 2026-12-02)
    client.post(
        "/api/logs",
        headers=_auth_header("token-safa"),
        json={
            "category": "transport",
            "activityType": "car_petrol",
            "value": 15,
            "unit": "km",
            "date": "2026-12-01",
        },
    )
    client.post(
        "/api/logs",
        headers=_auth_header("token-safa"),
        json={
            "category": "energy",
            "activityType": "electricity",
            "value": 2,
            "unit": "kWh",
            "date": "2026-12-03",
        },
    )

    # Arjun logs a huge activity on 2026-12-03
    client.post(
        "/api/logs",
        headers=_auth_header("token-arjun"),
        json={
            "category": "energy",
            "activityType": "lpg_gas",
            "value": 10,
            "unit": "kg",
            "date": "2026-12-03",
        },
    )

    resp = client.get(
        "/api/dashboard?date=2026-12-03", headers=_auth_header("token-safa")
    )
    assert resp.status_code == 200
    data = resp.get_json()

    assert data == {
        "dailyTotalKg": 1.0,
        "dailyBudgetKg": 12.0,
        "streak": 3,
        "breakdown": {"transport": 0.0, "food": 0.0, "energy": 1.0},
        "history": [
            {"date": "2026-12-01", "co2Kg": 2.88},
            {"date": "2026-12-03", "co2Kg": 1.0},
        ],
        "badges": ["First Step"],
    }
    # 2026-12-02 had no logs, so it must NOT be fabricated as a zero-emission day
    assert all(item["date"] != "2026-12-02" for item in data["history"])


def test_dashboard_invalid_date(client):
    resp = client.get("/api/dashboard?date=invalid", headers=_auth_header())
    assert resp.status_code == 400


# --- POST /api/recommendations ---


def test_recommendations_success(client):
    client.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    resp = client.post(
        "/api/recommendations",
        headers=_auth_header(),
        json={"date": "2026-12-03"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "recommendations" in body
    assert isinstance(body["recommendations"], list)
    assert body["recommendations"][0]["title"] == "Switch to Metro"
    assert set(body["recommendations"][0].keys()) == {
        "title",
        "description",
        "savedKg",
        "category",
    }


# --- Unavailable dependencies & unexpected errors ---


def test_unconfigured_production_app_returns_503_with_bearer_token():
    prod_app = create_app()
    prod_app.config["TESTING"] = True
    prod_client = prod_app.test_client()

    # Health still works publicly
    assert prod_client.get("/api/health").status_code == 200

    # Business endpoint without token still requires auth (401)
    assert (
        prod_client.post(
            "/api/user/setup", json={"name": "Safa", "dailyBudgetKg": 12.0}
        ).status_code
        == 401
    )

    # With Bearer token, unconfigured Firebase auth service returns 503 (never bypasses)
    resp = prod_client.post(
        "/api/user/setup",
        headers=_auth_header("any-token"),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    assert resp.status_code == 503
    assert "error" in resp.get_json()


def test_unavailable_ai_service_returns_503(mock_db):
    def _unavailable_ai(_summary):
        raise ServiceUnavailableError("AI recommendation service is unavailable.")

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": lambda: mock_db,
            "generate_recommendations": _unavailable_ai,
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    resp = c.post(
        "/api/recommendations",
        headers=_auth_header(),
        json={"date": "2026-12-03"},
    )
    assert resp.status_code == 503
    assert resp.get_json() == {"error": "AI recommendation service is unavailable."}


def test_unexpected_error_hides_internal_details(mock_db):
    def _broken_db():
        raise RuntimeError("secret-connection-string-leak")

    app = create_app(
        services={
            "verify_token": _mock_verify_token,
            "get_db": _broken_db,
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    resp = c.post(
        "/api/user/setup",
        headers=_auth_header(),
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    assert resp.status_code == 500
    body = resp.get_json()
    assert body == {"error": "An unexpected internal error occurred."}
    assert "secret-connection-string-leak" not in str(body)
