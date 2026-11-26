# Retrieval-quality baseline — November 23, 2026

## Scope and reproducibility

This evaluates the current working tree, including the existing uncommitted October upload and four-line selector changes. The latest commit alone (`82cac46`) does not identify the evaluated implementation; the private report records SHA-256 hashes of the active retrieval, answer, chunking, ingestion, and upload-extraction files, the fixture, and the index snapshot.

No RAG behavior, prompt, ingestion setting, model setting, live collection, or saved chat was changed for this baseline. The evaluator copies the existing Chroma directory to a temporary location and queries that copy with `get_collection`. It refuses a missing database, checks that the live directory remains byte-for-byte unchanged during the run, and refuses to overwrite an existing output. Keep ingestion/index writes idle while copying. This is not a snapshot suitable for concurrent database writers; a changed-index run must be repeated.

## Inspected pipeline

| Stage | Current behavior |
| --- | --- |
| PDF/text reading | `app/upload_validation.py`: pypdf page text and labels; UTF-8/UTF-16 text; extraction preview reused for upload confirmation. Legacy `ingest_file` uses LlamaIndex readers. No OCR or diagram understanding. |
| Chunking | `app/chunking.py`: structural headings/bullets/table handling, repeating context and table headers. Nominal 512-token budget; heading/metadata plus 8-token reserve reduce body budget. Overlap is `min(50, body_budget // 4)`, not a fixed 50 tokens for every chunk. |
| Embeddings | Explicit `nomic-embed-text` calls for documents and questions. The Chroma configuration's default embedding-function object does not override these supplied vectors. |
| Index | Existing persistent `test_notes` collection: 171 chunks in this run. HNSW configured with `space=l2`, construction/search ef 100, max neighbors 16. |
| Query | One embedding call and one Chroma query, up to 20 candidates; optional exact course metadata filter. |
| Selection | Accept only when best semantic distance is at most 1.1; sort by query-term overlap in the first four text-bearing lines, then distance; select five full passages. Later passages have no independent distance cutoff. |
| Follow-ups | Pronoun/reference heuristic adds a prior explicit user topic (up to 600 characters). Recent four messages and a missing topic anchor can be appended to the answer prompt. No model rewrite. |
| Answering | `llama3.2:3b`, context window 8,192, timeout 180 seconds. Original context-only/refusal instructions; default temperature, no fixed seed or application output-token cap. NDJSON streaming; incomplete/length-limited streams fail. |
| Source display | File/page metadata for retrieved passages, not claim-level verified citations. API saves only completed exchanges. Evaluation calls the pipeline directly and saves no chats. |

Existing tests cover query/filter/gate behavior, prefix selection, baseline-prompt parity, follow-up context, framing/error recovery, ingestion, previews, and sessions. They mock generation and cannot establish real answer accuracy. The older root `evaluate_retrieval.py` imports an archived retriever, so it is not the runner for this baseline. `evaluate_answers.py` remains useful for larger manual answer reviews.

## Suite and metrics

`tests/retrieval_baseline_cases.json` has 10 cases: three direct, two conceptual, two follow-ups, and three out-of-scope cases (unsupported topic, wrong course, empty course). Nine existing cases reuse the previously documented note-based expectations; one keeps the reported system-call regression. This is a small development set, not held-out or independently graded.

`evaluation/run_baseline.py` measures reference recall in the 20 candidates and the selected five, and reciprocal rank of the first annotated reference among the selected passages. Labels name files/pages and are incomplete. These are source-coverage proxies: an unannotated passage may still be useful, and a matching page may not contain the complete answer. Do not interpret them as semantic precision or general accuracy.

Each raw report includes actual candidate/selected text, resolved query, distances, timing, metadata, expected points, and nullable review fields. For manual review, mark each selected passage relevant/partial/irrelevant; check original file/page and whether it supports the question; then mark each answer claim supported/unsupported and record required omissions. Review refusals separately. Unreviewed fields remain null.

## Executed retrieval results

All 10 retrieval cases completed on November 23. The source index remained unchanged.

