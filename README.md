# PaperRAG

PaperRAG is a local research-paper search and question-answering app. Search OpenAlex, add papers or private PDFs, compare retrieval methods, and ask questions grounded in selected papers with page-level citations.

The project uses React, JavaScript, Vite, Tailwind CSS, FastAPI, MongoDB Atlas M0, and a separate Python ingestion worker. It implements retrieval directly without LangChain or LlamaIndex.

## Features

### Google sign-in and private data

- Sign in with any Google account. The backend verifies the Google ID token and creates a secure, HTTP-only session cookie.
- Write requests use CSRF protection.
- Papers, chats, and messages are scoped to their owner.
- The session lasts seven days by default. The duration is configurable.

### Research search and paper library

- Search research works through the OpenAlex Works API. OpenAlex matches titles, abstracts, and available full text.
- Search results include title, authors, year, reconstructed abstract, reported license, and a source record link.
- Select up to three papers for ingestion or retrieval.
- Upload a private PDF from the paper library.
- View paper status, ingestion details, and available Gemini summaries in a responsive paper library.

### PDF ingestion and embeddings

- A separate worker claims jobs from MongoDB, leases them, recovers interrupted work, and retries failed jobs up to three times after the first attempt.
- The worker downloads only HTTPS sources with public IP addresses. Redirect targets are checked too. It does not try paywalled links.
- OpenAlex papers use an accessible open-access PDF when available. If there is no accessible PDF but an abstract exists, PaperRAG indexes the abstract and labels it as abstract-only.
- PDF uploads are limited to 30 MB and 100 pages. Files are checked as PDFs, scanned documents without selectable text are rejected, and temporary files are removed after processing or terminal failure.
- PyMuPDF extracts page text. The worker splits text into 384 embedding-token chunks with a 60-token overlap.
- `BAAI/bge-small-en-v1.5` creates normalized, 384-dimensional embeddings locally on CPU. Search queries use the model's recommended search prefix.
- Atlas must be able to retrieve a paper's first chunk before the paper becomes ready.
- If Gemini cannot make a summary, indexed chunks remain available and the library shows an error. Failed OpenAlex jobs can be retried by selecting and adding the same paper again.

### Retrieval comparison

Compare four retrieval methods for the same question and one to three ready papers:

1. Keyword search with MongoDB Search `$search`.
2. Exact vector search with MongoDB `$vectorSearch`.
3. Hybrid search with `$rankFusion`.
4. Hybrid retrieval followed by the CPU cross-encoder `cross-encoder/ms-marco-MiniLM-L6-v2`.

The hybrid methods consider up to 40 candidates. The comparison shows retrieved chunks, rank, score, source paper, page, and latency. The comparison screen does not call Gemini.

### Chat, citations, and saved memory

- Chat retrieves and reranks paper passages, then sends the best five to Gemini. Responses stream into the page.
- Paper citations are limited to chunks retrieved for that turn. OpenAlex citations show title, page or abstract, and source link. Uploaded-PDF citations show only filename and page. PaperRAG does not provide a PDF viewer.
- If selected papers do not support an answer, PaperRAG says it could not find evidence. With no retrieved evidence or relevant saved exchange, it returns a fixed no-evidence response.
- Chats and messages are saved per user. Reopen, continue, or delete saved chats. Deleting a chat deletes its messages and vectors.
- Follow-up questions use the last six messages in the current chat to resolve context.
- Each completed exchange is embedded from its question and the beginning of its answer, capped at 512 tokenizer tokens. New questions search other chats for up to three exchanges above the configured similarity threshold.
- The app shows which earlier chats informed a response. When asked about an earlier discussion, the answer starts with “From an earlier chat” and includes its date. Prior messages provide context, not evidence for claims about papers.
- Questions about earlier chats can be asked without selecting a paper.

### Error handling

Paper ingestion status and failure details remain visible in the library. Search, upload, chat-stream, and comparison errors are shown in the interface. OpenAlex or Gemini may still apply their own service-side availability or rate policies.

### Interface

The frontend currently uses a dark navy workspace with responsive top navigation, paper search and library panels, saved-chat history, streaming chat with citations, and a horizontally scrollable four-column comparison view. It includes labeled controls, keyboard focus styles, loading and disabled states, and inline error messages.

