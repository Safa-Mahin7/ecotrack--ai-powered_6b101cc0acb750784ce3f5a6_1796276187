"""Firebase Admin SDK initialization, Auth verification, and Cloud Firestore repository."""

import hashlib
import inspect
import json
import math
import os
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import firebase_admin
from firebase_admin import auth, credentials, firestore
from firebase_admin.exceptions import FirebaseError

_INIT_LOCK = threading.Lock()
_PLACEHOLDER_PROJECT_IDS = {"", "your_firebase_project_id_here"}


class FirebaseUnavailableError(Exception):
    """Raised when Firebase Admin or Firestore is unconfigured or unreachable."""


class FirebaseAuthError(Exception):
    """Raised when a Firebase ID token is missing, malformed, invalid, or expired."""


class FirestoreOperationError(Exception):
    """Raised when a Firestore read or write operation fails."""


class IdempotencyConflictError(Exception):
    """Raised when an Idempotency-Key is reused with a different payload."""


def _validate_co2_kg(co2_kg: Any) -> float:
    """Validate that co2_kg is a finite, non-negative number (not bool)."""
    if isinstance(co2_kg, bool) or not isinstance(co2_kg, (int, float)):
        raise FirestoreOperationError("Calculated CO2 value must be a valid number.")
    numeric_value = float(co2_kg)
    if not math.isfinite(numeric_value) or numeric_value < 0:
        raise FirestoreOperationError(
            "Calculated CO2 value must be a finite non-negative number."
        )
    return round(numeric_value, 4)


def _is_configured_credential_path(raw_path: Optional[str]) -> Optional[str]:
    """Return resolved credential file path if set and present, else None."""
    if not raw_path or not raw_path.strip():
        return None
    resolved = os.path.abspath(os.path.expanduser(raw_path.strip()))
    if os.path.isfile(resolved):
        return resolved
    return None


def initialize_firebase() -> firebase_admin.App:
    """Initialize and return the singleton Firebase Admin app.

    Supports either a local service-account JSON file via FIREBASE_CREDENTIALS_PATH
    or Application Default Credentials when GOOGLE_APPLICATION_CREDENTIALS or
    FIREBASE_USE_ADC=true is configured.
    """
    with _INIT_LOCK:
        if firebase_admin._apps:
            return firebase_admin.get_app()

        cred_path_env = os.getenv("FIREBASE_CREDENTIALS_PATH")
        gac_env = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
        use_adc = os.getenv("FIREBASE_USE_ADC", "").lower() == "true"

        cred: Any = None
        if cred_path_env and cred_path_env.strip():
            resolved_path = _is_configured_credential_path(cred_path_env)
            if not resolved_path:
                raise FirebaseUnavailableError(
                    "Firebase credentials file is missing or not configured."
                )
            try:
                cred = credentials.Certificate(resolved_path)
            except Exception as exc:
                raise FirebaseUnavailableError(
                    "Firebase credentials configuration is invalid."
                ) from exc
        elif (gac_env and _is_configured_credential_path(gac_env)) or use_adc:
            try:
                cred = credentials.ApplicationDefault()
            except Exception as exc:
                raise FirebaseUnavailableError(
                    "Firebase Application Default Credentials are unavailable."
                ) from exc
        else:
            raise FirebaseUnavailableError(
                "Firebase credentials are not configured."
            )

        options: Dict[str, str] = {}
        project_id = (os.getenv("FIREBASE_PROJECT_ID") or "").strip()
        if project_id not in _PLACEHOLDER_PROJECT_IDS:
            options["projectId"] = project_id

        try:
            return firebase_admin.initialize_app(cred, options or None)
        except ValueError:
            # Another caller initialized the default app concurrently.
            return firebase_admin.get_app()
        except Exception as exc:
            raise FirebaseUnavailableError(
                "Failed to initialize Firebase Admin SDK."
            ) from exc


def get_firestore_client() -> Any:
    """Return an initialized Cloud Firestore client."""
    app = initialize_firebase()
    try:
        return firestore.client(app=app)
    except Exception as exc:
        raise FirebaseUnavailableError(
            "Cloud Firestore client is unavailable."
        ) from exc


