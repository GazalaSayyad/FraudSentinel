# 🛡️ FraudSentinel
### Autonomous Financial Crime Detection & Response  
**Google ADK × Elasticsearch × Cloud Run**

---

## 📁 Repo Structure

```
fraudsentinel/
│
├── orchestrator/               ← ADK entry point (root_agent)
│   ├── __init__.py             ← exports root_agent (adk web orchestrator)
│   └── agent.py               ← orchestrator + elastic_mcp toolset
│
├── agents/                     ← One folder per sub-agent
│   ├── transaction_sentinel/   ← velocity, card testing, transaction context
│   │   ├── agent.py
│   │   ├── tools.py            ← ES tools for this agent only
│   │   └── __init__.py
│   ├── behavior_profiler/      ← deviation scoring, pattern matching
│   ├── network_investigator/   ← shared device, IP rep, fraud rings
│   ├── action_executor/        ← block/flag/alert/case creation
│   └── compliance_reporter/    ← SAR generation and filing
│
├── mcp_elastic_server/         ← Standalone MCP HTTP server
│   ├── server.py               ← FastAPI wrapper around @elastic/mcp-server-elasticsearch
│   └── __init__.py
│
├── shared/
│   ├── es_client.py            ← Singleton Elasticsearch client (used by all agents)
│   └── __init__.py
│
├── setup/
│   └── setup_elastic.py        ← Creates indices + seeds fraud scenarios
│
├── frontend/
│   ├── Dockerfile              ← Frontend container
│   ├── server.js               ← Node.js Express server
│   ├── package.json
│   └── public/
│       └── index.html          ← Live monitoring dashboard
│
├── a2a/                        ← A2A compliance orchestrator
│   └── compliance_orchestrator.py
│
├── analyst_chat/               ← Chat agent interface
│   └── agent.py
│
├── demo.py                     ← ⭐ LOCAL TEST: Run 3 fraud scenarios
├── requirements.txt
├── Dockerfile                  ← Backend container
├── cloudbuild.yaml             ← Cloud Build config (builds both images)
├── backend-service.yaml        ← Kubernetes service config
├── deploy.md                   ← 📋 FULL DEPLOYMENT GUIDE
├── deploy steps.txt            ← Step-by-step deployment commands
├── .env.example                ← Environment template (DO NOT commit .env)
├── .gitignore                  ← Excludes .env and secrets
├── LICENSE                     ← MIT License (OSI-Approved)
├── CONTRIBUTING.md             ← 🤝 Contribution guidelines
└── README.md                   ← This file
```

---

## 🏗️ Architecture

```
                     ┌─────────────────────────────┐
                     │  Decision Orchestrator        │
                     │  (root_agent — Gemini 2.5)    │
                     │  + Elastic MCP direct access  │
                     └──────────┬───────────────────┘
          ┌───────────┬─────────┼──────────┬──────────────┐
          ▼           ▼         ▼          ▼              ▼
   ┌─────────┐ ┌──────────┐ ┌──────┐ ┌────────┐ ┌──────────┐
   │Sentinel │ │ Behavior │ │ Net. │ │ Action │ │Compliance│
   │ Velocity│ │ Profiler │ │ Inv. │ │Executor│ │ Reporter │
   └────┬────┘ └────┬─────┘ └──┬───┘ └───┬────┘ └────┬─────┘
        │            │          │          │            │
        └────────────┴──────────┴──────────┴────────────┘
                              │
                   ┌──────────▼──────────┐
                   │   Elasticsearch 8    │
                   │  (Elastic Cloud)     │
                   └─────────────────────┘
```

---

## 🚀 Quick Start

### Prerequisites

```bash
python --version          # 3.11+
node --version            # 18+
npm --version
gcloud --version          # Google Cloud CLI
```

### Installation

```bash
# 1. Clone and navigate
git clone <your-repo-url>
cd fraudsentinel_FINAL

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate     # Windows
# source venv/bin/activate # Mac/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Setup .env (copy from .env.example)
copy .env.example .env
# Then edit .env with your credentials (see Secret Management section below)
```

---