## Stack and architecture

| Area | Implementation |
| --- | --- |
| Frontend | React JavaScript, Vite, Tailwind CSS |
| API | Python, FastAPI, Uvicorn |
| Database | MongoDB Atlas M0 and PyMongo |
| Ingestion | Separate Python worker using a MongoDB job queue |
| PDF text | PyMuPDF; repository license is AGPL-3.0 |
| Embeddings | Sentence Transformers, `BAAI/bge-small-en-v1.5`, CPU, 384 dimensions |
| Reranker | Sentence Transformers CrossEncoder, `cross-encoder/ms-marco-MiniLM-L6-v2`, CPU |
| LLM | Gemini through the `google-genai` Python SDK and Interactions API |
| Paper metadata | OpenAlex Works API |

MongoDB collections used by the app include users, sessions, papers, chunks, jobs, chats, and messages. Atlas Search uses exactly three search indexes: a vector and text index on chunks, and a vector index on messages with `user_id` and `chat_id` filters. Index creation is asynchronous; a newly created index may need time before it can answer searches. MongoDB's `$rankFusion` aggregation stage requires MongoDB 8.0 or later.

## Requirements

- Windows 10 or 11 with PowerShell
- Python 3.11 or newer
- Node.js 20.19+ or 22.12+
- A MongoDB Atlas M0 cluster and a database user with read/write access
- A Google OAuth web client ID
- A Gemini API key for summaries and chat answers
- Network access to OpenAlex and the Hugging Face model repository for first model download

No Docker or Redis is required.

## Setup on Windows

### 0. Get the project

Clone the repository from PowerShell, then enter its folder:

```powershell
git clone <repository-url> PaperRAG
Set-Location PaperRAG
```

Replace `<repository-url>` with the HTTPS or SSH URL shown by GitHub. If you already have a local checkout, run the remaining commands from that folder.

### 1. Create the local environment file

Run in PowerShell from the repository root:

```powershell
Copy-Item .env.example .env
notepad .env
```

Fill in the values described in the configuration table below. `.env` contains local secrets and must not be committed.

### 2. Configure MongoDB Atlas

1. Create an Atlas M0 cluster.
2. Create a database user with read and write access.
3. Add your current development IP address in Network Access.
4. Copy the cluster's connection string into `MONGODB_URI` in `.env`, replacing its username, password, and host placeholders.
5. Use a URL-encoded password if it contains characters that have special meaning in a connection string.

### 3. Configure Google sign-in

1. Create an OAuth client ID for a web application in Google Cloud.
2. Add `http://localhost:5173` as an authorized JavaScript origin.
3. Set both `GOOGLE_CLIENT_ID` and `VITE_GOOGLE_CLIENT_ID` to that client ID.
4. Leave `GOOGLE_ALLOWED_DOMAIN` empty to allow any Google account.

### 4. Configure Gemini and OpenAlex

- Set `GEMINI_API_KEY` to an API key from Google AI Studio. Some free-tier projects require project verification; check Google's current [verification guide](https://ai.google.dev/gemini-api/docs/verification). Gemini access is required for chat answers and summaries. If Gemini summary generation fails, ingestion still keeps the searchable chunks.
- `OPENALEX_API_KEY` is optional. Keep it in the backend `.env`; it is never sent to the browser.
- Google documents that free-tier content may be used to improve its products. Review Google's [pricing and data terms](https://ai.google.dev/gemini-api/docs/pricing) before sending sensitive paper text or conversations.

