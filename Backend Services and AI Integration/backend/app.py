"""Flask REST API application for EcoTrack (Milestone 3, Task 3.1)."""

from datetime import datetime, timedelta, timezone, tzinfo
from functools import wraps
import inspect
import math
import os
import re
from typing import Any, Callable, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import BadRequest, HTTPException

import ai_service
import firebase_config

load_dotenv()

ALLOWED_ACTIVITIES: Dict[str, set] = {
    "transport": {"car_petrol", "car_diesel", "bus", "train", "flight", "bike_walk"},
    "food": {"beef", "chicken", "vegetarian", "vegan", "dairy"},
    "energy": {"electricity", "lpg_gas"},
}

EXPECTED_UNITS: Dict[Tuple[str, str], str] = {
    ("transport", "car_petrol"): "km",
    ("transport", "car_diesel"): "km",
    ("transport", "bus"): "km",
    ("transport", "train"): "km",
    ("transport", "flight"): "km",
    ("transport", "bike_walk"): "km",
    ("food", "beef"): "meals",
    ("food", "chicken"): "meals",
    ("food", "vegetarian"): "meals",
    ("food", "vegan"): "meals",
    ("food", "dairy"): "meals",
    ("energy", "electricity"): "kWh",
    ("energy", "lpg_gas"): "kg",
}


ALLOWED_FLIGHT_TYPES = {"domestic", "international"}
try:
    APP_TIMEZONE: tzinfo = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    APP_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


def get_current_kolkata_date() -> str:
    """Return the current local date in Asia/Kolkata as YYYY-MM-DD."""
    return datetime.now(APP_TIMEZONE).strftime("%Y-%m-%d")


class APIError(Exception):
    """Base error for structured JSON API responses."""

    status_code = 400

    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        if status_code is not None:
            self.status_code = status_code


class ValidationError(APIError):
    """Raised when request input fails validation."""

    status_code = 400


class AuthenticationError(APIError):
    """Raised when Firebase Bearer authentication is missing or invalid."""

    status_code = 401


class NotFoundError(APIError):
    """Raised when a requested user profile or resource does not exist."""

    status_code = 404


class ServiceUnavailableError(APIError):
    """Raised when an external or teammate service is not yet configured."""

    status_code = 503


class ConflictError(APIError):
    """Raised when an Idempotency-Key conflicts with a different request payload."""

    status_code = 409


_IDEMPOTENCY_KEY_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,128}$")


def _validate_idempotency_key(raw_key: Optional[str]) -> Optional[str]:
    """Validate optional Idempotency-Key header for duplicate request protection."""
    if raw_key is None:
        return None
    key = raw_key.strip()
    if not key or not _IDEMPOTENCY_KEY_RE.fullmatch(key):
        raise ValidationError(
            "'Idempotency-Key' header must be 1-128 alphanumeric, '.', '_', ':', or '-' characters."
        )
    return key


def _parse_json_body() -> Dict[str, Any]:
    """Parse and validate that the request body is a JSON object."""
    try:
        payload = request.get_json(force=False, silent=False)
    except BadRequest as exc:
        raise ValidationError("Request body must be valid JSON.") from exc

    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a JSON object.")
    return payload


