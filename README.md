# FinBase AI — Financial Policy Support Assistant

**AIML Engineering Assignment | Python · FastAPI · Hybrid RAG · Ollama / OpenAI-compatible LLMs**

A complete, evidence-first Retrieval-Augmented Generation (RAG) assignment based on the six supplied FinBase financial PDFs (152 pages). The web application provides a conversational assistant, document manager, page-linked sources, transparent retrieval inspector, evaluation dashboard, and architecture view.

**Important:** Results describe the supplied assignment policies and are not verified current banking rules or personalized financial advice. The local default is an extractive answer engine, not an LLM. To demonstrate the required **retrieval → context → LLM → grounded answer** pipeline, connect an OpenAI-compatible chat model using the server environment configuration below. No real provider key is included.

## Version 1.5 — Banking learning library, loan center and rate examples

This version expands the earlier assistant with a **separate, built-in banking education library of 100 topics**, including internet banking, account types, digital payments, loans, cards, deposits, customer safety, RBI terminology and investment basics. It does not need an API key or internet access to retrieve and display its local learning notes. The original notes link to official further reading from RBI, NPCI, SEBI, DICGC, Swift and government consumer-support sources. They are not direct quotations of those authorities or FinBase policies.

### New in v1.5

- Loan center with nine product categories: personal, home, education, vehicle, gold, deposit-backed, business/MSME, property-backed, and agricultural loans.
- Detailed general guides covering eligibility, typical documents, application workflow, comparison and repayment. Deterministic routing handles natural questions and common misspellings such as “how to take lone” and “car lone intrest precentage” without a model key.
- Six **dated SBI published loan-rate examples** plus savings-account and retail fixed-deposit examples. The example bank was chosen as an Indian reference, not as a partnership or FinBase product. Dates, source links and limitations are shown; rates are not fetched live. Business, property and farm lending have scheme-specific quotations rather than invented rates.
- Interactive EMI illustration based on amount, annual fixed rate and months, with zero-interest support, input validation, total interest and total paid. It excludes fees, floating-rate changes, moratoria and balloon/bullet repayment.
- Explicit FinBase personal-loan overviews retrieve actual assignment PDF clauses; the separate learning guide does not alter policy-only evaluation.
- Better customer-service walkthroughs for account opening/closure, deposits, cards and money transfer.

**Try these questions in Auto mode:**
- How to take lone?
- What are the interest rates of different types of loans?
- How can I apply for an education loan without property?
- How do I apply for a home loan? What documents are required?
- What is the FinBase personal loan interest rate?
- What is the SBI FD interest rate?
- Bank full details.

The rate reference records are in `data/banking_education.json` with their respective source dates and URLs. The application deliberately labels them as dated snapshots, and a bank's current offer must be verified on its official website.

### Three answer modes

| Mode | Behavior |
|---|---|
| Auto (default) | Routes general questions to the learning guide; uses document-grounded RAG for FinBase policy questions; labels any general fallback separately when specific evidence is missing. |
| Policy only | Searches the supplied/ uploaded policy corpus only. Select this for the original AIML assignment demonstration. |
| Banking guide | Explains banking concepts from the independent learning library, with linked official further reading. |

Selecting policy documents forces policy-only mode. The assignment's 35-case benchmark remains document-only, so the extra education content does not inflate policy evaluation. The assistant does not access bank accounts, make transactions, promise loan approvals or generate unverified live rates. There is no claim of complete or always-current banking knowledge; new guide articles can be added in `data/banking_education.json`.

Open the **Banking guide** navigation tab to browse and search all learning topics. Ask “What is net banking?”, “What is KYC?”, “Difference between NEFT, RTGS and IMPS”, or “What is a recurring deposit?”. Definitions use the local learning notes; more complex matched questions can be synthesized using a configured LLM and citation validation. The engine label indicates which path actually ran.

### Model connection improvements

