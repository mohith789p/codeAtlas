-- CodeAtlas PostgreSQL Schema
-- Stores repository metadata, indexing runs, chunk metadata + backup embeddings,
-- and RAG/hybrid query audit logs. Live vector/BM25 retrieval remains in LanceDB.

-- 1. Repository Info
CREATE TABLE IF NOT EXISTS repositories (
    repo_id          TEXT PRIMARY KEY,                  -- e.g. 'owner/repo'
    repo_url         TEXT,
    default_branch   TEXT,
    local_path       TEXT,
    status           TEXT NOT NULL DEFAULT 'pending',   -- 'pending' | 'indexing' | 'ready' | 'failed'
    total_files      INTEGER NOT NULL DEFAULT 0,
    total_chunks     INTEGER NOT NULL DEFAULT 0,
    total_tokens     INTEGER NOT NULL DEFAULT 0,
    last_indexed_at  TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Indexing Run Telemetry (maps to IndexingMetrics)
CREATE TABLE IF NOT EXISTS indexing_runs (
    id                         BIGSERIAL PRIMARY KEY,
    repo_id                    TEXT NOT NULL REFERENCES repositories(repo_id) ON DELETE CASCADE,
    request_id                 TEXT,
    status                     TEXT NOT NULL,           -- 'success' | 'skipped' | 'failed'
    files_scanned              INTEGER NOT NULL DEFAULT 0,
    files_indexed              INTEGER NOT NULL DEFAULT 0,
    files_skipped              INTEGER NOT NULL DEFAULT 0,
    total_chunks               INTEGER NOT NULL DEFAULT 0,
    total_tokens               INTEGER NOT NULL DEFAULT 0,
    embedding_duration_seconds DOUBLE PRECISION,
    storage_duration_seconds   DOUBLE PRECISION,
    total_duration_seconds     DOUBLE PRECISION,
    error_message              TEXT,
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 3. Code Chunks Metadata, Content & Backup Embeddings (maps to CodeChunk + CodeMetadata)
CREATE TABLE IF NOT EXISTS code_chunks (
    chunk_id         TEXT PRIMARY KEY,                  -- Deterministic SHA-256 ID
    repo_id          TEXT NOT NULL REFERENCES repositories(repo_id) ON DELETE CASCADE,
    file_path        TEXT NOT NULL,
    start_line       INTEGER NOT NULL CHECK (start_line >= 1),
    end_line         INTEGER NOT NULL CHECK (end_line >= 1),
    start_byte       INTEGER NOT NULL CHECK (start_byte >= 0),
    end_byte         INTEGER NOT NULL CHECK (end_byte >= 0),
    scope_path       TEXT NOT NULL DEFAULT '',
    language         TEXT NOT NULL DEFAULT 'unknown',
    element_type     TEXT NOT NULL DEFAULT 'block',
    token_count      INTEGER NOT NULL DEFAULT 0,
    code             TEXT NOT NULL,
    context          TEXT NOT NULL DEFAULT '',
    embedding        REAL[],                            -- Backup copy of float32 embedding vector
    embedding_model  TEXT,
    embedding_dim    INTEGER,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. RAG & Hybrid Query Audit Runs (correlates with logs/app.log via request_id)
CREATE TABLE IF NOT EXISTS rag_runs (
    id               BIGSERIAL PRIMARY KEY,
    request_id       TEXT NOT NULL,                     -- Matches X-Request-ID & logs/app.log
    repo_id          TEXT NOT NULL,
    query            TEXT NOT NULL,
    mode             TEXT NOT NULL,                     -- 'hybrid' | 'dense' | 'fts'
    limit_requested  INTEGER NOT NULL,
    file_path_filter TEXT,
    language_filter  TEXT,
    is_stream        BOOLEAN NOT NULL DEFAULT FALSE,
    model            TEXT NOT NULL,
    status           TEXT NOT NULL,                     -- 'success' | 'insufficient_context' | 'fallback' | 'error'
    answer           TEXT,
    citations        JSONB NOT NULL DEFAULT '[]'::jsonb,
    error_code       TEXT,
    error_message    TEXT,
    duration_ms      DOUBLE PRECISION,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. Per-Chunk Retrieval Scores for Each RAG Run (maps to SearchResult)
CREATE TABLE IF NOT EXISTS rag_retrieved_chunks (
    id               BIGSERIAL PRIMARY KEY,
    rag_run_id       BIGINT NOT NULL REFERENCES rag_runs(id) ON DELETE CASCADE,
    chunk_id         TEXT NOT NULL,
    rank             INTEGER NOT NULL,                  -- 1-based position returned
    score            DOUBLE PRECISION NOT NULL,         -- Primary ranking score
    vector_score     DOUBLE PRECISION,                  -- Normalized vector similarity (1/(1+distance))
    keyword_score    DOUBLE PRECISION,                  -- FTS / BM25 score
    rrf_score        DOUBLE PRECISION,                  -- RRF combined relevance score
    search_type      TEXT NOT NULL,                     -- 'hybrid' | 'dense' | 'fts'
    file_path        TEXT NOT NULL,
    start_line       INTEGER NOT NULL,
    end_line         INTEGER NOT NULL,
    metadata         JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- Indexes for fast filtering & analytics
CREATE INDEX IF NOT EXISTS idx_indexing_runs_repo_created
    ON indexing_runs (repo_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_code_chunks_repo_file
    ON code_chunks (repo_id, file_path);

CREATE INDEX IF NOT EXISTS idx_code_chunks_repo_lang
    ON code_chunks (repo_id, language);

CREATE INDEX IF NOT EXISTS idx_rag_runs_request_id
    ON rag_runs (request_id);

CREATE INDEX IF NOT EXISTS idx_rag_runs_repo_created
    ON rag_runs (repo_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_rag_runs_status_created
    ON rag_runs (status, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_rag_runs_citations_gin
    ON rag_runs USING GIN (citations);

CREATE INDEX IF NOT EXISTS idx_rag_retrieved_chunks_run_rank
    ON rag_retrieved_chunks (rag_run_id, rank);

CREATE INDEX IF NOT EXISTS idx_rag_retrieved_chunks_score
    ON rag_retrieved_chunks (search_type, score DESC);
