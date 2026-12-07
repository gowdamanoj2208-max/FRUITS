# FRUITIQ Project Report

**Project:** FRUITIQ — Smart Vision. Fresh Decisions.  
**Report date:** 24 November 2026  
**Project type:** Full-stack fruit image and quality tracking web application

## 1. Executive summary

FRUITIQ is a full-stack web application for recording fruit scans and viewing related quality estimates. A user can create an account, sign in, upload a fruit image, view a best-effort fruit name and Fresh/Stale estimate, and save the result to their account. The application also includes a dashboard, scan history, inventory management, analytics, a fruit reference library, passport endpoints, and report exports.

The system uses a React single-page application, a FastAPI backend, MongoDB persistence, and separate image models for fruit naming and freshness estimation. Image predictions are experimental and can be incorrect; they are visual estimates and do not establish whether food is safe to eat.

## 2. Objectives

- Provide an accessible web interface for fruit scans and saved records.
- Keep user accounts and their scan and inventory records separate.
- Use image models to estimate fruit identity and visible freshness independently.
- Provide reference information for a broad range of common fruits.
- Support local development and cloud deployment.

## 3. Technology stack

| Area | Technologies |
|---|---|
| Frontend | React 18, Vite 6, React Router, Axios, Recharts, Framer Motion, Lucide icons |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Database | MongoDB with PyMongo |
| Authentication | bcrypt password hashing and JWT bearer tokens |
| Image processing and inference | Pillow, NumPy, PyTorch, TorchVision, Keras 3 using the PyTorch backend |
| Deployment configuration | Render Blueprint for the API and Vercel configuration for the frontend |

## 4. System architecture and data flow

```mermaid
flowchart LR
    Browser[React frontend] -->|REST requests and image uploads| API[FastAPI backend]
    API -->|Users, scans, inventory, passports| DB[(MongoDB)]
    API --> Name[36-class produce name model]
    API --> General[ImageNet fruit-label supplement]
    API --> Fresh[Fresh/Stale model]
    API -->|JSON, CSV, PDF| Browser
```

1. The browser sends an image to the authenticated `/api/analyze` endpoint.
2. The API checks the image type and 10 MB size limit, then runs the available fruit-name and freshness classifiers.
3. The API stores scan metadata under the authenticated user's ID; the uploaded image itself is not stored.
4. The frontend displays the prediction and refreshes the user's dashboard and scan history.

## 5. Main application features

- **Account and login:** Registration, sign-in, current-user lookup, account details, and sign-out.
- **Fruit scanner:** Image upload and clipboard paste support; displays fruit identity and Fresh/Stale estimates. A manual demo mode is clearly separate from model analysis.
- **Dashboard and analytics:** Per-user scan counts, freshness summaries, category breakdowns, and recent activity.
- **Scan history:** Lists saved scans and supports deletion.
- **Inventory:** Create, list, update, and delete inventory records.
- **Fruit passports:** Backend endpoints group scan history for a fruit passport; the frontend passport area is currently a listing shell.
- **Reports:** CSV export for scan history and a PDF report endpoint for an individual scan.
- **Fruit reference library:** Searchable information for 93 fruit profiles, including general flavor, ripeness, storage, and nutrient notes. Library coverage does not mean that the photo model recognizes each profile.
- **Notifications:** The bell shows recent saved scan activity and keeps read markers in browser local storage. It is not a push notification or email service.

## 6. Backend API summary

The API is documented by FastAPI at `/docs` when the backend is running.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | API, database, and model availability |
| `POST /api/auth/register` | Create an account and return a JWT |
| `POST /api/auth/login` | Authenticate and return a JWT |
| `GET /api/auth/me` | Return the signed-in account profile |
| `POST /api/auth/logout` | Acknowledge sign-out; the frontend removes the stored token |
| `POST /api/analyze` | Analyze and save an uploaded image |
| `GET /api/scans` | List a user's scans with pagination |
| `GET` / `DELETE /api/scans/{scan_id}` | Retrieve or delete a user's scan |
| `GET /api/dashboard/stats` | Dashboard totals and weekly activity |
| `GET /api/dashboard/analytics` | Analytics summary |
| `GET`, `POST`, `PUT`, `DELETE /api/inventory...` | Inventory operations |
| `GET`, `POST /api/passports...` | Create and retrieve fruit passports |
| `GET /api/reports/export/csv` | Export the user's scans as CSV |
| `GET /api/reports/{scan_id}/pdf` | Create a PDF report for a saved scan |

