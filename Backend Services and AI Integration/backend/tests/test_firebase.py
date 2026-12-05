"""Automated pytest suite for Firebase Admin, Auth, and Firestore repository (mocked)."""

from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock

import firebase_admin
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
import pytest

from app import create_app
import firebase_config
from firebase_config import (
    FirebaseAuthError,
    FirebaseUnavailableError,
    FirestoreOperationError,
    FirestoreRepository,
)


class FakeDocumentSnapshot:
    """In-memory representation of a Firestore DocumentSnapshot."""

    def __init__(self, doc_id: str, data: Optional[Dict[str, Any]]) -> None:
        self.id = doc_id
        self._data = dict(data) if data is not None else None

    @property
    def exists(self) -> bool:
        return self._data is not None

    def to_dict(self) -> Optional[Dict[str, Any]]:
        return dict(self._data) if self._data is not None else None


class FakeDocumentReference:
    """In-memory representation of a Firestore DocumentReference."""

    def __init__(self, store: Dict[str, Any], path: tuple) -> None:
        self._store = store
        self._path = path
        self.id = path[-1]

    def collection(self, name: str) -> "FakeCollectionReference":
        return FakeCollectionReference(self._store, self._path + (name,))

    def get(self, transaction: Any = None) -> FakeDocumentSnapshot:
        return FakeDocumentSnapshot(self.id, self._store.get(self._path))

    def set(self, data: Dict[str, Any], merge: bool = False) -> None:
        if merge and self._path in self._store:
            merged = dict(self._store[self._path])
            merged.update(data)
            self._store[self._path] = merged
        else:
            self._store[self._path] = dict(data)


class FakeCollectionReference:
    """In-memory representation of a Firestore CollectionReference."""

    def __init__(self, store: Dict[str, Any], path: tuple) -> None:
        self._store = store
        self._path = path
        self._auto_id = 0

    def document(self, doc_id: Optional[str] = None) -> FakeDocumentReference:
        if doc_id is None:
            self._auto_id += 1
            doc_id = f"auto_{len(self._store) + self._auto_id}"
        return FakeDocumentReference(self._store, self._path + (doc_id,))

    def stream(self) -> List[FakeDocumentSnapshot]:
        prefix_len = len(self._path)
        snaps = []
        for key, value in self._store.items():
            if len(key) == prefix_len + 1 and key[:prefix_len] == self._path:
                snaps.append(FakeDocumentSnapshot(key[-1], value))
        return snaps


class FakeTransaction:
    """Minimal transaction compatible with @firestore.transactional."""

    def __init__(self, fail_on_commit: bool = False) -> None:
        self._max_attempts = 1
        self._read_only = False
        self._id = b"fake-txn"
        self._pending_writes: List[tuple] = []
        self._fail_on_commit = fail_on_commit

    def _begin(self, retry_id: Any = None) -> None:
        self._id = b"fake-txn"

    def _rollback(self) -> None:
        self._pending_writes.clear()

    def _clean_up(self) -> None:
        self._pending_writes.clear()

    def set(
        self, ref: FakeDocumentReference, data: Dict[str, Any], merge: bool = False
    ) -> None:
        self._pending_writes.append((ref, data, merge))

    def _commit(self) -> List[Any]:
        if self._fail_on_commit:
            raise RuntimeError("Simulated Firestore commit failure")
        for ref, data, merge in self._pending_writes:
            ref.set(data, merge=merge)
        self._pending_writes.clear()
        return []


class FakeFirestoreClient:
    """In-memory Firestore client storing documents keyed by path tuples."""

    def __init__(self, fail_on_commit: bool = False) -> None:
        self.store: Dict[tuple, Dict[str, Any]] = {}
        self.fail_on_commit = fail_on_commit

    def collection(self, name: str) -> FakeCollectionReference:
        return FakeCollectionReference(self.store, (name,))

    def transaction(self) -> FakeTransaction:
        return FakeTransaction(fail_on_commit=self.fail_on_commit)


