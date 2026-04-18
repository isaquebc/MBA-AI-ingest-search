# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

MBA "Engenharia de Software com IA" (Full Cycle) challenge: a RAG pipeline that ingests a PDF into a pgvector store and answers user questions **strictly from retrieved context**. User-facing strings and the prompt are in Portuguese.

## Commands

```bash
# Python env (local iteration)
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then fill in keys

# Postgres + pgvector only (bootstrap service creates the `vector` extension)
docker compose up -d postgres bootstrap_vector_ext

# Run the pipeline locally (requires Postgres up)
python src/ingest.py
python src/search.py "sua pergunta"
python src/chat.py

# Run fully containerized — services are gated by the `app` profile
docker compose --profile app run --rm ingest
docker compose --profile app run --rm search "sua pergunta"
docker compose --profile app run --rm chat

# Reset state (drops the pgvector volume too)
docker compose down -v
```

No test suite, linter, or build step is configured.

## Architecture

Three-stage RAG wired together by `.env`. A small `providers.py` factory keeps the embedding and LLM choices configurable without touching the pipeline code.

### `src/providers.py`

Two factories with **lazy imports** (only the SDK of the active provider is loaded):

- `get_embeddings()` → dispatches on `EMBEDDING_PROVIDER` (`openai` | `google` | `huggingface`). HuggingFace uses `sentence-transformers` locally — no API key, no quota, but ~1.5GB install and CPU-bound.
- `get_chat_llm()` → dispatches on `CHAT_PROVIDER` (`google` | `openai`). Default is `gemini-2.5-flash-lite`, picked because the free-tier Gemini `generateContent` quota is separate from the embedding quota.

### `src/ingest.py`

Loads `PDF_PATH` with `PyPDFLoader`, splits with `RecursiveCharacterTextSplitter(1000, 150)`, embeds via `get_embeddings()`, and writes to the pgvector collection `PG_VECTOR_COLLECTION_NAME` using `langchain-postgres` (`PGVector`, `use_jsonb=True`). Runs once per corpus.

### `src/search.py`

Exposes `search_prompt(question=None)`:
- With `question` → returns the answer string (one-shot use, also the `__main__` path).
- Without `question` → returns a reusable `answer(q)` callable that keeps the pgvector connection open (what `chat.py` uses to avoid reconnecting per turn).

The retriever uses `k = SEARCH_TOP_K` (default 10). The `PROMPT_TEMPLATE` is in Portuguese and enforces: answer **only** from `{contexto}`; when information is absent, reply exactly `"Não tenho informações necessárias para responder sua pergunta."`; never use outside knowledge or opinion. **Preserve this wording and the fallback string verbatim** — the exercise is graded against it.

### `src/chat.py`

REPL loop. Calls `search_prompt()` (no arg) once to get the `answer` callable, then reads from stdin until `sair`/`exit`/`quit`/EOF. Imports `search_prompt` as a top-level symbol (`from search import search_prompt`), so it must run with `src/` on `sys.path` (either from `src/` as cwd, or via `python src/chat.py` which adds the script dir automatically).

### Invariants

- The **same embedding model** must be used at ingest and search time — vectors from different models are incomparable. Switching `EMBEDDING_PROVIDER` (or the model within a provider) requires `docker compose down -v` + re-ingestion. Dimensions also differ across providers (MiniLM-L6 = 384, text-embedding-3-small = 1536, gemini-embedding-001 = 3072), and pgvector fixes the column dimension at first insert.
- `DATABASE_URL` must use the psycopg3 driver: `postgresql+psycopg://...`, not plain `postgresql://...`. `langchain-postgres` rejects the latter.

## Docker notes

- `docker-compose.yml` defines two always-on services (`postgres`, `bootstrap_vector_ext`) and three profile-gated app services (`ingest`, `search`, `chat`) sharing config via the `x-app` YAML anchor.
- App services **override** `DATABASE_URL` (to `postgresql+psycopg://postgres:postgres@postgres:5432/rag`) and `PDF_PATH` (`/app/document.pdf`) after `env_file: .env` is applied, so a local `.env` tuned for `localhost` still works inside the compose network without edits.
- `env_file: .env` requires the file to exist — even an empty `.env` is enough if all needed keys are already in `environment:`.
- The `chat` service sets `stdin_open` + `tty` so `docker compose run --rm chat` is interactive.
- `bootstrap_vector_ext` runs `CREATE EXTENSION IF NOT EXISTS vector` after the Postgres healthcheck passes and exits; the app services wait on `service_completed_successfully`.

## Corpus

`document.pdf` at the repo root is the default PDF — point `PDF_PATH` at it. The Dockerfile copies it into the image at `/app/document.pdf`.
