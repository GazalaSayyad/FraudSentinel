# FraudSentinel — Full Stack Cloud Deploy Guide (Windows)

---

## ✅ DEPLOYMENT COMPLETED

**Status**: All services running in Google Cloud Run (us-central1)

| Service | URL | Status | Revision |
|---------|-----|--------|----------|
| **Backend API** | https://fraudsentinel-backend-269112921384.us-central1.run.app | ✅ Running | 00003-rjm |
| **Frontend Dashboard** | https://fraudsentinel-frontend-269112921384.us-central1.run.app | ✅ Running | 00001-mbk |

**Resources**: Memory: 1Gi (backend) / 512Mi (frontend) • CPU: 1 • Timeout: 300s • Instances: 0-3 (auto-scaling)

**Endpoints Verified**:
- Backend `/api/stats` → HTTP 200 ✅
- Frontend `/health` → HTTP 200 ✅

---

## ⚠️ CRITICAL FIX APPLIED — Secret Whitespace Issue

**Problem Identified**: Backend deployment failed with "port binding error" on initial attempt.

**Root Cause**: Secrets stored in Google Secret Manager contained trailing newlines (`\n\n`), causing URL parsing to fail:
- `ELASTICSEARCH_URL`: Had `\n\n` suffix (61 chars instead of 59)
- `ELASTICSEARCH_API_KEY`: Had `\n\n` suffix (18 chars instead of 16)
- `GOOGLE_API_KEY`: Had `\n\n` suffix (22 chars instead of 20)

**Solution Applied**:
1. Inspected secret values with: `gcloud secrets versions access latest --secret=ELASTICSEARCH_URL ... | python -c "print(repr(sys.stdin.read()))"`
2. Cleaned secrets using `.strip()` method
3. Re-added cleaned values to Secret Manager

**New Secret Versions Created**:
- `ELASTICSEARCH_URL`: Version 5 (clean)
- `ELASTICSEARCH_API_KEY`: Version 3 (clean)
- `GOOGLE_API_KEY`: Version 2 (clean)

**Result**: Backend redeployed successfully with cleaned secrets. If you need to recreate secrets, ensure NO trailing whitespace when copying values.

---

## Architecture After Deploy

```
Browser
   ↓
Cloud Run: fraudsentinel-frontend  (Node.js · serves dashboard HTML)
   ↓  API calls via BACKEND_URL env var
Cloud Run: fraudsentinel-backend   (Python FastMCP · all 14 ES tools + /api/*)
   ↓
Elasticsearch Cloud
```

## Project Structure (what goes where)

```
fraudsentinel/               ← PROJECT ROOT (run all commands from here)
│
├── Dockerfile                     ← BACKEND Docker build file
├── requirements.txt               ← Python packages
├── .dockerignore                  ← Excludes frontend/ from backend build
├── cloudbuild.yaml                ← Builds BOTH images in one command
│
├── frontend/
│   ├── Dockerfile                 ← FRONTEND Docker build file
│   ├── server.js                  ← Node.js Express server
│   ├── package.json               ← Node dependencies
│   ├── .dockerignore
│   └── public/
│       └── index.html             ← Dashboard (copied from dashboard/)
│
├── mcp_elastic_server/server.py   ← Main backend (all APIs + MCP tools)
├── agents/                        ← 5 sub-agents (unchanged)
├── orchestrator/                  ← Root agent (unchanged)
├── a2a/                           ← A2A compliance agent
├── analyst_chat/                  ← Chat agent
├── shared/                        ← ES client
├── setup/setup_elastic.py         ← Seed data (run locally)
└── deploy/deploy_windows.bat      ← ONE-CLICK deploy script
```

---

## STEP 0 — Pre-flight check (do this ONCE)

Open CMD as Administrator:

```bat
cd C:\forage_projects\fraudsentinel
gcloud auth login
gcloud auth application-default login
gcloud config set project aisecurity-493611
```

---

## STEP 1 — Create secrets (ONCE — skip if already done)

Check what exists:
```bat
gcloud secrets list --project=aisecurity-493611
```

Add values to existing secrets (for each one that exists but has no version):
```bat
gcloud secrets versions add ELASTICSEARCH_URL --data-file=- --project=aisecurity-493611
```
→ Paste your ES URL → Enter → Ctrl+Z → Enter

```bat
gcloud secrets versions add ELASTICSEARCH_API_KEY --data-file=- --project=aisecurity-493611
```
→ Paste your ES API Key → Enter → Ctrl+Z → Enter

Create GOOGLE_API_KEY if it doesn't exist:
```bat
gcloud secrets create GOOGLE_API_KEY --project=aisecurity-493611
gcloud secrets versions add GOOGLE_API_KEY --data-file=- --project=aisecurity-493611
```
→ Paste your Google API Key → Enter → Ctrl+Z → Enter