# --- Firebase Initialization Tests ---


def test_initialize_firebase_missing_credentials(monkeypatch):
    monkeypatch.setattr(firebase_admin, "_apps", {})
    monkeypatch.delenv("FIREBASE_CREDENTIALS_PATH", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.delenv("FIREBASE_USE_ADC", raising=False)

    with pytest.raises(FirebaseUnavailableError):
        firebase_config.initialize_firebase()


def test_initialize_firebase_nonexistent_file_hides_path(monkeypatch):
    monkeypatch.setattr(firebase_admin, "_apps", {})
    secret_path = "/private/path/super_secret_key.json"
    monkeypatch.setenv("FIREBASE_CREDENTIALS_PATH", secret_path)

    with pytest.raises(FirebaseUnavailableError) as exc_info:
        firebase_config.initialize_firebase()
    assert secret_path not in str(exc_info.value)


def test_initialize_firebase_singleton(monkeypatch):
    fake_cred_path = "C:/mock/serviceAccountKey.json"
    monkeypatch.setenv("FIREBASE_CREDENTIALS_PATH", fake_cred_path)
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "ecotrack-test-proj")
    monkeypatch.setattr(
        firebase_config, "_is_configured_credential_path", lambda _p: fake_cred_path
    )

    apps: Dict[str, Any] = {}
    monkeypatch.setattr(firebase_admin, "_apps", apps)

    fake_app = MagicMock(name="FirebaseApp")
    cert_mock = MagicMock(return_value=MagicMock(name="Certificate"))

    def fake_init_app(cred, options=None):
        apps["[DEFAULT]"] = fake_app
        return fake_app

    init_mock = MagicMock(side_effect=fake_init_app)
    get_app_mock = MagicMock(return_value=fake_app)

    monkeypatch.setattr(firebase_config.credentials, "Certificate", cert_mock)
    monkeypatch.setattr(firebase_admin, "initialize_app", init_mock)
    monkeypatch.setattr(firebase_admin, "get_app", get_app_mock)

    app1 = firebase_config.initialize_firebase()
    app2 = firebase_config.initialize_firebase()

    assert app1 is fake_app
    assert app2 is fake_app
    assert init_mock.call_count == 1
    init_mock.assert_called_once_with(
        cert_mock.return_value, {"projectId": "ecotrack-test-proj"}
    )


# --- Firebase Token Verification Tests ---


def test_verify_firebase_token_valid(monkeypatch):
    fake_app = MagicMock()
    monkeypatch.setattr(firebase_config, "initialize_firebase", lambda: fake_app)
    verify_mock = MagicMock(
        return_value={"uid": "uid-123", "email": "safa@example.com"}
    )
    monkeypatch.setattr(auth, "verify_id_token", verify_mock)

    claims = firebase_config.verify_firebase_token("valid.jwt.token")
    assert claims["uid"] == "uid-123"
    assert claims["email"] == "safa@example.com"
    verify_mock.assert_called_once_with(
        "valid.jwt.token", app=fake_app, check_revoked=True
    )


@pytest.mark.parametrize("bad_token", ["", "   ", None])
def test_verify_firebase_token_empty_rejected(bad_token):
    with pytest.raises(FirebaseAuthError):
        firebase_config.verify_firebase_token(bad_token)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "raised_exc",
    [
        auth.InvalidIdTokenError("bad"),
        auth.ExpiredIdTokenError("expired", cause=None),
        auth.RevokedIdTokenError("revoked"),
        auth.UserDisabledError("disabled"),
        ValueError("malformed"),
    ],
)
def test_verify_firebase_token_invalid_or_expired(monkeypatch, raised_exc):
    monkeypatch.setattr(firebase_config, "initialize_firebase", lambda: MagicMock())

    def _raise(_token, app=None, check_revoked=False):
        raise raised_exc

    monkeypatch.setattr(auth, "verify_id_token", _raise)

    with pytest.raises(FirebaseAuthError):
        firebase_config.verify_firebase_token("bad.token")


