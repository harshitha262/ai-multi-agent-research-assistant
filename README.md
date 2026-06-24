# 🧠 AI Multi-Agent Research & Coding Assistant

A production-style, full-stack platform that combines **Retrieval-Augmented
Generation (RAG)**, **multi-agent orchestration (LangGraph)**, **document
intelligence**, **AI code generation/debugging**, **automated quiz
generation**, and **report automation** behind a single FastAPI backend with
a Streamlit dark-mode UI.

Built as a final-year engineering capstone-style project to demonstrate AI
Agents, RAG, NLP, Generative AI, Vector Databases, and Research Automation
in one cohesive, runnable system.

> **Runs out of the box, with or without an OpenAI API key.** Without a key,
> every agent automatically falls back to a deterministic offline mode so
> the entire pipeline (auth, RAG ingestion, chat routing, quiz generation,
> reports, analytics) is fully exercisable for grading, demos, and CI.
> Set `OPENAI_API_KEY` in `.env` to get real LLM-quality answers.

---

## ✨ Features

| Requirement | Where it lives |
|---|---|
| User authentication (JWT) | `backend/api/routes_auth.py` |
| Chat interface | `frontend/pages/1_💬_Chat.py` |
| Multi-agent workflow (LangGraph) | `backend/agents/orchestrator.py` |
| File upload system | `backend/api/routes_upload.py` |
| Chat history storage | `backend/database/models.py` (`ChatSession`, `ChatMessage`) |
| Project dashboard | `frontend/pages/4_📊_Dashboard.py` |
| Analytics page | `frontend/pages/5_📈_Analytics.py` |
| Dark mode UI | `frontend/style/dark_theme.css` |
| Error handling | global exception handlers in `backend/main.py` |
| Logging | `backend/core/logging_config.py` (loguru, console + rotating file) |
| Hybrid search (BM25 + vector) + re-ranking | `backend/services/bm25_index.py`, `backend/services/reranker.py`, `backend/vectorstore/chroma_store.py` |
| Tool use / function calling (calculator, live web search) | `backend/agents/tools.py`, `backend/agents/tool_agent.py` |
| Planning & task decomposition | `backend/agents/planner_agent.py` |
| API key management | `backend/core/api_keys.py`, `backend/api/routes_apikeys.py` |
| Rate limiting | `backend/core/rate_limit.py` (slowapi, per-account/API-key/IP) |

### The eight agents

| Agent | File | Does |
|---|---|---|
| 🔎 **Research Agent** | `backend/agents/research_agent.py` | Searches across all uploaded documents (hybrid BM25 + vector retrieval, re-ranked), extracts insights, summarizes findings with citations |
| 📚 **RAG Agent** | `backend/agents/rag_agent.py` | Ingests PDF/DOCX/TXT (extract → chunk → embed → store in ChromaDB), answers grounded questions on a single document via hybrid retrieval |
| 💻 **Coding Agent** | `backend/agents/coding_agent.py` | Generates Python / Java / C++ / JavaScript (and more) with explanations |
| 🐞 **Debug Agent** | `backend/agents/debug_agent.py` | Analyzes code, detects bugs, proposes fixes, suggests optimizations |
| 🧪 **Quiz Agent** | `backend/agents/quiz_agent.py` | Generates MCQs from documents, evaluates submitted answers, computes scores |
| 📄 **Report Agent** | `backend/agents/report_agent.py` | Composes detailed reports from chats/topics/documents, exports as PDF |
| 🛠️ **Tool Agent** | `backend/agents/tool_agent.py` | Function-calling agent: calculator + live web search, with offline regex-routing fallback |
| 🧭 **Planner Agent** | `backend/agents/planner_agent.py` | Decomposes multi-part requests into subtasks, runs each, synthesizes one final answer |

A **LangGraph** state graph (`backend/agents/orchestrator.py`) routes every
chat message to the right specialist agent — either automatically (intent
classification) or by explicit user selection — which is the "Multi-Agent
Workflow" at the heart of this project.

---

## 🏗️ Tech stack

- **Backend:** Python 3.11, FastAPI, Uvicorn
- **Frontend:** Streamlit (multipage app, custom dark theme)
- **Database:** SQLite by default, PostgreSQL-ready (`DATABASE_URL`) via SQLAlchemy ORM
- **Agent orchestration:** LangGraph + LangChain
- **Vector database:** ChromaDB (persistent, on-disk)
- **LLM:** any OpenAI-compatible endpoint (OpenAI, Azure OpenAI, Ollama, LM Studio, vLLM, ...)
- **Auth:** JWT (python-jose) + bcrypt password hashing (passlib)
- **PDF export:** ReportLab
- **Document parsing:** pypdf, python-docx
- **Containerization:** Docker + docker-compose
- **Testing:** pytest + httpx (FastAPI `TestClient`)
- **Logging:** loguru (console + rotating file)

---

## 📁 Folder structure

