# Ash v0.1

A local study assistant for PDF and text notes. Upload documents under a course, ask questions, continue saved conversations, and open the original notes from retrieved sources.

Ash is a single-user local prototype built with FastAPI, Ollama, ChromaDB, LlamaIndex, SQLite, and a responsive HTML/CSS/JavaScript frontend. No cloud model or API key is required for normal use. Answers can be incomplete or incorrect; check important claims against the original notes.

## Run locally

Open Ollama, then open PowerShell in the project folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-Ash.ps1
```

The helper checks the models, starts the backend and frontend on localhost, and opens [Ash](http://127.0.0.1:3000). Repeated startup reuses healthy services. It does not reinstall packages, download models, or reindex notes.

To stop the helper-managed services:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Stop-Ash.ps1
```

Stopping leaves Ollama and saved data in place. Closing the startup console alone does not stop background services. After backend edits or configuration changes, stop and restart Ash. Diagnostics log timings and counts without prompt/document/chat text, but treat `.run/` as private because historical traces and upload previews may contain that data.

For separate terminals, run these from the project root (one command per terminal):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
.\.venv\Scripts\python.exe -m http.server 3000 --bind 127.0.0.1 --directory frontend
```

Keep both services bound to localhost. Refresh manually after frontend edits. Do not restart the backend during an answer or upload. VS Code Live Preview may instead serve `/frontend/index.html` on port 3000; `data-server-no-reload` protects active streams from database-triggered page reloads.

## First-time setup

Install Python 3.14 and [Ollama](https://ollama.com/download). The current automated checks ran on Windows with Python 3.14.10 and Node.js 22.23.5. A clean-machine installation has not yet been verified. Open PowerShell in your local Ash checkout before running:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull llama3.2:3b
ollama pull nomic-embed-text
```

Open the Ollama app (or run `ollama serve` in a separate terminal if no server is running), then check `ollama list`. Both names above must be installed. Run `Start-Ash.ps1` only after setup completes. On a fresh checkout, upload a small PDF/text document through Ash before asking note-based questions; no private index or notes ship with the code.

Installing packages and downloading models requires internet access. Normal questions and document previews use local services. `requirements.txt` pins direct dependencies, not the full dependency tree. Node.js is needed only for frontend checks.

## Use Ash

1. Choose **Library** in the workspace navigation, then select a PDF or `.txt` file under **Upload notes**. Expand **Course & upload**, select or add a course, and choose **Check file**. Read the extraction warnings and short text sample, then choose **Add to notes** to index it. Keep the page open until processing finishes. Checking alone does not save the file to your notes or change the search index.
2. Choose a course using **Search scope** in the header. **All courses** searches across your notes. Choose **Explore** to return to your conversation.
3. Type a question and use the send button or Enter. Backend-driven searching, preparation and generation stages appear before the streamed answer. **Stop generating** cancels the browser stream and closes its request-scoped Ollama connection. Text received so far stays visible; only completed exchanges are saved.
4. The first question creates a short deterministic title without another model call. Search conversations by title, switch chats, or choose **New conversation**. Each conversation's **⋯** menu contains Rename and confirmed Delete; manual titles survive follow-ups. The refresh control beside Conversations reloads the list.
5. Select a document name in **Library**, or expand **Show sources** and select a citation, to open the optional **Verify** inspector. PDF/text previews reuse the existing original-document endpoint; numeric PDF pages can be opened directly. Missing or nonnumeric labels are not guessed. **Open original** opens a separate tab if the embedded preview is unavailable. On tablet/mobile the inspector overlays the workspace; Close or Escape returns to it. The mobile workspace menu provides Library and Explore access.

The original filename identifies a document. Uploading another file with the same name replaces its indexed content. Documents placed directly in `data/notes/` are not automatically indexed: upload through the application when starting with an empty index. Scanned PDFs require OCR elsewhere first.

