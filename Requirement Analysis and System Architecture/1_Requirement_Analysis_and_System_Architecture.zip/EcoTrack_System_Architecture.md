# EcoTrack – System Architecture and Data Flow

## Milestone 1 – Task 1.2

| Field | Detail |
|---|---|
| Project | EcoTrack – AI-Powered Personal Carbon Footprint Tracker |
| Document version | 1.2 |
| Status | Architecture baseline – current implementation and planned integrations distinguished |

---

## 1. Architecture Overview

EcoTrack follows a layered client-server architecture.

### 1.1 Architecture Layers

1. **Client layer:** React frontend for user registration, login, activity logging and dashboard interaction.
2. **Application layer:** Python Flask REST API for authentication checks, request validation, carbon calculations and application logic.
3. **Identity and data layer:** Firebase Authentication and Cloud Firestore.
4. **External integration layer:** Carbon Interface API and Groq AI API are proposed integrations. Their availability and successful integration must be verified before they are treated as active services.

### 1.2 Authentication Flow

1. The user registers or logs in through Firebase Authentication.
2. Firebase issues an ID token.
3. The frontend sends the token in the HTTP Authorization header using the Bearer scheme.
4. Flask authentication middleware verifies the token using Firebase Admin SDK.
5. The verified Firebase UID is attached to the request.
6. Backend operations use the UID to access the corresponding user's Firestore records.

Requests without a valid token are rejected with HTTP 401 Unauthorized.

### 1.3 Key Design Decisions

- Authentication is handled by Firebase Authentication.
- The backend verifies Firebase ID tokens before protected operations.
- User-specific records are organized using the authenticated UID.
- Firestore is accessed from the backend using Firebase Admin SDK.
- Private credentials and API keys must never be exposed in frontend code or committed to Git.
- Emission calculations use an internal factor-based calculation module in the current backend.
- External AI and emission-service integrations remain subject to implementation and verification.

---

## 2. Architecture Diagram

The architecture diagram is maintained separately in:

`01_architecture_diagram.mmd`

It illustrates the React frontend, Flask backend, Firebase services, internal calculation module, Firestore and proposed external integrations.

---

## 3. Component Descriptions

| Component | Layer | Responsibility | Status |
|---|---|---|---|
| React Frontend | Client | User interface, forms and dashboard | Present in repository |
| Firebase Authentication | Identity | User authentication and ID tokens | Configured for integration; end-to-end verification pending |
| Flask REST API | Application | Handles HTTP requests and backend operations | Implemented |
| Authentication Middleware | Application | Verifies Firebase ID tokens | Implemented |
| Carbon Calculation Engine | Application | Calculates emissions using internal factors | Implemented for supported activities |
| Firestore Service | Data access | Saves profiles, activity logs and daily summaries | Implemented |
| Cloud Firestore | Database | Stores user and activity information | Integration work in progress |
| Carbon Interface API | External | Proposed external emission estimates | Pending verification |
| Groq AI API | External | Proposed personalised recommendations | Pending verification |
| Gamification Engine | Application | Streaks, points and badges | Planned; full implementation not verified |

---

## 4. Carbon Calculation Design

The current backend contains an internal emission-factor table.

### 4.1 Activity Factors in the Calculation Module

| Category | Activity | Unit |
|---|---|---|
| Transport | car_petrol | km |
| Transport | car_diesel | km |
| Transport | bus | km |
| Transport | train | km |
| Transport | bike_walk | km |
| Energy | electricity | kWh |
| Energy | lpg_gas | kg |

The calculation module validates the activity type, category, quantity and unit before calculating emissions.

The calculation result includes:

- Calculated emissions in kg.
- Emission metric.
- Applied emission factor.
- Unit.
- Calculation source.
- Factor version and source description.

### 4.2 Current API Support

The current Flask activity-logging route allows five transport activity types:

- car_petrol
- car_diesel
- bus
- train
- bike_walk

Although electricity and lpg_gas are present in the calculation module, they are not currently included in the route's activity allowlist.

Food activities and flight are requirements-level activities and are not currently supported by the root calculation module.

### 4.3 Future Integration

Carbon Interface may be integrated for supported activity types after its API support, credentials, response format and reliability have been tested.

The internal calculation factors also require source and unit validation before production use.

---

## 5. Firestore Data Model

The current backend uses the following Firestore document structure.

### 5.1 User Profile

**Collection path:** `users/{uid}`

Profile fields include:

- `name`
- `dailyBudgetKg`
- `updatedAt`

The dashboard service also reads optional `streak` and `badges` fields when present.

### 5.2 Activity Logs

**Collection path:** `users/{uid}/logs/{logId}`

Activity records contain the submitted activity information, including:

- `category`
- `activityType`
- `value`
- `unit`
- `date`
- `co2Kg`
- `createdAt`

### 5.3 Daily Summary

**Collection path:** `users/{uid}/daily_summary/{date}`

Summary fields include:

- `dailyTotalKg`
- `breakdown`
- `updatedAt`

The `breakdown` field stores category-wise emission totals.

### 5.4 Data Consistency

The Firestore service uses a transaction when saving an activity and updating its daily summary. This helps keep the activity record and corresponding daily totals consistent.

---

## 6. REST API Design

