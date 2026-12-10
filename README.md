# PaperTrail AI

**Read the paper. Find the proof.**

[![Python 3.12](https://img.shields.io/badge/Python-3.12-2f5b4d?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-2f5b4d?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 19](https://img.shields.io/badge/React-19-2f5b4d?style=flat-square&logo=react&logoColor=white)](https://react.dev/)
[![PostgreSQL + pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-2f5b4d?style=flat-square&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![Tests](https://img.shields.io/badge/tests-98_passing-2f5b4d?style=flat-square)](backend/tests)
[![License: MIT](https://img.shields.io/badge/license-MIT-c9a227?style=flat-square)](LICENSE)

PaperTrail AI is a private, page-aware research assistant for PDF papers. Upload a
paper and it reads every page, writes a study guide, and answers your questions in
plain language — with citations that point to the exact page the evidence came from.

It is built on retrieval-augmented generation (RAG): the model never answers from
memory alone. It receives numbered excerpts retrieved from your library, must cite
them, and any citation that does not match a real source is removed before the answer
is shown.

![PaperTrail AI research desk](docs/screenshots/desktop-ask.png)

---

## What you can do

- **Upload a PDF** and get a study guide automatically: a plain-language summary, the
  key points, and questions the paper helps you answer.
- **Ask anything about the paper** — methods, results, limitations, definitions — and
  get a grounded answer with clickable page citations.
- **Ask across a whole collection** or your entire library.
- **Start from a suggested question** on a paper, or click a generated question in the
  study guide to ask it immediately.
- **Follow citations** into the page reader, where the exact excerpt and surrounding
  text are one click away.
- **Search semantically** without generating an answer when you only want passages.
- Organise papers into collections, rename them, reprocess them, or download the
  original file.

The reading room remains available even when the language model is down: extraction,
embedding, semantic search, and page browsing are local and independent of the LLM.

![Generated study guide with key points and questions](docs/screenshots/study-guide.png)

*Study guides are generated once, cached per paper, and cite the pages they read.
Every generated question is a shortcut into a grounded answer.*

---

## Stack

| Layer | Choice |
| --- | --- |
| API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic |
| Database | PostgreSQL 16 + pgvector (HNSW cosine index) |
| PDF extraction | PyMuPDF |
| Embeddings | fastembed / sentence-transformers / deterministic hash provider |
| LLM | Any OpenAI-compatible `/chat/completions` endpoint (FreeLLMAPI by default) |
| Auth | Bearer JWT (HS256), scrypt password hashing |
| Frontend | React 19, TypeScript, Vite 7, React Router 7, plain CSS |
| Tests | pytest, httpx/TestClient, Vitest, Testing Library |
| Deployment | Docker Compose, nginx |

---

## Quick start (Windows)

Requirements: Windows 10/11, [Docker Desktop](https://www.docker.com/products/docker-desktop/),
Python 3.12+, Node.js 20+, and an OpenAI-compatible model endpoint.

1. Copy `.env.example` to `.env` and add `LLM_API_KEY`.
2. Double-click **`start.bat`**.

The launcher starts Docker Desktop if needed, starts PostgreSQL, creates the Python
virtual environment and installs dependencies on first run, applies migrations, starts
the API and Vite dev server in their own windows, and opens http://localhost:5173.
Create an account on first launch.
If FreeLLMAPI is not running on port 31415, the app still opens and tells you AI
features are unavailable. Stop the app by closing the two PaperTrail windows.

```bat
start.bat
```

## Quick start (Docker)

Requirements: Docker Desktop with Compose, and an OpenAI-compatible model endpoint.

```bash
cp .env.example .env
# Add LLM_API_KEY. LLM_MODEL=auto uses the gateway's fallback chain.
# Edit SECRET_KEY before exposing this anywhere beyond your machine.
docker compose up --build
```

Then open:

- **Web app:** http://localhost:5173
- **API docs:** http://localhost:8000/docs
- **PostgreSQL:** `localhost:5433` (user/password/database: `papertrail`)

No paper handy? Upload `samples/papertrail-rag-study.pdf` — a short fictional paper
about this system — to see the full upload → study guide → cited answer flow.

The backend container runs `alembic upgrade head` before starting, so the schema is
created automatically. Uploaded files are persisted in `./storage` on the host.

### Connecting the model

PaperTrail speaks the OpenAI chat-completions protocol, so it works with a local
gateway, Ollama's OpenAI endpoint, OpenRouter, OpenAI, or any compatible server.

For the **FreeLLMAPI desktop gateway**, start it first and confirm the model name:

```bash
curl http://127.0.0.1:31415/v1/models
```

Then set, in `.env`:

```dotenv
LLM_API_KEY=freellmapi-...
LLM_MODEL=auto
```

`auto` lets the gateway choose a healthy free route for each request. The model that
actually answered is returned in the API response and printed in the answer and study
guide footers, so results remain attributable even when the route changes. Pin a
specific model ID when you need reproducible output.

**Inside Docker, `127.0.0.1` means the container itself.** Point Compose at the host
gateway instead:

```dotenv
LLM_BASE_URL=http://host.docker.internal:31415/v1
```

The Compose file adds a `host.docker.internal` host entry, so this also works on
Linux. `.env.example` already points at `host.docker.internal` for Docker. If you
run the backend directly on your machine (local development below), change it back
to `LLM_BASE_URL=http://127.0.0.1:31415/v1`.

The free routes are shared and rate-limited. A busy route can still return `429` or
`503`, even with `auto`; PaperTrail then shows a clear error instead of inventing an
answer. Retry, or pin a model that responds on your gateway, and restart the backend
after changing `.env`.

---

## Local development

### 1. Database

```bash
docker compose up -d db
```

This publishes pgvector/PostgreSQL on host port **5433** to avoid clashing with a
local PostgreSQL on 5432.

### 2. Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example ../.env
# In .env, set LLM_BASE_URL=http://127.0.0.1:31415/v1 for a host-run backend.
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:8000`. Open http://localhost:5173 (or
http://127.0.0.1:5173 — both origins are allowed by default).

### 4. Tests

```bash
cd backend
.venv\Scripts\python -m pytest        # Windows
# .venv/bin/python -m pytest           # macOS/Linux

cd ../frontend
npm test
npm run build
```

Backend integration tests create a separate `<database>_test` database and reset its
tables; they never touch the development schema. The database user therefore needs
permission to create a database (the Compose `papertrail` user is a superuser).

---

## How the AI layer works

```text
Question
   |
   +-- embed the question with the same local model used for the papers
   +-- retrieve page-bounded passages (scoped to papers / collection / library)
   +-- send numbered excerpts to the chat model
   +-- validate every [n] citation against the real source list
   +-- return the answer, cited sources, and latency
```

### Answers

`POST /api/v1/answer` accepts a question, an optional document/collection scope,
`top_k`, and a short history of prior turns for follow-ups. The prompt requires the
model to:

1. answer only from the numbered excerpts,
2. cite with `[n]` after every claim,
3. say when the excerpts do not contain enough evidence.

After generation, `validate_citations` removes any number that does not map to a
retrieved source. If no valid citation remains, or the model refuses, the response is
marked `insufficient_evidence` and the UI warns that the answer is not fully supported.

Short follow-ups such as “what about the second one?” are rewritten into a standalone
query using the previous question before retrieval.

### Study guides

`POST /api/v1/documents/{id}/insights` reads every chunk in the paper (spread across
pages, not just the top matches), then asks for structured JSON:

```json
{"summary": "...", "key_points": ["..."], "key_questions": ["..."]}
```

Results are cached in `document_insights`, so opening the same paper again is free.
`?refresh=true` regenerates the guide. The generator retries once at a lower
temperature if the model returns a thin or invalid object. If the model returns good
key points but forgets the questions, a focused repair call fills them in. If
structured output keeps failing, the summary falls back to the raw model text.

Questions such as “summarize this paper” and “give me five important questions” are
detected in `/answer` too, so they read the whole paper instead of only the top
retrieval hits.

### Model configuration

| Variable | Purpose |
| --- | --- |
| `LLM_API_KEY` | Credential for the gateway. Never exposed to the browser. |
| `LLM_BASE_URL` | OpenAI-compatible base URL, ending in `/v1`. |
| `LLM_MODEL` | `auto` for the gateway's fallback chain, or a specific model ID. |
| `LLM_TIMEOUT_SECONDS` | Per-request timeout (default 120). |
| `LLM_MAX_OUTPUT_TOKENS` | Answer/study-guide token budget (default 1400). |
| `LLM_TEMPERATURE` | Default sampling temperature (default 0.2). |
| `LLM_REASONING_EFFORT` | `none` avoids hidden reasoning tokens; blank if unsupported. |

If a provider rejects JSON mode (`response_format`), the client retries the same
request once without it, so structured study guides still work on stricter gateways.

**Privacy:** a normal question sends the question and the retrieved passages to the
configured LLM. A study guide or whole-paper summary sends the paper's extracted text
once, up to the model context limit. The original PDF and page images are never
uploaded, and embeddings are still computed locally. The Settings page shows the active provider, model, and this
boundary.

---

## How retrieval works

```text
PDF upload
   |
   +-- validate signature / size / encryption
   +-- extract text page by page (PyMuPDF)
   +-- clean running headers, footers, whitespace
   +-- split each page into overlapping paragraph chunks
   +-- embed chunks locally -> document_chunks (pgvector)

Question
   |
   +-- embed with the same provider/model
   +-- filter: owner = you, status = ready, embedding_model = current model
   +-- rank by cosine distance (HNSW index)
   +-- drop results below the relevance floor
   +-- return passages + document/page citations
```

Chunks never span page boundaries. A long page is split into multiple chunks, each
still carrying that page number. This keeps citations precise and avoids diluting a
passage's meaning with unrelated pages.

### Relevance floors

Cosine scores are model-specific, so there is no universal cut-off:

| Provider | Default floor |
| --- | --- |
| `hash` | 0.20 |
| `fastembed` | 0.50 |
| `sentence_transformers` | 0.50 |

Override with `RETRIEVAL_MIN_SIMILARITY` if your corpus needs a different balance.
A higher floor means fewer, more conservative citations. If nothing clears it, the
UI says that no passage was relevant enough rather than presenting a weak match as
evidence.

---

## Embeddings

| Provider | Model | Notes |
| --- | --- | --- |
| `hash` | `hash-ngrams-v1` | Offline deterministic character/word n-gram hashing. No semantic understanding. Use for development and tests only. |
| `fastembed` | `BAAI/bge-small-en-v1.5` | Recommended local semantic model. 384 dimensions. Downloads weights on first use, then runs locally. |
| `sentence_transformers` | any compatible model | Optional; install `sentence-transformers` and set the model. 384 dimensions required by the current schema. |

The embedding dimension is fixed at **384** in the database migration. Changing it
requires a new migration and reprocessing every document. Chunks are also filtered
by `embedding_model`, so vectors from different models are never compared.

Embeddings are generated locally; document text is not sent to an embedding API.

---

## API overview

All routes are under `/api/v1`. Protected routes require
`Authorization: Bearer <token>`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/register` | Create an account, returns an access token |
| `POST` | `/auth/login` | Sign in |
| `GET` | `/auth/me` | Current account |
| `POST` | `/documents` | Upload and ingest a PDF (multipart) |
| `GET` | `/documents` | List/filter/paginate your documents |
| `GET` | `/documents/{id}` | Document details |
| `GET` | `/documents/{id}/pages` | Extracted page text |
| `GET` | `/documents/{id}/file` | Download the original PDF |
| `PATCH` | `/documents/{id}` | Rename a document |
| `DELETE` | `/documents/{id}` | Delete the document and its chunks/file |
| `POST` | `/documents/{id}/reprocess` | Re-extract and re-embed |
| `POST` | `/documents/{id}/insights` | Cached AI study guide; `?refresh=true` regenerates |
| `POST` | `/answer` | Grounded, cited answer with optional conversation history |
| `GET/POST` | `/collections` | List/create collections |
| `GET/PATCH/DELETE` | `/collections/{id}` | Read/rename/delete a collection |
| `POST` | `/collections/{id}/documents` | Add ready documents |
| `DELETE` | `/collections/{id}/documents/{document_id}` | Remove a document |
| `POST` | `/search` | Semantic retrieval with scope and top-k controls |
| `GET` | `/meta` | Runtime configuration, limits, and AI provider status |
| `GET` | `/health/live` | Liveness |
| `GET` | `/health/ready` | Readiness (includes pgvector check) |

Interactive OpenAPI documentation is available at `/docs` when the backend is running.

---

## Security and privacy

- Passwords are hashed with scrypt; the plaintext is never stored or logged.
- Sessions are stateless HS256 JWTs. Set a strong `SECRET_KEY` outside local demos.
- Every document, chunk, insight, and collection query is scoped to the owner, and
  cross-user identifiers return 404 instead of leaking existence.
- Uploaded files are stored under per-user/per-document paths, not by original name.
- Uploads are validated by extension, declared MIME type, magic bytes, size, page
  count, encryption status, and extractable text.
- CORS is restricted to the configured browser origin(s).
- The LLM API key is read by the backend only; it is never sent to the browser.
- When AI features are used, the question and retrieved passages (or the paper's
  extracted text for a study guide) leave your server for the configured LLM provider.
  The original PDF, page images, and API key are not sent by PaperTrail.
- This is a self-hosted demo. The operator can access the database and stored PDFs.
  There is no encryption at rest, audit log, SSO, or third-party analytics.

Do not upload confidential material to a deployment you do not control.

---

## Project structure

```text
backend/
  app/
    api/routes/      auth, documents, collections, search, answers, insights, meta, health
    core/            settings, security, errors, logging
    db/              engine/session/base
    embeddings/      provider abstraction, hash, fastembed, sentence-transformers
    ingestion/       PDF extraction, cleaning, page-aware chunking
    llm/             OpenAI-compatible client, grounding prompt, study-guide parser
    models/          SQLAlchemy models, including cached document insights
    retrieval/       scoped pgvector search
    schemas/         Pydantic request/response models
    services/        storage, validation, ingestion, documents, collections
  migrations/        Alembic (initial schema, HNSW index, insights)
  tests/             unit and integration suites
frontend/
  src/
    components/      app shell, answer view, study guide, upload panel, async states
    context/         auth/session state
    pages/           library, document reader, ask, collection, settings
    services/        typed API client
    utils/           formatting and highlighting
docs/
  screenshots/       product screenshots used in this README
  PROJECT_BRIEF.md   original product brief
samples/             fictional paper for trying the full flow
start.bat            Windows one-click local launcher
docker-compose.yml
LICENSE
```

---

## Design decisions

- **Evidence before prose.** The model can only answer from retrieved passages, and
  citations are validated after generation. A refusal is a successful outcome when
  the paper does not support the question.
- **Page-bounded chunks.** Slightly less context than merging pages, but citations
  point to exactly one page and ranking is less diluted.
- **Whole-paper reading for summaries.** Retrieval is the wrong tool for “what is
  this paper about?”; summary and question-generation intents are detected and read
  every page instead.
- **Cached study guides.** Reading the whole paper is the expensive operation. Caching
  makes the document page instant on every later visit and keeps free-tier quotas
  usable.
- **Provider-aware similarity floors.** The right cut-off for a hash embedding model
  is not the right cut-off for a sentence-transformer.
- **Synchronous ingestion.** Simple and observable for a single-user demo. Large
  collections should move to a job queue (see roadmap).
- **Local-first embeddings.** No document text leaves the server for embedding; the
  LLM is a separate, explicit, user-visible integration.
- **Ownership in the query, not after it.** Access checks are part of the SQL, so
  pagination, counts, and search cannot accidentally include other users' data.

---

## Limitations

- Scanned/image-only PDFs are rejected; OCR is not enabled.
- English-oriented cleaning, chunking, and embedding model. Other languages are not
  explicitly supported or evaluated.
- Ingestion runs inside the upload request, so a very large PDF can hold the request
  open; 25 MB / 300 pages are the current hard limits.
- AI quality and latency depend on the configured model. Free gateways can queue
  requests, rate-limit, or temporarily fail; the UI reports this instead of faking an
  answer.
- Conversations are held in browser state for the current visit; there is no
  server-side conversation history yet.
- The similarity floor is a calibration choice, not a probability. A score of 0.65
  does not mean “65% likely to answer the question.”
- The embedded model download needs network access on first run.

---

## Roadmap

1. **Streaming answers** so long generations appear as they are written.
2. **Persisted conversations** — store questions, answers, and cited passages and
   expose them across devices.
3. **Evaluation harness** — a labelled question set measuring retrieval recall,
   citation correctness, refusal precision, and study-guide quality.
4. **Background ingestion** — queue extraction/embedding, expose progress, retry
   failures.
5. **Optional OCR** for scanned PDFs, with an explicit cost/quality trade-off.
6. **Hybrid retrieval** (BM25 + embeddings) and a reranker for ambiguous queries.

---

## Troubleshooting

**Port 5433 is already in use.** Another PostgreSQL instance may be running. Change
the published port in `docker-compose.yml` and `DATABASE_URL` together.

**The model returns 503 / “AI model is busy.”** The free route is rate-limited or
the gateway is not running. Check the gateway, retry, or pin a different `LLM_MODEL`.
`auto` already tries the gateway's fallback chain; it cannot bypass a total outage.

**Study guide says it could not be generated.** Check the backend log for the
gateway's error. Providers sometimes reject `response_format`; PaperTrail retries
without it automatically. If the model name is wrong, `/v1/models` lists what the
gateway serves.

**Docker cannot reach the model.** `127.0.0.1` inside a container is the container.
Use `LLM_BASE_URL=http://host.docker.internal:31415/v1` and make sure the gateway is
listening on the host. The Compose file already adds the host entry.

**Vite watch errors on Windows (`EBUSY`).** The dev server config uses polling to
avoid atomic-save watcher races. Keep `server.watch.usePolling` enabled on Windows.

**`start.bat` exits immediately.** Run it from File Explorer rather than a restricted
shell, and check the message it leaves on screen. The common causes are Docker Desktop
not running, port 5433 already occupied by another database, or missing Python/Node.

**Search returns nothing after switching embedding providers.** Existing chunks
carry the old `embedding_model` and are intentionally excluded. Reprocess each
document from the library, or use a fresh database.

**Migration appears to succeed but tables are missing.** Verify with
`alembic current` and `\dt` in `psql`; the Compose entrypoint runs migrations
automatically. The test suite uses a separate database and never drops the
development schema.

**A PDF is rejected as scanned.** PaperTrail requires selectable text. Extract or
OCR the document before uploading.

---

Built as a focused, honest implementation of the PaperTrail AI idea: evidence first,
answers second — and every answer points back to the page it came from.

---

## License

MIT © 2026 [Birendra Nath Nandi](https://github.com/Birendra-Nath-Nandi). See
[LICENSE](LICENSE). The sample paper in `samples/` is fictional and written for this
project.
