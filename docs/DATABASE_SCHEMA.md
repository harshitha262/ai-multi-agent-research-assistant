# Database Schema

The application uses SQLAlchemy ORM models (`backend/database/models.py`)
which are auto-created on startup via `Base.metadata.create_all()`. The
raw SQL DDL equivalent (for PostgreSQL deployments or manual inspection)
lives in `backend/database/schema.sql`.

Default database: SQLite (`./ai_assistant.db`), zero setup required.
Production option: PostgreSQL — just change `DATABASE_URL` in `.env`; no
code changes needed.

---

## Entity-relationship overview

```
users
 ├──< chat_sessions
 │       └──< chat_messages
 ├──< documents
 │       └──< quizzes  (quizzes.document_id -> documents.id)
 ├──< quizzes
 │       ├──< quiz_questions
 │       └──< quiz_attempts
 ├──< reports
 └──< analytics_events
```

`<` denotes a one-to-many relationship (e.g. one user has many chat
sessions). All foreign keys cascade-delete from the `User` side at the ORM
level (`cascade="all, delete-orphan"`), so deleting a user cleans up their
sessions, messages, documents, quizzes, and reports.

---

## Tables

### `users`
The application's accounts. Passwords are stored as bcrypt hashes
(`hashed_password`), never in plaintext.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| username | unique | |
| email | unique | |
| hashed_password | | bcrypt |
| full_name | | optional |
| is_active | bool | |
| created_at | timestamp | |

### `chat_sessions`
One row per conversation thread.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| user_id | FK → users.id | |
| title | | auto-derived from the first message |
| created_at | timestamp | |

### `chat_messages`
Every user/assistant turn within a session, tagged with which agent
produced it (`""` for user messages).

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| session_id | FK → chat_sessions.id | |
| role | `"user"` \| `"assistant"` | |
| agent | `research`\|`rag`\|`coding`\|`debug`\|`""` | which agent answered |
| content | text | |
| created_at | timestamp | |

### `documents`
Uploaded files and their ingestion metadata. `collection_name` is the
corresponding ChromaDB collection holding this document's embedded
chunks.

| Column | Type | Notes |
|---|---|---|
| id | PK | also used to namespace the Chroma collection |
| user_id | FK → users.id | |
| filename | | original filename |
| filepath | | path on disk |
| filetype | | `pdf`\|`docx`\|`txt`\|`md` |
| num_chunks | int | number of chunks embedded |
| collection_name | | ChromaDB collection name |
| uploaded_at | timestamp | |

### `quizzes`
A generated quiz, optionally linked to its source document.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| user_id | FK → users.id | |
| document_id | FK → documents.id, nullable | |
| title | | |
| created_at | timestamp | |

### `quiz_questions`
Individual MCQs belonging to a quiz.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| quiz_id | FK → quizzes.id | |
| question_text | text | |
| options | JSON | `{"A": "...", "B": "...", "C": "...", "D": "..."}` |
| correct_option | | one of `A`/`B`/`C`/`D` |
| explanation | text | |

### `quiz_attempts`
A scored submission of answers to a quiz.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| quiz_id | FK → quizzes.id | |
| user_id | FK → users.id | |
| answers | JSON | `{"<question_id>": "<chosen_letter>"}` |
| score | float | percentage, 0–100 |
| total_questions | int | |
| correct_count | int | |
| submitted_at | timestamp | |

### `reports`
Generated PDF reports.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| user_id | FK → users.id | |
| title | | |
| content | text | the report body (markdown-ish) |
| filepath | | path to the rendered PDF |
| created_at | timestamp | |

### `analytics_events`
A lightweight, append-only event log that powers the Analytics page —
every chat/agent call, upload, and quiz submission writes one row here,
making analytics queries trivial `GROUP BY`s instead of needing a separate
analytics pipeline.

| Column | Type | Notes |
|---|---|---|
| id | PK | |
| user_id | FK → users.id | |
| event_type | | `agent_call`\|`upload`\|`quiz_generate`\|`quiz_submit`\|`report_generate` |
| agent_name | | which agent, if applicable |
| meta | JSON | free-form event metadata |
| created_at | timestamp | |

---

## Vector store (ChromaDB) — not relational

Document embeddings are **not** stored in the relational database. Each
document gets its own persistent ChromaDB collection (named
`doc_<document_id>_<slugified-filename>`) under `vectorstore_data/`,
holding: chunk text, the chunk's embedding vector, and metadata
(`document_id`, `filename`, `chunk_index`). This keeps the relational
schema clean while ChromaDB handles the high-dimensional similarity search
the RAG and Research agents need.