```
ai-research-assistant/
├── backend/                  # FastAPI application
│   ├── main.py                #   app entrypoint, middleware, error handlers
│   ├── core/                  #   config, security (JWT/bcrypt), logging
│   ├── database/              #   SQLAlchemy models, session, schema.sql
│   ├── schemas/                #   Pydantic request/response models
│   ├── api/                   #   route modules (auth, chat, upload, agents, quiz, reports, dashboard, analytics)
│   ├── agents/                #   the 6 agents + LLM client + LangGraph orchestrator
│   ├── vectorstore/           #   ChromaDB wrapper
│   └── services/               #   document loading, chunking, PDF export
├── frontend/                  # Streamlit application
│   ├── streamlit_app.py        #   login / register / landing page
│   ├── pages/                  #   Chat, Documents, Quiz, Dashboard, Analytics, Reports
│   ├── utils/                   #   API client, auth/session helpers
│   └── style/                   #   dark_theme.css
├── tests/                     # pytest test suite (23 tests)
├── sample_data/                # sample .txt documents for RAG/Quiz demos
├── scripts/                    # init_db.py, run_dev.sh
├── docker/                     # Dockerfile.backend, Dockerfile.frontend, docker-compose.yml
├── docs/                       # API_DOCUMENTATION.md, DATABASE_SCHEMA.md
├── uploads/                     # uploaded documents (gitignored contents)
├── reports/                     # generated PDF reports (gitignored contents)
├── vectorstore_data/             # ChromaDB persistence (gitignored contents)
├── requirements.txt
├── .env.example
├── .gitignore
├── README.md
├── INSTALL.md
└── .gitignore
```

---

## 🚀 Quick start

See **[INSTALL.md](INSTALL.md)** for full setup instructions (local + Docker).

```bash
# 1. Clone & enter the project, then create a virtualenv
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# (optional) edit .env and set OPENAI_API_KEY for real AI responses

# 4. Run both services
bash scripts/run_dev.sh
# Backend:  http://localhost:8000  (interactive docs at /docs)
# Frontend: http://localhost:8501
```

Or with Docker:

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yml up --build
```

---

## 🧪 Running the tests

```bash
pytest tests/ -v
```

The test suite runs fully offline (no API key needed) and covers auth,
document upload/RAG ingestion, the multi-agent chat orchestrator, code
generation/debugging, quiz generation/scoring, report generation/PDF
export, and dashboard/analytics endpoints.

---

## 🔌 API documentation

Interactive Swagger UI is available at `http://localhost:8000/docs` (and
ReDoc at `/redoc`) whenever the backend is running. A written summary of
every endpoint is also in **[docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)**.

## 🗄️ Database schema

See **[docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)** for the entity
relationship overview, and `backend/database/schema.sql` for the raw SQL
DDL (PostgreSQL-compatible reference; the app itself auto-creates tables
via SQLAlchemy on startup).

---

## 🎨 Design notes

The frontend uses a "mission control" dark theme: each of the six agents
has a dedicated accent color (defined once in `frontend/style/dark_theme.css`)
that's reused consistently across chat bubbles, the dashboard, and the
analytics charts, so it's always visually obvious which agent produced a
given piece of output.

## 🚀 Most valuable additions

Five capabilities added on top of the original architecture:

1. **Hybrid search + re-ranking** (`backend/services/bm25_index.py`,
   `backend/services/reranker.py`, `VectorStore.hybrid_query`) — every
   retrieval (RAG agent, Research agent) now fuses dense vector search
   with BM25 lexical search via Reciprocal Rank Fusion, then re-ranks the
   fused candidates (lexical overlap offline; optional single-call LLM
   listwise rerank when live). This fixes the classic embedding-only
   weakness of missing exact keyword/code/number matches.
2. **Tool use / function calling** (`backend/agents/tool_agent.py`,
   `backend/agents/tools.py`) — a calculator (safe AST evaluation, no
   `eval`) and a live web search tool (DuckDuckGo HTML, no API key),
   exposed via real OpenAI function-calling when live, with offline
   regex-based routing as a fallback. Reachable via chat (`agent=tool` or
   auto-routed) or directly at `GET /api/agents/tool`.
3. **Planning & task decomposition** (`backend/agents/planner_agent.py`)
   — multi-part requests ("compare X and Y, then explain Z") are split
   into atomic subtasks, each answered independently against the user's
   documents, then synthesized into one coherent final answer. Reachable
   via chat (auto-routed for multi-part questions) or `GET /api/agents/plan`.
4. **API key management** (`backend/core/api_keys.py`,
   `backend/api/routes_apikeys.py`) — users can mint long-lived API keys
   (`POST /api/keys`) for programmatic access via an `X-API-Key` header,
   as an alternative to the JWT login flow. Only a SHA-256 hash is ever
   stored; the plaintext key is shown once, at creation time.
5. **Rate limiting** (`backend/core/rate_limit.py`) — slowapi-based
   limits keyed by API key / authenticated user / IP (in that order of
   precedence), with a global default plus stricter per-route limits on
   `/api/auth/login`, `/api/auth/register`, `/api/chat`, and
   `/api/documents/upload`. Toggle via `RATE_LIMIT_ENABLED` in `.env`.



`backend/agents/llm_client.py` wraps the OpenAI-compatible client with a
deterministic offline fallback for both chat completions and embeddings
(a hashed bag-of-words vector). This means:

- The whole application — auth, uploads, RAG ingestion/retrieval, chat
  routing, quiz generation/scoring, reports, dashboard, analytics — works
  immediately after `pip install -r requirements.txt`, with **zero**
  external credentials.
- Real, high-quality AI responses require setting `OPENAI_API_KEY` (and
  optionally `OPENAI_BASE_URL` / `LLM_MODEL` / `EMBEDDING_MODEL`) in `.env`.

## 📜 License

This project is provided as an educational / portfolio reference
implementation. Adapt and reuse freely.
