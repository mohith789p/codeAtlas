# CodeAtlas

## Overview

CodeAtlas is a GitHub repository indexer and grounded code Q&A assistant. It ingests public GitHub repositories, chunks source code, indexes embeddings and full-text content in LanceDB, and answers questions with verified, clickable code citations using hybrid search (dense vector + BM25 + RRF) and LLM generation.

## Key Features

- **GitHub Repository Ingestion:** Validates, downloads, filters, and chunks source files from GitHub repositories.
- **Hybrid Code Retrieval:** Combines dense vector search (Gemini embeddings) and full-text search (BM25) with Reciprocal Rank Fusion (RRF) in LanceDB.
- **Grounded Q&A & Streaming:** Answers codebase questions via `/api/chat` and `/api/chat/stream` with Groq models and automatic fallback models.
- **Citation Verification:** Verifies cited file paths and line ranges against retrieved source chunks and linkifies citations in Markdown.
- **Relational Auditing:** Persists repository metadata, backup chunks, and RAG run/score audit logs in PostgreSQL 16.
- **Interactive Web UI:** React + TypeScript interface for indexing repositories and chatting with clickable source references.

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Pydantic, LanceDB, PostgreSQL 16 (`psycopg`), `langchain-text-splitters`, `pathspec`
- **AI Providers:** Google Gemini (`models/gemini-embedding-2` for embeddings), Groq (`openai/gpt-oss-120b` with fallback models `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`)
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, `react-markdown`, `remark-gfm`, `lucide-react`
- **Infrastructure:** Docker, Docker Compose, Nginx (serving the frontend production build)

## Project Structure

```text
.
├── backend/                # FastAPI service, ingestion, RAG pipeline, and tests
│   ├── app/                # Application source code
│   ├── tests/              # Unit, integration, API, security, and smoke tests
│   ├── .env.example        # Backend environment template
│   ├── Dockerfile          # Backend container image (Python 3.12)
│   └── requirements.txt    # Python dependencies
├── frontend/               # React + TypeScript + Vite web application
│   ├── src/                # Components, hooks, API client, styles, and utilities
│   ├── .env.example        # Frontend environment template
│   ├── Dockerfile          # Multi-stage Vite build + Nginx runtime
│   └── package.json        # Node dependencies and scripts
├── docker-compose.yml      # Orchestrates postgres, backend, and frontend services
└── README.md               # Root project documentation
```

For service-specific details, see [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

## Prerequisites

- **Docker & Docker Compose** (recommended for running the full stack)
- **API Keys:**
  - Google Gemini API key (`GEMINI_API_KEY`)
  - Groq API key (`GROQ_API_KEY`)
- **For local development without Docker:**
  - Python 3.12+
  - Node.js 22+ and npm
  - PostgreSQL 16

## Installation & Setup

1. Clone the repository and navigate to the project root.
2. Create `backend/.env` from `backend/.env.example`:
   ```powershell
   Copy-Item backend\.env.example backend\.env
   ```
3. Add your `GEMINI_API_KEY` and `GROQ_API_KEY` to `backend/.env`.
4. *(Optional, for local non-Docker frontend development)* Create `frontend/.env` from `frontend/.env.example`:
   ```powershell
   Copy-Item frontend\.env.example frontend\.env
   ```

## Environment Variables

### Backend (`backend/.env`)

| Variable | Description | Default / Example |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Google Gemini API key (required for embeddings) | `your_gemini_api_key_here` |
| `GEMINI_EMBEDDING_MODEL` | Embedding model identifier | `models/gemini-embedding-2` |
| `GROQ_API_KEY` | Groq API key (required for answer generation) | `your_groq_api_key_here` |
| `GROQ_GENERATION_MODEL` | Primary Groq generation model | `openai/gpt-oss-120b` |
| `GROQ_FALLBACK_MODELS` | JSON list of fallback Groq models | `["openai/gpt-oss-20b","qwen/qwen3.8-27b"]` |
| `DATABASE_URL` | PostgreSQL connection string (overridden in `docker-compose.yml`) | `postgresql://postgres:postgres@localhost:5432/codeatlas` |

See [backend/README.md](backend/README.md) for the full list of backend configuration variables.

### Frontend (`frontend/.env`)

| Variable | Description | Default |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | Backend API base URL | `http://localhost:8000` |

## Running the Project

### Using Docker Compose (Recommended)

Build and start PostgreSQL, the FastAPI backend, and the Nginx-served frontend:

```powershell
docker compose up -d --build
```

- **Frontend:** http://localhost:5173
- **Backend API:** http://localhost:8000
- **Interactive API Docs (Swagger):** http://localhost:8000/docs

Useful Docker commands:

```powershell
# Follow backend application logs
docker exec codeatlas-backend tail -f /app/logs/app.log

# Open a PostgreSQL shell
docker exec -it codeatlas-postgres psql -U postgres -d codeatlas

# Stop all services
docker compose down
```

### Running Locally Without Docker

Start PostgreSQL, then run the backend and frontend in separate terminals (see [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md) for detailed commands).
