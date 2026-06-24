-- ============================================================
-- Reference SQL schema (PostgreSQL / SQLite compatible dialect)
-- This mirrors backend/database/models.py exactly. The application
-- creates these tables automatically on startup via SQLAlchemy
-- (Base.metadata.create_all); this file is provided for
-- documentation, manual inspection, and PostgreSQL deployments.
-- ============================================================

CREATE TABLE users (
    id              SERIAL PRIMARY KEY,
    username        VARCHAR(64)  UNIQUE NOT NULL,
    email           VARCHAR(128) UNIQUE NOT NULL,
    hashed_password VARCHAR(256) NOT NULL,
    full_name       VARCHAR(128) DEFAULT '',
    is_active       BOOLEAN DEFAULT TRUE,
    created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE chat_sessions (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       VARCHAR(255) DEFAULT 'New Chat',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE chat_messages (
    id          SERIAL PRIMARY KEY,
    session_id  INTEGER NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role        VARCHAR(16),                 -- 'user' | 'assistant'
    agent       VARCHAR(32) DEFAULT '',      -- which agent produced this message
    content     TEXT,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE documents (
    id               SERIAL PRIMARY KEY,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    filename         VARCHAR(255),
    filepath         VARCHAR(512),
    filetype         VARCHAR(16),
    num_chunks       INTEGER DEFAULT 0,
    collection_name  VARCHAR(128),
    uploaded_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE quizzes (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    document_id  INTEGER REFERENCES documents(id),
    title        VARCHAR(255),
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE quiz_questions (
    id              SERIAL PRIMARY KEY,
    quiz_id         INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    question_text   TEXT,
    options         JSON,                 -- {"A": "...", "B": "...", "C": "...", "D": "..."}
    correct_option  VARCHAR(4),
    explanation     TEXT DEFAULT ''
);

CREATE TABLE quiz_attempts (
    id               SERIAL PRIMARY KEY,
    quiz_id          INTEGER NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    user_id          INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    answers          JSON,                -- {"<question_id>": "<chosen_option>"}
    score            FLOAT,
    total_questions  INTEGER,
    correct_count    INTEGER,
    submitted_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE reports (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title       VARCHAR(255),
    content     TEXT,
    filepath    VARCHAR(512) DEFAULT '',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE analytics_events (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_type  VARCHAR(64),     -- 'agent_call' | 'upload' | 'quiz_submit' | 'login' | ...
    agent_name  VARCHAR(32) DEFAULT '',
    meta        JSON DEFAULT '{}',
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE api_keys (
    id                      SERIAL PRIMARY KEY,
    user_id                 INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name                    VARCHAR(128) DEFAULT 'default',
    prefix                  VARCHAR(16),          -- non-secret display prefix, e.g. 'sk_live_a1b2c3d4'
    hashed_key              VARCHAR(128) UNIQUE,  -- SHA-256 of the plaintext key; plaintext is never stored
    is_active               BOOLEAN DEFAULT TRUE,
    rate_limit_per_minute   INTEGER DEFAULT 60,
    created_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_used_at            TIMESTAMP
);

-- Helpful indexes for analytics queries
CREATE INDEX idx_events_user_type ON analytics_events(user_id, event_type);
CREATE INDEX idx_events_created   ON analytics_events(created_at);
CREATE INDEX idx_messages_session ON chat_messages(session_id);
CREATE INDEX idx_api_keys_hash    ON api_keys(hashed_key);
