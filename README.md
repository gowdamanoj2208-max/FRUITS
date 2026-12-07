# FRUITIQ — Smart Vision. Fresh Decisions.

FRUITIQ is a responsive fruit quality tracking app with a React/Vite frontend, FastAPI REST API, MongoDB persistence, JWT authentication, report export, and bundled image models. The scanner estimates a fruit name and Fresh/Stale quality separately. Predictions are experimental and can be wrong; they are not a food-safety assessment.

## Requirements

- Node.js 20+ and npm
- Python 3.10 or newer
- MongoDB local or MongoDB Atlas connection string

## Run locally on Windows

Open two PowerShell windows in the project directory.

1. Start MongoDB locally, or use your Atlas connection string.
2. Backend:

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-model.txt
Copy-Item ..\.env.example .env
# Edit .env and set MONGO_URI and a long random JWT_SECRET
uvicorn app.main:app --reload --port 8100
```

3. Frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5174** (this desktop already has another app using 5173). API docs are at **http://localhost:8100/docs** and health status is at **http://localhost:8100/api/health**. Register an account to save scans and inventory. Without MongoDB, API data features report a clear service error; the UI itself still loads.

## Environment variables

Backend reads `backend/.env` (copy from the root `.env.example`):

| Name | Purpose |
| --- | --- |
| `MONGO_URI` | Local MongoDB URI or Atlas connection string |
| `DATABASE_NAME` | Database name, defaults to `fruitiq` |
| `JWT_SECRET` | Long random signing secret; required to secure production sessions |
| `CORS_ORIGINS` | Comma-separated allowed frontend origins |
| `MODEL_PATH` | Freshness model path; defaults to the bundled Fresh/Stale checkpoint |

Frontend uses `VITE_API_URL` at build time. It defaults locally to `http://127.0.0.1:8100/api`; set it to the deployed API base URL ending in `/api`.

## Model training

See [ai_model/README.md](ai_model/README.md). Supply labeled train and validation folders for the 10 supported fruit classes, install TensorFlow in a supported Python environment, and run:

```powershell
cd ai_model
python training/train.py --data datasets --out models/fruit_quality.keras
```

The resulting `.keras` and `.labels.json` files must be made available to the backend. Dataset coverage and validation quality determine whether the model is appropriate to demonstrate. The current training script classifies fruit and visual quality only; it does not establish validated freshness scores, defect localization, safe-to-eat status, or shelf life.

## Implemented and documented limits

- Accounts use bcrypt hashes, JWT bearer authentication, user-scoped MongoDB access, upload MIME/size checks, paginated scan history, and database indexes.
- Scan records do not retain image files, reducing sensitive image retention. Model availability is checked at prediction time.
- The frontend includes dashboard, scanner/upload with a clearly labeled manual demo preview, account registration/sign-in, inventory create/list/delete and API update support, passport listing shell, analytics, scan history, storage guide, and CSV export. PDF endpoint is available per scan through `/api/reports/{scan_id}/pdf`.
- Webcam capture, multi-fruit detection, fruit comparison, QR rendering, in-app PDF download controls, inventory edit controls, and passport creation screens are not implemented in this initial build. API passport create/list/detail and PDF endpoints are available; QR payload should point to an authenticated, privacy-aware passport view before public use.
- Fruit storage copy is general household guidance, not individualized safety advice.

## Deploy

The repository includes a root `render.yaml` so Render can see both `backend/` and the sibling `ai_model/` folder. Push the contents of this project to a GitHub repository, then deploy the Render Blueprint from the repository root. It installs both backend requirements files and starts Uvicorn from `backend/`, where the configured relative model paths resolve.

Set `MONGO_URI` to a MongoDB Atlas connection string and `CORS_ORIGINS` to the exact public Vercel origin after the frontend deploys. Render generates `JWT_SECRET` from the Blueprint; keep it private. Confirm the Atlas network access settings allow connections from the backend host.

For the frontend, import the same repository into Vercel and set the project root to `frontend`, build command to `npm run build`, and output directory to `dist`. Add `VITE_API_URL` with the deployed API URL ending in `/api` (for example `https://fruitiq-api.example.onrender.com/api`), then deploy. Because Vite embeds `VITE_API_URL` during the build, redeploy after changing it. `frontend/vercel.json` routes app paths such as `/login` and `/account` to the React app.

Check the API at `/api/health` and its interactive docs at `/docs`. Free Render web services have limited memory, sleep after 15 minutes of inactivity, and use an ephemeral filesystem; if the ML runtime runs out of memory, use a larger service plan. Scan history and accounts stay in MongoDB Atlas, not on the service disk.

## API

The interactive OpenAPI reference at `/docs` documents registration/login/me/logout, scan analysis/history, dashboard stats/analytics, inventory CRUD, passports, CSV/PDF reports, and health. The analysis endpoint requires authentication, a valid image, MongoDB and an installed model.