## 🧪 Local Testing with `demo.py`

The `demo.py` script runs 3 real fraud scenarios locally before deployment.

### Setup

```bash
# Ensure .env is configured with:
# - GOOGLE_API_KEY (Gemini API key)
# - ELASTICSEARCH_URL (Elasticsearch cloud endpoint)
# - ELASTICSEARCH_API_KEY (Elasticsearch API key)

# Verify connection
python -c "from dotenv import load_dotenv; load_dotenv(); import os; print('GOOGLE_API_KEY:', 'OK' if os.getenv('GOOGLE_API_KEY') else 'MISSING')"
```

### Run Demo

```bash
python demo.py
```

This will execute 3 fraud scenarios:

1. **Account Takeover (ATO)** — Detect unusual geographic/device change
2. **Card Testing Attack** — Identify velocity spike + micro-transaction pattern
3. **Organized Fraud Ring** — Correlate activity across multiple accounts with shared device

**Output**: Real-time agent reasoning + action recommendations

---

## 🔐 Secret Management (GitHub-Ready)

### ⚠️ IMPORTANT: Never commit secrets to GitHub

#### 1. Create `.gitignore` (if not exists)

```gitignore
# Environment & Secrets
.env
.env.local
.env.*.local
secrets/
credentials.json
*.key
*.pem

# Python
__pycache__/
*.py[cod]
*$py.class
.venv/
venv/
env/

# Node
node_modules/
npm-debug.log

# IDE
.vscode/
.idea/
*.swp
*.swo
```

#### 2. Create `.env.example` (template for team)

```bash
# .env.example - Commit this, NOT the actual .env

# Google Cloud
GOOGLE_API_KEY=<your-gemini-api-key-here>
GOOGLE_PROJECT_ID=aisecurity-493611

# Elasticsearch
ELASTICSEARCH_URL=https://xxxx.elastic.cloud:9243
ELASTICSEARCH_API_KEY=<your-api-key-here>

# Optional
DEBUG=false
LOG_LEVEL=info
```

#### 3. Using Encoded Secrets for Deployment

When deploying to Google Cloud Run, encode secrets using **Secret Manager** (secrets are base64-encoded and never exposed in code):

```bash
# Create secrets in Google Secret Manager
gcloud secrets create GOOGLE_API_KEY --replication-policy="automatic"
echo -n "your-actual-api-key" | gcloud secrets versions add GOOGLE_API_KEY --data-file=-

gcloud secrets create ELASTICSEARCH_URL --replication-policy="automatic"
echo -n "https://xxxx.elastic.cloud:9243" | gcloud secrets versions add ELASTICSEARCH_URL --data-file=-

gcloud secrets create ELASTICSEARCH_API_KEY --replication-policy="automatic"
echo -n "your-actual-api-key" | gcloud secrets versions add ELASTICSEARCH_API_KEY --data-file=-

# Verify secrets (without exposing values)
gcloud secrets list
gcloud secrets versions list GOOGLE_API_KEY
```

**Key Points:**
- ✅ Secrets are automatically stripped of trailing whitespace by Secret Manager
- ✅ Never copy/paste secrets into environment variables in code
- ✅ Use `--data-file=-` to pipe secret values directly from stdin
- ✅ For debugging, secrets can be accessed via: `gcloud secrets versions access latest --secret=GOOGLE_API_KEY | python -c "import sys; print(repr(sys.stdin.read()))"`

---

## 📦 Deployment

See [deploy.md](deploy.md) for **complete deployment guide**.

### Quick Deploy (from `deploy steps.txt`)

```bash
# 1. Authenticate
gcloud auth login
gcloud auth application-default login
gcloud config set project aisecurity-493611

# 2. Create/verify secrets (ONCE)
gcloud secrets list --project=aisecurity-493611

# 3. Build & deploy both services
gcloud builds submit . --config=cloudbuild.yaml --project=aisecurity-493611

# 4. Verify services are running
curl https://fraudsentinel-backend-XXXX.us-central1.run.app/api/stats
curl https://fraudsentinel-frontend-XXXX.us-central1.run.app/health
```