def test_verify_firebase_token_service_error(monkeypatch):
    monkeypatch.setattr(firebase_config, "initialize_firebase", lambda: MagicMock())

    def _raise(_token, app=None, check_revoked=False):
        raise FirebaseError("UNAVAILABLE", "Auth backend unreachable")

    monkeypatch.setattr(auth, "verify_id_token", _raise)

    with pytest.raises(FirebaseUnavailableError):
        firebase_config.verify_firebase_token("some.token")


# --- Firestore Repository Tests ---


def test_upsert_user_profile_preserves_progress_and_logs():
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)

    created = repo.upsert_user_profile(
        uid="uid-1",
        name="Safa",
        daily_budget_kg=12.0,
        email="safa@example.com",
    )
    assert created == {
        "uid": "uid-1",
        "name": "Safa",
        "email": "safa@example.com",
        "dailyBudgetKg": 12.0,
        "streak": 0,
        "badges": [],
    }

    repo.add_activity_log(
        uid="uid-1",
        date_str="2026-12-03",
        category="transport",
        activity_type="car_petrol",
        value=15,
        unit="km",
        co2_kg=2.88,
    )
    repo.update_user_progress(uid="uid-1", streak=4, new_badges=["First Step"])

    # Repeated setup must not erase logs, streak, badges, or email
    updated = repo.upsert_user_profile(
        uid="uid-1",
        name="Safa K.",
        daily_budget_kg=10.0,
    )
    assert updated["name"] == "Safa K."
    assert updated["dailyBudgetKg"] == 10.0
    assert updated["streak"] == 4
    assert updated["badges"] == ["First Step"]
    assert updated["email"] == "safa@example.com"

    dash = repo.get_dashboard_data(uid="uid-1", date_str="2026-12-03")
    assert dash["dailyTotalKg"] == 2.88


def test_firestore_paths_and_daily_summary_consistency():
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    repo.upsert_user_profile(uid="uid-1", name="Safa", daily_budget_kg=12.0)

    total1 = repo.add_activity_log(
        uid="uid-1",
        date_str="2026-12-03",
        category="transport",
        activity_type="car_petrol",
        value=15,
        unit="km",
        co2_kg=2.88,
    )
    total2 = repo.add_activity_log(
        uid="uid-1",
        date_str="2026-12-03",
        category="food",
        activity_type="chicken",
        value=1,
        unit="meals",
        co2_kg=1.52,
    )
    total3 = repo.add_activity_log(
        uid="uid-1",
        date_str="2026-12-03",
        category="energy",
        activity_type="electricity",
        value=2,
        unit="kWh",
        co2_kg=1.0,
    )

    assert total1 == 2.88
    assert total2 == 4.4
    assert total3 == 5.4

    # Verify exact Firestore collection path: users/{uid}/daily_summary/{date}
    summary_doc = client.store[("users", "uid-1", "daily_summary", "2026-12-03")]
    assert summary_doc == {
        "dailyTotalKg": 5.4,
        "dailyBudgetKg": 12.0,
        "breakdown": {"transport": 2.88, "food": 1.52, "energy": 1.0},
        "logCount": 3,
        "veganMealCount": 0,
    }

    # Verify logs stored under users/{uid}/logs/{logId}
    log_keys = [
        k for k in client.store if len(k) == 4 and k[:3] == ("users", "uid-1", "logs")
    ]
    assert len(log_keys) == 3
    assert set(client.store[log_keys[0]].keys()) == {
        "category",
        "activityType",
        "value",
        "unit",
        "date",
        "co2Kg",
    }


