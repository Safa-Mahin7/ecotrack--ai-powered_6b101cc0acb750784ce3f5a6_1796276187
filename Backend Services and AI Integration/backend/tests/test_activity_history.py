"""Activity history API tests: real repository logic, simulated Firebase/Firestore."""
import pytest
from app import create_app
from firebase_config import FirestoreRepository
from test_firebase import FakeFirestoreClient


@pytest.fixture
def history_client():
    fake = FakeFirestoreClient()
    for uid in ("alice", "bob", "empty"):
        user = fake.collection("users").document(uid)
        user.set({"name": uid, "dailyBudgetKg": 12.0, "streak": 0, "badges": []})
    samples = [
        ("alice", "car", "2026-12-02", {"category": "transport", "activityType": "car_petrol", "value": 20, "unit": "km", "co2Kg": 0.96, "occupants": 4}),
        ("alice", "meal", "2026-12-03", {"category": "food", "activityType": "vegan", "value": 2, "unit": "meals", "co2Kg": 1.1}),
        ("alice", "flight", "2026-12-04", {"category": "transport", "activityType": "flight", "value": 100, "unit": "km", "co2Kg": 12.1, "flight_type": "domestic"}),
        ("bob", "private", "2026-12-03", {"category": "energy", "activityType": "electricity", "value": 3, "unit": "kWh", "co2Kg": 2.025}),
    ]
    for uid, log_id, date, data in samples:
        fake.collection("users").document(uid).collection("logs").document(log_id).set({"date": date, **data, "internalField": "not public"})
    repo = FirestoreRepository(fake)
    def verify(token):
        if token not in ("alice", "bob", "empty", "missing"):
            raise ValueError("invalid test token")
        return {"uid": token}
    app = create_app(services={"verify_token": verify, "get_db": lambda: repo})
    app.config["TESTING"] = True
    return app.test_client()


def fetch(client, query="", token="alice"):
    headers = {"Authorization": "Bearer " + token} if token else {}
    return client.get("/api/logs" + query, headers=headers)


def test_activity_history_fields_and_isolation(history_client):
    response = fetch(history_client, "?uid=bob")
    assert response.status_code == 200
    logs = response.get_json()["logs"]
    assert [item["logId"] for item in logs] == ["flight", "meal", "car"]
    assert logs[0]["flight_type"] == "domestic"
    assert logs[2]["occupants"] == 4
    assert set(logs[1]) == {"logId", "category", "activityType", "value", "unit", "date", "co2Kg"}
    assert [item["logId"] for item in fetch(history_client, token="bob").get_json()["logs"]] == ["private"]


@pytest.mark.parametrize("query,expected", [
    ("?from=2026-12-02&to=2026-12-03", ["meal", "car"]),
    ("?from=2026-12-04", ["flight"]),
    ("?to=2026-12-02", ["car"]),
    ("?from=2026-12-03&to=2026-12-03", ["meal"]),
    ("?from=2026-12-05", []),
])
def test_activity_history_date_filters(history_client, query, expected):
    response = fetch(history_client, query)
    assert response.status_code == 200
    assert [item["logId"] for item in response.get_json()["logs"]] == expected


@pytest.mark.parametrize("query", ["?from=", "?to=bad", "?from=2026-02-30", "?from=2026-12-04&to=2026-12-01"])
def test_activity_history_invalid_dates(history_client, query):
    assert fetch(history_client, query).status_code == 400


@pytest.mark.parametrize("token", [None, "invalid"])
def test_activity_history_requires_authentication(history_client, token):
    assert fetch(history_client, token=token).status_code == 401


def test_activity_history_empty_and_missing_profile(history_client):
    assert fetch(history_client, token="empty").get_json() == {"logs": []}
    assert fetch(history_client, token="missing").status_code == 404
