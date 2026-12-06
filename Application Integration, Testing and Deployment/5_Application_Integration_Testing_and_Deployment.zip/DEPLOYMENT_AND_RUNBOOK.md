# EcoTrack - Full-Stack Deployment & Operations Runbook

**Author:** Safa Mahin (Team Lead - Integration, Testing & Deployment)
**System:** React 19 + Vite (Port 5173) | Python Flask REST API (Port 5000) | Firebase Auth & Firestore | Groq AI

## 1. Environment Configuration Matrix
### Frontend (Responsive Frontend and Sustainability Dashboard/frontend-react/.env)
- VITE_API_BASE_URL=http://localhost:5000
- VITE_FIREBASE_API_KEY, VITE_FIREBASE_AUTH_DOMAIN, VITE_FIREBASE_PROJECT_ID, VITE_FIREBASE_STORAGE_BUCKET, VITE_FIREBASE_MESSAGING_SENDER_ID, VITE_FIREBASE_APP_ID

### Backend (Backend Services and AI Integration/backend/.env)
- FLASK_ENV=development | PORT=5000 | CORS_ORIGINS=http://localhost:5173,http://localhost:3000
- FIREBASE_CREDENTIALS_PATH=./serviceAccountKey.json | FIREBASE_PROJECT_ID=ecotrack-cc8c3
- GROQ_API_KEY=<configured> | GROQ_MODEL=openai/gpt-oss-20b

## 2. Integration Issues Resolved During Milestone 5
1. **Repository Structure Normalization:** Reorganized Milestone 1 architecture diagrams and requirement specifications from root into Requirement Analysis and System Architecture/.
2. **Cross-Origin & Port Alignment:** Aligned frontend VITE_API_BASE_URL to Flask port 5000 and verified CORS preflight headers for localhost:5173.
3. **UTF-8 BOM Encoding Fix:** Eliminated Windows PowerShell UTF-8 BOM headers in .env files so Vite and python-dotenv parse environment variables reliably.
4. **Carbon Engine Resilience:** Verified seamless operation of local emission factor calculations (carbon_engine.py) during external Carbon Interface API downtime.

## 3. Production & Local Startup
- Run .\start_ecotrack.ps1 from Application Integration, Testing and Deployment/ to launch both servers simultaneously.