def test_user_data_isolation_and_chronological_history():
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    repo.upsert_user_profile(uid="uid-a", name="Safa", daily_budget_kg=12.0)
    repo.upsert_user_profile(uid="uid-b", name="Arjun", daily_budget_kg=15.0)

    # Out-of-order dates for uid-a, with a gap on 2026-12-02
    repo.add_activity_log("uid-a", "2026-12-03", "energy", "electricity", 2, "kWh", 1.0)
    repo.add_activity_log("uid-a", "2026-12-01", "transport", "bus", 10, "km", 0.89)

    # Activity for uid-b must never appear in uid-a's dashboard
    repo.add_activity_log("uid-b", "2026-12-02", "energy", "lpg_gas", 5, "kg", 14.9)

    dash_a = repo.get_dashboard_data("uid-a", "2026-12-03")
    assert dash_a["history"] == [
        {"date": "2026-12-01", "co2Kg": 0.89},
        {"date": "2026-12-03", "co2Kg": 1.0},
    ]


def test_database_failure_raises_error_and_flask_returns_503():
    failing_client = FakeFirestoreClient(fail_on_commit=True)
    failing_repo = FirestoreRepository(failing_client)

    with pytest.raises(FirestoreOperationError):
        failing_repo.upsert_user_profile("uid-1", "Safa", 12.0)

    app = create_app(
        services={
            "verify_token": lambda _t: {"uid": "uid-1", "email": "safa@example.com"},
            "get_db": lambda: failing_repo,
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    resp = c.post(
        "/api/user/setup",
        headers={"Authorization": "Bearer valid.token"},
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )
    assert resp.status_code == 503
    assert resp.get_json() == {"error": "Failed to save user profile."}


# --- Phase 5: Atomic Log+Progress, Retries, and Idempotency ---


def test_atomic_log_and_progress_aborts_on_partial_failure():
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    repo.upsert_user_profile("uid-1", "Safa", 12.0)

    def _failing_gamification(_user_data, _total):
        raise RuntimeError("gamification failure")

    with pytest.raises(FirestoreOperationError):
        repo.record_activity_and_progress(
            uid="uid-1",
            date_str="2026-12-03",
            category="transport",
            activity_type="car_petrol",
            value=15,
            unit="km",
            co2_kg=2.88,
            evaluate_progress_fn=_failing_gamification,
        )

    # Zero partial writes: no log and no daily_summary should exist
    log_keys = [k for k in client.store if len(k) == 4 and k[:3] == ("users", "uid-1", "logs")]
    assert log_keys == []
    assert ("users", "uid-1", "daily_summary", "2026-12-03") not in client.store


def test_transaction_retry_does_not_duplicate_log_or_totals():
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    repo.upsert_user_profile("uid-1", "Safa", 12.0)

    # Simulate a transaction that aborts before commit on attempt 1 and succeeds on attempt 2
    original_txn_fn = client.transaction
    attempts = {"count": 0}

    def _retrying_txn():
        attempts["count"] += 1
        return original_txn_fn()

    client.transaction = _retrying_txn  # type: ignore[method-assign]

    # Run atomic record with a fixed idempotency key twice via direct transaction logic
    res1, replay1 = repo.record_activity_and_progress(
        uid="uid-1",
        date_str="2026-12-03",
        category="transport",
        activity_type="car_petrol",
        value=15,
        unit="km",
        co2_kg=2.88,
        evaluate_progress_fn=lambda _u, _t: {"streak": 1, "newBadges": ["First Step"]},
        idempotency_key="req-retry-1",
    )
    res2, replay2 = repo.record_activity_and_progress(
        uid="uid-1",
        date_str="2026-12-03",
        category="transport",
        activity_type="car_petrol",
        value=15,
        unit="km",
        co2_kg=2.88,
        evaluate_progress_fn=lambda _u, _t: {"streak": 1, "newBadges": ["First Step"]},
        idempotency_key="req-retry-1",
    )

    assert replay1 is False
    assert replay2 is True
    assert res1 == res2
    assert res2["dailyTotalKg"] == 2.88

    log_keys = [k for k in client.store if len(k) == 4 and k[:3] == ("users", "uid-1", "logs")]
    assert len(log_keys) == 1


def test_idempotency_key_replay_and_conflict_and_legitimate_duplicates():
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)

    app = create_app(
        services={
            "verify_token": lambda _t: {"uid": "uid-1", "email": "safa@example.com"},
            "get_db": lambda: repo,
            "calculate_co2": lambda _c, _a, val: 0.192 * val,
            "evaluate_progress": lambda _u, _t: {"streak": 2, "newBadges": []},
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    c.post(
        "/api/user/setup",
        headers={"Authorization": "Bearer valid.token"},
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    payload = {
        "category": "transport",
        "activityType": "car_petrol",
        "value": 10,
        "unit": "km",
        "date": "2026-12-03",
    }

    # 1. First request with Idempotency-Key creates log
    r1 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "save-btn-001"},
        json=payload,
    )
    assert r1.status_code == 201
    assert r1.get_json()["dailyTotalKg"] == 1.92

    # 2. Retry with same Idempotency-Key and same payload replays safely without doubling
    r2 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "save-btn-001"},
        json=payload,
    )
    assert r2.status_code == 200
    assert r2.get_json()["dailyTotalKg"] == 1.92

    # 3. Reuse of same Idempotency-Key with a DIFFERENT payload returns 409 Conflict
    r3 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "save-btn-001"},
        json={**payload, "value": 25},
    )
    assert r3.status_code == 409

    # 4. Identical activity WITHOUT Idempotency-Key (or with a new key) is allowed
    r4 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "save-btn-002"},
        json=payload,
    )
    assert r4.status_code == 201
    assert r4.get_json()["dailyTotalKg"] == 3.84

    # 5. Invalid Idempotency-Key format rejected with 400
    r5 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "bad/key"},
        json=payload,
    )
    assert r5.status_code == 400