def verify_firebase_token(id_token: str) -> Dict[str, Any]:
    """Verify a Firebase ID token and return decoded user claims containing 'uid'."""
    if not isinstance(id_token, str) or not id_token.strip():
        raise FirebaseAuthError("Missing or invalid authentication token.")

    app = initialize_firebase()

    try:
        decoded = auth.verify_id_token(id_token.strip(), app=app, check_revoked=True)
    except (
        auth.InvalidIdTokenError,
        auth.ExpiredIdTokenError,
        auth.RevokedIdTokenError,
        auth.UserDisabledError,
        ValueError,
    ) as exc:
        raise FirebaseAuthError("Invalid, revoked, or expired authentication token.") from exc
    except FirebaseError as exc:
        raise FirebaseUnavailableError(
            "Firebase Authentication service is unavailable."
        ) from exc
    except Exception as exc:
        raise FirebaseUnavailableError(
            "Firebase Authentication service is unavailable."
        ) from exc

    if not isinstance(decoded, dict) or not decoded.get("uid"):
        raise FirebaseAuthError("Invalid or expired authentication token.")

    return decoded


def _normalize_meal_count(value: float) -> Union[int, float]:
    """Return int when meal count is whole, else rounded float."""
    rounded = round(float(value), 4)
    return int(rounded) if rounded.is_integer() else rounded


def _stream_with_optional_txn(col_or_query: Any, txn: Any = None) -> List[Any]:
    """Stream a collection or query, passing transaction=txn when supported."""
    if txn is not None:
        try:
            params = inspect.signature(col_or_query.stream).parameters
            if "transaction" in params or any(
                p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
            ):
                return list(col_or_query.stream(transaction=txn))
        except (TypeError, ValueError):
            pass
    return list(col_or_query.stream())