- Seven answerable cases retained all nine annotated references in both candidates and selected passages: reference recall 9/9; case coverage 7/7.
- Mean selected-reference reciprocal rank across the seven answerable cases: 0.810. Bus-topology and system-call references first appeared at selected rank three; the other five first appeared at rank one.
- All 45 selected source-file paths exist. This is file provenance, not proof of correct page attribution or support for every answer claim.
- Photosynthesis under Operating Systems returned five OS passages (best distance about 1.013). Bus topology restricted to Operating Systems also returned five OS passages (best distance about 0.881). Both passed the 1.1 gate despite missing the requested subject in those sources. Their retrieval is irrelevant to the requested answers; no successful answer refusal is inferred from retrieval alone.
- The empty-course question returned no passages. This is a retrieval rejection, not a model-grounding score.
- Median recorded retrieval time: 0.089 seconds. Repeated questions reuse query embeddings in the evaluator. Caches/warm-up were uncontrolled; this is diagnostic timing, not a speed improvement claim.

Private evidence: `evaluation/private/baseline-2026-11-23.json`. Keep it private because it contains source text and local model metadata. Historical October results remain separate; the old 14/20 review is not this version's answer-accuracy score.

## Executed software checks

47 Python tests passed, including three new evaluation-metric checks for duplicate/page labels, missing references, and avoiding an invented out-of-scope grounding score. Both frontend scripts passed. These establish software behavior, not the correctness of local-model answers.

## Executed answer checks

Two actual unchanged local-model answers completed against a second temporary snapshot, whose live-index unchanged check also passed. Private evidence: `evaluation/private/answers-2026-11-23.json`.

| Case | Observed answer | Assistant review against selected evidence |
| --- | --- | --- |
| q01: bus topology | Shared central cable, bidirectional travel, one transmitter at a time | All three claims appear in the selected Networking page 6 passage; required central-cable point covered. |
| q18: photosynthesis | “I could not find that in the notes.” | Appropriate refusal for the supplied OS evidence, despite the retriever accepting irrelevant passages. |

The other eight answer cases were not generated or graded in this run. Full passage-level semantic relevance, PDF page-attribution verification, and independent claim grading were not completed; their automated report fields intentionally remain null. Source-file existence alone must not be called source accuracy. These two assistant reviews provide limited grounding evidence, not a 100% answer-accuracy claim. They are separate from the 10-case retrieval metrics and from historical October reviews.

## Ranked improvements for review

1. **Evidence rejection / answerability calibration.** Highest demonstrated gap: unrelated and wrong-course requests still receive evidence. First proposed implementation experiment: evaluate a generic relevance gate on a separate annotated set containing supported, unsupported, paraphrased, and wrong-course questions. Compare distance distributions and graded passage relevance before choosing a rule. Do not simply tighten 1.1 on these ten cases or assume retrieval rejection equals correct answer refusal.
2. **Replace or constrain heading-driven selection.** Four lines remains an arbitrary window; it can miss deeper headings and promote weak semantic candidates. Compare semantic-only, bounded heading bonuses, and a reranker using passage relevance labels. Keep the system-call and deadlock regressions in the suite.
3. **Improve grounding and calibrated refusals.** Review complete answers against supplied evidence and expected points; distinguish omissions, hallucinations, and incorrect refusals. Only then compare a stronger model or changed instructions using matched evidence.
4. **Improve extraction where a corpus audit demonstrates gaps.** Preview already reveals some blank/sparse pages. OCR, table/layout parsing, or changed chunking should target observed missing evidence; they are not justified solely by these successful reference-recall results.

These are recommendations only. No implementation recommendation was applied.

## Run locally

From the Ash root, with the existing documents indexed and Ollama running:

```powershell
.\.venv\Scripts\python.exe evaluation\run_baseline.py --output evaluation\private\retrieval-new.json
.\.venv\Scripts\python.exe evaluation\run_baseline.py --answers --ids q01 q18 --output evaluation\private\answers-new.json
.\.venv\Scripts\python.exe -m unittest discover -s tests
node tests/test_frontend.cjs
node tests/test_navigation.cjs
```

Use a fresh output filename each run. `--answers` without `--ids` runs all ten answers and may be slow on CPU; it uses the unchanged answer pipeline against the snapshot. Every answer completion/error is saved for review; no automatic judge is added. Ollama must have `nomic-embed-text` for retrieval and `llama3.2:3b` for answers. Missing notes/models/services are errors, not passing cases. No dependencies were added. On Windows, Chroma may hold temporary snapshot files until the evaluator exits; cleanup is best-effort and leftover `ash-baseline-*` folders in the system temporary directory can be removed after the process ends.
