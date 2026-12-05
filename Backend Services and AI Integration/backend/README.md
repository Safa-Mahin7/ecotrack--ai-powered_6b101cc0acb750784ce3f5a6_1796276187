# EcoTrack Backend

REST API, Firebase Authentication, Cloud Firestore persistence, and Groq AI sustainability recommendations for **EcoTrack** (Milestone 3).

---

## 1. Backend Overview

The EcoTrack backend is a Flask-based REST service that:

- Authenticates every protected request using **Firebase ID tokens** (`Authorization: Bearer <token>`).
- Persists user profiles, activity logs, daily carbon summaries, and idempotency records in **Cloud Firestore**, strictly scoped to `users/{uid}`.
- Delegates deterministic CO₂ emission calculations to the team's `carbon_engine.py` module and validates all calculated outputs before any database write.
- Delegates streak and badge evaluation to the team's `gamification.py` module inside an atomic Firestore transaction.
- Generates personalized, non-PII sustainability recommendations via **Groq** (`openai/gpt-oss-20b` by default) with deterministic fallback and starter guidance.

### Implementation Status Summary

| Component | Status | Notes |
| --- | --- | --- |
| Flask REST API (`app.py`) | **Completed (Mock-tested)** | All 4 core endpoints + `/api/health`, CORS, input validation, `calculate_co2()` output validation, error handling |
| Firebase Auth & Firestore (`firebase_config.py`) | **Completed (Mock-tested)** | Token verification (`check_revoked=True`), atomic `record_activity_and_progress`, idempotency keys |
| Groq AI Service (`ai_service.py`) | **Completed (Mock-tested)** | PII sanitization, JSON Object Mode, `savedKg: 0.0` sentinel, `starter_guidance` & `fallback` |
| `carbon_engine.py` (Sindhu) | **Pending Integration** | Not yet in repository; backend returns `503` when missing |
| `gamification.py` (Sindhu) | **Pending Integration** | Not yet in repository; backend passes `user_data` and `daily_total_kg` |
| Live Cloud Verification (Safa / Team) | **Pending Live Verification** | Live Firebase Auth, live Cloud Firestore transactions, and live Groq API calls have not yet been executed |

---

## 2. Milestone 3 Responsibilities & Team Distribution

| Team Member | Assigned Scope |
| --- | --- |
| **Prathusha** | Requirements, architecture, environment configuration, and shared cloud setup |
| **Sindhu** | Carbon calculation engine (`carbon_engine.py`), Carbon Interface integration, and gamification (`gamification.py`) |
| **Mehnaaz** | Flask REST APIs (`app.py`), backend Firebase/Firestore operations (`firebase_config.py`), and Groq AI recommendations (`ai_service.py`) |
| **Sindhu Krishna** | Frontend and dashboard integration |
| **Safa** | Final application integration, testing, and deployment |

---

## 3. Technology Stack

Pinned dependencies in [`backend/requirements.txt`](requirements.txt):

- **Python**: 3.13 (tested with Python 3.13.0 on Windows)
- **Web Framework**: `Flask==3.1.3`, `Flask-CORS==6.0.5`
- **Firebase / Firestore**: `firebase-admin==7.8.0`
- **AI Recommendations**: `groq==1.7.0`
- **Configuration & HTTP**: `python-dotenv==1.2.4`, `requests==2.34.2`
- **Testing**: `pytest==9.2.0`

---

## 4. Project Folder Structure

```text
EcoTrack/
├── .gitignore                  # Protects credentials, .env files, venvs, and caches
└── backend/
    ├── .env.example            # Placeholder environment template (safe to commit)
    ├── .venv/                  # Local Python virtual environment (gitignored)
    ├── app.py                  # Flask application factory, routes, validation, error handlers
    ├── firebase_config.py      # Firebase Admin init, token verification, FirestoreRepository
    ├── ai_service.py           # Groq recommendation service, prompt, fallback & starter guidance
    ├── requirements.txt        # Pinned Python dependencies
    ├── README.md               # This documentation
    └── tests/
        ├── test_api.py         # Flask endpoint, auth, CORS, validation & carbon-output tests
        ├── test_firebase.py    # Firebase init, token, Firestore path, transaction & idempotency tests
        └── test_ai_service.py  # Groq prompt, PII stripping, sentinel & fallback tests
```

