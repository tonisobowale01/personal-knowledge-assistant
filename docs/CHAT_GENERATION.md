# Progress and stopping an answer

Restart the backend and refresh the frontend to load these changes. No new settings are needed.

The streaming endpoint reports actual transitions: searching uploaded notes, relevant information
prepared, then generating an answer. As text arrives, the existing writing indicator remains.
There are no percentages or estimated finish times. The middle stage confirms that preparation
finished; it is often brief because preparation itself is fast.

Stop generating appears while a request is active. It aborts the browser fetch and cancels the
stream reader, including while waiting for the first text. Repeated Stop clicks are harmless,
and Stop is disabled as soon as a completion event arrives. Duplicate submissions remain blocked
until cleanup finishes. Previously received text remains in the current view.

Only complete exchanges are saved, preserving the existing chat-history policy. Partial cancelled
answers are not added as factual conversation history and do not survive reopening the chat.
If completion was already committed on the server just before Stop, the complete answer may
still appear in saved history. Stop does not undo an already saved answer. Source citations
continue to accompany complete answers; partial answers do not invent missing source events.

The streaming route now uses an async Ollama connection owned by each request. A disconnect
watcher cancels pending generation, closes the upstream response and closes that request's HTTP
client without affecting another chat. Model options and evidence preparation are reused. The
nonstreaming API and synchronous evaluation helper remain available.

Tests cover genuine local HTTP disconnects before the first token and after a partial answer,
upstream HTTP response/client closure, normal completion, errors, partial preservation, repeated
Stop, retrying after Stop, duplicate prevention, history, and citations. All 104 Python tests and
the frontend flow/syntax checks passed. The HTTP transport tests simulate Ollama and perform no
inference. A browser visual check was attempted, but the browser access host was unavailable;
desktop/mobile appearance was not visually verified.

Closing the connection sends cancellation upstream; actual Ollama CPU shutdown was not tested
with a live model. Server-side work may stop at its next cancellation boundary rather than
instantly. Retrieval/embedding already running in a worker thread cannot be forcibly interrupted,
but cancelled preparation does not proceed to answer generation. Closing the tab also cancels
the stream. These changes do not alter prompts, retrieval, models, context settings or ChromaDB.
