# Evidence rejection experiment — November 23, 2026

## Decision

Keep production unchanged. The **course-relative semantic check** is the most promising candidate for further validation: it rejected the two wrong-course validation questions accepted by the current gate, while preserving all 12 legitimate validation questions. It is a scope-mismatch signal, not a sufficient-evidence detector. It still accepted all five unsupported validation questions accepted by baseline and two legitimate paraphrases with incomplete selected evidence. No candidate demonstrated the complete milestone goal.

Do not promote the lexical or combined hard gates: both rejected a previously successful deadlock question and a supported Wagner follow-up. Do not lower `1.1` based on this experiment. Unsupported detail requests had distances as low as 0.483, while legitimate SJF had distance 0.966; absolute distance alone does not separate these examples.

## Scope and annotations

Inspected the [November baseline](NOVEMBER_BASELINE.md), its two private reports, current `app/retrieval.py`, and the earlier system-call/deadlock checks. The existing baseline was not rerun. This new experiment captured the additional annotated questions against one temporary copy of the existing 171-chunk `test_notes` collection. It checked the live directory hash before copying, checked copy/live parity before opening the copy, and checked the live directory again after querying. The checks passed. No live collection was opened through Chroma, rebuilt, deleted, or written by this experiment. No answer generation, saved-chat writes, new dependencies, prompt edits, or production edits were made.

[tests/relevance_gate_cases.json](../tests/relevance_gate_cases.json) contains **48 cases**, 12 in each category: supported, paraphrased, unsupported, wrong-course. Labels, expected evidence, references where available, course scope, and histories were written before capture. Each category has six calibration and six validation cases. The validation split is a development check, not blind held-out data: topics overlap, historical regressions were already known, and the author-assistant supplied the labels. Music is represented narrowly; most positives concern OS and Networking.

All five exact historical questions (`calls_three`, `calls_list`, `deadlock_natural`, `deadlock_four`, `deadlock_keywords`) remain unchanged in the validation split. Existing fixture/test files were preserved. Two November history questions and All courses scope are included. Negative cases cover absent topics, absent specifics about known topics, a false premise, a partly supported multipart request, wrong-course requests, and an empty course.

Two label axes are reported separately:

- **Corpus answerability:** does the selected course corpus contain the expected full answer? False acceptance = accepted negative / all negative questions. False rejection = rejected legitimate question / all legitimate questions. Each split has 12 negatives and 12 positives.
- **Selected-evidence sufficiency:** does the actual unchanged five-passage set cover the pre-annotated expected content? A subsequent assistant audit labeled 21 sufficient, 11 partial, eight irrelevant, eight empty. Set-level supporting passage IDs and rationales are stored privately. These reviews did not choose thresholds. They are not independent human ratings or original-PDF verification.

Partial support is counted as insufficient for a full answer. That includes questions where a useful partial response or premise correction is possible. In particular, the seventh-system-call-category question could be corrected using the six-category list; it is not an invented-answer test. The paraphrased deadlock case's annotation expects all four conditions, which is stricter than a short circular-wait explanation. Treat these labels as reviewable judgments, not unquestionable ground truth.

## Compared policies

Every policy retains the exact production candidate search, course filter, heading-based passage selection, best-distance ceiling `1.1`, and five full passages. Candidates only veto baseline acceptance; they never add, remove individually, or reorder passages.

| Policy | Additional rule |
| --- | --- |
| Baseline | Accept whenever production returns passages. |
| Lexical | Require a minimum IDF-weighted fraction of resolved-query content terms to occur anywhere in the selected passages. Uses production token normalization, an explicit generic stop list, and document frequencies from the selected-course snapshot. |
| Course-relative | Reuse the query vector for one unfiltered top-20 query. Reject when the best selected-course distance exceeds the best observed other-course distance by more than a margin. Outside-course passages are diagnostic only and never become answer evidence. All courses has no mismatch veto. |
| Combined | Apply both vetoes. |