File checks accept PDF and UTF-8/UTF-16 text, reject unreadable/empty/encrypted files, and limit uploads to 20 MB, PDFs to 500 pages, and extracted text to 2 million characters. The sample is at most 1,500 characters. Page coverage and sparse-text warnings are extraction heuristics, not a guarantee of comprehension or correct answers. Original bytes and extracted text are temporarily cached under ignored `.run/upload-previews/` for confirmation; previews expire after 15 minutes and only four are retained. Expired/older previews are removed on subsequent checks; a successful confirmation consumes its preview. These files are private and should not be committed. See [upload validation](docs/UPLOAD_VALIDATION.md).

## Architecture

```text
Browser (frontend/index.html + styles.css + app.js)
  -> FastAPI (app/main.py)
     -> PDF/text ingestion -> structural chunks -> Ollama embeddings -> ChromaDB
     -> question + course + bounded history -> retrieval -> Ollama answer stream
     -> SQLite chat persistence and on-demand original-document previews
```

Retrieval makes one embedding call and one semantic search over up to 20 candidates, then selects five full passages using a lightweight heading-overlap hint. Follow-ups use a bounded user-topic anchor. Answers are generated with `llama3.2:3b`; embeddings use `nomic-embed-text`. There is no separate lexical index, learned reranker, or model training step.

The existing heading-first selector remains the default. Set `ASH_PASSAGE_SELECTOR=bounded_020` before restarting the backend to opt into the tested bounded heading bonus; use `current` or leave it unset to restore the default. See [passage-selection configuration](docs/PASSAGE_SELECTION.md) for PowerShell commands and known limits.

## Optional configuration and diagnostics

Set environment variables in the PowerShell window **before** starting the backend; they are read from the process environment, not automatically from a `.env` file. Restart the backend to inherit changes.

| Setting | Default | Optional value and scope |
| --- | --- | --- |
| `ASH_PASSAGE_SELECTOR` | `current` | `bounded_020`: fixed maximum heading adjustment of 0.20; same search/filter/distance gate and five-passage limit |
| `ASH_CONTEXT_FORMAT` | `plain` | `structured`: passage numbers and file/page boundaries; same evidence order |
| `ASH_CONTEXT_SIZE` | `full` | `compact`: conservative blank-line cleanup; preserves all nonblank text with table/code fallbacks; measured savings were small |
| `ASH_OLLAMA_THREADS` | unset; Ollama decides | Positive whole number up to detected logical CPU count, e.g. `4`; affects answer inference only; speed gain unproven |

For example, `$env:ASH_CONTEXT_FORMAT = "structured"`. Restore the named default, or remove a setting with `Remove-Item Env:ASH_CONTEXT_FORMAT -ErrorAction SilentlyContinue`. Invalid values produce configuration errors; thread values are checked at startup. The model remains `llama3.2:3b` with an 8192-token context window; embeddings remain `nomic-embed-text`.

Use [performance diagnostics](docs/PERFORMANCE_DIAGNOSTICS.md) to distinguish embedding/search, input preparation, first text, model loading, prompt evaluation and output generation. With helper-managed startup:

```powershell
Get-Content .run/backend.stderr.log -Tail 100 -Wait | Select-String 'Performance'
```

Feature guides: [structured format](docs/CONTEXT_FORMAT.md), [compact size](docs/CONTEXT_SIZE.md), [CPU threads](docs/OLLAMA_THREADS.md), [progress and cancellation](docs/CHAT_GENERATION.md). These options do not guarantee faster or more accurate answers.

If Ollama is unavailable, start it and verify both models with `ollama list`, then retry. If an upload/answer fails after processing starts, check the document list or saved chat before repeating it. If a port is busy, stop only the Ash helper-managed services; do not terminate unrelated software. See `.run/backend.stderr.log` for diagnostics.

## Evaluation

The historical October 14 baseline completed 20 development questions. Assistant review against the reference notes marked **14/20** as meeting all content criteria. Median retrieval was **0.11 seconds**; for 17 answerable cases, median first text was **35.5 seconds** and median completion was **43.2 seconds**.

