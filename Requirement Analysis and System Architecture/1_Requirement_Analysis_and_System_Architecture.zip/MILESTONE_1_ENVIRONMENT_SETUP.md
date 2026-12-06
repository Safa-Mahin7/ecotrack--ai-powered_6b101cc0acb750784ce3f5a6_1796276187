# EcoTrack Milestone 1 Environment Setup



## 1. Development Environment



EcoTrack uses a React frontend, a Python Flask backend, Firebase Authentication and Cloud Firestore.



| Component | Version / Details |

|---|---|

| Operating System | Windows |

| Python | 3.14.8 |

| Node.js | 24.21.0 |

| npm | 11.19.0 |

| Git | 2.53.0 |

| Flask | 3.1.3 |

| Flask-CORS | 6.0.5 |

| Firebase Admin SDK | 7.8.0 |

| python-dotenv | 1.2.4 |

| Requests | 2.34.2 |



## 2. Backend Dependencies



The backend dependencies are listed in the root requirements.txt file:



```text

flask

flask-cors

firebase-admin

python-dotenv

requests

```



The dependencies were installed and verified in the project's Python virtual environment.



## 3. Virtual Environment Setup



Create and activate a Python virtual environment:



```powershell

py -3.14 -m venv .venv

.\\.venv\\Scripts\\Activate.ps1

```



Install the required dependencies:



```powershell

python -m pip install --upgrade pip

python -m pip install -r requirements.txt

```



## 4. Firebase Configuration



1\. Access the EcoTrack Firebase project.

2\. Generate a Firebase service account key.

3\. Store the JSON file at `backend/firebase-service-account.json`.

4\. Configure the root `.env` file:



```env

FIREBASE_CREDENTIALS=backend/firebase-service-account.json

```



Never commit `.env` files or Firebase service-account JSON files to GitHub.



## 5. Run the Flask Backend



From the project root, run:



```powershell

python -m backend.app

```



Local server: `http://127.0.0.1:5000`



Health endpoint: `http://127.0.0.1:5000/api/health`



## 6. Verification Status



- Python virtual environment: Created and used.

- Backend dependencies: Installed and verified.

- Flask application: Started successfully.

- Firebase initialization: Successful.

- Firebase authentication: End-to-end verification pending.

- Firestore operations: End-to-end verification pending.

- React frontend setup: Not yet verified.

- Groq and Carbon Interface integrations: Pending verification.



## 7. Development Notes



This document records the local development environment and setup procedure for Milestone 1.



The Flask debug server is intended only for local development. Production deployment and complete end-to-end integration testing are separate tasks.


