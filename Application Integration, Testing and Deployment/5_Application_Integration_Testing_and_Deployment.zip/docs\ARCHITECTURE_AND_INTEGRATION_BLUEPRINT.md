# EcoTrack Full-Stack Integration & DevOps Blueprint

**Lead Architect & Integration Engineer:** Safa Mahin

## System Integration Flow
```mermaid
flowchart LR
    UI[React 19 + Vite :5173] -->|Bearer JWT + JSON| API[Flask REST API :5000]
    API --> CE[Carbon Engine]
    API --> GM[Gamification Engine]
    API --> FS[(Cloud Firestore)]
    API --> AI[Groq LLM Service]
```

## Folder Contents
- **docker/**: Multi-stage frontend (Node -> Nginx) and Python Flask backend Dockerfiles + docker-compose.yml
- **ci/**: Automated GitHub Actions CI/CD workflow (ecotrack-ci.yml)
- **scripts/**: Automated full-stack verification script (verify_full_stack.py)
- **tests/**: End-to-end cross-module pytest suite (test_e2e_integration.py)
- **docs/**: System integration architecture & deployment runbooks
