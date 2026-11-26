# Context inspection: supporting details

## Inspection scope

Read-only source inspection covered `app/rag.py`, `app/retrieval.py`, `app/chunking.py`, and source rendering in `frontend/app.js`. No production module was imported for measurement: importing `app.rag` would initialize Chroma. No Ollama calls, database operations, embeddings, retrieval reruns, dependency installation, or answer generation occurred.

`prepare_evidence` makes `sources` from each selected passage's metadata, then constructs context exactly as `"\n\n".join(p["text"] for p in passages)`. No labels, semantic grouping, summarization, section extraction, or character clipping occurs here. Ordering is the selector's ordering. Course filtering, the distance gate, and selection of at most five passages precede this step and remain unchanged. `current` remains the default and `bounded_020` is available.

The answer instruction prefix precedes `Context:`, the question follows it, and conversation follows the question. `history_text` includes the latest four messages with role names and may prepend a prior user-topic anchor (limited to 600 characters) if absent from those messages. Message bodies in that recent history have no explicit character budget in this helper. Saved assistant messages can therefore contribute input length, though instructions limit their use to reference understanding. The sample context-only statistics exclude all history.

`llm.stream_complete(prompt)` passes the assembled string through the installed LlamaIndex Ollama integration using `llama3.2:3b`, context window 8192 and timeout 180. The application does not apply a preflight token budget or reserve an explicit output allowance. This inspection does not measure wrapper/model-template overhead or establish actual truncation. Source file/page entries return alongside the completed answer, and the frontend deduplicates displayed source entries. These are retrieved-source citations, not verified per-claim attribution. Adding model-visible labels would not by itself establish that each generated claim is supported.

Chunking repeats structural prefixes and headings; continued tables preserve headers. Such repetition can be necessary for standalone interpretation. Its nominal token budget is 512 including metadata/heading reserves. Metadata influences ingestion's chunk budget, but `prepare_evidence` sends only stored passage text, not metadata dictionaries, distances or file paths. Some source text itself includes page numbers, course titles, captions and URLs.

## Offline measurements

Reproduction command (existing Python environment only):

```powershell
.\.venv\Scripts\python.exe experiments/inspect_saved_context.py | Set-Content -Encoding utf8 evaluation/private/context-inspection-2026-11-23.json
```

The script reads saved JSON only and prints descriptive measurements. It does not import application code. `evaluation/private/context-inspection-2026-11-23.json` retains input SHA256s, inspected production-file hashes, group metrics and the five prompt-trial sizes/timings. Private captures contain source text and are intentionally not included in a fresh clone. Reproduction requires those artifacts. No new evaluation cases or judgments were created.

| Saved artifact/group | Nonempty / total | Context characters min / median / max | Duplicate whole passages | Repeated eligible line characters / all eligible line characters |
| --- | --- | --- | ---: | --- |
| `selection-capture-2026-11-23.json`, saved current selection | 62 / 71 | 1,536 / 2,984 / 9,680 | 0 | 16,678 / 221,726 (7.52%) |
| `selection-validation-capture-2026-11-23.json`, current | 15 / 16 | 2,647 / 3,403 / 8,689 | 0 | 2,994 / 64,707 (4.63%) |
| Same validation capture, bounded_020 | 15 / 16 | 2,631 / 3,728 / 9,828 | 0 | 3,011 / 71,581 (4.21%) |
| `answer-quality-plan-2026-11-23.json`, bounded_020 | 5 / 5 | 1,841 / 2,697 / 4,000 | 0 | 1,453 / 12,634 (11.50%) |

Context characters include the two newline separators between passages. Empty requests are excluded from min/median/max; their counts remain visible. These groups overlap; do not pool them as independent observations. Approximate tokens are characters divided by four, a rough English-text heuristic, not a model-specific tokenizer measurement. Tables, unusual PDF symbols and URLs can have different ratios. No token counts for the current raw passage strings were available from the saved answer timing fields.

Duplicate passages mean exact text equality within a request. Repeated lines are measured after whitespace normalization, ignoring lines shorter than 12 characters, and counting each occurrence after its first within that request. The denominator sums eligible normalized line characters, excluding separators. This is not a percentage of safely removable text, nor a measurement of all semantic repetition or overlap. Short headings and partial sentence overlap are not exhaustively counted. There is no evidence here for a large exact-duplicate-passage problem.

## Four examples

### Bridge/router and switch address

Saved validation case `v03_connections`: bounded selection contains 9,828 context characters. Networking p8 (`networking summary.pdf-page-8-chunk-12`) is the **first** selected passage, 1,686 characters long. “MAC addresses” begins at zero-based character offset 596; the connection-device definitions follow later. The page starts with Hybrid Topology, continues into network interconnection and switches, then bridge/router/gateway definitions. Thus the fact is buried within a mixed-topic passage, not late in the five-passage sequence. The current-selector capture lacks this required passage.