def _validate_positive_number(value: Any, field_name: str) -> float:
    """Validate that a field is a finite, strictly positive number (not bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"'{field_name}' must be a valid number.")
    numeric_value = float(value)
    if not math.isfinite(numeric_value) or numeric_value <= 0:
        raise ValidationError(f"'{field_name}' must be a positive finite number.")
    return numeric_value


def _validate_calculated_co2(raw_value: Any) -> float:
    """Validate that calculate_co2() returns a finite, non-negative number (not bool)."""
    if isinstance(raw_value, bool) or not isinstance(raw_value, (int, float)):
        raise ServiceUnavailableError("Carbon calculation service returned invalid data.")
    numeric_value = float(raw_value)
    if not math.isfinite(numeric_value) or numeric_value < 0:
        raise ServiceUnavailableError("Carbon calculation service returned invalid data.")
    return round(numeric_value, 4)


def _validate_date(date_value: Any) -> str:
    """Validate that a date string strictly matches YYYY-MM-DD."""
    if not isinstance(date_value, str) or len(date_value) != 10:
        raise ValidationError("'date' must be a valid date in YYYY-MM-DD format.")
    try:
        datetime.strptime(date_value, "%Y-%m-%d")
    except ValueError as exc:
        raise ValidationError("'date' must be a valid date in YYYY-MM-DD format.") from exc
    return date_value


def _validate_setup_payload(payload: Dict[str, Any]) -> Tuple[str, float]:
    """Validate POST /api/user/setup request payload."""
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValidationError("'name' must be a non-empty string.")
    clean_name = name.strip()
    if len(clean_name) > 100:
        raise ValidationError("'name' must not exceed 100 characters.")

    daily_budget = _validate_positive_number(payload.get("dailyBudgetKg"), "dailyBudgetKg")
    return clean_name, daily_budget


def _validate_log_payload(
    payload: Dict[str, Any], as_of_date: Optional[str] = None
) -> Dict[str, Any]:
    """Validate POST /api/logs request payload against the team contract."""
    category = payload.get("category")
    if not isinstance(category, str) or category not in ALLOWED_ACTIVITIES:
        raise ValidationError(
            "Unsupported 'category'. Must be one of: transport, food, energy."
        )

    activity_type = payload.get("activityType")
    if (
        not isinstance(activity_type, str)
        or activity_type not in ALLOWED_ACTIVITIES[category]
    ):
        allowed = ", ".join(sorted(ALLOWED_ACTIVITIES[category]))
        raise ValidationError(
            f"Unsupported 'activityType' for category '{category}'. Allowed: {allowed}."
        )

    value = _validate_positive_number(payload.get("value"), "value")

    unit = payload.get("unit")
    expected_unit = EXPECTED_UNITS[(category, activity_type)]
    if not isinstance(unit, str) or unit != expected_unit:
        raise ValidationError(
            f"Invalid 'unit' for '{activity_type}'. Expected '{expected_unit}'."
        )

    date_str = _validate_date(payload.get("date"))
    if as_of_date is not None and date_str > as_of_date:
        raise ValidationError("'date' cannot be in the future.")

    is_car = category == "transport" and activity_type in {"car_petrol", "car_diesel"}
    is_flight = category == "transport" and activity_type == "flight"

    occupants: Optional[int] = None
    if "occupants" in payload and payload["occupants"] is not None:
        if not is_car:
            raise ValidationError(
                "'occupants' is only supported for 'car_petrol' and 'car_diesel'."
            )
        raw_occ = payload["occupants"]
        if isinstance(raw_occ, bool) or not isinstance(raw_occ, int) or raw_occ < 1:
            raise ValidationError(
                "'occupants' must be a positive integer (1 or greater)."
            )
        occupants = raw_occ
    elif "occupants" in payload and payload["occupants"] is None:
        raise ValidationError("'occupants' must be a positive integer (1 or greater).")
    elif is_car:
        occupants = 1

    flight_type: Optional[str] = None
    if is_flight:
        raw_ft = payload.get("flight_type")
        if not isinstance(raw_ft, str) or raw_ft not in ALLOWED_FLIGHT_TYPES:
            raise ValidationError(
                "'flight_type' is required for flight activities and must be 'domestic' or 'international'."
            )
        flight_type = raw_ft
    elif "flight_type" in payload and payload["flight_type"] is not None:
        raise ValidationError("'flight_type' is only supported for 'flight' activities.")

    result: Dict[str, Any] = {
        "category": category,
        "activityType": activity_type,
        "value": value,
        "unit": unit,
        "date": date_str,
    }
    if occupants is not None:
        result["occupants"] = occupants
    if flight_type is not None:
        result["flight_type"] = flight_type
    return result


def _default_verify_token(id_token: str) -> Dict[str, Any]:
    """Delegate token verification to firebase_config."""
    try:
        return firebase_config.verify_firebase_token(id_token)
    except firebase_config.FirebaseAuthError as exc:
        raise AuthenticationError(str(exc)) from exc
    except (firebase_config.FirebaseUnavailableError, NotImplementedError) as exc:
        raise ServiceUnavailableError("Authentication service is unavailable.") from exc


def _default_get_db() -> Any:
    """Delegate Firestore repository lookup to firebase_config."""
    try:
        return firebase_config.get_firestore_repository()
    except (firebase_config.FirebaseUnavailableError, NotImplementedError) as exc:
        raise ServiceUnavailableError("Database service is unavailable.") from exc


def _default_calculate_co2(
    category: str,
    activity_type: str,
    value: float,
    occupants: int = 1,
    flight_type: Optional[str] = None,
) -> float:
    """Delegate CO2 calculation to teammate's carbon_engine module."""
    try:
        from carbon_engine import calculate_co2  # type: ignore
    except ImportError as exc:
        raise ServiceUnavailableError("Carbon calculation service is unavailable.") from exc
    return _validate_calculated_co2(
        calculate_co2(
            category,
            activity_type,
            value,
            occupants=occupants,
            flight_type=flight_type,
        )
    )