**Deployment Guide Reference**: See [deploy.md](deploy.md) for:
- Full step-by-step instructions
- Secret whitespace issues & fixes
- Frontend backend URL setup
- Logging & troubleshooting
- Updating individual services

---

## 📋 What's in Each File

| File | Purpose |
|------|---------|
| **demo.py** | Run 3 fraud scenarios locally (no deployment needed) |
| **deploy.md** | Complete deployment guide with troubleshooting |
| **deploy steps.txt** | Copy-paste deployment commands |
| **.env.example** | Template for environment variables (commit this) |
| **.env** | Actual secrets (DO NOT COMMIT - add to .gitignore) |
| **requirements.txt** | Python dependencies |
| **cloudbuild.yaml** | Cloud Build config for CI/CD |
| **Dockerfile** | Backend container image |
| **frontend/Dockerfile** | Frontend container image |

---

## 🤖 Agents Overview

| Agent | Purpose | Tools |
|-------|---------|-------|
| **Root Orchestrator** | Coordinates all agents | Access all elastic tools + routing |
| **Transaction Sentinel** | Velocity checks, card testing | ES query, transaction analysis |
| **Behavior Profiler** | Deviation scoring, anomalies | User history, pattern matching |
| **Network Investigator** | Device/IP correlation | Fraud ring detection |
| **Action Executor** | Block/flag/alert/cases | CMS integration, notifications |
| **Compliance Reporter** | SAR filing | Regulatory compliance |
| **A2A Orchestrator** | Compliance workflows | Orchestration |
| **Analyst Chat** | Team interface | Multi-turn conversation |

---

## 🔧 Configuration

### Environment Variables

Create `.env` from `.env.example`:

```bash
# Google Cloud
GOOGLE_API_KEY=sk-...your-key-here...
GOOGLE_PROJECT_ID=aisecurity-493611

# Elasticsearch (from Elastic Cloud)
ELASTICSEARCH_URL=https://your-name.es.us-central1.gcp.cloud.es.io
ELASTICSEARCH_API_KEY=...your-api-key...

# Optional
DEBUG=false
LOG_LEVEL=info
```

### Elasticsearch Setup (First Time)

```bash
python setup/setup_elastic.py
```

This creates indices and seeds 3 fraud scenarios for testing:
- Account Takeover (ATO)
- Card Testing
- Fraud Ring

---

## 🚀 Running Locally

### 1. Start the Backend MCP Server

```bash
python mcp_elastic_server/server.py
```

Output: `Server running on http://localhost:8000`

### 2. Run Demo (in another terminal)

```bash
python demo.py
```

### 3. Analytics / Local Development

```bash
# Test a single agent
python -c "from agents.transaction_sentinel.agent import transaction_sentinel; print(transaction_sentinel)"

# Query Elasticsearch directly
python -c "from shared.es_client import es; print(es.info())"
```

---

## 🐛 Troubleshooting

### Common Issues

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: No module named 'google.adk'` | `pip install google-genai google-adk` |
| `Connection timeout to Elasticsearch` | Check `ELASTICSEARCH_URL` in .env, ensure Elastic Cloud deployment is running |
| `Invalid API key` | Verify `ELASTICSEARCH_API_KEY` has no trailing whitespace — compare with Elastic Cloud UI |
| `GOOGLE_API_KEY not found` | Ensure `.env` is in project root and has `GOOGLE_API_KEY=...` |
| Port 8000 already in use | Change in `mcp_elastic_server/server.py` or: `lsof -i :8000 && kill -9 <PID>` |

### Debug Mode

```bash
# Enable verbose logging
DEBUG=true python demo.py

# Check .env is loaded
python -c "from dotenv import load_dotenv; load_dotenv(); import os; print(os.getenv('GOOGLE_API_KEY')[:20])"
```

---

## 📤 GitHub Workflow (Safe to Push)

### Before Pushing:

```bash
# 1. Verify .gitignore includes secrets
cat .gitignore | grep -E "\.env|secrets|credentials"

# 2. Check for hardcoded secrets
git diff --cached | grep -i "api_key\|password\|token"