> **Note:** `carbon_engine.py` and `gamification.py` (owned by Sindhu) are expected to reside in `backend/` when integrated.

---

## 5. Environment Setup Instructions (Windows)

Run all commands from PowerShell inside the `backend` directory:

```powershell
cd backend

# 1. Create a virtual environment
python -m venv .venv

# 2. Activate the virtual environment
.\.venv\Scripts\Activate.ps1

# 3. Install dependencies
pip install -r requirements.txt

# 4. Create your local .env from the template
Copy-Item .env.example .env
```

Next, edit `backend/.env` with your real local values:

- Place your Firebase Admin service account JSON file in `backend/` (for example `serviceAccountKey.json` or `firebase-service-account.json` — both are gitignored) and set `FIREBASE_CREDENTIALS_PATH`.
- Set `FIREBASE_PROJECT_ID`, `GROQ_API_KEY`, and `CORS_ORIGINS` as needed.

> **Security Warning:** Never commit `.env`, `serviceAccountKey.json`, `firebase-service-account.json`, or any `*firebase-adminsdk*.json` / `*credentials*.json` file. Keep `.env.example` strictly with placeholder values.

---

## 6. Required Environment Variables

Defined in [`backend/.env.example`](.env.example):

| Variable | Required | Default / Example | Description |
| --- | --- | --- | --- |
| `FLASK_ENV` | Optional | `development` | Flask environment mode |
| `FLASK_DEBUG` | Optional | `False` | Enable Flask debug mode (`true` / `false`) |
| `PORT` | Optional | `5000` | Port bound by `app.py` |
| `CORS_ORIGINS` | Yes | `http://localhost:5173,http://localhost:3000` | Comma-separated allowed frontend origins for `/api/*` |
| `FIREBASE_CREDENTIALS_PATH` | Yes (local) | `./serviceAccountKey.json` | Path to Firebase Admin service account JSON |
| `FIREBASE_PROJECT_ID` | Recommended | `your_firebase_project_id_here` | Firebase project ID (placeholders are ignored) |
| `GOOGLE_APPLICATION_CREDENTIALS` | Alternative | — | Standard Google ADC file path if `FIREBASE_CREDENTIALS_PATH` is unset |
| `FIREBASE_USE_ADC` | Alternative | `false` | Set `true` to use Application Default Credentials in cloud environments |
| `GROQ_API_KEY` | Yes (for AI) | `your_groq_api_key_here` | Groq API key; if missing/placeholder, service uses deterministic fallback |
| `GROQ_MODEL` | Optional | `openai/gpt-oss-20b` | Groq chat completion model ID |
| `CARBON_INTERFACE_API_KEY` | For `carbon_engine.py` | `your_carbon_interface_api_key_here` | Used by Sindhu's carbon calculation module |
| `CARBON_INTERFACE_BASE_URL` | For `carbon_engine.py` | `https://www.carboninterface.com/api/v1` | Base URL for Carbon Interface API |

---

## 7. Firebase Authentication Workflow

1. The frontend signs in the user via Firebase Authentication and obtains a Firebase ID token.
2. Every protected endpoint (`/api/user/setup`, `/api/logs`, `/api/dashboard`, `/api/recommendations`) is decorated with `@require_auth` in `app.py`.
3. `@require_auth` extracts the token from `Authorization: Bearer <idToken>`.
   - Missing header, non-`Bearer` scheme, or empty token returns **401 Unauthorized**.
4. `verify_firebase_token(id_token)` in `firebase_config.py` calls:
   ```python
   auth.verify_id_token(id_token.strip(), app=app, check_revoked=True)
   ```
5. Invalid, expired, revoked, or disabled tokens raise `FirebaseAuthError`, mapped to **401 Unauthorized**.
6. If Firebase Admin is not configured or unreachable, `FirebaseUnavailableError` is raised and mapped to **503 Service Unavailable** (authentication is never bypassed).
7. On success, `g.uid` and `g.auth_claims` are attached to the Flask request context; all Firestore reads/writes are scoped strictly to `g.uid`.