def _invoke_calculate_co2(
    fn: Callable[..., Any],
    category: str,
    activity_type: str,
    value: float,
    occupants: int = 1,
    flight_type: Optional[str] = None,
) -> float:
    """Invoke calculate_co2 supporting both 3-arg legacy mocks and 5-arg contract."""
    try:
        params = inspect.signature(fn).parameters
        accepts_kwargs = any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
        if accepts_kwargs or ("occupants" in params and "flight_type" in params):
            return fn(
                category,
                activity_type,
                value,
                occupants=occupants,
                flight_type=flight_type,
            )
    except (TypeError, ValueError):
        pass
    return fn(category, activity_type, value)


def _default_evaluate_progress(
    user_data: Dict[str, Any],
    today_total_kg: float,
    activity_date: Optional[str] = None,
    daily_summaries: Optional[List[Dict[str, Any]]] = None,
    as_of_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Delegate streak and badge evaluation to teammate's gamification module."""
    try:
        from gamification import evaluate_progress  # type: ignore
    except ImportError as exc:
        raise ServiceUnavailableError("Gamification service is unavailable.") from exc
    return evaluate_progress(
        user_data,
        today_total_kg,
        activity_date=activity_date,
        daily_summaries=daily_summaries,
        as_of_date=as_of_date,
    )


def _default_calculate_streak(
    daily_summaries: List[Dict[str, Any]], as_of_date: str
) -> Optional[int]:
    """Delegate streak calculation to teammate's gamification module when available."""
    try:
        from gamification import calculate_streak  # type: ignore
    except ImportError:
        return None
    return int(calculate_streak(daily_summaries, as_of_date))


def _invoke_evaluate_progress(
    fn: Callable[..., Dict[str, Any]],
    user_data: Dict[str, Any],
    today_total_kg: float,
    activity_date: Optional[str] = None,
    daily_summaries: Optional[List[Dict[str, Any]]] = None,
    as_of_date: Optional[str] = None,
) -> Dict[str, Any]:
    """Invoke evaluate_progress supporting both 2-arg legacy mocks and 5-arg contract."""
    try:
        params = inspect.signature(fn).parameters
        accepts_kwargs = any(
            p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values()
        )
        if accepts_kwargs or "activity_date" in params:
            return fn(
                user_data,
                today_total_kg,
                activity_date=activity_date,
                daily_summaries=daily_summaries,
                as_of_date=as_of_date,
            )
    except (TypeError, ValueError):
        pass
    return fn(user_data, today_total_kg)


def _default_generate_recommendations(user_summary: Dict[str, Any]) -> list:
    """Delegate AI recommendations to ai_service."""
    try:
        return ai_service.generate_eco_recommendations(user_summary)
    except NotImplementedError as exc:
        raise ServiceUnavailableError("AI recommendation service is unavailable.") from exc


def create_app(services: Optional[Dict[str, Any]] = None) -> Flask:
    """Create and configure the Flask application with optional injected services."""
    app = Flask(__name__)

    raw_origins = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"
    )
    allowed_origins = [
        origin.strip() for origin in raw_origins.split(",") if origin.strip()
    ]

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": allowed_origins,
                "methods": ["GET", "POST", "OPTIONS"],
                "allow_headers": ["Content-Type", "Authorization", "Idempotency-Key"],
            }
        },
    )

    deps = services or {}
    verify_token: Callable[[str], Dict[str, Any]] = deps.get(
        "verify_token", _default_verify_token
    )
    get_db: Callable[[], Any] = deps.get("get_db", _default_get_db)
    calculate_co2: Callable[..., float] = deps.get(
        "calculate_co2", _default_calculate_co2
    )
    evaluate_progress: Callable[..., Dict[str, Any]] = deps.get(
        "evaluate_progress", _default_evaluate_progress
    )
    calculate_streak: Callable[[List[Dict[str, Any]], str], Optional[int]] = deps.get(
        "calculate_streak", _default_calculate_streak
    )
    get_current_date: Callable[[], str] = deps.get(
        "get_current_date", get_current_kolkata_date
    )
    generate_recommendations: Callable[[Dict[str, Any]], list] = deps.get(
        "generate_recommendations", _default_generate_recommendations
    )

    def require_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
        """Require a valid Firebase Bearer token and attach uid to flask.g."""

        @wraps(fn)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            auth_header = request.headers.get("Authorization", "")
            if not auth_header.startswith("Bearer "):
                raise AuthenticationError(
                    "Missing or invalid Authorization Bearer token."
                )

            token = auth_header[len("Bearer ") :].strip()
            if not token:
                raise AuthenticationError(
                    "Missing or invalid Authorization Bearer token."
                )

            try:
                decoded = verify_token(token)
            except APIError:
                raise
            except NotImplementedError as exc:
                raise ServiceUnavailableError(
                    "Authentication service is unavailable."
                ) from exc
            except Exception as exc:
                raise AuthenticationError(
                    "Invalid or expired authentication token."
                ) from exc

            if not isinstance(decoded, dict) or not decoded.get("uid"):
                raise AuthenticationError("Invalid or expired authentication token.")

            g.uid = decoded["uid"]
            g.auth_claims = decoded
            return fn(*args, **kwargs)

        return wrapper

    def _require_db() -> Any:
        """Obtain the database service or raise 503 if unavailable."""
        db = get_db()
        if db is None:
            raise ServiceUnavailableError("Database service is unavailable.")
        return db

    @app.errorhandler(APIError)
    def handle_api_error(exc: APIError):
        return jsonify({"error": exc.message}), exc.status_code

    @app.errorhandler(firebase_config.IdempotencyConflictError)
    def handle_idempotency_conflict(exc: Exception):
        return jsonify({"error": str(exc)}), 409

    @app.errorhandler(firebase_config.FirebaseUnavailableError)
    @app.errorhandler(firebase_config.FirestoreOperationError)
    def handle_firebase_error(exc: Exception):
        return jsonify({"error": str(exc)}), 503

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        return jsonify({"error": exc.description or "Request error."}), exc.code or 400

    @app.errorhandler(Exception)
    def handle_unexpected_error(_exc: Exception):
        return jsonify({"error": "An unexpected internal error occurred."}), 500

    @app.route("/api/health", methods=["GET"])
    def health_check():
        """Public health check endpoint without sensitive system details."""
        return jsonify({"status": "ok", "service": "ecotrack-backend"}), 200

    @app.route("/api/user/setup", methods=["POST"])
    @require_auth
    def setup_user():
        """Create or update user profile without erasing existing activity data."""
        payload = _parse_json_body()
        name, daily_budget_kg = _validate_setup_payload(payload)

        db = _require_db()
        if getattr(db, "accepts_email", False):
            email = (
                g.auth_claims.get("email")
                if isinstance(getattr(g, "auth_claims", None), dict)
                else None
            )
            user_profile = db.upsert_user_profile(
                uid=g.uid,
                name=name,
                daily_budget_kg=daily_budget_kg,
                email=email,
            )
        else:
            user_profile = db.upsert_user_profile(
                uid=g.uid,
                name=name,
                daily_budget_kg=daily_budget_kg,
            )
        return jsonify({"status": "success", "user": user_profile}), 200

    @app.route("/api/logs", methods=["POST"])
    @require_auth
    def create_log():
        """Log a daily carbon-emitting activity and update user progress."""
        idempotency_key = _validate_idempotency_key(
            request.headers.get("Idempotency-Key")
        )
        payload = _parse_json_body()
        as_of_date = get_current_date()
        log_data = _validate_log_payload(payload, as_of_date=as_of_date)

        if log_data.get("flight_type") == "international":
            raise ValidationError(
                "International flight emission calculations are not yet supported until an approved emission factor is available."
            )

        db = _require_db()
        user_data = db.get_user_profile(g.uid)
        if not user_data:
            raise NotFoundError(
                "User profile not found. Please complete user setup first."
            )

        raw_co2 = _invoke_calculate_co2(
            calculate_co2,
            log_data["category"],
            log_data["activityType"],
            log_data["value"],
            occupants=log_data.get("occupants", 1),
            flight_type=log_data.get("flight_type"),
        )
        co2_kg = _validate_calculated_co2(raw_co2)

        if getattr(db, "supports_atomic_log_and_progress", False):
            response_body, is_replay = db.record_activity_and_progress(
                uid=g.uid,
                date_str=log_data["date"],
                category=log_data["category"],
                activity_type=log_data["activityType"],
                value=log_data["value"],
                unit=log_data["unit"],
                co2_kg=co2_kg,
                evaluate_progress_fn=lambda u, t, **kw: _invoke_evaluate_progress(
                    evaluate_progress, u, t, **kw
                ),
                idempotency_key=idempotency_key,
                occupants=log_data.get("occupants"),
                flight_type=log_data.get("flight_type"),
                as_of_date=as_of_date,
            )
            return jsonify(response_body), (200 if is_replay else 201)

        daily_total_kg = round(
            float(
                db.add_activity_log(
                    uid=g.uid,
                    date_str=log_data["date"],
                    category=log_data["category"],
                    activity_type=log_data["activityType"],
                    value=log_data["value"],
                    unit=log_data["unit"],
                    co2_kg=co2_kg,
                )
            ),
            4,
        )

        progress = _invoke_evaluate_progress(
            evaluate_progress,
            user_data,
            daily_total_kg,
            activity_date=log_data["date"],
            as_of_date=as_of_date,
        )
        streak = int(progress.get("streak", user_data.get("streak", 0)))
        new_badges = list(progress.get("newBadges", []))

        db.update_user_progress(uid=g.uid, streak=streak, new_badges=new_badges)

        return (
            jsonify(
                {
                    "co2Kg": co2_kg,
                    "dailyTotalKg": daily_total_kg,
                    "dailyBudgetKg": user_data["dailyBudgetKg"],
                    "streak": streak,
                    "newBadges": new_badges,
                }
            ),
            201,
        )

    @app.route("/api/logs", methods=["GET"])
    @require_auth
    def get_activity_logs():
        """Return individual records belonging to the authenticated user."""
        from_date = request.args.get("from")
        to_date = request.args.get("to")
        if from_date is not None:
            from_date = _validate_date(from_date)
        if to_date is not None:
            to_date = _validate_date(to_date)
        if from_date is not None and to_date is not None and from_date > to_date:
            raise ValidationError("'from' must be on or before 'to'.")

        db = _require_db()
        if not db.get_user_profile(g.uid):
            raise NotFoundError("User profile not found. Please complete user setup first.")
        logs = db.get_activity_logs(uid=g.uid, from_date=from_date, to_date=to_date)
        return jsonify({"logs": logs}), 200

    @app.route("/api/dashboard", methods=["GET"])
    @require_auth
    def get_dashboard():
        """Retrieve authenticated user's daily summary, breakdown, history, and badges."""
        date_str = _validate_date(request.args.get("date"))
        as_of_date = get_current_date()

        db = _require_db()
        user_data = db.get_user_profile(g.uid)
        if not user_data:
            raise NotFoundError(
                "User profile not found. Please complete user setup first."
            )

        dashboard_data = db.get_dashboard_data(uid=g.uid, date_str=date_str)
        breakdown = dashboard_data.get("breakdown", {})

        streak = user_data.get("streak", 0)
        if "dailySummaries" in dashboard_data:
            live_streak = calculate_streak(
                dashboard_data["dailySummaries"], as_of_date
            )
            if live_streak is not None:
                streak = int(live_streak)

        return (
            jsonify(
                {
                    "dailyTotalKg": dashboard_data.get("dailyTotalKg", 0.0),
                    "dailyBudgetKg": user_data["dailyBudgetKg"],
                    "streak": streak,
                    "breakdown": {
                        "transport": breakdown.get("transport", 0.0),
                        "food": breakdown.get("food", 0.0),
                        "energy": breakdown.get("energy", 0.0),
                    },
                    "history": dashboard_data.get("history", []),
                    "badges": user_data.get("badges", []),
                }
            ),
            200,
        )

    @app.route("/api/recommendations", methods=["POST"])
    @require_auth
    def create_recommendations():
        """Generate AI sustainability recommendations for the authenticated user."""
        payload = _parse_json_body()
        date_str = _validate_date(payload.get("date"))

        db = _require_db()
        user_data = db.get_user_profile(g.uid)
        if not user_data:
            raise NotFoundError(
                "User profile not found. Please complete user setup first."
            )

        dashboard_data = db.get_dashboard_data(uid=g.uid, date_str=date_str)
        user_summary = {
            "date": date_str,
            "dailyBudgetKg": user_data.get("dailyBudgetKg"),
            "dailyTotalKg": dashboard_data.get("dailyTotalKg", 0.0),
            "breakdown": dashboard_data.get("breakdown", {}),
            "history": dashboard_data.get("history", []),
            "hasRecordedActivity": bool(
                dashboard_data.get("hasRecordedActivity")
                or dashboard_data.get("history")
            ),
        }

        recommendations = generate_recommendations(user_summary)
        if not isinstance(recommendations, list):
            raise ServiceUnavailableError("AI recommendation service returned invalid data.")
        return jsonify({"recommendations": recommendations}), 200

    return app


app = create_app()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug = os.getenv("FLASK_DEBUG", "False").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