The coverage grid was `[0.25, 0.5, 0.75, 1.0]`; the course-gap margin grid was `[0, 0.05, 0.10, 0.20]`. Configuration selection used **only calibration question labels**: minimize false rejections first, then false acceptances; ties prefer lower coverage and larger margins. Chosen rules were lexical coverage `0.25`, course-relative margin `0.05`, combined coverage `0.25` / margin `0.20`. No topic-specific or per-course rules were added. Missing other-course results in the global top 20 supply no mismatch veto; this is not an exhaustive comparison of all course distances.

## Question-level results

Rates below concern gate decisions, not generated-answer correctness. FA and FR use their own denominators.

| Policy | Calibration FA | Calibration FR | Validation FA | Validation FR |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 9/12 (75.0%) | 0/12 (0%) | 7/12 (58.3%) | 0/12 (0%) |
| Lexical | 2/12 (16.7%) | 0/12 (0%) | 5/12 (41.7%) | 2/12 (16.7%) |
| Course-relative | 4/12 (33.3%) | 0/12 (0%) | 5/12 (41.7%) | 0/12 (0%) |
| Combined | 2/12 (16.7%) | 0/12 (0%) | 4/12 (33.3%) | 2/12 (16.7%) |

Validation breakdown: baseline accepted five of six unsupported and two of six wrong-course requests. Course-relative accepted the same five unsupported requests but zero wrong-course requests. Lexical accepted four unsupported and one wrong-course request; combined accepted four unsupported and zero wrong-course requests. The empty course stayed rejected for every policy.

The course-relative check preserved both system-call questions and all three deadlock questions. Lexical and combined rejected `deadlock_four`: the notes express four conditions as bullets, without the literal word "four", producing coverage 0.238. Both also rejected `p_wagner_followup` (coverage 0.223): inflection differences and the generated `Follow-up:` query wrapper penalized otherwise supported evidence. These failures were retained, not patched with special cases or tuned away using validation labels.

Course-relative retained both supported paraphrases with modest cross-course ambiguity (`p_bus` gap 0.042 and `p_peer` gap 0.012) at the calibration-selected 0.05 margin. Their proximity to the boundary is a risk on other phrasings and corpora, not evidence that this margin is universal. Also, retaining `p_peer` did not mean its selected evidence was sufficient.

## Selected-evidence results

The audit found three corpus-supported paraphrases whose reference evidence reached the semantic candidates but was omitted from the final five: peer-to-peer node roles, system-call categories, and the complete four-condition deadlock passage. All four gates still accepted those sets. These are existing selection weaknesses, not new gate regressions. Under the conservative pre-capture expectations, they add one insufficient set in calibration and two in validation.

| Policy | Calibration accepted insufficient | Calibration rejected sufficient | Validation accepted insufficient | Validation rejected sufficient |
| --- | ---: | ---: | ---: | ---: |
| Baseline | 10/13 (76.9%) | 0/11 | 9/14 (64.3%) | 0/10 |
| Lexical | 3/13 (23.1%) | 0/11 | 7/14 (50.0%) | 2/10 (20.0%) |
| Course-relative | 5/13 (38.5%) | 0/11 | 7/14 (50.0%) | 0/10 |
| Combined | 3/13 (23.1%) | 0/11 | 6/14 (42.9%) | 2/10 (20.0%) |

Topic overlap and a favorable semantic distance do not establish coverage of the requested fact. All policies still accept requests such as an exact bus-cable manufacturer or Wagner's email without that information in the supplied text. These are insufficient-evidence acceptances; no generated hallucination is inferred. November's photosynthesis answer already showed that the unchanged answer model can refuse despite an accepting retriever.

## Performance and software verification

No additional embedding or answer-model calls are needed by the candidates. The course-relative policy needs one additional Chroma query for scoped questions. The capture measured a median **16.5 ms** for that extra query. IDF/coverage feature construction, currently recomputed from the small corpus for each case, had a median **19.1 ms**. Median combined extra-query-plus-feature time was **37.3 ms**. These are one-run, cache-uncontrolled diagnostic measurements, not production latency or speedup claims. They include features not needed by course-relative alone. A production lexical implementation would need precomputed/cached corpus statistics with invalidation; that work was not implemented or benchmarked. No end-to-end answer speed was measured.