---

## 8. Firestore Database Structure

All documents are isolated under the authenticated user's UID:

```text
users/{uid}
│   ├── name: string
│   ├── email: string (optional, from Firebase token claims)
│   ├── dailyBudgetKg: number
│   ├── streak: number
│   ├── badges: string[]
│   └── lastActivityDate: "YYYY-MM-DD" (monotonic; never moves backwards on backdated logs)
│
├── logs/{logId}                       # or logs/idem_{Idempotency-Key}
│   ├── category: "transport" | "food" | "energy"
│   ├── activityType: string
│   ├── value: number
│   ├── unit: string
│   ├── date: "YYYY-MM-DD"
│   ├── co2Kg: number                  # rounded to 4 decimal places
│   ├── occupants: int                 # optional; stored only for car_petrol / car_diesel
│   └── flight_type: string            # optional; stored only for flight ("domestic")
│
├── daily_summary/{YYYY-MM-DD}
│   ├── dailyTotalKg: number
│   ├── dailyBudgetKg: number          # preserved on existing historical summaries
│   ├── logCount: number               # total committed activities on this date
│   ├── veganMealCount: number         # sum of vegan meal values on this date
│   └── breakdown:
│       ├── transport: number
│       ├── food: number
│       └── energy: number
│
└── idempotency/{Idempotency-Key}      # created only when Idempotency-Key header is sent
    ├── payloadHash: string            # SHA-256 of canonical request fields (incl. occupants/flight_type)
    └── response: object               # cached 201 response payload for safe replay
```

### Atomic Transaction Behavior & Historical Budgets