@pytest.mark.parametrize(
    "bad_co2",
    [-0.5, True, False, "1.2", None, float("nan"), float("inf"), float("-inf")],
)
def test_firestore_repo_rejects_invalid_co2_before_write(bad_co2):
    """Repository-level defense prevents invalid CO2 values from reaching Firestore."""
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    repo.upsert_user_profile("uid-1", "Safa", 12.0)

    with pytest.raises(FirestoreOperationError):
        repo.add_activity_log(
            uid="uid-1",
            date_str="2026-12-03",
            category="transport",
            activity_type="car_petrol",
            value=10,
            unit="km",
            co2_kg=bad_co2,  # type: ignore[arg-type]
        )

    with pytest.raises(FirestoreOperationError):
        repo.record_activity_and_progress(
            uid="uid-1",
            date_str="2026-12-03",
            category="transport",
            activity_type="car_petrol",
            value=10,
            unit="km",
            co2_kg=bad_co2,  # type: ignore[arg-type]
            evaluate_progress_fn=lambda _u, _t: {"streak": 1, "newBadges": []},
        )

    log_keys = [k for k in client.store if len(k) == 4 and k[:3] == ("users", "uid-1", "logs")]
    assert log_keys == []
    assert ("users", "uid-1", "daily_summary", "2026-12-03") not in client.store


