# EcoTrack – AI-Powered Personal Carbon Footprint Tracker
## Software Requirements Document (Milestone 1 – Task 1.1)

| Field | Detail |
|---|---|
| Project | EcoTrack – AI-Powered Personal Carbon Footprint Tracker |
| Milestone | 1 – Requirement Analysis, Architecture, Environment Setup |
| Task | 1.1 – Requirement Analysis |
| Document version | 1.0 (Draft for team review) |
| Status | Draft for team review – Firebase and backend integration work is in progress; end-to-end verification remains pending |

---

## 1. Project Introduction

EcoTrack is a web application that helps individuals understand and reduce their personal carbon footprint. Users log everyday habits in three categories: **Transport**, **Food** and **Energy**. The system converts each habit into an estimated CO₂-equivalent (CO₂e) value, stores it, and presents it on a personal dashboard. An AI assistant then turns the user's own history into practical recommendations, and a gamification layer (points, streaks, badges) encourages consistent, low-carbon behaviour.

The application is planned as a React single-page frontend, a Python Flask REST backend, Firebase Authentication and Firestore for identity and data, the Carbon Interface API for supported emission estimates, a custom Python Carbon Calculation Engine, the Groq AI API for recommendations, and a Gamification Engine.

## 2. Problem Statement

Most people have little visibility into how daily choices (commuting, meals, home energy) add up to a carbon footprint. Awareness is low, and where it exists, the numbers are abstract (kilograms of CO₂e) and not connected to specific actions. Existing calculators are typically one-off questionnaires that give a single yearly figure with no ongoing feedback, no personalisation, and no motivation to keep going.

The problem EcoTrack addresses: **individuals lack an easy, continuous, personalised and engaging way to measure their daily emissions and receive actionable guidance on reducing them.**

## 3. Project Objectives

1. Let users log daily habits across Transport, Food and Energy quickly and with minimal typing.
2. Calculate per-activity and per-day emissions in kg CO₂e using a transparent, configurable method.
3. Persist each user's history securely and retrieve it for trends and summaries.
4. Visualise emissions by category, by day and over time on a dashboard.
5. Generate personalised, AI-based reduction recommendations grounded in the user's own logged data.
6. Motivate sustained engagement through points, streaks and unlockable badges.
7. Protect user data through authenticated, per-user access and server-side secret handling.
8. Deliver a modular codebase that a student team can build and test in separable milestones.

## 4. Existing System and Its Limitations

"Existing systems" here refers to commonly available carbon calculators and general fitness/habit apps.

| Limitation | Description |
|---|---|
| One-off calculation | Many calculators give a single snapshot rather than continuous tracking. |
| Generic advice | Tips are static and not based on the user's own behaviour. |
| Low engagement | Little or no motivation mechanism, so users stop after one use. |
| Manual, heavy input | Long questionnaires discourage frequent use. |
| Opaque methodology | Emission factors and assumptions are often not shown to the user. |
| Fragmented categories | Transport, food and energy are often handled in separate tools. |
| Limited history | Few tools keep a retrievable timeline for trend analysis. |

## 5. Proposed System

EcoTrack provides one integrated platform that:

- Authenticates users with Firebase Authentication.
- Accepts daily habit logs for 13 predefined activity types (see Section 7).
- Computes emissions in the Flask backend. The Python Carbon Calculation Engine is the single entry point; for activity types supported by the Carbon Interface API it may request an external estimate, and for the rest it applies its own configurable emission-factor table.
- Stores logs, summaries and gamification state in Cloud Firestore.
- Serves dashboard data (totals, category split, trends) to the React frontend.
- Sends a summary of recent user data to the Groq AI API to produce personalised recommendations.
- Runs a Gamification Engine that awards points and unlocks badges after each logged entry.

**Design principle:** all calculation, AI calls and secret keys live in the backend. The frontend never holds third-party API keys.

## 6. Target Users

| User group | Needs |
|---|---|
| Environmentally conscious individuals | Understand and reduce their own footprint. |
| Students and young adults | Simple, engaging, mobile-friendly tracking. |
| Commuters | See impact of car, bus, train, bike/walk and flight choices. |
| Households | Track electricity and LPG use alongside food habits. |
| Sustainability educators / clubs (secondary) | Use the app to illustrate emissions concepts. |