`FirestoreRepository.record_activity_and_progress()` executes inside `@firestore.transactional` to atomically:
1. Perform **all reads before writes**: `idempotency/{key}`, `users/{uid}`, `daily_summary/{activity_date}`, and all `daily_summary` docs (deriving missing `logCount` / `veganMealCount` from `logs` if a legacy summary doc lacks them).
2. Accumulate `breakdown[category]`, `dailyTotalKg`, `logCount` (`+1`), and `veganMealCount` (`+value` when `category == "food"` and `activityType == "vegan"`).
3. Preserve the existing `dailyBudgetKg` on existing historical `daily_summary` documents (never overwriting it with the user's latest budget).
4. Prepare `daily_summaries` (mapping `dailyTotalKg` -> `totalKg`) including the newly updated `activity_date` summary, then call `evaluate_progress(...)`.
5. Write `logs/{logId}`, `daily_summary/{activity_date}`, `users/{uid}` (`streak`, `badges`, `lastActivityDate`), and `idempotency/{key}` together.

> **Unresolved Policy — New Historical Summary Budget:** If a user backdates an activity to a past date that has **no** existing `daily_summary` document, the backend currently falls back to the user's current `dailyBudgetKg` because no historical budget-change log is stored. A team policy decision is pending if historical budget snapshots are needed for unlogged past dates.

### Date Handling (`Asia/Kolkata`)

- **`as_of_date`**: Current local date in `Asia/Kolkata` (`UTC+05:30`), generated by `get_current_kolkata_date()` in `app.py`.
- **`activity_date`**: The `YYYY-MM-DD` date submitted in `POST /api/logs`. Future dates (`activity_date > as_of_date`) are rejected with `400 Bad Request`.
- **`lastActivityDate`**: Updated monotonically on `users/{uid}`; backdated logs do not move `lastActivityDate` backwards.

---

## 9. REST API Endpoints & Examples

### `GET /api/health` (Public)

Health check without sensitive configuration details.

- **Response (`200 OK`)**:
  ```json
  {
    "status": "ok",
    "service": "ecotrack-backend"
  }
  ```

---

### `POST /api/user/setup` (Authenticated)

Creates or updates the user's profile (`name`, `dailyBudgetKg`) while preserving existing `logs`, `streak`, `badges`, and `email`.

- **Headers**: `Authorization: Bearer <idToken>`, `Content-Type: application/json`
- **Request**:
  ```json
  {
    "name": "Safa",
    "dailyBudgetKg": 12.0
  }
  ```
- **Response (`200 OK`)**:
  ```json
  {
    "status": "success",
    "user": {
      "uid": "user-safa",
      "name": "Safa",
      "email": "safa@example.com",
      "dailyBudgetKg": 12.0,
      "streak": 0,
      "badges": []
    }
  }
  ```

---

### `POST /api/logs` (Authenticated)

Logs an activity, calculates CO₂ emissions via `calculate_co2()`, updates `daily_summary/{date}`, evaluates gamification progress, and updates `users/{uid}`.

- **Headers**:
  - `Authorization: Bearer <idToken>` (required)
  - `Content-Type: application/json` (required)
  - `Idempotency-Key: <1-128 chars matching [A-Za-z0-9_.:-]>` (optional; prevents duplicate writes on client retries)
- **Request (Car with optional `occupants`, defaults to `1`)**:
  ```json
  {
    "category": "transport",
    "activityType": "car_petrol",
    "value": 15,
    "unit": "km",
    "date": "2026-12-03",
    "occupants": 2
  }
  ```
- **Request (Flight with required `flight_type`: `"domestic"` or `"international"`)**:
  ```json
  {
    "category": "transport",
    "activityType": "flight",
    "value": 300,
    "unit": "km",
    "date": "2026-12-03",
    "flight_type": "domestic"
  }
  ```
  > Note: `flight_type: "international"` returns `400 Bad Request` without calling `calculate_co2()` or writing to Firestore until an approved emission factor is available.
- **Response (`201 Created`, or `200 OK` on idempotent replay)**:
  ```json
  {
    "co2Kg": 2.88,
    "dailyTotalKg": 2.88,
    "dailyBudgetKg": 12.0,
    "streak": 1,
    "newBadges": ["First Step"]
  }
  ```
- **Idempotency Conflict (`409 Conflict`)**: Returned if the same `Idempotency-Key` is reused with a different payload.

---

### `GET /api/dashboard?date=YYYY-MM-DD` (Authenticated)

Retrieves the user's daily emission total, category breakdown, chronological history of logged dates, streak, and badges. Dates with no logged activity are not fabricated as zero-emission entries in `history`.

- **Headers**: `Authorization: Bearer <idToken>`
- **Response (`200 OK`)**:
  ```json
  {
    "dailyTotalKg": 3.88,
    "dailyBudgetKg": 12.0,
    "streak": 3,
    "breakdown": {
      "transport": 2.88,
      "food": 0.0,
      "energy": 1.0
    },
    "history": [
      { "date": "2026-12-01", "co2Kg": 2.88 },
      { "date": "2026-12-03", "co2Kg": 3.88 }
    ],
    "badges": ["First Step"]
  }
  ```

---

### `POST /api/recommendations` (Authenticated)

Generates 3 personalized sustainability recommendations for the user's emission summary on the requested date.

- **Headers**: `Authorization: Bearer <idToken>`, `Content-Type: application/json`
- **Request**:
  ```json
  {
    "date": "2026-12-03"
  }
  ```
- **Response (`200 OK`)**:
  ```json
  {
    "recommendations": [
      {
        "title": "Use Public Transport for Regular Trips",
        "description": "Where bus or metro routes are convenient, replacing solo car or two-wheeler rides for part of your commute can lower fuel costs and emissions.",
        "savedKg": 0.0,
        "category": "transport"
      },
      {
        "title": "Combine Short Errands into One Trip",
        "description": "Grouping nearby errands into a single route or walking for short distances reduces repeated cold-start fuel use.",
        "savedKg": 0.0,
        "category": "transport"
      },
      {
        "title": "Include More Plant-Forward Meals",
        "description": "Choosing dal, legumes, or seasonal vegetables for a couple of meals each week is an affordable way to keep food emissions low.",
        "savedKg": 0.0,
        "category": "food"
      }
    ]
  }
  ```

---

## 10. Supported Activity Categories & Units

Enforced strictly in `app.py` (`ALLOWED_ACTIVITIES` and `EXPECTED_UNITS`):

| Category | `activityType` | Required `unit` |
| --- | --- | --- |
| `transport` | `car_petrol` | `km` |
| `transport` | `car_diesel` | `km` |
| `transport` | `bus` | `km` |
| `transport` | `train` | `km` |
| `transport` | `flight` | `km` |
| `transport` | `bike_walk` | `km` |
| `food` | `beef` | `meals` |
| `food` | `chicken` | `meals` |
| `food` | `vegetarian` | `meals` |
| `food` | `vegan` | `meals` |
| `food` | `dairy` | `meals` |
| `energy` | `electricity` | `kWh` |
| `energy` | `lpg_gas` | `kg` |

`value` must be a finite, strictly positive number (booleans are rejected). `date` must strictly match `YYYY-MM-DD`.

---

## 11. Groq Recommendation Workflow & Provenance

Implemented in [`backend/ai_service.py`](ai_service.py):

1. **PII Stripping (`_sanitize_context`)**: Extracts only `date`, `dailyTotalKg`, `dailyBudgetKg`, `breakdown`, `highestCategory`, and the last 7 `history` entries. Fields such as `uid`, `name`, `email`, and auth tokens are never sent to Groq.
2. **Activity Check**: Distinguishes users with no recorded activity (`hasRecordedActivity=False`) from users who logged a zero-emission activity such as `bike_walk` (`hasRecordedActivity=True`).
3. **Groq Call**: Uses `response_format={"type": "json_object"}`, `temperature=0.4`, `timeout=15.0`, `max_retries=2`, and model `GROQ_MODEL` (default `openai/gpt-oss-20b`).
4. **Strict Validation & Sentinel**: `_validate_and_normalize_recommendations()` requires 3 distinct items with non-empty `title` and `description`, valid `category` (`transport` | `food` | `energy`), and **always overwrites `savedKg` to `0.0`**.
   - **`savedKg: 0.0` Sentinel**: `0.0` indicates **unquantified savings** (never trust LLM-invented kg figures). It will remain `0.0` until deterministic savings calculation via `carbon_engine.py` is integrated.

### Fallback Behavior & Provenance (`generate_eco_recommendations_with_meta`)

`ai_service.generate_eco_recommendations_with_meta(user_summary)` returns:

```python
{
    "recommendations": [...],  # always 3 items
    "source": "ai" | "fallback" | "starter_guidance"
}
```

- **`"starter_guidance"`**: Returned immediately without calling Groq when the user has no recorded activity yet.
- **`"fallback"`**: Returned when `GROQ_API_KEY` is missing/placeholder, or when Groq raises a timeout/rate-limit/model/JSON/schema error. Tailored to the user's `highestCategory` (`transport`, `food`, or `energy`).
- **`"ai"`**: Returned when Groq produces 3 valid, distinct recommendations.

> **Public API Contract Note:** `generate_eco_recommendations()` (used by `POST /api/recommendations`) unwraps only `["recommendations"]` to preserve the agreed Lock-In Contract (`{"recommendations": [...]}`). Until the team approves adding `"source"` to the `POST /api/recommendations` response schema, the endpoint does not expose `"source"` directly.

---

## 12. Error Status Codes

All errors return JSON in the form `{"error": "<message>"}` without leaking stack traces, file paths, or secrets:

| Status Code | Meaning | Typical Cause |
| --- | --- | --- |
| `400 Bad Request` | Validation error | Malformed JSON, invalid `category`/`activityType`/`unit`, non-positive `value`, invalid `date`, invalid `Idempotency-Key` |
| `401 Unauthorized` | Authentication failed | Missing, malformed, invalid, revoked, or expired Firebase Bearer token |
| `404 Not Found` | Profile missing | Authenticated user has not completed `POST /api/user/setup` |
| `409 Conflict` | Idempotency conflict | Same `Idempotency-Key` reused with a different request payload |
| `500 Internal Server Error` | Unexpected failure | Unhandled internal exception (sanitized message) |
| `503 Service Unavailable` | Dependency unavailable | Missing `carbon_engine.py`, invalid `calculate_co2()` output, missing `gamification.py`, unconfigured/unreachable Firebase or Firestore |

---

## 13. Automated Testing

Run the complete test suite from the `backend` directory using the virtual environment:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Test Coverage & Mock vs. Live Distinction

- **`tests/test_api.py`**: Tests `/api/health`, CORS headers, auth enforcement, request validation, `calculate_co2()` output validation (rejecting negative, non-numeric, boolean, `NaN`, `inf`, while allowing `0.0`), user isolation, and error sanitization using an in-memory `MockDatabase` and mocked token verifier.
- **`tests/test_firebase.py`**: Tests Firebase initialization, token verification error mapping, Firestore document paths, repository-level `co2_kg` validation, transaction rollback on partial failure, transaction retry behavior, and `Idempotency-Key` replay/conflict handling.
  - **Important:** Transaction and idempotency tests in `test_firebase.py` run against **`FakeFirestoreClient` / `FakeTransaction` (in-memory mocks)**, **not** against a live Cloud Firestore database or the Firebase Emulator Suite. Real Firestore optimistic concurrency retries, network latency, and Firestore Security Rules remain unverified until live integration testing.
- **`tests/test_ai_service.py`**: Tests Groq prompt sanitization, `savedKg: 0.0` sentinel enforcement, `starter_guidance`, and `fallback` paths using mocked Groq clients.

---

## 14. Integration Requirements for `carbon_engine.py` & `gamification.py`

### `carbon_engine.py` (Sindhu)

Updated proposed callable:

```python
def calculate_co2(
    category: str,
    activity_type: str,
    value: float,
    occupants: int = 1,
    flight_type: Optional[str] = None,
) -> float:
    ...
```

- Must accept `(category, activity_type, value, occupants=1, flight_type=None)` matching the supported categories/units in Section 10.
- `occupants`: positive integer (`>= 1`, default `1`), forwarded for `car_petrol` and `car_diesel`.
- `flight_type`: `"domestic"` supported; `"international"` rejected in `app.py` before calling `calculate_co2()` until an approved emission factor is finalized.
- Must return a finite, non-negative `int` or `float` (not `bool`, `str`, `None`, `NaN`, `inf`, or `< 0`).
- Legitimate zero-emission activities (e.g., `bike_walk`) should return `0.0`.
- `app.py` (`_validate_calculated_co2`) and `firebase_config.py` (`_validate_co2_kg`) reject invalid return values with `503` before any Firestore write occurs.
- **Pending Calculation Provenance Contract:** Recording whether a calculation used Carbon Interface or a local fallback (plus factor version) is pending the teammate's provenance return contract; the backend currently expects a numerical CO₂ return value.

### `gamification.py` (Sindhu)

Updated confirmed function signatures:

```python
def calculate_streak(
    daily_summaries: List[Dict[str, Any]],
    as_of_date: str,
) -> int:
    ...

def evaluate_progress(
    user_data: Dict[str, Any],
    today_total_kg: float,
    activity_date: Optional[str] = None,
    daily_summaries: Optional[List[Dict[str, Any]]] = None,
    as_of_date: Optional[str] = None,
) -> Dict[str, Any]:
    # Expected return:
    # {
    #   "dailyBudgetKg": float,
    #   "todayTotalKg": float,
    #   "remainingBudgetKg": float,
    #   "isUnderBudget": bool,
    #   "streak": int,
    #   "newBadges": List[str],
    #   "badges": List[str],
    # }
```

**Data forwarded by the backend:**
- `user_data`: `{"uid": str, "name": str, "dailyBudgetKg": float, "streak": int, "badges": List[str], "veganMealCount": int|float, "lastActivityDate": str (if set)}`.
- `today_total_kg`: Accumulated `dailyTotalKg` for `activity_date`. **Note on backdated activities:** When `activity_date != as_of_date`, the backend passes the historical `activity_date` total and its preserved `dailyBudgetKg` (rather than `as_of_date`'s total) so `evaluate_progress()` evaluates the logged date accurately; confirm this interpretation when `gamification.py` is integrated.
- `daily_summaries`: Chronological list of `{"date": "YYYY-MM-DD", "totalKg": float, "dailyBudgetKg": float, "logCount": int}` (mapping Firestore `dailyTotalKg` -> `totalKg` and including the newly updated `activity_date` summary).
- `activity_date` & `as_of_date`: Passed separately so `gamification.py` can evaluate the logged date and recalculate the current streak relative to `as_of_date` (`Asia/Kolkata`).
- **Dashboard (`GET /api/dashboard`)**: When `gamification.calculate_streak` is available, `GET /api/dashboard` evaluates the live streak relative to `as_of_date` rather than relying on a stale stored streak.

---

## 15. Frontend Integration Requirements (Sindhu Krishna)

- **Auth Header**: Send `Authorization: Bearer <firebase_id_token>` on all endpoints except `GET /api/health`.
- **CORS**: Ensure the frontend dev/prod origin is listed in `CORS_ORIGINS`.
- **Idempotency**: Send a unique `Idempotency-Key` header (1–128 chars from `[A-Za-z0-9_.:-]`) on `POST /api/logs` retries so double-clicks or network retries return `200 OK` instead of creating duplicate logs.
- **Car & Flight Fields**: Send optional `occupants` (positive integer `>= 1`, default `1`) for `car_petrol`/`car_diesel`, and required `flight_type` (`"domestic"` or `"international"`) for `flight`. Handle `400 Bad Request` for unsupported `"international"` flights gracefully.
- **Dates**: Always send `YYYY-MM-DD` strings for `date` (future dates relative to `Asia/Kolkata` are rejected with `400`).
- **Recommendations (`savedKg: 0.0`)**: Treat `savedKg: 0.0` as **"unquantified savings"** in the UI (for example, omit numeric savings or show qualitative text rather than displaying `"Saves 0 kg"`).
- **Recommendation Provenance**: Currently `POST /api/recommendations` returns only `{"recommendations": [...]}`. If the UI needs to badge AI vs. fallback vs. starter guidance, coordinate a Lock-In Contract update to expose the `source` field already returned internally by `ai_service.generate_eco_recommendations_with_meta()`.

---

## 16. Known Limitations & Pending Live Verification

1. **Teammate modules absent**: `carbon_engine.py` and `gamification.py` are not yet present in `backend/`; running `POST /api/logs` without mocked services currently returns `503`.
2. **No live cloud verification yet**: Firebase Admin Auth, Cloud Firestore transactions, and live Groq API calls have only been verified with mocks/fakes.
3. **Gamification date context**: `evaluate_progress(user_data, today_total_kg)` does not yet receive `date_str` or `lastLoggedDate` under the current Lock-In Contract.
4. **Recommendation provenance not in public JSON**: `source` (`"ai"` / `"fallback"` / `"starter_guidance"`) is tracked internally by `generate_eco_recommendations_with_meta()` but not yet exposed by `POST /api/recommendations`.

---

## 17. Running the Flask Backend

From `backend/` with `.venv` activated and `.env` configured:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python app.py
```

Or using Flask CLI:

```powershell
cd backend
.\.venv\Scripts\python.exe -m flask --app app run --host 0.0.0.0 --port 5000
```

Verify the server is up:

```powershell
Invoke-RestMethod http://localhost:5000/api/health
```


## Individual activity history (GET /api/logs)

This authenticated, read-only endpoint extends the original API contract without changing the dashboard or POST /api/logs.

- Authorization: Bearer <Firebase ID token>.
- Optional query parameters: `from` and `to` in YYYY-MM-DD format, inclusive. Either can be omitted; if both are omitted, return all recorded activities.
- Example: `GET /api/logs?from=2026-12-01&to=2026-12-05`.
- Results are sorted by date descending, then log ID descending for stable ordering. Within-day order is not necessarily submission order.
- Records are restricted to the verified user's Firestore `users/{uid}/logs` collection.
- Example 200 response:

```json
{"logs":[{"logId":"example-id","category":"transport","activityType":"car_petrol","value":20,"unit":"km","date":"2026-12-02","co2Kg":0.96,"occupants":4}]}
```

`occupants` and `flight_type` appear only when stored and applicable. Empty results return `{"logs":[]}`. Invalid dates or reversed ranges return 400; missing or invalid authentication returns 401; missing user profile returns 404; unavailable database returns 503.

The prototype streams the authenticated user's collection and filters locally; large histories will benefit from indexed Firestore queries and pagination. No new Firestore collection is required. Local tests simulate Firebase and Firestore; live verification remains necessary.