These results describe that configuration and corpus, not the current application's general accuracy. They are a small, non-independent development review with uncontrolled caching and warm-up effects. Later focused retrieval checks are separate evidence; they do not establish a new overall accuracy score or speed improvement.

See [evaluation](evaluation/README.md) for the method, evidence inventory, reproduction instructions, and limits. Full local reports contain document excerpts and remain ignored by Git.

## Known limitations

- Correct retrieval does not guarantee a correct answer. The model can omit facts, mix nearby concepts, or invent explanations. The Wagner-theatre relationship case remains unresolved; SJF answers can be incomplete.
- Sources identify retrieved passages, not independently verified support for every claim. Refusals may still list unrelated retrieved pages. Reopening chats restores messages, but not historical source disclosures or timings.
- Follow-up context and heading hints are heuristics. Ambiguous references may need the topic name spelled out.
- CPU-only generation may take tens of seconds or over a minute. Streaming does not remove prompt-processing time; performance varies with prompt length and caching.
- Cancellation closes the HTTP connection, but immediate live Ollama CPU shutdown has not been confirmed. Retrieval already executing in a worker thread cannot be forcibly interrupted. A completion committed just before Stop may still appear in saved history.
- Scanned pages, diagrams, and complex PDF layouts may not yield useful text. Very long inputs are not covered by a complete token-budget guard.
- Upload replacement and index updates are not one transaction. Keep originals; a failed replacement may require retrying a valid file.
- Ash has no login and is intended for one local user. Public hosting and multi-user concurrency have not been validated.

## Project layout and data

| Path | Purpose |
| --- | --- |
| `app/`, `ingest_notes.py`, `chat_db.py` | Application backend, ingestion, and chat storage |
| `frontend/` | HTML structure, CSS styling, JavaScript behavior, and icon license |
| `tests/` | Automated checks and development question fixtures |
| `evaluation/` | Readable results and evaluation entry point |
| `benchmarks/` | Frozen reference implementations and revision metadata |
| `experiments/` | Historical development tools; not run during normal startup |
| `docs/` | Feature guides, historical decisions, release notes, and cleanup review |
| Root `evaluate_*.py`, `benchmark_*.py` | Evaluation tools; run deliberately from the project root |
| `data/notes/`, `chroma_db/`, `chat_history.db` | Private uploaded originals, search index, and saved chats |
| `.run/`, trial indexes, generated reports | Ignored local runtime and experiment output |

Stop Ash before backing up originals, the search index, and chat database together. Do not reindex as a routine startup step. Existing raw reports remain at their original paths because historical scripts reference them. See [cleanup review](docs/CLEANUP_REVIEW.md) before removing development files.

## Checks

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
node tests/test_frontend.cjs
node tests/test_navigation.cjs
node --check frontend/app.js
powershell -NoProfile -ExecutionPolicy Bypass -File .\tests\test_startup.ps1
.\.venv\Scripts\python.exe -m pip check
```

Backend flow checks use isolated data and mocked generation/indexing, including real local HTTP disconnects. Frontend checks simulate the DOM and API responses; they do not replace browser testing or measure generated-answer correctness. The startup check stubs service responses and starts/stops no processes. Git hygiene checks require a Git checkout and skip when Git is absent. A Windows test-folder access error requires rerunning in a terminal with permission to create/delete temporary directories; do not point tests at live data.

Current sign-off and the remaining manual checks are in the [v0.1 release checklist](docs/V0_1_RELEASE.md). [Earlier release notes](docs/V1_RELEASE.md) are historical and do not substitute for current verification.

## Git hygiene

Commit application code, tests, guides, selected evaluation summaries, and startup scripts. Keep `.env`, personal notes, chats, vector indexes, runtime logs, and raw answer traces out of Git. Review explicit file selections and the staged diff before committing. See [the evaluation privacy boundary](evaluation/README.md#what-to-share).