All **53 Python tests passed**, including six new experiment integrity checks covering separate denominators, course comparison, baseline-veto behavior, validation-label isolation, incomplete captures, and regression preservation. The first full-suite attempt had sandbox temporary-file access errors; the rerun outside that restriction passed. Existing dependencies emitted a Starlette/httpx deprecation warning; no packages were changed. No frontend/browser checks were run because this milestone changed only experimental tooling, fixtures, and documentation.

Offline replay reproduced every captured policy decision. Active retrieval, answer, chunking, ingestion, and upload-extraction file hashes still matched the captured hashes. The original historical/November reports were preserved. The final live-directory hash also matched the capture hash.

## Recommendation and limits

Carry **course-relative mismatch detection** forward as a limited experiment candidate, without installing a hard production veto yet. It is the only tested additional gate with fewer validation false acceptances and no observed false rejections. Before promotion, validate it on a larger independently reviewed, topic-separated set with legitimate cross-course concepts, less literal paraphrases, and additional courses. Freeze the policy before those labels are used. Verify actual refusal behavior separately if end-to-end answer reliability becomes the next task.

Do not combine it with the tested lexical veto. The measured regressions violate the requirement to preserve legitimate questions. This experiment also exposes a prerequisite for reliable full-answer gating: selected passages must cover requested content, not merely match the topic. Retain the three new paraphrase selection failures as future regressions; do not fix selection or the answer prompt under this experiment's scope.

The suite is small, balanced by design rather than representative of user traffic, assistant-annotated, and based on one local corpus/model snapshot. Calibration and validation share topic families; no general error-rate or answer-accuracy claim follows. The unfiltered diagnostic query does not authorize answering outside the user's course. No stronger model, cross-encoder, learned classifier, or model-based answerability judge was tested.

## Artifacts and reproduction

- [Experiment runner](experiment_relevance_gate.py): not imported by production; snapshot capture and offline replay.
- [Annotated questions](../tests/relevance_gate_cases.json) and [integrity tests](../tests/test_relevance_gate_experiment.py).
- Private `evaluation/private/gate-capture-2026-11-23.json`: full indexed corpus, selected/global candidate text, distances, timings, configuration, fingerprints, calibration grid, decisions.
- Private `evaluation/private/gate-review-2026-11-23.json`: evidence audit bound to the capture SHA-256.
- Private `evaluation/private/gate-reviewed-2026-11-23.json`: offline replay, question metrics, and separately reviewed evidence metrics. Raw text stays ignored by Git.

Recorded fixture SHA-256: `5d7189dd0e834639cd38c700fa9fb893f9d13640b7d5e4027d2b97d2a3ebe875`.
Capture SHA-256: `9f90857d60f5b8f9bd801cab5acb78e0808607e589b89f90ea6753909c7fcdbb`.
Live-directory SHA-256: `abff9e37c773ae3dec19a7da303970cc3aa6abb4cc78ff55b0bb5853ce5d54c0`.

Reproduce decisions without Ollama or opening any database:

```powershell
.\.venv\Scripts\python.exe evaluation\experiment_relevance_gate.py --replay evaluation\private\gate-capture-2026-11-23.json --review evaluation\private\gate-review-2026-11-23.json --output evaluation\private\gate-replay-new.json
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Optional fresh capture, only when deliberately testing a new corpus/configuration, with ingestion idle and local Ollama serving the existing `nomic-embed-text` model:

```powershell
.\.venv\Scripts\python.exe evaluation\experiment_relevance_gate.py --output evaluation\private\gate-capture-new.json
```

Each output name must be unused. Capture records code, fixture, model and index fingerprints; replay records input and current experiment hashes. The runner gained the optional review-replay path after capture; capture/query/features/policy-selection logic remained unchanged, and its original and reviewed replay decisions matched. Fresh captures can differ with a changed index or runtime; offline replay is the exact decision comparison. Replays preserve labels and captured features rather than regenerating embeddings. Scripts depend on the author's permitted corpus/private reports and are not an out-of-the-box public benchmark.

On Windows Chroma can retain temporary-copy handles until process exit; disposable snapshot cleanup is best effort. Preserve live data regardless of temporary cleanup status.