# 3. Verify only public files are staged
git status

# 4. Dry-run the push
git push --dry-run origin main
```

### Safe Commit Checklist:

- ✅ `.env.example` exists with placeholders
- ✅ `.env` is in `.gitignore`
- ✅ No API keys in code files
- ✅ `Dockerfile`, `requirements.txt`, `deploy.md` included
- ✅ `README.md` with setup instructions
- ✅ Comments in `mcp_elastic_server/server.py` explain auth

### Push to GitHub:

```bash
git add .
git status  # review before commit
git commit -m "Add FraudSentinel: AI fraud detection with multi-agent orchestration"
git push origin main
```

### For Team Members (First Clone):

```bash
git clone https://github.com/your-org/fraudsentinel_FINAL.git
cd fraudsentinel_FINAL
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Ask team lead for .env values (never commit real secrets)
python demo.py
```

---

## 📚 API Endpoints

When running locally or deployed:

```
GET  /api/stats              → System metrics + agent status
GET  /api/alerts             → Recent fraud alerts
GET  /api/cases              → Open cases
POST /api/investigate        → Trigger investigation
GET  /api/transaction/:id    → Transaction details
```

---

## 🔗 Related Docs

- [deploy.md](deploy.md) — Full Cloud Run deployment guide
- [deploy steps.txt](deploy steps.txt) — Copy-paste commands
- `.env.example` — Configuration template
- `mcp_elastic_server/server.py` — MCP server entry point
- `orchestrator/agent.py` — Root agent logic

---

## 📞 Support

For issues with:
- **Elasticsearch**: Visit https://cloud.elastic.co/support
- **Google Cloud Run**: Check GCP Console → Cloud Run → fraudsentinel services
- **Google ADK**: See https://github.com/google-adk/google-adk-python
- **This project**: Review logs in `deploy.md` troubleshooting section

---

---

## 🤝 Contributing

We welcome contributions from the community! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for:
- How to report issues
- Pull request guidelines
- Development workflow
- Code standards
- Security considerations

---

**MIT License (OSI-Approved Open Source)**

This project is licensed under the **MIT License** — an OSI-approved, permissive open-source license.

**Key Rights:**
- ✅ Use commercially
- ✅ Modify the code
- ✅ Distribute copies
- ✅ Use privately

**Requirements:**
- ✓ Include a copy of the license and copyright notice

See [LICENSE](LICENSE) file for full details.

**SPDX Identifier:** `MIT`  
**OSI Approval:** [MIT License on opensource.org](https://opensource.org/licenses/MIT)

---

## ✨ Features

✅ Real-time fraud detection with AI agents  
✅ Multi-agent coordination (5 specialized agents)  
✅ Elasticsearch integration for scalable search  
✅ Google Cloud Run serverless deployment  
✅ Compliance reporting (SAR filing ready)  
✅ Live monitoring dashboard  
✅ API endpoints for integrations  
✅ Secret encoding via Google Secret Manager  
✅ GitHub-ready code structure  

---

**Last Updated**: 2025-01-22  
**Version**: 1.0 (Production Ready)
✓ 15 transactions (10 fraud / 5 normal)
```

---

### Step 6 — Run locally

**Option A — ADK interactive UI (best for development):**
```bash
adk web orchestrator
# Opens http://localhost:8000
```

**Option B — Terminal demo:**
```bash
python demo.py
```

**Option C — Live dashboard:**
```bash
open frontend/public/index.html
```

**Demo prompts to try in the ADK UI:**
```
Investigate transaction T-ATO1 for user u001. Possible account takeover.

Investigate transaction T-CT5 for user u002. Check for card testing pattern.

Investigate transaction T-FR1 for user u003. Check device dev_ring_001 for fraud ring.
```

---

## ☁️ Deploying to Google Cloud Run

### Architecture: Backend + Frontend

Two Cloud Run services work together:

| Service | What it does |
|---------|-------------|
| **Backend (fraudsentinel-backend)** | Python FastAPI service running all agents, MCP tools, and API endpoints for fraud detection |
| **Frontend (fraudsentinel-frontend)** | Node.js Express server serving `frontend/public/index.html` dashboard + API calls to backend |