MongoDB stores `users`, `scans`, `inventory`, and `fruit_passports` data, with indexes for user-scoped lookups. A `reports` collection index is also initialized for future report records.

## 7. AI model behavior

Fruit identity and visible freshness are separate predictions:

- The **fruit-name model** is a 36-class fruit/produce classifier. A general ImageNet classifier supplements it for a limited set of additional fruit labels; a narrow shape heuristic helps with green grape clusters.
- The **freshness model** estimates Fresh or Stale. Its training coverage is limited to apple, banana, bitter gourd, capsicum, orange, and tomato.
- The reference library's 93 profiles are informational data and are not all model classes.

The models have not been independently validated for FRUITIQ. Their confidence scores are model outputs, not guaranteed probabilities of correctness. They are not suitable for food-safety decisions, defect diagnosis, shelf-life prediction, or automated grading.

## 8. Security and privacy

- Passwords are stored as bcrypt hashes, not plaintext.
- Protected API requests use JWT bearer authentication; the default token lifetime is 12 hours.
- Database queries for scans, inventory, and passports are scoped to the signed-in user.
- Image uploads are limited to JPEG, PNG, or WEBP and a maximum of 10 MB.
- Scan images are not retained by the backend; scan metadata is stored in MongoDB.
- Production deployment must use a strong private `JWT_SECRET`, a protected MongoDB connection string, and a CORS allowlist containing the deployed frontend origin.

## 9. Local setup

Requirements: Node.js and npm, Python, and a running MongoDB instance or MongoDB Atlas database.

From the extracted project folder, open two PowerShell terminals.

**Backend:**

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-model.txt
Copy-Item ..\.env.example .env
uvicorn app.main:app --reload --port 8100
```

Set `MONGO_URI` and a private `JWT_SECRET` in `backend/.env`.

**Frontend:**

```powershell
cd frontend
npm install
npm run dev
```

The expected local frontend is `http://localhost:5174`; the API is `http://localhost:8100`.

## 10. Deployment

The project root includes `render.yaml`. It installs backend and model dependencies from the repository root so the API can access the sibling `ai_model` directory. Deploy that Blueprint on Render with `MONGO_URI` set to MongoDB Atlas and `CORS_ORIGINS` set to the public frontend origin. Render generates `JWT_SECRET` through the Blueprint.

Deploy the `frontend` directory on Vercel with build command `npm run build`, output directory `dist`, and `VITE_API_URL` set to the deployed API URL ending in `/api`. After Vercel provides the public site URL, set that exact origin in Render's `CORS_ORIGINS` and redeploy the API.

Free hosting tiers can have memory and availability limits. The model runtime may require a larger backend instance if it exceeds the available memory.

## 11. Verification and current limitations

- The frontend production build completed successfully during development.
- The local frontend and API health endpoint responded successfully during development; cloud deployment has not been performed as part of this report.
- Passport creation screens, QR rendering, webcam capture, multi-fruit detection, password reset, email verification, and profile editing are not implemented.
- The bell displays saved scan activity only; it does not send push or email notifications.
- Model quality depends on the input photo and the training data; fruit names can still be misclassified.

## 12. Conclusion

FRUITIQ demonstrates a complete full-stack workflow: authenticated user access, image upload, model inference, MongoDB-backed records, dashboard reporting, and deployment configuration. It is suitable as an educational prototype and starting point for further development. Its AI outputs should remain clearly labeled as experimental until validated on representative data.