For Groq GPT-OSS models, the adapter uses supported strict JSON-schema output, low reasoning effort and a larger completion budget; if schema mode is rejected, it retries once with JSON-object mode. It identifies common provider HTTP errors and citation/numeric validation issues without disclosing credentials. The API request format and errors are mock-tested, not verified with a live provider key. Use **Settings → Test model connection** and ask a specific FinBase policy question to verify real LLM generation. The learning guide operates even if the model is not configured or unavailable.

### Existing account functionality (v1.3)

**Already deployed?** Keep your existing GitHub repository and Render service. Extract this ZIP, then copy the contents of its `finbase-ai` directory into the existing local project directory (replace matching files). Preserve the existing `.git`, `.env`, `.venv` and `storage/` folders. Run `git add .`, `git commit -m "Expand banking knowledge and add loan center"`, and `git push origin main`. Render should redeploy automatically if auto-deploy is enabled; otherwise select **Manual Deploy → Deploy latest commit**. The same URL remains in use.

- New sign-up, sign-in, sign-out and account-specific local browser conversation history. Registration uses an email-formatted username and a unique password of at least 10 characters; this demo does not send verification or reset emails.
- Authenticated APIs require a valid server-side session cookie. Passwords are salted and hashed with scrypt; sessions are random, hashed at rest, expire in seven days and are revoked on logout. SameSite/HttpOnly cookies, HTTPS secure cookies on Render, cross-origin mutation rejection and basic process-local rate limits are implemented.
- User records default to `storage/accounts.sqlite3`. Render's free instance filesystem is ephemeral: accounts and sessions can disappear after restarts or deploys. For durable accounts, mount a persistent disk (on a compatible hosting plan) and configure `AUTH_DB_PATH=/path/to/disk/accounts.sqlite3`. This is demo-grade authentication; no email verification, password recovery, multi-instance coordination, or cloud account database is included.
- In Policy only mode, short queries such as “What is KYC?”, “What is UPI?”, “What is FD?” and “What is SIP?” route to actual policy sections, even without a literal dictionary definition. Auto mode uses learning notes for general definitions. Unrelated or unsupported questions still abstain. This does not turn FinBase into a general-purpose chatbot.
- First open `/signup`, create a demo account, then check **Settings → Test model connection**. For any hosted LLM use a valid provider key, base URL and model in Render's **Environment** panel; never commit them.

## Features

- Retrieval-Augmented Generation grounded in the six supplied financial policy PDFs.
- Independent, searchable banking education library with 100 topics and official reading references; separate from policy retrieval.
- Loan center with detailed guides, dated official SBI reference rates, and an interactive EMI estimator.
- Cited answers with source document, section, page number, and exact evidence.
- Follow-up questions, conversation history, document filters, and top-k controls.
- Hybrid retrieval (cosine similarity + BM25 + FAQ reranking), a relevance gate, and explicit abstention for unsupported questions.
- Real LLM integration via a local Ollama model or an authorized OpenAI-compatible hosted provider.
- Account creation, sign-in, sign-out and account-scoped browser conversation history.
- Responsive dashboard, light/dark themes, knowledge-base management, and interactive retrieval/evidence inspector.
- Automated benchmark, JSON export, Swagger API documentation, integration tests, Dockerfile, and Render deployment blueprint.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| Backend | Python 3.12, FastAPI, Uvicorn |
| Document extraction | pypdf, python-docx |
| Embeddings | TF-IDF word/character vectors; optional SentenceTransformers |
| Vector index and storage | In-memory sparse vector index + SQLite |
| Retrieval | Cosine similarity, BM25, coverage and FAQ reranking |
| LLM | Local Llama 3.2 3B via Ollama or OpenAI-compatible hosted API |
| Validation and evaluation | Exact quotation and citation checks, numeric grounding, curated benchmark |
| Deployment | Render, Docker |

## Installation and setup

### Prerequisites