### Deploy Step 1 — Set up your Google Cloud project

```bash
# Log in
gcloud auth login
gcloud auth application-default login

# Set your project (create one at console.cloud.google.com if needed)
gcloud config set project YOUR_PROJECT_ID

# Confirm
gcloud config get-value project
```

### Deploy Step 2 — Create secrets in Google Secret Manager

See [deploy steps.txt](deploy%20steps.txt) for exact commands:

```bash
# Create each secret
gcloud secrets create GOOGLE_API_KEY --replication-policy="automatic"
echo -n "your-actual-key" | gcloud secrets versions add GOOGLE_API_KEY --data-file=-

gcloud secrets create ELASTICSEARCH_URL --replication-policy="automatic"
echo -n "https://your-url" | gcloud secrets versions add ELASTICSEARCH_URL --data-file=-

gcloud secrets create ELASTICSEARCH_API_KEY --replication-policy="automatic"
echo -n "your-actual-key" | gcloud secrets versions add ELASTICSEARCH_API_KEY --data-file=-
```

### Deploy Step 3 — Build and Deploy with Cloud Build

Use cloudbuild.yaml to build both backend and frontend images:

```bash
gcloud builds submit . --config=cloudbuild.yaml --project=YOUR_PROJECT_ID
```

This will:
1. Build backend Docker image (Dockerfile)
2. Build frontend Docker image (frontend/Dockerfile)
3. Push both to Artifact Registry
4. Deploy to Cloud Run

Full deployment walkthrough: See [deploy.md](deploy.md)

### Deploy Step 4 — Verify Deployment

```bash
# Check backend service
curl https://fraudsentinel-backend-XXXX.us-central1.run.app/api/stats

# Check frontend dashboard
curl https://fraudsentinel-frontend-XXXX.us-central1.run.app/health
```

Once deployed:
- **Frontend Dashboard**: Visit frontend URL in browser → frontend/public/index.html served by Node.js
- **Backend API**: All agents + MCP tools available via REST endpoints

---

## 🌐 Frontend Dashboard

The frontend runs as a Node.js Express server serving the dashboard at `frontend/public/index.html`.

**Local Development:**
```bash
cd frontend
npm install
node server.js
# Dashboard available at http://localhost:3000
```

**Deployed:**
- Frontend served from Cloud Run at the deployed frontend URL
- Connects to backend via `BACKEND_URL` environment variable
- Real-time fraud monitoring and case management interface

---

## 🔍 Elasticsearch MCP Integration

The MCP (Model Context Protocol) server provides the orchestrator **direct Elasticsearch access** for ad-hoc queries in addition to typed tools each sub-agent uses.

**Locally:** The MCP server is started via `mcp_elastic_server/server.py` and runs on port 8000.

**Deployed:** The MCP server runs as part of the backend service on Cloud Run. All Elasticsearch queries go through:
- Named agents for structured fraud detection
- Direct MCP calls for complex ad-hoc queries

**To test locally:**
```bash
python mcp_elastic_server/server.py
# Server runs on http://localhost:8000
```

---

## 🎯 Fraud Scenarios

| Scenario | Transactions | Fraud Type | Risk Score |
|----------|-------------|------------|------------|
| Alice's account taken over | T-ATO1, T-ATO2 | account_takeover | 0.94 |
| Bob's card being tested | T-CT1 → T-CT5 | card_testing | 0.97 |
| Organised ring (u003/u004/u005) | T-FR1, T-FR2, T-FR3 | fraud_ring | 0.96 |

---

## 🔌 Elasticsearch Index Summary

| Index | Purpose |
|-------|---------|
| `fs-transactions` | All transactions with fraud labels |
| `fs-user-profiles` | User behavioral baselines |
| `fs-fraud-cases` | Open investigation cases |
| `fs-alerts` | Real-time fraud alerts |
| `fs-fraud-patterns` | Known fraud pattern library (BM25 text search) |

All indexes are created in your Elastic Cloud deployment (not Google Cloud). Run `setup/setup_elastic.py` once to create them.
