# Optional compact context

Full context remains the default. Enable the conservative cleanup before starting the
backend in the same PowerShell window:

```powershell
$env:ASH_CONTEXT_SIZE = "compact"
```

Set it to `"full"`, or remove the variable, to disable. Restart an existing backend so it
inherits the new setting. Invalid values raise a configuration error during context preparation.
`ASH_CONTEXT_FORMAT=structured` and `ASH_PASSAGE_SELECTOR=bounded_020` work independently.

Compact mode removes leading/trailing blank lines and reduces consecutive blank lines to
one empty line, including whitespace-only PDF extraction lines. Every nonblank line stays
byte-for-byte intact, including its indentation and line ending. It keeps every selected
passage in order and preserves its metadata, source citations, definitions, lists and
qualifications. It does not filter sections by question keywords or clip to a size limit.

Tables/pipes, fenced code, indented preformatted content, known code file extensions and
page-break controls trigger full-passage fallback. All-whitespace passages are also left
unchanged. Substantive repeated headings, captions and URLs remain because removing them
could lose meaning. This intentionally limits the savings; it is not a general document parser
and does not promise that less whitespace materially speeds token processing.

Existing performance logs now include `raw_passage_chars`, `sent_passage_chars` and
`saved_chars`. These exclude source wrappers and separators; `context_chars` and `prompt_chars`
in preparation logs include the actual formatted input. Preparation duration includes cleanup.
Existing first-text and Ollama prompt-evaluation diagnostics are unchanged.

`tests/test_context_size.py` covers cleanup, fallback, metadata/order, multipart facts,
deadlock/system-call/Networking preservation, default behavior, and structured-context integration.
`experiments/check_context_size.py` performs at most two live requests using saved five-passage
Networking evidence and the identical question, with no index opening, retrieval or embeddings.
It refuses an existing output and does not retry failed calls. Results remain in ignored
`evaluation/private/context-size-check-2026-11-24.json`.

That smoke check runs full first and compact second without warm-up or cache resets. It cannot
establish a causal speed improvement: later requests can reuse prompt processing, and generation
is stochastic. No production settings other than context whitespace are changed.

## Recorded two-answer check

Question: “What is a bus topology?” Same five saved `bounded_020` passages, structured format,
existing model/settings; exactly two completed requests, no retries. Chroma's byte fingerprint
matched before/after. Review is assistant-authored, not independent.

| Measurement | Full | Compact |
| --- | ---: | ---: |
| Formatted context characters | 4,025 | 3,996 |
| Whole prompt characters | 4,235 | 4,206 |
| Prompt evaluation seconds | 49.70 | 44.90 |
| First text seconds | 56.03 | 45.08 |
| Total generation seconds | 81.05 | 93.14 |
| Output tokens/second | 4.52 | 4.39 |
| Required definition points present | 2/2 | 2/2 |

Savings: 29 passage characters (0.79% of raw passage text; 0.72% of formatted context).
Both describe the shared cable and transmission. Compact adds unnecessary Token Ring text and
commentary, a relevance/style regression; full also explains cable failure. No definite new
unsupported factual claim was established, but the bus/ring association is distracting.
Model loading was 6.18 seconds versus 0.02 seconds. Earlier first text does not demonstrate
that cleanup caused a speed gain, and total time worsened. Leave full mode as the baseline.
All 99 Python tests passed, including eight new cleanup/integration tests. An offline check
also confirmed nonblank-line preservation and idempotence on 160 unique captured passages.