- Python 3.12 (recommended for the supplied Windows starter).
- Git Bash or PowerShell.
- [Ollama for Windows](https://ollama.com/download/windows) for local LLM generation.
- Enough available disk/RAM for the local model; its download is approximately 2 GB, and inference speed depends on hardware.

No npm installation or frontend build is needed. A paid API key is not required for local Ollama inference.

### Option A — Quick start on Windows

1. Extract the project ZIP into a new folder and open the inner `finbase-ai` folder.
2. Install Python 3.12 and Ollama if they are not already installed.
3. Start the Ollama application, then run `ollama list` to check the local server.
4. Double-click `start_ollama.bat`. This checks/downloads Llama 3.2 3B, creates the Python environment if necessary, installs required dependencies, and starts the app.
5. Open [http://localhost:8001](http://localhost:8001).
6. Create an account and sign in. In the dashboard, open **Settings → Test model connection**.

Keep the server window and Ollama running. The first generation may be slow while the model loads. The Windows starter uses port 8001 to avoid Splunk or other services on port 8000.

### Option B — Manual fresh installation (Windows Git Bash)

Open Git Bash inside the extracted `finbase-ai` folder containing `requirements.txt` and `app/`.

**1. Check your installations**

```bash
py -3.12 --version
ollama --version
ollama list
```

**2. Create and activate a virtual environment**

```bash
py -3.12 -m venv .venv
source .venv/Scripts/activate
```

**3. Install dependencies**

```bash
python -m pip install -r requirements.txt
```

**4. Download the local LLM**

```bash
ollama pull llama3.2:3b
```

**5. Configure the model**

```bash
cp .env.example .env
notepad .env
```

Set these values and save the file:

```dotenv
LLM_API_KEY=ollama
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=llama3.2:3b
LLM_TIMEOUT_SECONDS=120
ALLOW_UPLOADS=true
```

The value `ollama` is a local placeholder, not a paid provider API key. Keep Ollama running.

**6. Start FinBase AI**

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Open the following URLs:

| Page | Address |
|---|---|
| Dashboard | [http://localhost:8001](http://localhost:8001) |
| API documentation | [http://localhost:8001/docs](http://localhost:8001/docs) |
| Health endpoint | [http://localhost:8001/api/health](http://localhost:8001/api/health) |

First startup automatically seeds and indexes the six PDFs. Keep Git Bash open while using the application.

### Run again later

Open Git Bash inside the same project folder, start Ollama, and run:

```bash
source .venv/Scripts/activate
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

You only need to reinstall dependencies or redownload the model if your environment or local model files are removed. You can also use `start_ollama.bat` again.

### macOS/Linux

Install Python 3.12 and Ollama for your OS, ensure Ollama is running, and download the same model.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
ollama pull llama3.2:3b
cp .env.example .env
```

Edit `.env` using the local Ollama values above, then run the same Uvicorn command.

### Optional hosted model

Instead of Ollama, use an authorized OpenAI-compatible provider. Set `.env` to your provider's actual endpoint, key and available model (for example):

```dotenv
LLM_API_KEY=your-own-provider-api-key
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
ALLOW_UPLOADS=true
```

Restart the server and test the connection. Hosted API usage may incur charges. Never share or commit your real API key.

### Environment variables

| Variable | Purpose |
|---|---|
| `LLM_API_KEY` | Hosted provider secret or local Ollama placeholder |
| `LLM_BASE_URL` | OpenAI-compatible API base URL (including /v1) |
| `LLM_MODEL` | Chat model name available at the endpoint |
| `LLM_TIMEOUT_SECONDS` | Request timeout; local setup uses 120 seconds |
| `ALLOW_UPLOADS` | Enable document uploads/removal locally; disable for public demo |
| `DATA_DIR` | Optional storage directory; defaults to project storage/ |
| `EMBEDDING_MODEL` | Optional SentenceTransformer model ID |

### Verify actual LLM generation

Open **Settings → Test model connection**, then ask a financial question. A successful generated response displays a per-message **LLM · llama3.2:3b** label (or your configured provider model). If the provider is offline or its output fails citation validation, the app explicitly labels the extractive fallback. A configured model label alone does not prove generation succeeded.

Run the **Evaluation** page with the configured LLM option and inspect the actual engine breakdown. The local extractive benchmark is not a live LLM benchmark. The adapter and validation are tested with mocked model responses; actual local or hosted inference must be verified on your system.

Optional dense semantic embeddings: install `pip install -r requirements-semantic.txt`, set `EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2` in `.env` and restart. This downloads model weights if not cached. Default embeddings are TF-IDF sparse vectors (word unigram/bigram and character 3–5 grams). The lexical baseline works fully offline after installing dependencies.

## Architecture

```text
6 PDFs / additional uploaded files
            │
    PDF / text extraction
    clean glyphs, remove TOC + FAQ boilerplate
            │
  section boundaries / ≤250-word chunks
  ≤40-word overlap; deduped FAQ question-answer pairs
            │
  SQLite metadata + chunks + original file store
            │
  TF-IDF word + character vector index
  optional normalized SentenceTransformer dense vectors
            │
User query → follow-up contextualization → hybrid retriever
   (cosine similarity + BM25 + weighted term coverage + FAQ reranking)
            │
  top-k context + source/page IDs → relevance gate
            │
  configured chat model / extractive fallback
            │
  JSON schema, valid citation IDs, exact evidence quotes,
  numeric support, abstain if insufficient evidence
            │
  answer + citations + original PDF page + inspector
```

### Why these choices?

- **Preprocessing:** pypdf preserves page provenance. Headings and paragraph boundaries remain; the repeated table of contents and FAQ operational boilerplate are removed. The supplied PDF's square currency glyph is normalized to ₹. FAQ questions and answers are kept together across page boundaries; duplicate FAQ text is collapsed.
- **Chunking:** section/subsection boundaries retain policy intent. Longer text splits at approximately 250 words with up to 40-word overlap. FAQ chunks preserve full direct answers without repetitive metadata; real references are retained.
- **Embeddings and vector store:** scikit-learn TF-IDF produces L2-normalized sparse vectors for efficient cosine similarity. Character grams support spelling variations. Optional SentenceTransformers adds dense semantics. SQLite persists original metadata and chunk records, and an in-memory sparse vector index is rebuilt after updates or restart. For millions of chunks migrate to a dedicated approximate nearest-neighbor store.
- **Retrieval:** keyword BM25 captures precise fees, abbreviations and thresholds; cosine handles overlap. IDF-weighted coverage, FAQ-question similarity and numeric mismatches rerank hits. The three strategies can be benchmarked separately. Relevance is a ranking score, *not* calibrated confidence.
- **Generation:** context-only prompt treats user and documents as untrusted data; structured evidence requests require valid citations and exact quotes; numeric validation rejects invented numbers. Local extractive mode avoids unsupported wording. These heuristics are not a proof of semantic entailment.
- **Memory:** browser conversation history, bounded history sent to the backend, contextual rewriting for short/pronominal follow-ups; no global cross-user memory. History is stored locally in the browser.
- **Privacy/security:** no API key in frontend; bounded file size, input validation, allow-listed extensions, same-origin APIs and document ID safe lookup. For shared/public deployment, set `ALLOW_UPLOADS=false` (the supplied Render config does so), use durable account storage, admin-only document permissions, stronger distributed rate limits, moderation, and access controls before exposing sensitive documents. User data is sent to the configured external model only if enabled.

### Dataset provenance

| Source | Domain | Pages |
|---|---|---:|
| sample_1.pdf | Fixed deposits and wealth | 25 |
| sample_2.pdf | Payments, UPI, refunds | 25 |
| sample_3.pdf | Credit cards | 26 |
| sample_4.pdf | Savings accounts | 25 |
| sample_5.pdf | Personal loans | 26 |
| sample_6.pdf | KYC, compliance, security | 25 |

Some FAQ internal section labels in the supplied documents differ from actual section headings. The assistant preserves the FAQ's stated label and cites the original FAQ page rather than fabricating a corrected section. PDF text extraction may flatten multi-column tables; the original page remains accessible. Password-protected or scanned PDFs need to be converted/OCR'd first.

## Evaluation

Run the benchmark in the signed-in UI's **Evaluation** tab. API clients must authenticate via `/api/auth/signin` and retain the returned session cookie before calling protected endpoints.

The evaluation set (`data/evaluation.json`) contains FAQ-derived, paraphrased, policy-only and out-of-scope questions. The generated report (`docs/evaluation-results.json`) is the measured result from the local extractive engine.

### Recorded local benchmark

| Metric | Result |
|---|---:|
| Total cases | 35 |
| Retrieval hit@5 | 100% |
| MRR@5 | 100% |
| Answer correctness | 100% |
| Citation accuracy | 100% |
| Exact quote groundedness | 100% |
| Abstention accuracy | 100% |
| Average measured answer latency | 7.1 ms |
| Automated backend tests | 19 passed |

These results are only for this small test set, using the **local extractive engine**. Latency varies by computer. Actual LLM evaluation and broader independent evaluation remain required; the percentages do not imply perfect production accuracy.

### Metric definitions

- Hit@5: relevant source and evidence appears within the first five candidates.
- MRR@5: reciprocal rank of first matching reference, averaged across answerable questions.
- Answer correctness: expected substrings present; abstention on unanswerable cases.
- Citation accuracy: correct source and expected evidence; no citations when abstaining.
- Quote groundedness: cited quote appears exactly (whitespace normalized) in actual chunk.
- Abstention accuracy: percentage of deliberately unanswerable cases refused.

This small, in-domain benchmark is not an independent production-grade semantic evaluation. High scores can be inflated by direct FAQ overlap; evaluate with more paraphrases, cross-document questions, human raters, unsupported entities and prompt-injection attacks. Local extraction results should not be presented as actual LLM evaluation. For LLM evaluations, inspect the actual engine breakdown to verify which outputs were generated versus fallback or abstained. Select "Use configured LLM" to evaluate a real configured provider.

## Example questions

Use questions related to the provided FinBase policy documents:

- What is the foreclosure charge if I close my personal loan in 18 months?
- What about after 26 months? (Follow-up question)
- My UPI transaction failed but money was deducted. When will I receive a refund?
- What is the minimum savings account balance?
- What are the accepted documents for video KYC?
- What is computer science? (Out of scope; the assistant should abstain rather than invent an answer.)

These examples describe the assignment documents, not verified live financial advice.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Index and engine configuration status (public) |
| POST | /api/auth/signup | Create a demo account and session |
| POST | /api/auth/signin | Sign in and issue a session cookie |
| GET | /api/auth/me | Current signed-in user |
| POST | /api/auth/logout | Revoke the session and sign out |
| POST | /api/llm/check | Test configured model connection (one small request, no policy data) |
| GET | /api/documents | Source metadata |
| POST | /api/documents | Multipart file upload |
| GET | /api/documents/{id}/file | Original document |
| DELETE | /api/documents/{id} | Remove and reindex |
| POST | /api/chat | Retrieve and answer (`scope`: `auto`, `policy`, `education`) |
| GET | /api/loans | Nine loan categories and dated rate reference cards |
| GET | /api/education | Searchable catalog of general banking topics |
| GET | /api/education/{article_id} | Learning explanation and official reference |
| POST | /api/evaluate | Run automated benchmark |
| GET | /api/evaluation/cases | Evaluation set |
| GET | /docs | Interactive Swagger UI |

Example request:
```json
{
  "question": "What is the foreclosure charge if I close my personal loan in 18 months?",
  "history": [],
  "k": 5,
  "doc_ids": [],
  "strategy": "hybrid"
}
```
Response includes `answer`, `sources`, `retrieved`, `abstained`, `mode`, `query`, relevance and latency. `sources[].url` opens the source page. Use Swagger for complete schema.

## Run tests

```bash
python -m unittest discover -s tests -v
```

## Deploy and submit

The repository has a `render.yaml` blueprint and a Dockerfile. **Actual GitHub upload and public deployment require your account and explicit permission to publish the supplied PDFs.** Check the assignment's dataset redistribution permission before using a public repository; otherwise use a private repository and permitted share settings.

### Push with Git Bash

```bash
git init
git add .
git commit -m "Build FinBase AI RAG assistant"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/finbase-ai.git
git push -u origin main
```

Create the empty repository in GitHub first. Do not commit API keys or `storage/`; `.gitignore` covers them. The supplied PDFs intentionally ship in `data/` so the app can seed the index; confirm distribution authorization.

### Deploy to Render

1. In Render, create a Web Service or choose New → Blueprint, connect the GitHub repository.
2. Select Python, build command `pip install -r requirements.txt`.
3. Start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; health check `/api/health`.
4. Configure `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` with your provider's available model. For Groq: `LLM_BASE_URL=https://api.groq.com/openai/v1`, `LLM_MODEL=openai/gpt-oss-120b` (or a currently available compatible model), `LLM_TIMEOUT_SECONDS=60`. Set `ALLOW_UPLOADS=false` and `COOKIE_SECURE=true` for public demo. Save and deploy.
5. Open the Render-provided URL, create a demo account and sign in, test the model connection, ask a question, verify PDF links and `/docs`. Submit the actual working URL and GitHub URL. Render ephemeral storage means uploaded files and local user accounts may be lost on restart/redeploy unless a persistent disk is configured. The seed PDFs reindex on restart.

Docker local (use a hosted provider in .env or a model endpoint reachable from inside the container; 127.0.0.1 inside the container is not the host):
```bash
docker build -t finbase-ai .
docker run --rm -p 8001:8000 --env-file .env -v finbase-data:/app/storage finbase-ai
```

## Project structure

```text
app/                 FastAPI, ingestion, vector retrieval, generation, evaluation
static/              UI (HTML, CSS, JS)
data/                supplied PDFs, benchmark questions, and separate banking education notes
docs/                evaluation report, assignment mapping, tests, video outline
tests/               integration and LLM validation tests
.env.example         environment variable template
Dockerfile           container deployment
render.yaml          Render configuration
requirements*.txt    Python dependencies
start_ollama.bat     Windows local LLM launcher
start.bat            Windows configured-provider / extractive launcher
start.sh             macOS / Linux launcher
```

## Troubleshooting

| Problem | Solution |
|---|---|
| `requirements.txt` not found | Open Git Bash inside the inner project folder; verify using `ls`. |
| `No module named uvicorn` | Activate `.venv` and run `python -m pip install -r requirements.txt`. |
| `No suitable Python runtime found` | Install Python 3.12, restart the terminal, and verify `py -3.12 --version`. |
| Browser opens Splunk | Use port 8001, not port 8000. |
| `ERR_CONNECTION_REFUSED` | Start Uvicorn and keep its terminal open. |
| Ollama command not found | Install Ollama, then reopen Git Bash. |
| Model connection failed | Start Ollama, run `ollama list`, verify `llama3.2:3b` is installed, check the .env values and restart Uvicorn. |
| Local extractive fallback | Check model connection, actual response mode, and retrieval/citation validation. This is a safety fallback, not an LLM result. |
| Unrelated question returns "Not found" | Expected behavior; the app deliberately answers only from the supplied knowledge base. |

## Submission checklist

- [ ] Run the local or authorized hosted LLM and verify actual generation.
- [ ] Run the LLM evaluation and save its results.
- [ ] Confirm the UI, API, and source links work in your browser.
- [ ] Push the complete repository to GitHub, subject to dataset publication permission.
- [ ] Configure and verify an accessible deployment with a hosted model; local Ollama alone cannot serve a remote Render instance.
- [ ] Record the explanation video (maximum 5 minutes) using [docs/video-script.md](docs/video-script.md).
- [ ] Submit actual repository and deployed application URLs.

For requirement mapping, see [docs/assignment-requirements.md](docs/assignment-requirements.md). The current verification scope and limitations are documented in [docs/verification-notes.md](docs/verification-notes.md).

## Next steps

Live LLM deployment and human evaluation, OCR/table-aware layout analysis, conflict detection, genuine semantic retrieval comparison, email verification and recovery, admin roles, distributed rate limiting, durable account and vector storage, prompt-injection adversarial evaluation, observability and data governance.
