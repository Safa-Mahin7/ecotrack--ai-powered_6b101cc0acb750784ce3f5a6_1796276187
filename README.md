# EcoTrack - AI-Powered Sustainability Platform



EcoTrack is a sustainability platform designed to help users record daily activities, understand their carbon footprint, and access environmental insights.



## Project Overview



The project uses a React frontend, Python Flask backend, and Firebase services.



### Core Architecture



- Frontend: React

- Backend: Python Flask REST API

- Authentication: Firebase Authentication

- Database: Cloud Firestore

- Carbon Calculation: Internal emission-factor-based calculation engine

- External AI and carbon APIs: Proposed integrations, pending verification



## Milestone 1 Documentation



1\. \[Project Requirements](EcoTrack_Requirements.md)

2\. \[System Architecture](EcoTrack_System_Architecture.md)

3\. \[Architecture Diagram](01_architecture_diagram.mmd)

4\. \[Data Flow Diagram](02_data_flow_diagram.mmd)

5\. \[Environment Setup](MILESTONE_1_ENVIRONMENT_SETUP.md)



## Backend Setup



### 1. Create a virtual environment



```powershell

py -3.14 -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

```



### 2. Install dependencies



```powershell

python -m pip install -r requirements.txt

```



### 3. Configure Firebase



Configure the Firebase service account path in the root `.env` file:



```env

FIREBASE_CREDENTIALS=backend/firebase-service-account.json

```



Never commit `.env` files or service-account credentials to GitHub.



### 4. Start the backend



```powershell

python -m backend.app

```



Local development server: `http://127.0.0.1:5000`



Health endpoint: `http://127.0.0.1:5000/api/health`



## Current Verification Status



- Backend dependencies installed.

- Flask application starts successfully.

- Firebase initialization confirmed.

- Authentication and Firestore end-to-end testing pending.

- Frontend setup verification pending.

- Groq and Carbon Interface integrations pending verification.



## Development Scope



This repository documentation describes the Milestone 1 requirements, architecture, and environment setup. Features and integrations that have not been fully tested are identified as pending verification.



## Security



Do not upload API keys, Firebase service-account JSON files, passwords, or environment files to the public repository.



## License



To be determined.



---
## Milestone 5: Integration & Verification Status
- **Full-Stack Integration:** Completed & verified end-to-end (React/Vite on :5173 <-> Flask REST API on :5000 <-> Firebase Auth & Firestore <-> Groq AI).
- **Automated Test Suite:** 178 backend unit/integration tests + 2 end-to-end integration tests passing (180/180 PASSED).
- **Integration Deliverables:** See Application Integration, Testing and Deployment/ for the Integration Report, Deployment Runbook, E2E Test Suite, and One-Click Startup Script.
