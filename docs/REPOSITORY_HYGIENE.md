# Repository hygiene before publishing

## What stays local

The ignore rules exclude live ChromaDB indexes, SQLite databases and sidecars,
uploaded notes, extracted text, private evaluation captures, generated answer
reports, environments, caches, logs, temporary files, local editor settings,
environment files, and common credential/key files. Put new raw evaluation
outputs in `evaluation/private/` and local diagnostics in `.run/`.

Public environment templates, application code, tests, regression fixtures,
archived source snapshots, and engineering summaries remain eligible for Git.
An ignore rule cannot remove an already tracked file or sanitize an old commit.
Review public summaries and fixtures for excerpts or filenames you do not want
to publish; file-pattern and credential scans cannot decide content ownership.

## Audit completed 2026-11-26

- No private runtime paths were tracked or staged. No such paths or binary
  documents were found in the trees reachable from all local refs and reflogs.
- A heuristic text scan of the working files and 98 historical blobs found no
  obvious credential matches. This is not a guarantee that every secret or
  private fact is absent. No matched values were retained in the audit output.
- A machine-specific home-directory path was redacted from the working copy of
  `docs/V1_RELEASE.md`. It remains in older release-note versions, associated
  with commits `82cac46`, `9aebdce`, and `29a23b3`. Decide whether that personal
  metadata is acceptable before publishing history. Removing it from history
  requires a separately approved cleanup; no history was rewritten here.
- Of 21 fingerprinted local files, 20 remained byte-for-byte unchanged,
  including documents, conversation data, and vector-index binaries. ChromaDB's
  SQLite file changed after the initial fingerprint (last-write time 03:49:22,
  before the full test run at 03:51). The cause is unconfirmed; do not describe
  the complete index as verified unchanged. It was not restored or overwritten.

The sanitized local audit details are in `.run/push-audit.json` (ignored).
No files were removed from tracking because no tracked private runtime files
were found. Historical experiments and snapshots were retained.

## Final review before any future staging or push

Run these read-only checks from the repository root:

```powershell
git status --short
git diff --check
git diff --cached --name-only
git ls-files
git check-ignore --no-index .env chat_history.db chroma_db/chroma.sqlite3 evaluation/private/answers.json
.\.venv\Scripts\python.exe -m unittest discover -s tests
node --check frontend/app.js
node tests/test_frontend.cjs
node tests/test_navigation.cjs
powershell -NoProfile -ExecutionPolicy Bypass -File tests/test_startup.ps1
```

Review pending source, fixture, and documentation changes explicitly, including
untracked runtime modules needed by the application. Do not use a blanket
staging operation without reviewing the file list and content. Resolve the
historical path disclosure decision and recheck the staged file list before
authorizing a commit or push. Never force-add private output directories.

Verification passed: 115 Python tests, both frontend suites, JavaScript syntax,
startup-script checks (stubbed services), and `git diff --check`. The staging
area was empty. No live model requests were run. Investigate or repeat the
local-data fingerprint comparison with Ash stopped before claiming that all
runtime files remained unchanged.

## Final read-only follow-up

Ash's Uvicorn backend and Ollama were still running. Uvicorn had `--reload`
enabled; its spawned Python worker started at 03:49:15, shortly before the
SQLite file's 03:49:22 write. `app/rag.py` creates the persistent Chroma client
at module load. A backend reload followed by normal Chroma initialization is
therefore the strongest explanation, but process timing does not prove which
database records changed. There is no earlier database copy or write audit to
establish the exact difference. No process was stopped and no database was
restored, migrated, or rebuilt.

Inspection used Python SQLite with `mode=ro&immutable=1`, not the Chroma client;
there were no SQLite sidecars. `quick_check` returned `ok`, and the database
hash stayed unchanged across the read-only checks. All original files remain
present; 20 of the 21 original fingerprints still match. Structural integrity
does not establish that historical collection contents are identical.

The historical path reveals local operating-system account and directory names,
not an authentication secret. Mandatory history rewriting is not justified by
this finding alone. Retain history if that metadata is acceptable; otherwise
approve a separate sanitization before the first public push. The affected
versions are `82cac4687628:docs/V1_RELEASE.md:23`,
`9aebdcececb4:V1_RELEASE.md:23`, and `29a23b3b1d2f:V1_RELEASE.md:3`.

The final review found no tracked private runtime paths, staged files, obvious
credential matches, or exact source-passage overlaps of 12 consecutive words
or more in candidate public files. Shorter excerpts, paraphrases, and publication
rights cannot be certified by these checks. Keep source code, required untracked
runtime modules, tests, snapshots, and engineering summaries; raw captures remain
ignored. The previously passing test suite was not rerun for this follow-up.
