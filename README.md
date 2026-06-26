# DAMA Consolidated Workspace (`damafull`)

Welcome to the unified workspace for the DAMA project. All services, ingestion pipelines, manga scripts, databases, and deployment files have been consolidated into this single repository structure.

---

## Workspace Directory Map

- `/databases/`
  SQLite files containing behavioral logs, users, and audit trail data (`dama_prod.db`, `final_sim.db`).
  
- `/backend_api/`
  Modular FastAPI Python backend. Exposes the RAG query engine, system endpoints, and user analytics.
  
- `/frontend_app/`
  The main user interface built using TanStack Start (TypeScript + React).
  
- `/ingestion_pipeline/`
  The `scripts2` data pipeline stages (00_normalize through 16_translate_ja) used to ingest, segment, clean, validate, and tally suttas.
  
- `/manga_pipeline/`
  Manga-related depanneling, optimization, and tagging scripts.
  
- `/forensic_simulation/`
  Simulation and forensic scripts (`automated_forensics.py`, `strategic_forensics.py`, etc.).
  
- `/deploy/`
  Unified cloud build triggers and docker files (`Dockerfile.backend`, `Dockerfile.frontend`).

---

## Getting Started

### 1. Environment Configuration
Copy `.env.example` to `.env` in the root folder:
```bash
cp .env.example .env
```
Fill in your GCP, OpenAI/Gemini, and Supabase credentials as needed.

### 2. Running Backend API Locally
Navigate to `backend_api/`, install requirements, and run the FastAPI server:
```bash
cd backend_api
pip install -r requirements.txt
python main.py
```
By default, this launches the server on `http://localhost:8001`.

### 3. Running Frontend App Locally
Navigate to `frontend_app/`, install Node dependencies, and run the Vite dev server:
```bash
cd frontend_app
npm install
npm run dev
```
The frontend is configured to proxy `/api` requests to the backend at `http://localhost:8001`.

### 4. Cloud Build & Deployment
The repository includes a unified `cloudbuild.yaml` in the root. Pushing to the `main` branch of the connected GitHub repository will trigger a build and deployment to Google Cloud Run.
- **Backend Service**: `dama5-backend`
- **Frontend Service**: `dama5-frontend`

### 4. Running the Ingestion Pipeline
Navigate to `ingestion_pipeline/` and run the master pipeline runner:
```bash
cd ingestion_pipeline
python pipeline.py --from-stage download --to-stage tally
```

---

*Note: For the user's convenience, please set `C:\Users\ADMIN\Desktop\damafull` as your active workspace in your IDE.*