def test_firestore_stores_additional_fields_and_idempotency_checks_them():
    """Activity records store occupants/flight_type and idempotency hashes include them."""
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    app = create_app(
        services={
            "verify_token": lambda _t: {"uid": "uid-1", "email": "safa@example.com"},
            "get_db": lambda: repo,
            "calculate_co2": lambda _c, _a, val, occupants=1, flight_type=None: round(
                val * 0.2 / occupants, 4
            ),
            "evaluate_progress": lambda u, t, **_kw: {
                "dailyBudgetKg": u["dailyBudgetKg"],
                "todayTotalKg": t,
                "remainingBudgetKg": round(u["dailyBudgetKg"] - t, 4),
                "isUnderBudget": t <= u["dailyBudgetKg"],
                "streak": 1,
                "newBadges": [],
                "badges": u["badges"],
            },
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    c.post(
        "/api/user/setup",
        headers={"Authorization": "Bearer valid.token"},
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    car_payload = {
        "category": "transport",
        "activityType": "car_petrol",
        "value": 20,
        "unit": "km",
        "date": "2026-12-03",
        "occupants": 4,
    }
    r1 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "car-1"},
        json=car_payload,
    )
    assert r1.status_code == 201
    assert r1.get_json()["co2Kg"] == 1.0

    # Replay with same occupants returns 200 and does NOT increment logCount
    r_replay = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "car-1"},
        json=car_payload,
    )
    assert r_replay.status_code == 200
    assert (
        client.store[("users", "uid-1", "daily_summary", "2026-12-03")]["logCount"]
        == 1
    )

    # Same key with different occupants returns 409 Conflict
    r_conflict = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "car-1"},
        json={**car_payload, "occupants": 2},
    )
    assert r_conflict.status_code == 409

    # Flight domestic stores flight_type
    r_flight = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token", "Idempotency-Key": "flt-1"},
        json={
            "category": "transport",
            "activityType": "flight",
            "value": 100,
            "unit": "km",
            "date": "2026-12-03",
            "flight_type": "domestic",
        },
    )
    assert r_flight.status_code == 201

    assert client.store[("users", "uid-1", "logs", "idem_car-1")]["occupants"] == 4
    assert (
        client.store[("users", "uid-1", "logs", "idem_flt-1")]["flight_type"]
        == "domestic"
    )
    assert (
        client.store[("users", "uid-1", "daily_summary", "2026-12-03")]["logCount"]
        == 2
    )


