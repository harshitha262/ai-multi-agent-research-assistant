# Installation Guide

This guide covers two ways to run the project: **locally with Python**, and
**with Docker**. Both are zero-configuration for a first run (the app works
without an OpenAI API key, in offline fallback mode — see the README).

---

## Prerequisites

| Requirement | Local install | Docker install |
|---|---|---|
| Python 3.11+ | ✅ required | not required |
| Docker + Docker Compose | not required | ✅ required |
| An OpenAI-compatible API key | optional (recommended) | optional (recommended) |

---

## Option A — Local installation (no Docker)

### 1. Get the code

Unzip the project and `cd` into it:

```bash
cd ai-research-assistant
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows (PowerShell)
venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

> If you're on a system that enforces PEP 668 ("externally-managed-environment"),
> make sure you installed into the virtualenv above (not system Python) — the
> error goes away as soon as the venv is activated.

### 4. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and, optionally, set:

```ini
OPENAI_API_KEY=sk-...your-key...
OPENAI_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
EMBEDDING_MODEL=text-embedding-3-small
```

Leaving `OPENAI_API_KEY` blank is fine — the app runs in offline fallback
mode (see README → "Offline fallback mode").

To use **PostgreSQL** instead of the default SQLite, change:

```ini
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/ai_assistant
```

and uncomment `psycopg2-binary` in `requirements.txt`, then re-run `pip install -r requirements.txt`.

### 5. Initialize the database (optional — happens automatically on first run too)

```bash
python scripts/init_db.py
```

### 6. Run the backend

```bash
uvicorn backend.main:app --reload --port 8000
```

Visit `http://localhost:8000/docs` for the interactive API documentation.

### 7. Run the frontend (in a second terminal, same venv activated)

```bash
streamlit run frontend/streamlit_app.py --server.port 8501
```

Visit `http://localhost:8501`.

### One-command alternative

```bash
bash scripts/run_dev.sh
```

This initializes the DB and starts both the backend and frontend together
(Ctrl+C stops both).

---

## Option B — Docker installation

### 1. Configure environment variables

```bash
cp .env.example .env
# edit .env if you want to set OPENAI_API_KEY
```

### 2. Build and start both containers

```bash
docker compose -f docker/docker-compose.yml up --build
```

This starts:
- **backend** on `http://localhost:8000` (FastAPI + Uvicorn)
- **frontend** on `http://localhost:8501` (Streamlit)

Data persists across restarts via named Docker volumes (`backend_data`,
`uploads_data`, `reports_data`, `vectorstore_data`).

### 3. Stop the stack

```bash
docker compose -f docker/docker-compose.yml down
```

Add `-v` to also remove the named volumes (wipes all stored data):

```bash
docker compose -f docker/docker-compose.yml down -v
```

---

## First steps after installation

1. Open the frontend (`http://localhost:8501`) and **create an account**
   (the "Create Account" tab on the login screen).
2. Go to **📁 Documents** and upload one of the provided sample files in
   `sample_data/` (or any PDF/DOCX/TXT of your own).
3. Go to **💬 Chat** and ask a question — try "Auto" mode first to see the
   multi-agent router in action, then try forcing the Coding or Debug agent.
4. Go to **🧪 Quiz** to auto-generate a multiple-choice quiz from your
   uploaded document and test yourself.
5. Go to **📄 Reports** to compile a polished PDF report.
6. Check **📊 Dashboard** and **📈 Analytics** to see your usage stats.

---

## Running the test suite

```bash
pip install -r requirements.txt   # if not already installed
pytest tests/ -v
```

Tests run fully offline against a temporary SQLite database and temporary
upload/vectorstore directories — they never touch your real `.env` /
`ai_assistant.db` / `uploads/` / `vectorstore_data/`.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError` on startup | Make sure your virtualenv is activated and `pip install -r requirements.txt` completed without errors. |
| `email-validator is not installed` | Re-run `pip install -r requirements.txt` — it's pinned in the requirements file. |
| Port 8000 / 8501 already in use | Pass a different port: `uvicorn backend.main:app --port 8001` and update `BACKEND_URL` in `.env`, or `streamlit run ... --server.port 8502`. |
| Streamlit pages show "Could not load..." errors | The backend isn't running, or `BACKEND_URL` in `.env` doesn't match where it's listening. |
| LLM responses say "Offline / demo mode" | Expected when `OPENAI_API_KEY` is unset — set it in `.env` and restart the backend for real AI responses. |
| Uploaded PDF extracts no text | The PDF is likely a scanned image with no embedded text layer — OCR is out of scope for this project; use a text-based PDF, DOCX, or TXT instead. |
