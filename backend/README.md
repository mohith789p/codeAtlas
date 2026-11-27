# CodeAtlas Backend

## Overview

The CodeAtlas backend is a FastAPI service responsible for downloading and filtering GitHub repositories, chunking source files, generating Gemini embeddings, indexing and searching code in LanceDB, generating grounded answers via Groq (with model fallback and streaming), verifying citations, and auditing runs in PostgreSQL.

## Tech Stack

- **Web Framework:** FastAPI, Uvicorn, Pydantic
- **Vector & Full-Text Search:** LanceDB (dense + BM25 hybrid retrieval)
- **Relational Database:** PostgreSQL 16 (`psycopg`, `psycopg_pool`)
- **AI & Chunking:** `google-genai` (Gemini embeddings), Groq API (generation), `langchain-text-splitters`, `pathspec`
- **Testing:** `pytest`

## Project Structure

```text
backend/
├── app/
│   ├── api/                # FastAPI router, middleware (request_id), and routes (indexing, chat)
│   ├── common/             # Shared embedding utilities
│   ├── core/               # Configuration, logging, and domain exceptions
│   ├── db/
│   │   ├── relational_db/  # PostgreSQL schema and managers (repos, chunks, RAG audit)
│   │   └── vector_db/      # LanceDB table, data, and hybrid search managers
│   ├── extraction/         # GitHub URL parsing, metadata fetching, and repo downloading
│   ├── ingestion/          # File filtering, AST/token chunking, and ingestion service
│   ├── integrations/       # External clients (Gemini, GitHub, Groq, LanceDB, PostgreSQL)
│   ├── models/             # Pydantic models for repository, indexing, and retrieval
│   ├── rag/                # Retriever, generator, citation verifier, and RAG service
│   ├── utils/              # Exclusion rules, language config, and prompt builder
│   ├── workflows/          # End-to-end indexing and chat orchestration workflows
│   └── main.py             # FastAPI application entry point and lifespan hooks
├── tests/                  # Unit, integration, API, relational DB, security, and smoke tests
├── .env.example            # Environment variable template
├── Dockerfile              # Python 3.12 multi-stage container build
├── pytest.ini              # Pytest configuration
└── requirements.txt        # Python dependencies
```

## Core Components

- **Extraction (`app/extraction/`):** Parses GitHub URLs, fetches repository metadata, and downloads repository archives.
- **Ingestion (`app/ingestion/`):** Filters ignored/oversized files using `pathspec` and exclusion rules, splits code into token-bounded chunks, and coordinates embedding + storage.
- **Vector DB (`app/db/vector_db/`):** Manages LanceDB tables, vector/FTS indexing, and hybrid search queries.
- **Relational DB (`app/db/relational_db/`):** Manages PostgreSQL tables (`schema.sql`) for repository records, chunk backups, and RAG run/score auditing.
- **RAG Pipeline (`app/rag/`):** Retrieves relevant chunks, builds prompts, streams or generates answers via Groq with fallback models, and verifies citations against retrieved context.
- **Workflows (`app/workflows/`):** Coordinates the multi-step indexing and chat pipelines invoked by the API routes.

## Environment Variables

Copy `.env.example` to `.env` and configure the required values:

```powershell
Copy-Item .env.example .env
```

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `APP_TITLE` | FastAPI application title | `CodeAtlas API` |
| `APP_VERSION` | FastAPI application version | `1.0.0` |
| `GEMINI_API_KEY` | Google Gemini API key (required for embeddings) | `your_gemini_api_key_here` |
| `GEMINI_EMBEDDING_MODEL` | Gemini embedding model | `models/gemini-embedding-2` |
| `EMBEDDING_DIMENSION` | Vector embedding dimension | `768` |
| `EMBEDDING_BATCH_SIZE` | Batch size for embedding requests | `64` |
| `GROQ_API_KEY` | Groq API key (required for answer generation) | `your_groq_api_key_here` |
| `GROQ_GENERATION_MODEL` | Primary Groq model | `openai/gpt-oss-120b` |
| `GROQ_FALLBACK_MODELS` | JSON list of fallback Groq models | `["openai/gpt-oss-20b","qwen/qwen3.8-27b"]` |
| `GITHUB_API_BASE` | GitHub REST API base URL | `https://api.github.com` |
| `USER_AGENT` | User-Agent header for GitHub requests | `CodeAtlas/1.0` |
| `ACCEPT_HEADER` | Accept header for GitHub requests | `application/vnd.github.v3+json` |
| `API_TIMEOUT` | HTTP timeout for API calls (seconds) | `30.0` |
| `DOWNLOAD_TIMEOUT` | Timeout for repository downloads (seconds) | `60.0` |
| `STORAGE_ROOT` | Local directory for downloaded repositories | `storage/repos` |
| `LANCEDB_URI` | Local directory for LanceDB storage | `storage/lancedb` |
| `TABLE_NAME` | LanceDB table name | `code_chunks` |
| `FTS_INDEX_COLUMN` | Column indexed for full-text search | `code_content` |
| `DATABASE_URL` | PostgreSQL connection string (set automatically in `docker-compose.yml`) | `postgresql://postgres:postgres@localhost:5432/codeatlas` |
| `CHUNK_MAX_TOKENS` | Maximum tokens per code chunk | `400` |
| `CHUNK_OVERLAP_TOKENS` | Overlap tokens between adjacent chunks | `40` |
| `CHARS_PER_TOKEN` | Approximate characters per token | `3.8` |
| `MAX_FILE_SIZE_BYTES` | Maximum source file size to index (bytes) | `5242880` |

## Installation

Create and activate a Python 3.12 virtual environment, then install dependencies from `backend/`:

```powershell
pip install -r requirements.txt
```

## Running the Server

Start the FastAPI development server with auto-reload:

```powershell
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Run the test suite:

```powershell
pytest -q
```

## API Documentation

Interactive OpenAPI documentation is available at `http://localhost:8000/docs` when the server is running.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Root status check returning the application title. |
| `GET` | `/api/health` | Liveness health check (`{"status": "ok"}`). |
| `POST` | `/api/index` | Download, chunk, embed, and index a GitHub repository (`url`, optional `ref`). |
| `POST` | `/api/chat` | Run RAG Q&A against an indexed `repo_id` and return an answer with verified citations. |
| `POST` | `/api/chat/stream` | Stream RAG answer tokens with request-ID logging and PostgreSQL run/score auditing. |