### 5. Install dependencies

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
npm --prefix frontend install
```

### 6. Start the app

Open three PowerShell terminals from the repository root.

**Terminal 1 — FastAPI:**

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Vite:**

```powershell
npm --prefix frontend run dev -- --host 127.0.0.1
```

**Terminal 3 — PDF ingestion worker:**

```powershell
.\.venv\Scripts\Activate.ps1
python -m backend.app.worker
```

Open [http://localhost:5173](http://localhost:5173). The API health endpoint is [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health). Keep the worker running while adding or uploading papers.

## Configuration reference

All values are read from `.env`. The committed `.env.example` contains placeholders only.

| Variable | Purpose | Default or example |
| --- | --- | --- |
| `MONGODB_URI` | Atlas connection string | Required; secret |
| `MONGODB_DATABASE` | Database name | `paperrag` |
| `GOOGLE_CLIENT_ID` | Backend ID-token verification client ID | Required |
| `VITE_GOOGLE_CLIENT_ID` | Frontend Google sign-in client ID | Same as `GOOGLE_CLIENT_ID` |
| `GOOGLE_ALLOWED_DOMAIN` | Optional Google Workspace restriction | Empty allows any Google account |
| `FRONTEND_ORIGIN` | Allowed browser origin for API requests | `http://localhost:5173` |
| `SESSION_TTL_HOURS` | Session duration | `168` |
| `VITE_API_BASE_URL` | Frontend API base path | `/api` |
| `OPENALEX_WORKS_URL` | OpenAlex Works endpoint | `https://api.openalex.org/works` |
| `OPENALEX_API_KEY` | Optional OpenAlex key | Empty |
| `GEMINI_API_KEY` | Server-side Gemini key | Used for chat answers and summaries |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `UPLOAD_DIR` | Temporary uploaded-PDF directory | `var/uploads` |
| `MEMORY_SIMILARITY_THRESHOLD` | Minimum cosine score for cross-chat memory | `0.70` |

## API routes

All routes except `/health` and the CSRF-token endpoint require a signed-in session where appropriate.

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Check API and Atlas connectivity |
| `GET` | `/auth/csrf` | Issue a CSRF token |
| `POST` | `/auth/google` | Verify a Google credential and sign in |
| `GET` | `/auth/me` | Get the current account |
| `POST` | `/auth/logout` | End the session |
| `GET` | `/papers/search` | Search OpenAlex works |
| `GET` | `/papers/mine` | List the current user's papers |
| `POST` | `/papers/ingest` | Add one to three OpenAlex papers |
| `POST` | `/papers/upload` | Upload a PDF for private ingestion |
| `POST` | `/papers/compare` | Compare four retrieval methods |
| `GET` | `/chat` | List saved chats |
| `GET` | `/chat/{chat_id}` | Reopen an owned chat |
| `DELETE` | `/chat/{chat_id}` | Delete an owned chat and its messages |
| `POST` | `/chat/stream` | Stream a cited answer and memory metadata |

## Project layout

```text
backend/
  app/                 FastAPI routes, retrieval, worker, and configuration
  requirements.txt     Python dependencies
frontend/
  src/App.jsx          React screens and interactions
  src/style.css        Monochrome responsive styles
  vite.config.js       Vite development proxy
.env.example           Safe configuration template
AGENTS.md              Repository contribution instructions
PLAN.md                Staged implementation plan
LICENSE                AGPL-3.0
```

## Build and evaluation status

Create a production frontend build with:

```powershell
npm --prefix frontend run build
```

The 30-question retrieval accuracy benchmark and verified Hit@5, MRR, and latency results are not included yet. No backend automated test suite is currently included in this repository.

## Official documentation

- [Google Identity Services: verify an ID token](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)
- [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/)
- [FastAPI CORS](https://fastapi.tiangolo.com/tutorial/cors/)
- [OpenAlex API](https://help.openalex.org/api/)
- [PyMongo connection guide](https://www.mongodb.com/docs/languages/python/pymongo-driver/current/connect/)
- [MongoDB Vector Search](https://www.mongodb.com/docs/vector-search/)
- [MongoDB `$rankFusion`](https://www.mongodb.com/docs/manual/reference/operator/aggregation/rankfusion/)
- [MongoDB Atlas free-cluster limits](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/)
- [Sentence Transformers](https://www.sbert.net/docs/)
- [PyMuPDF page text extraction](https://pymupdf.readthedocs.io/en/latest/classes/page.html)
- [Gemini Interactions API streaming](https://ai.google.dev/gemini-api/docs/streaming)
- [Gemini project verification](https://ai.google.dev/gemini-api/docs/verification)
- [Gemini pricing and data terms](https://ai.google.dev/gemini-api/docs/pricing)

## License

PaperRAG is licensed under the GNU Affero General Public License v3.0. See [LICENSE](LICENSE).