Assumed user profile: basic web literacy, no technical or climate-science background.

## 7. Functional Requirements

### 7.1 Tracked Activities

| Category | Activity key | Description | Proposed input unit |
|---|---|---|---|
| Transport | `car_petrol` | Petrol car travel | distance (km) |
| Transport | `car_diesel` | Diesel car travel | distance (km) |
| Transport | `bus` | Bus travel | distance (km) |
| Transport | `train` | Train travel | distance (km) |
| Transport | `flight` | Air travel | distance (km) or origin/destination |
| Transport | `bike_walk` | Cycling / walking | distance (km) |
| Food | `beef` | Beef-based meal | servings / meals |
| Food | `chicken` | Chicken-based meal | servings / meals |
| Food | `vegetarian` | Vegetarian meal | servings / meals |
| Food | `vegan` | Vegan meal | servings / meals |
| Food | `dairy` | Dairy consumption | servings |
| Energy | `electricity` | Household electricity | consumption (kWh) |
| Energy | `lpg_gas` | LPG cooking/heating gas | consumption (kg) |

> Units above are proposals to be confirmed in Milestone 2 when the calculation engine is specified.

### 7.2 Requirement List

**Authentication & Profile**

| ID | Requirement |
|---|---|
| FR-01 | The system shall allow a user to register with email and password via Firebase Authentication. |
| FR-02 | The system shall allow a registered user to log in and log out. |
| FR-03 | The backend shall verify the Firebase ID token on every protected request. |
| FR-04 | The system shall create a user profile document on first sign-in. |

**Habit Logging**

| ID | Requirement |
|---|---|
| FR-05 | The user shall be able to log an activity by choosing category, activity type, quantity and date. |
| FR-06 | The system shall support only the 13 defined activity keys and reject others. |
| FR-07 | The backend shall validate quantity (numeric, positive, within sane limits) and date (not in the future). |
| FR-08 | The user shall be able to view, edit and delete their own previous logs. |

**Emission Calculation**

| ID | Requirement |
|---|---|
| FR-09 | The Carbon Calculation Engine shall compute kg CO₂e for each log entry. |
| FR-10 | The engine shall use the Carbon Interface API where it supports the activity, and a configurable internal emission-factor table otherwise. |
| FR-11 | If the external API fails or is unavailable, the engine shall fall back to internal factors where possible and flag the record's calculation source. |
| FR-12 | Each stored record shall include the calculation source (`carbon_interface` or `internal`) and factor version. |
| FR-13 | `bike_walk` shall be recorded as a zero-emission activity. |

**Data Storage**

| ID | Requirement |
|---|---|
| FR-14 | The system shall save each log, with its computed emissions, to Firestore under the authenticated user's data. |
| FR-15 | The system shall maintain per-day aggregates to support efficient dashboard queries. |

**Dashboard**

| ID | Requirement |
|---|---|
| FR-16 | The dashboard shall show today's total, weekly and monthly totals. |
| FR-17 | The dashboard shall show emissions by category (Transport, Food, Energy). |
| FR-18 | The dashboard shall show a time-series trend of daily emissions. |
| FR-19 | The dashboard shall support a selectable date range. |

**AI Recommendations**

| ID | Requirement |
|---|---|
| FR-20 | The user shall be able to request personalised recommendations. |
| FR-21 | The backend shall build a compact summary of the user's recent data and send it to the Groq AI API. |
| FR-22 | The system shall return recommendations in a structured format (e.g. title, reason, estimated saving, category). |
| FR-23 | The system shall show a safe fallback message if the AI service fails. |
| FR-24 | Personally identifying information (name, email) shall not be sent to the AI service. |

**Gamification**

| ID | Requirement |
|---|---|
| FR-25 | The Gamification Engine shall award points for logging and for low-carbon choices. |
| FR-26 | The system shall track logging streaks. |
| FR-27 | The system shall unlock badges when predefined conditions are met and store them per user. |
| FR-28 | The user shall be able to view earned and locked badges, points and streak. |