Verify all 3 have versions:
```bat
gcloud secrets versions list ELASTICSEARCH_URL --project=aisecurity-493611
gcloud secrets versions list ELASTICSEARCH_API_KEY --project=aisecurity-493611
gcloud secrets versions list GOOGLE_API_KEY --project=aisecurity-493611
```
Each must show: STATE = ENABLED

---

## STEP 2 — Copy dashboard to frontend/public

```bat
copy dashboard\index.html frontend\public\index.html
```

---

## STEP 3 — Deploy everything (ONE command)

```bat
deploy\deploy_windows.bat
```

This does everything automatically:
1. Enables APIs
2. Creates Artifact Registry
3. Grants permissions
4. Builds backend + frontend Docker images
5. Deploys backend to Cloud Run
6. Gets backend URL automatically
7. Deploys frontend with BACKEND_URL injected
8. Prints both live URLs

Takes about 8-12 minutes total.

---

## STEP 4 — Seed Elasticsearch data (run locally)

```bat
python setup/setup_elastic.py
```

This seeds 40 transactions, 5 users, fraud patterns into Elasticsearch.
Only needs to run once, or when you want to reset data.

---

## STEP 5 — Run demo locally (agents use Cloud Run backend)

Update your local .env with the deployed backend URL:
```
MCP_ELASTIC_SERVER_URL=https://fraudsentinel-backend-269112921384.us-central1.run.app/mcp
```

Then:
```bat
python demo.py
```

---

## STEP 6 — Open dashboard

**Live URLs** (Ready to use):

```
FRONTEND (Dashboard) : https://fraudsentinel-frontend-269112921384.us-central1.run.app
BACKEND  (Python API): https://fraudsentinel-backend-269112921384.us-central1.run.app
```

Open the FRONTEND URL in your browser. Dashboard auto-connects to backend.

**Note**: Backend returns empty data until Elasticsearch is seeded (see STEP 4).

---

## Verify everything works

```bat
REM Check backend API
curl https://fraudsentinel-backend-269112921384.us-central1.run.app/api/stats

REM Check frontend loads
curl https://fraudsentinel-frontend-269112921384.us-central1.run.app/health
```

**Expected results**:
- Backend returns JSON with KPI metrics (values may be 0 until data is seeded)
- Frontend returns `{"status":"ok","backend":"..."}`

---

## If backend deploy fails — check logs

```bat
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=fraudsentinel-backend" --project=aisecurity-493611 --limit=20
```

## If frontend deploy fails — check logs

```bat
gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=fraudsentinel-frontend" --project=aisecurity-493611 --limit=20
```

---

## Redeploy after code changes

Backend change (server.py, agents, etc.):
```bat
gcloud builds submit . --config=cloudbuild.yaml --project=aisecurity-493611
gcloud run deploy fraudsentinel-backend --image=us-central1-docker.pkg.dev/aisecurity-493611/fraudsentinel/fraudsentinel-backend:latest --region=us-central1 --project=aisecurity-493611
```

Frontend change (index.html):
```bat
copy dashboard\index.html frontend\public\index.html
gcloud builds submit . --config=cloudbuild.yaml --project=aisecurity-493611
gcloud run deploy fraudsentinel-frontend --image=us-central1-docker.pkg.dev/aisecurity-493611/fraudsentinel/fraudsentinel-frontend:latest --region=us-central1 --project=aisecurity-493611
```

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com --project=aisecurity-493611

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com secretmanager.googleapis.com --project aisecurity-493611



gcloud artifacts repositories create fraudsentinel --repository-format=docker --location=us-central1 --project=aisecurity-493611

gcloud projects add-iam-policy-binding aisecurity-493611 --member="serviceAccount:269112921384-compute@developer.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"

gcloud projects add-iam-policy-binding aisecurity-493611 --member="serviceAccount:269112921384@cloudbuild.gserviceaccount.com" --role="roles/secretmanager.secretAccessor"

gcloud builds submit . --config=cloudbuild.yaml --project=aisecurity-493611



gcloud run deploy fraudsentinel-mcp-elastic --image=us-central1-docker.pkg.dev/aisecurity-493611/fraudsentinel/fraudsentinel-mcp-elastic:latest --region=us-central1 --platform=managed --allow-unauthenticated --memory=1Gi --cpu=1 --min-instances=0 --max-instances=3 --timeout=300 --set-secrets=ELASTICSEARCH_URL=ELASTICSEARCH_URL:latest,ELASTICSEARCH_API_KEY=ELASTICSEARCH_API_KEY:latest,GOOGLE_API_KEY=GOOGLE_API_KEY:latest --project=aisecurity-493611

REM View logs for the service
gcloud run services logs read fraudsentinel-mcp-elastic ^
  --region=us-central1 ^
  --project=aisecurity-493611

REM Tail logs live (beta track)
gcloud beta run revisions logs read fraudsentinel-mcp-elastic ^
  --region=us-central1 ^
  --project=aisecurity-493611


gcloud logging read "resource.type=cloud_run_revision AND resource.labels.service_name=fraudsentinel-mcp-elastic" --project=aisecurity-493611 --limit=30





