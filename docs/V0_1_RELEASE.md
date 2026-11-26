# Ash v0.1 release checklist

This is the current local release-readiness checklist. `V1_RELEASE.md` records older acceptance
runs; its live-answer results and test counts are historical. No commit, tag, push or deployment
is authorized by this document.

## Verified in this checkout

- Verification date: November 26, 2026. **115 Python tests passed**, both frontend suites passed,
  JavaScript syntax passed, PowerShell startup checks passed, and `pip check` found no conflicts.
- [x] Existing Python suite, including uploads/extraction, course filters, passage regressions,
  streaming completion/error paths, cancellation, chat persistence/rename/delete, and document previews.
- [x] Temporary upload-to-answer integration: preview a text file, confirm upload, list its course
  and metadata, create a chat, stream an answer and sources, reload saved messages, preview the
  original, delete that temporary document, and retain its chat. Indexing and generation are mocked.
- [x] Real local HTTP disconnect tests before first text and after partial text. Simulated Ollama
  response/client closure is verified. Live Ollama CPU termination is not established.
- [x] Frontend flow and mobile-navigation checks, including cached chat search, title preservation,
  source labels, deletion feedback, course scope, cancellation and duplicate-submission guards.
- [x] Startup health checks recognize the current Ash frontend, reuse healthy services and reject
  unrelated services. This is a stubbed PowerShell regression test, not an actual service restart.
- [x] `pip check` passes; installed direct dependencies match `requirements.txt`.
- [x] Git hygiene checks: private example paths are ignored, public fixtures remain visible, and
  no private runtime folders, uploaded notes, SQLite databases or environment settings are tracked.

Run the exact commands in [README](../README.md#checks). Current environment: Windows, Python
3.14.10, Node.js 22.23.5. Direct dependency versions are pinned, but transitive packages are not
fully locked and clean-machine installation remains unverified.

## Confirmed issues fixed for this pass

1. Startup still expected the pre-Ash frontend title. It could reject the real frontend as an
   unrelated service. Health recognition now matches the current title and is also applied after launch.
2. Browser error handling discarded the backend's error message. Connection/timeout recovery
   instructions now reach the user without logging or displaying provider exception contents.
3. Alternate context/CPU report filenames were outside the old narrow ignore patterns. Those
   generated report families and local SQLite copies/sidecars are now ignored, with regression checks.

## Pre-demo operator checklist

- [ ] Stop/restart Ash through the documented helpers; verify `ollama list` contains both required
  models and the expected frontend opens. Do this after code changes, with no active upload/answer.
- [ ] Check desktop and mobile layout, including Stop, source disclosure, document actions and
  title search. Browser automation was unavailable during this pass, so visual verification is pending.
- [ ] With a small **permitted demo document**, confirm one live note-backed answer and one Stop
  action. This pass deliberately used no live model questions; existing notes/chats were not modified.
- [ ] Back up originals, ChromaDB and SQLite together while Ash is stopped. Do not rebuild the index.
- [ ] For a portfolio demonstration, use your own synthetic/nonprivate material. Review citations
  and answer content manually; correct retrieval does not guarantee complete or grounded answers.

## Before publishing a reproducible release

- [ ] Verify first-time setup on a clean Windows environment. Do not claim a clean-install guarantee
  from the current working virtual environment alone.
- [ ] Review explicit source/test/documentation selections and the staged diff for sensitive text.
  Ignore rules do not scan document contents or remove private material from Git history.
- [ ] Include the new runtime modules and tests currently untracked in this working tree when a
  commit is approved. There are no staged files; the release is not committed or tagged.
- [ ] Obtain approval before committing, pushing, tagging or deploying.

## Decision and limitations

The automated local integration gates can support a controlled local demonstration. Formal v0.1
release sign-off still needs the manual pre-demo and clean-install checks above; public/multi-user
hosting is outside scope. There is no new accuracy or speed claim. CPU prompt processing can take
60–120 seconds or more, answers can omit or invent facts, and historical source citations are not
restored from saved messages. Upload/file/index changes are not a single transaction; failure can
require inspecting the document list and retrying a valid upload. No live index, conversation or
uploaded original was changed by release verification.