The [validation report](PASSAGE_SELECTION_VALIDATION.md) records a primary candidate timeout and a separate retry that explains bridges/routers but refuses the supplied switch-address fact. That confirms incomplete evidence use, not its cause. Preserve the author's protocol notes: retry prompt processing was unusually short, so its speed cannot be substituted for the primary run.

### FCFS

Saved prompt trial: 2,697 context characters; whole existing prompt 2,897. Passage sizes in order: 597, 504, 710, 637, 241. The first is the actual FCFS section with expansion, non-preemption, arrival order, advantages and disadvantages. The second is a scheduling comparison table, followed by SJF, Round Robin and metrics. Repeated course headings and related-but-unrequested algorithms increase text. Some redundancy reinforces the answer: both the FCFS section and table establish non-preemption. Blind removal of repeated evidence would not necessarily help.

The [answer trial](ANSWER_QUALITY_TRIAL.md) reproduces acronym-only output from the current prompt, while the alternative explains FCFS using the same evidence. This demonstrates that presentation/order is not the only factor. It does not validate any context cleanup.

### Multicore

The multipart prompt has 2,011 context characters; whole existing prompt 2,365. Sizes: 543 (virtualization), 813 (clustering), 143 (symmetric clustering), 295 (asymmetric clustering), 209 (multicore). The last passage says multiple CPU cores share a chip with more efficient communication. The prompt trial's alternative broadens this to overall efficiency. A short explicit source can still be overgeneralized. Moving or highlighting it might help, but is not measured here. The question genuinely asks three topics, so retaining multiple sections is necessary.

### Bus/star

The prompt trial has 4,000 context characters; whole existing prompt 4,219. Sizes: 415 (tree), 1,686 (hybrid/interconnection), 357 (star), 769 (bus plus token ring), 765 (FDDI/diagram/bus collision material). Tree and hybrid precede the requested definitions. Device/gateway material is off-topic for this comparison, while the same p8 material is essential to the bridge/router question. Relevance is question-dependent. Captions reference diagrams absent from the text input, and URLs add tokens without conveying the diagrams. The saved answer adds unsupported comparisons despite sufficient bus/star facts; removing distractions remains a hypothesis, not a demonstrated fix.

## Latency evidence and limits

Existing-prompt saved timings from `answer-quality-responses-2026-11-23.json`:

| Case | Context characters | Prompt-processing seconds | First text seconds | Answer-generation wall seconds |
| --- | ---: | ---: | ---: | ---: |
| FCFS | 2,697 | 40.47 | 46.98 | 50.35 |
| Virtualization/multicore multipart | 2,011 | 23.61 | 23.71 | 58.40 |
| Bus/star | 4,000 | 69.47 | 69.73 | 195.61 |

These are reused observations, not matched context-format comparisons. FCFS includes about 6.43 seconds of model loading; the other two have negligible loading. Prompt processing is a substantial component of waiting for first text, while output generation also contributes strongly to total time. Cache state, hardware load, tokenization, and output length prevent attributing differences solely to context characters. No correlation model or causal speed claim is made. Raw historical retrieval times are not new retrieval measurements.

## Recommendation boundaries

Ranked by safety-adjusted value, not proven answer improvement:

1. In a future reversible context-format experiment, add explicit passage boundaries and compact file/page identifiers, keeping text and order intact and retaining the existing source-return mapping. Expected benefit is attribution and clearer separation, not speed. Labels cost extra input. Unknown-page sources must stay explicitly unknown, and model-produced citations would still need checking.
2. Test conservative blank-line/whitespace cleanup separately. Preserve tables, bullets, heading associations and semantic content. Expected speed benefit is modest and unmeasured; do not strip repeated headers automatically.
3. Later test deterministic extraction of complete relevant sections from already selected passages, preserving file/page/parent IDs and a full-passage fallback. This has the greatest potential reduction but also the greatest risk of dropping multipart evidence, qualifications, or facts beneath misleading headings. No fixed two-passage limit, arbitrary clipping, new ranking, new embeddings, or model-generated summaries are recommended here.

The archived `docs/COMPACT_CONTEXT.md` describes an older heuristic and a large bus/star reduction, but its functions are in historical retrieval code. It is not the active pipeline, and its own notes report unsupported claims and insufficient speed evidence. `benchmark_context.py` and `evaluate_compact_context.py` are archived and were not executed; they can open Chroma or call Ollama. Their historical results are not treated as present-day validation.

This inspection stops at recommendations. Production code, prompt, selector configuration, collection, chunking and dependencies remain unchanged.