class FirestoreRepository:
    """Cloud Firestore repository scoped strictly to authenticated user UIDs."""

    accepts_email = True
    supports_atomic_log_and_progress = True

    def __init__(self, client: Any) -> None:
        if client is None:
            raise FirebaseUnavailableError("Cloud Firestore client is unavailable.")
        self._db = client

    def _user_ref(self, uid: str) -> Any:
        return self._db.collection("users").document(uid)

    def _summary_collection(self, uid: str) -> Any:
        return self._user_ref(uid).collection("daily_summary")

    def _logs_collection(self, uid: str) -> Any:
        return self._user_ref(uid).collection("logs")

    def _idempotency_collection(self, uid: str) -> Any:
        return self._user_ref(uid).collection("idempotency")

    @staticmethod
    def _compute_payload_hash(
        date_str: str,
        category: str,
        activity_type: str,
        value: float,
        unit: str,
        occupants: Optional[int] = None,
        flight_type: Optional[str] = None,
    ) -> str:
        payload: Dict[str, Any] = {
            "date": date_str,
            "category": category,
            "activityType": activity_type,
            "value": float(value),
            "unit": unit,
        }
        if occupants is not None:
            payload["occupants"] = int(occupants)
        if flight_type is not None:
            payload["flight_type"] = flight_type
        canonical = json.dumps(payload, sort_keys=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def _derive_counts_from_logs(
        self, uid: str, date_str: str, txn: Any = None
    ) -> Tuple[int, Union[int, float]]:
        """Derive logCount and veganMealCount for a date from actual activity records."""
        logs_col = self._logs_collection(uid)
        if hasattr(logs_col, "where"):
            docs = _stream_with_optional_txn(
                logs_col.where("date", "==", date_str), txn=txn
            )
        else:
            docs = [
                doc
                for doc in _stream_with_optional_txn(logs_col, txn=txn)
                if (doc.to_dict() or {}).get("date") == date_str
            ]

        log_count = len(docs)
        vegan_total = 0.0
        for doc in docs:
            data = doc.to_dict() or {}
            if data.get("category") == "food" and data.get("activityType") == "vegan":
                vegan_total += float(data.get("value", 0.0) or 0.0)
        return log_count, _normalize_meal_count(vegan_total)

    def upsert_user_profile(
        self,
        uid: str,
        name: str,
        daily_budget_kg: float,
        email: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create or update user profile fields without erasing logs, streak, or badges."""
        user_ref = self._user_ref(uid)
        transaction = self._db.transaction()

        @firestore.transactional
        def _txn(txn: Any) -> Dict[str, Any]:
            snap = user_ref.get(transaction=txn)
            if snap.exists:
                existing = snap.to_dict() or {}
                profile = {
                    "name": name,
                    "dailyBudgetKg": float(daily_budget_kg),
                    "streak": int(existing.get("streak", 0)),
                    "badges": list(existing.get("badges", [])),
                }
                resolved_email = email or existing.get("email")
                if resolved_email:
                    profile["email"] = resolved_email
                if existing.get("lastActivityDate"):
                    profile["lastActivityDate"] = existing["lastActivityDate"]
                txn.set(user_ref, profile, merge=True)
                return {"uid": uid, **profile}

            profile = {
                "name": name,
                "dailyBudgetKg": float(daily_budget_kg),
                "streak": 0,
                "badges": [],
            }
            if email:
                profile["email"] = email
            txn.set(user_ref, profile)
            return {"uid": uid, **profile}

        try:
            return _txn(transaction)
        except FirebaseUnavailableError:
            raise
        except Exception as exc:
            raise FirestoreOperationError("Failed to save user profile.") from exc

    def get_user_profile(self, uid: str) -> Optional[Dict[str, Any]]:
        """Retrieve a user's profile document from users/{uid}, or None if missing."""
        try:
            snap = self._user_ref(uid).get()
        except Exception as exc:
            raise FirestoreOperationError("Failed to read user profile.") from exc

        if not snap.exists:
            return None

        data = snap.to_dict() or {}
        profile: Dict[str, Any] = {
            "uid": uid,
            "name": data.get("name", ""),
            "dailyBudgetKg": float(data.get("dailyBudgetKg", 0.0)),
            "streak": int(data.get("streak", 0)),
            "badges": list(data.get("badges", [])),
        }
        if data.get("email"):
            profile["email"] = data["email"]
        if data.get("lastActivityDate"):
            profile["lastActivityDate"] = data["lastActivityDate"]
        return profile

    def add_activity_log(
        self,
        uid: str,
        date_str: str,
        category: str,
        activity_type: str,
        value: float,
        unit: str,
        co2_kg: float,
        occupants: Optional[int] = None,
        flight_type: Optional[str] = None,
    ) -> float:
        """Atomically write an activity log and update the daily_summary totals."""
        validated_co2 = _validate_co2_kg(co2_kg)
        user_ref = self._user_ref(uid)
        summary_ref = self._summary_collection(uid).document(date_str)
        log_ref = self._logs_collection(uid).document()
        transaction = self._db.transaction()

        @firestore.transactional
        def _txn(txn: Any) -> float:
            user_snap = user_ref.get(transaction=txn)
            if not user_snap.exists:
                raise FirestoreOperationError("User profile does not exist.")
            user_data = user_snap.to_dict() or {}
            user_budget_kg = float(user_data.get("dailyBudgetKg", 0.0))

            summary_snap = summary_ref.get(transaction=txn)
            if summary_snap.exists:
                summary_data = summary_snap.to_dict() or {}
                applicable_budget_kg = float(
                    summary_data.get("dailyBudgetKg", user_budget_kg)
                )
                prev_breakdown = summary_data.get("breakdown", {})
                breakdown = {
                    "transport": float(prev_breakdown.get("transport", 0.0)),
                    "food": float(prev_breakdown.get("food", 0.0)),
                    "energy": float(prev_breakdown.get("energy", 0.0)),
                }
                prev_total = float(summary_data.get("dailyTotalKg", 0.0))
                if (
                    "logCount" not in summary_data
                    or "veganMealCount" not in summary_data
                ):
                    derived_logs, derived_vegan = self._derive_counts_from_logs(
                        uid, date_str, txn=txn
                    )
                else:
                    derived_logs, derived_vegan = 0, 0
                prev_log_count = int(
                    summary_data["logCount"]
                    if "logCount" in summary_data
                    else derived_logs
                )
                prev_vegan_count = float(
                    summary_data["veganMealCount"]
                    if "veganMealCount" in summary_data
                    else derived_vegan
                )
            else:
                applicable_budget_kg = user_budget_kg
                breakdown = {"transport": 0.0, "food": 0.0, "energy": 0.0}
                prev_total = 0.0
                prev_log_count = 0
                prev_vegan_count = 0.0

            breakdown[category] = round(breakdown[category] + validated_co2, 4)
            daily_total_kg = round(prev_total + validated_co2, 4)
            added_vegan = (
                float(value) if (category == "food" and activity_type == "vegan") else 0.0
            )
            new_log_count = prev_log_count + 1
            new_vegan_count = _normalize_meal_count(prev_vegan_count + added_vegan)

            log_doc: Dict[str, Any] = {
                "category": category,
                "activityType": activity_type,
                "value": float(value),
                "unit": unit,
                "date": date_str,
                "co2Kg": validated_co2,
            }
            if occupants is not None:
                log_doc["occupants"] = int(occupants)
            if flight_type is not None:
                log_doc["flight_type"] = flight_type

            summary_doc = {
                "dailyTotalKg": daily_total_kg,
                "dailyBudgetKg": applicable_budget_kg,
                "breakdown": breakdown,
                "logCount": new_log_count,
                "veganMealCount": new_vegan_count,
            }

            txn.set(log_ref, log_doc)
            txn.set(summary_ref, summary_doc)
            return daily_total_kg

        try:
            return _txn(transaction)
        except FirestoreOperationError:
            raise
        except Exception as exc:
            raise FirestoreOperationError("Failed to record activity log.") from exc

    def update_user_progress(
        self, uid: str, streak: int, new_badges: List[str]
    ) -> None:
        """Atomically update streak and append any newly earned badges."""
        user_ref = self._user_ref(uid)
        transaction = self._db.transaction()

        @firestore.transactional
        def _txn(txn: Any) -> None:
            snap = user_ref.get(transaction=txn)
            if not snap.exists:
                raise FirestoreOperationError("User profile does not exist.")
            existing = snap.to_dict() or {}
            badges = list(existing.get("badges", []))
            for badge in new_badges:
                if badge not in badges:
                    badges.append(badge)
            txn.set(
                user_ref,
                {"streak": int(streak), "badges": badges},
                merge=True,
            )

        try:
            _txn(transaction)
        except FirestoreOperationError:
            raise
        except Exception as exc:
            raise FirestoreOperationError("Failed to update user progress.") from exc

    def record_activity_and_progress(
        self,
        uid: str,
        date_str: str,
        category: str,
        activity_type: str,
        value: float,
        unit: str,
        co2_kg: float,
        evaluate_progress_fn: Callable[..., Dict[str, Any]],
        idempotency_key: Optional[str] = None,
        occupants: Optional[int] = None,
        flight_type: Optional[str] = None,
        as_of_date: Optional[str] = None,
    ) -> Tuple[Dict[str, Any], bool]:
        """Atomically record activity log, daily_summary, user progress, and idempotency."""
        validated_co2 = _validate_co2_kg(co2_kg)
        user_ref = self._user_ref(uid)
        summary_ref = self._summary_collection(uid).document(date_str)
        # Allocate log_ref once before transaction so contention retries are idempotent.
        log_doc_id = f"idem_{idempotency_key}" if idempotency_key else None
        log_ref = (
            self._logs_collection(uid).document(log_doc_id)
            if log_doc_id
            else self._logs_collection(uid).document()
        )
        idem_ref = (
            self._idempotency_collection(uid).document(idempotency_key)
            if idempotency_key
            else None
        )
        payload_hash = self._compute_payload_hash(
            date_str,
            category,
            activity_type,
            value,
            unit,
            occupants=occupants,
            flight_type=flight_type,
        )
        transaction = self._db.transaction()

        @firestore.transactional
        def _txn(txn: Any) -> Tuple[Dict[str, Any], bool]:
            # --- Phase 1: Perform all Firestore transaction reads before writes ---
            if idem_ref is not None:
                idem_snap = idem_ref.get(transaction=txn)
                if idem_snap.exists:
                    idem_data = idem_snap.to_dict() or {}
                    if idem_data.get("payloadHash") != payload_hash:
                        raise IdempotencyConflictError(
                            "Idempotency-Key already used with a different request payload."
                        )
                    return dict(idem_data.get("response", {})), True

            user_snap = user_ref.get(transaction=txn)
            if not user_snap.exists:
                raise FirestoreOperationError("User profile does not exist.")
            user_data = user_snap.to_dict() or {}
            user_budget_kg = float(user_data.get("dailyBudgetKg", 0.0))

            summary_snap = summary_ref.get(transaction=txn)
            all_summary_snaps = _stream_with_optional_txn(
                self._summary_collection(uid), txn=txn
            )

            # Derive missing counts from actual logs for any legacy summary docs.
            derived_counts_cache: Dict[str, Tuple[int, Union[int, float]]] = {}
            for snap in all_summary_snaps:
                s_dict = snap.to_dict() or {}
                if "logCount" not in s_dict or (
                    snap.id == date_str and "veganMealCount" not in s_dict
                ):
                    derived_counts_cache[snap.id] = self._derive_counts_from_logs(
                        uid, snap.id, txn=txn
                    )

            if summary_snap.exists:
                summary_data = summary_snap.to_dict() or {}
                applicable_budget_kg = float(
                    summary_data.get("dailyBudgetKg", user_budget_kg)
                )
                prev_breakdown = summary_data.get("breakdown", {})
                breakdown = {
                    "transport": float(prev_breakdown.get("transport", 0.0)),
                    "food": float(prev_breakdown.get("food", 0.0)),
                    "energy": float(prev_breakdown.get("energy", 0.0)),
                }
                prev_total = float(summary_data.get("dailyTotalKg", 0.0))
                if date_str in derived_counts_cache:
                    d_logs, d_vegan = derived_counts_cache[date_str]
                else:
                    d_logs, d_vegan = 0, 0
                prev_log_count = int(
                    summary_data["logCount"] if "logCount" in summary_data else d_logs
                )
                prev_vegan_count = float(
                    summary_data["veganMealCount"]
                    if "veganMealCount" in summary_data
                    else d_vegan
                )
            else:
                applicable_budget_kg = user_budget_kg
                breakdown = {"transport": 0.0, "food": 0.0, "energy": 0.0}
                prev_total = 0.0
                prev_log_count = 0
                prev_vegan_count = 0.0

            # --- Phase 2: Compute updated summary & prepare gamification input ---
            rounded_co2 = validated_co2
            breakdown[category] = round(breakdown[category] + rounded_co2, 4)
            daily_total_kg = round(prev_total + rounded_co2, 4)
            added_vegan = (
                float(value) if (category == "food" and activity_type == "vegan") else 0.0
            )
            new_log_count = prev_log_count + 1
            new_vegan_count = _normalize_meal_count(prev_vegan_count + added_vegan)

            summaries_by_date: Dict[str, Dict[str, Any]] = {}
            for snap in all_summary_snaps:
                s_dict = snap.to_dict() or {}
                d_logs = (
                    derived_counts_cache[snap.id][0]
                    if snap.id in derived_counts_cache
                    else 0
                )
                summaries_by_date[snap.id] = {
                    "date": snap.id,
                    "totalKg": round(float(s_dict.get("dailyTotalKg", 0.0)), 4),
                    "dailyBudgetKg": float(
                        s_dict.get("dailyBudgetKg", user_budget_kg)
                    ),
                    "logCount": int(
                        s_dict["logCount"] if "logCount" in s_dict else d_logs
                    ),
                }
            summaries_by_date[date_str] = {
                "date": date_str,
                "totalKg": daily_total_kg,
                "dailyBudgetKg": applicable_budget_kg,
                "logCount": new_log_count,
            }
            daily_summaries = [
                summaries_by_date[k] for k in sorted(summaries_by_date.keys())
            ]

            prev_last_activity = user_data.get("lastActivityDate")
            new_last_activity = (
                date_str
                if not prev_last_activity or date_str > prev_last_activity
                else prev_last_activity
            )

            gamification_user_data: Dict[str, Any] = {
                "uid": uid,
                "name": user_data.get("name", ""),
                "dailyBudgetKg": applicable_budget_kg,
                "streak": int(user_data.get("streak", 0)),
                "badges": list(user_data.get("badges", [])),
                "veganMealCount": new_vegan_count,
            }
            if prev_last_activity:
                gamification_user_data["lastActivityDate"] = prev_last_activity

            try:
                fn_params = inspect.signature(evaluate_progress_fn).parameters
                accepts_kwargs = any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in fn_params.values()
                )
                supports_extended = accepts_kwargs or "activity_date" in fn_params
            except (TypeError, ValueError):
                supports_extended = False

            if supports_extended:
                progress = evaluate_progress_fn(
                    gamification_user_data,
                    daily_total_kg,
                    activity_date=date_str,
                    daily_summaries=daily_summaries,
                    as_of_date=as_of_date,
                )
            else:
                progress = evaluate_progress_fn(gamification_user_data, daily_total_kg)

            streak = int(progress.get("streak", user_data.get("streak", 0)))
            new_badges = list(progress.get("newBadges", []))
            badges = list(user_data.get("badges", []))
            for badge in list(progress.get("badges", [])) + new_badges:
                if badge not in badges:
                    badges.append(badge)

            response_budget = float(
                progress.get("dailyBudgetKg", applicable_budget_kg)
            )
            response_payload = {
                "co2Kg": rounded_co2,
                "dailyTotalKg": daily_total_kg,
                "dailyBudgetKg": response_budget,
                "streak": streak,
                "newBadges": new_badges,
            }

            # --- Phase 3: Perform all Firestore transaction writes ---
            log_doc: Dict[str, Any] = {
                "category": category,
                "activityType": activity_type,
                "value": float(value),
                "unit": unit,
                "date": date_str,
                "co2Kg": rounded_co2,
            }
            if occupants is not None:
                log_doc["occupants"] = int(occupants)
            if flight_type is not None:
                log_doc["flight_type"] = flight_type

            txn.set(log_ref, log_doc)
            txn.set(
                summary_ref,
                {
                    "dailyTotalKg": daily_total_kg,
                    "dailyBudgetKg": applicable_budget_kg,
                    "breakdown": breakdown,
                    "logCount": new_log_count,
                    "veganMealCount": new_vegan_count,
                },
            )
            txn.set(
                user_ref,
                {
                    "streak": streak,
                    "badges": badges,
                    "lastActivityDate": new_last_activity,
                },
                merge=True,
            )
            if idem_ref is not None:
                txn.set(
                    idem_ref,
                    {"payloadHash": payload_hash, "response": response_payload},
                )

            return response_payload, False

        try:
            return _txn(transaction)
        except (IdempotencyConflictError, FirestoreOperationError):
            raise
        except Exception as exc:
            raise FirestoreOperationError("Failed to record activity log.") from exc

    def get_activity_logs(
        self, uid: str, from_date: Optional[str] = None, to_date: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Read individual activities for a single authenticated user."""
        try:
            records = []
            # Prototype: stream only this user's collection, then filter by date.
            # Use indexed date queries and pagination if activity volume grows.
            for snapshot in self._logs_collection(uid).stream():
                data = snapshot.to_dict() or {}
                date_str = data["date"]
                if from_date is not None and date_str < from_date:
                    continue
                if to_date is not None and date_str > to_date:
                    continue
                record = {"logId": snapshot.id}
                for field in ("category", "activityType", "value", "unit", "date", "co2Kg"):
                    record[field] = data[field]
                for field in ("occupants", "flight_type"):
                    if field in data and data[field] is not None:
                        record[field] = data[field]
                records.append(record)
            records.sort(key=lambda record: (record["date"], record["logId"]), reverse=True)
            return records
        except Exception as exc:
            raise FirestoreOperationError("Failed to retrieve activity records.") from exc

    def get_dashboard_data(self, uid: str, date_str: str) -> Dict[str, Any]:
        """Fetch daily summary for date_str, chronological history, and dailySummaries."""
        try:
            user_snap = self._user_ref(uid).get()
            summary_snap = self._summary_collection(uid).document(date_str).get()
            all_summaries = list(self._summary_collection(uid).stream())
        except Exception as exc:
            raise FirestoreOperationError("Failed to retrieve dashboard data.") from exc

        user_budget_kg = (
            float((user_snap.to_dict() or {}).get("dailyBudgetKg", 0.0))
            if user_snap.exists
            else 0.0
        )

        if summary_snap.exists:
            s_data = summary_snap.to_dict() or {}
            raw_breakdown = s_data.get("breakdown", {})
            daily_total_kg = round(float(s_data.get("dailyTotalKg", 0.0)), 4)
            breakdown = {
                "transport": round(float(raw_breakdown.get("transport", 0.0)), 4),
                "food": round(float(raw_breakdown.get("food", 0.0)), 4),
                "energy": round(float(raw_breakdown.get("energy", 0.0)), 4),
            }
        else:
            daily_total_kg = 0.0
            breakdown = {"transport": 0.0, "food": 0.0, "energy": 0.0}

        history = []
        daily_summaries = []
        for doc in all_summaries:
            doc_data = doc.to_dict() or {}
            total_kg = round(float(doc_data.get("dailyTotalKg", 0.0)), 4)
            history.append({"date": doc.id, "co2Kg": total_kg})
            if "logCount" in doc_data:
                log_count = int(doc_data["logCount"])
            else:
                log_count, _ = self._derive_counts_from_logs(uid, doc.id)
            daily_summaries.append(
                {
                    "date": doc.id,
                    "totalKg": total_kg,
                    "dailyBudgetKg": float(
                        doc_data.get("dailyBudgetKg", user_budget_kg)
                    ),
                    "logCount": log_count,
                }
            )
        history.sort(key=lambda entry: entry["date"])
        daily_summaries.sort(key=lambda entry: entry["date"])

        return {
            "dailyTotalKg": daily_total_kg,
            "breakdown": breakdown,
            "history": history,
            "dailySummaries": daily_summaries,
            "hasRecordedActivity": bool(summary_snap.exists or history),
        }


def get_firestore_repository() -> FirestoreRepository:
    """Return a FirestoreRepository backed by the initialized Firestore client."""
    return FirestoreRepository(get_firestore_client())