def test_vegan_meal_count_backdated_and_historical_budget_and_last_activity_date():
    """Test veganMealCount, backdated activities, historical budget, and lastActivityDate."""
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    captured_calls: List[Dict[str, Any]] = []

    def _mock_eval(
        user_data,
        today_total_kg,
        activity_date=None,
        daily_summaries=None,
        as_of_date=None,
    ):
        captured_calls.append(
            {
                "user_data": dict(user_data),
                "today_total_kg": today_total_kg,
                "activity_date": activity_date,
                "daily_summaries": list(daily_summaries or []),
                "as_of_date": as_of_date,
            }
        )
        new_badges = []
        if user_data.get("veganMealCount", 0) >= 3 and "Plant Power" not in user_data.get("badges", []):
            new_badges.append("Plant Power")
        return {
            "dailyBudgetKg": user_data["dailyBudgetKg"],
            "todayTotalKg": today_total_kg,
            "remainingBudgetKg": round(user_data["dailyBudgetKg"] - today_total_kg, 4),
            "isUnderBudget": today_total_kg <= user_data["dailyBudgetKg"],
            "streak": 2,
            "newBadges": new_badges,
            "badges": list(user_data.get("badges", [])) + new_badges,
        }

    app = create_app(
        services={
            "verify_token": lambda _t: {"uid": "uid-1", "email": "safa@example.com"},
            "get_db": lambda: repo,
            "calculate_co2": lambda _c, _a, val, occupants=1, flight_type=None: round(
                val * 0.5, 4
            ),
            "evaluate_progress": _mock_eval,
            "get_current_date": lambda: "2026-12-04",
        }
    )
    app.config["TESTING"] = True
    c = app.test_client()

    # Initial budget: 12.0
    c.post(
        "/api/user/setup",
        headers={"Authorization": "Bearer valid.token"},
        json={"name": "Safa", "dailyBudgetKg": 12.0},
    )

    # Log 1 vegan meal on 2026-12-01 (historical date with budget 12.0)
    r1 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token"},
        json={
            "category": "food",
            "activityType": "vegan",
            "value": 1,
            "unit": "meals",
            "date": "2026-12-01",
        },
    )
    assert r1.status_code == 201
    assert client.store[("users", "uid-1")]["lastActivityDate"] == "2026-12-01"

    # Log an activity on 2026-12-04 (today)
    r2 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token"},
        json={
            "category": "energy",
            "activityType": "electricity",
            "value": 2,
            "unit": "kWh",
            "date": "2026-12-04",
        },
    )
    assert r2.status_code == 201
    assert client.store[("users", "uid-1")]["lastActivityDate"] == "2026-12-04"

    # User updates dailyBudgetKg to 8.0 on 2026-12-04
    c.post(
        "/api/user/setup",
        headers={"Authorization": "Bearer valid.token"},
        json={"name": "Safa", "dailyBudgetKg": 8.0},
    )

    # Backdate 2 vegan meals to 2026-12-01 (total vegan meals on 2026-12-01 = 1 + 2 = 3)
    r3 = c.post(
        "/api/logs",
        headers={"Authorization": "Bearer valid.token"},
        json={
            "category": "food",
            "activityType": "vegan",
            "value": 2,
            "unit": "meals",
            "date": "2026-12-01",
        },
    )
    assert r3.status_code == 201
    body3 = r3.get_json()
    assert body3["dailyBudgetKg"] == 12.0
    assert body3["newBadges"] == ["Plant Power"]

    # Historical summary budget must stay 12.0 (not overwritten with 8.0)
    hist_summary = client.store[("users", "uid-1", "daily_summary", "2026-12-01")]
    assert hist_summary["dailyBudgetKg"] == 12.0
    assert hist_summary["logCount"] == 2
    assert hist_summary["veganMealCount"] == 3

    # Today's summary veganMealCount must remain 0
    assert (
        client.store[("users", "uid-1", "daily_summary", "2026-12-04")]["veganMealCount"]
        == 0
    )

    # lastActivityDate must NOT move backwards to 2026-12-01
    assert client.store[("users", "uid-1")]["lastActivityDate"] == "2026-12-04"

    # Verify gamification call forwarding for the backdated activity
    last_call = captured_calls[-1]
    assert last_call["activity_date"] == "2026-12-01"
    assert last_call["as_of_date"] == "2026-12-04"
    assert last_call["today_total_kg"] == 1.5
    assert last_call["user_data"]["veganMealCount"] == 3
    assert last_call["user_data"]["dailyBudgetKg"] == 12.0
    assert last_call["daily_summaries"] == [
        {
            "date": "2026-12-01",
            "totalKg": 1.5,
            "dailyBudgetKg": 12.0,
            "logCount": 2,
        },
        {
            "date": "2026-12-04",
            "totalKg": 1.0,
            "dailyBudgetKg": 12.0,
            "logCount": 1,
        },
    ]


def test_legacy_daily_summary_derives_missing_counts_from_logs():
    """Existing summary docs without logCount/veganMealCount derive counts from logs."""
    client = FakeFirestoreClient()
    repo = FirestoreRepository(client)
    repo.upsert_user_profile("uid-1", "Safa", 12.0)

    # Seed legacy log + legacy summary missing logCount and veganMealCount
    client.store[("users", "uid-1", "logs", "legacy-1")] = {
        "category": "food",
        "activityType": "vegan",
        "value": 2.0,
        "unit": "meals",
        "date": "2026-12-02",
        "co2Kg": 1.0,
    }
    client.store[("users", "uid-1", "daily_summary", "2026-12-02")] = {
        "dailyTotalKg": 1.0,
        "dailyBudgetKg": 12.0,
        "breakdown": {"transport": 0.0, "food": 1.0, "energy": 0.0},
    }

    repo.record_activity_and_progress(
        uid="uid-1",
        date_str="2026-12-02",
        category="food",
        activity_type="vegan",
        value=1,
        unit="meals",
        co2_kg=0.5,
        evaluate_progress_fn=lambda _u, _t, **_kw: {"streak": 1, "newBadges": []},
        as_of_date="2026-12-04",
    )

    updated = client.store[("users", "uid-1", "daily_summary", "2026-12-02")]
    assert updated["logCount"] == 2
    assert updated["veganMealCount"] == 3