## 8. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-01 | Security | All API endpoints (except health check) require a valid Firebase ID token. |
| NFR-02 | Security | API keys and Firebase service credentials are stored in backend environment variables and never committed or exposed to the frontend. |
| NFR-03 | Security | Firestore security rules restrict users to their own documents. |
| NFR-04 | Privacy | Only the minimum data required is stored and sent to third parties. |
| NFR-05 | Performance | Standard API responses (excluding AI) target under 2 seconds; AI responses show a loading state. |
| NFR-06 | Scalability | Per-day aggregates avoid scanning full history for the dashboard. |
| NFR-07 | Reliability | External API failures are handled gracefully with fallbacks and clear errors. |
| NFR-08 | Usability | Logging an activity takes no more than a few interactions; layout is responsive (mobile and desktop). |
| NFR-09 | Maintainability | Modular code: routes, services, calculation engine and gamification engine are separate modules. |
| NFR-10 | Transparency | Emission factors and their version are documented and visible to the user. |
| NFR-11 | Testability | The calculation and gamification engines are pure Python modules testable without network access. |
| NFR-12 | Portability | Configuration through environment variables; reproducible dependency files. |
| NFR-13 | Compatibility | Supports current versions of major browsers. |
| NFR-14 | Rate-limit awareness | The backend respects third-party API rate limits and caches or throttles where needed. |

## 9. Application Scope

### 9.1 In Scope
- Web application (responsive) for individual users.
- Email/password authentication through Firebase.
- Logging of the 13 listed activities.
- Emission calculation, storage, dashboard and history.
- AI-generated personalised recommendations.
- Points, streaks and badges.

### 9.2 Out of Scope (for the initial version)
- Native mobile apps.
- Social features, friends, leaderboards and team competitions.
- Automatic data import (smart meters, bank, GPS, wearables).
- Carbon offset purchasing or payments.
- Categories beyond Transport, Food and Energy (e.g. shopping, waste, water).
- Organisation/enterprise dashboards.
- Offline-first operation.

### 9.3 Assumptions and Constraints
- Emission results are **estimates** based on averages and published factors, not audited measurements.
- Carbon Interface API availability, supported activity types and rate limits must be verified in Milestone 3 before relying on it.
- Groq API and Carbon Interface API require valid credentials. Their configuration and successful integration must be verified separately before use.
- Firebase project and local backend configuration work have started; authentication and Firestore end-to-end verification must be completed.

## 10. Main Modules

| # | Module | Responsibility |
|---|---|---|
| 1 | Authentication Module | Registration, login, token handling, token verification middleware. |
| 2 | Habit Logging Module | Forms, validation, create/read/update/delete of log entries. |
| 3 | Carbon Calculation Engine | Converts quantity + activity into kg CO₂e; integrates Carbon Interface API; maintains internal factor table. |
| 4 | Data Persistence Module | Firestore read/write, aggregates, schema management. |
| 5 | Dashboard & Analytics Module | Totals, category breakdowns, trends, date filtering. |
| 6 | AI Recommendation Module | Builds data summary, prompts Groq, parses and validates response. |
| 7 | Gamification Engine | Points, streaks, badge rules, badge unlock events. |
| 8 | Configuration & Security Module | Environment config, secrets, CORS, Firestore rules. |

## 11. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| Frontend | React | Single-page UI, forms, dashboard |
| Backend | Python, Flask | REST API and business logic |
| Authentication | Firebase Authentication | Identity and ID tokens |
| Database | Firebase Cloud Firestore | NoSQL document storage |
| Server-side Firebase access | Firebase Admin SDK (Python) | Token verification and Firestore access |
| Emissions (external) | Carbon Interface API | Estimates for supported activity types |
| Emissions (internal) | Python Carbon Calculation Engine | Factor-based calculation and fallback |
| AI | Groq AI API | Recommendation generation |
| Engagement | Python Gamification Engine | Points, streaks, badges |
| Version control | Git / GitHub | Team collaboration |

Specific libraries (charting, HTTP client, testing, hosting) will be selected during Task 1.3 and later milestones.

## 12. Expected Outcomes

1. A clearly defined, agreed requirement baseline for the team.
2. A working system, in later milestones, in which a user can register, log habits, see emissions and trends, receive AI tips and earn badges.
3. A transparent, extensible calculation approach with documented emission factors.
4. A secure architecture with per-user data isolation and protected secrets.
5. Increased user awareness of the emission impact of everyday choices and measurable engagement through streaks and badges.
6. A modular foundation that can later add categories, social features or additional data sources.

---
*End of document – Milestone 1, Task 1.1.*