The following routes are present in the current root Flask application.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Root application response |
| GET | `/api/health` | Health check |
| POST | `/api/test-firestore` | Firestore diagnostic operation |
| POST | `/api/user/setup` | Saves the user profile |
| POST | `/api/logs` | Creates an activity log |
| GET | `/api/dashboard?date=YYYY-MM-DD` | Retrieves dashboard information |
| POST | `/api/recommendations` | Recommendations endpoint |

The routes above describe the current application structure. The presence of a route does not by itself confirm successful integration with an external service.

### 6.1 User Setup API

**Method:** POST

**Endpoint:** `/api/user/setup`

Purpose:

- Save the user's profile.
- Store the daily carbon budget.

Request fields:

- `name`
- `dailyBudgetKg`

The backend associates the profile with the authenticated Firebase UID.

### 6.2 Activity Logging API

**Method:** POST

**Endpoint:** `/api/logs`

Request fields include:

- `category`
- `activityType`
- `value`
- `unit`
- `date`

The backend validates the activity and calculates emissions using the internal calculation module.

The Firestore service saves the activity and updates its daily summary.

### 6.3 Dashboard API

**Method:** GET

**Endpoint:** `/api/dashboard?date=YYYY-MM-DD`

The dashboard service retrieves:

- `dailyTotalKg`
- `dailyBudgetKg`
- `streak`
- `breakdown`
- `history`
- `badges`

The history is assembled from activity records stored for the requested date.

### 6.4 Recommendations API

**Method:** POST

**Endpoint:** `/api/recommendations`

This route is present in the current Flask application. Its successful use of Groq AI and its response structure must be verified separately before describing the external AI integration as operational.

### 6.5 API Integration Gap

The current root backend provides `POST /api/logs`, but does not define `GET /api/logs`.

If the frontend requires a separate activity-history endpoint, the team must agree on and implement that API or use the history returned by the dashboard endpoint.

---

## 7. Data Flow Diagram

The data flow diagram is maintained separately in:

`02_data_flow_diagram.mmd`

It describes user setup, authenticated activity logging, emission calculation, Firestore storage and dashboard retrieval.

External AI and emission-service interactions are shown as proposed integrations rather than verified active services.

---

## 8. Detailed Data Flows

### 8.1 User Registration and Setup

1. The user registers or logs in through Firebase Authentication.
2. Firebase provides an ID token.
3. The frontend sends the token to the Flask API.
4. Authentication middleware verifies the token.
5. The backend obtains the user's UID.
6. The user profile and daily budget are saved in Firestore.

### 8.2 Activity Logging

1. The user selects an activity category and type.
2. The user enters the quantity, unit and date.
3. The frontend sends the activity to `POST /api/logs`.
4. Flask verifies the Firebase ID token.
5. The backend validates the activity.
6. The internal calculation module calculates emissions.
7. The Firestore service saves the activity record and updates the daily summary using a transaction.
8. The API returns the result of the operation.

### 8.3 Dashboard Retrieval

1. The frontend requests the dashboard for a selected date.
2. Flask verifies the user's token.
3. The backend retrieves the user profile and daily summary.
4. The backend retrieves activity records for the requested date.
5. The response includes the daily total, budget, category breakdown and history.

### 8.4 AI Recommendation Flow – Proposed

1. The user requests recommendations.
2. The frontend calls `POST /api/recommendations`.
3. The backend processes the request.
4. A future verified Groq integration may generate personalised suggestions using relevant activity information.
5. The backend returns the recommendations.

The external AI integration and response format require verification.

### 8.5 External Emission Service – Proposed

1. The backend identifies whether an activity is supported by the external service.
2. If an integration is implemented and available, it may request an emission estimate.
3. The backend validates the response.
4. The result is returned or stored according to the agreed calculation design.

The current root calculation module uses internal factors; a working Carbon Interface integration is not confirmed.

---

## 9. Security and Configuration

- Firebase service-account credentials must remain private.
- API keys must be stored securely on the backend.
- Local `.env` files and service-account JSON files must not be committed to Git.
- The frontend must not contain private backend credentials.
- Flask must verify Firebase ID tokens on protected routes.
- Firestore operations must use the authenticated user's UID.
- API inputs must be validated before database operations.
- Appropriate error handling must be used for authentication and database failures.

---

## 10. Future Enhancements

The following items require further implementation or team agreement:

- Separate GET activity-history endpoint.
- Editing and deleting activity records.
- Complete support for all 13 planned activities.
- Verified Carbon Interface integration.
- Verified Groq AI recommendation integration.
- Complete gamification rules, points, streaks and badge updates.
- Additional analytics and reporting endpoints.

---

## 11. Risks and Items to Verify

| Item | Verification required |
|---|---|
| Firebase Authentication | Confirm registration, login and token verification end to end |
| Firestore | Confirm profile, log and summary read/write operations |
| Emission factors | Validate sources, units and calculation assumptions |
| Activity coverage | Align the API allowlist with the requirements document |
| Carbon Interface | Confirm credentials, supported activities and API responses |
| Groq AI | Confirm credentials, model availability and recommendation responses |
| Frontend integration | Confirm API paths, request fields and response formats |
| Security | Verify secret handling and per-user data access |
| Gamification | Verify streak, points and badge update logic |

---

**End of document – Milestone 1, Task 1.2.**
