# Passage Selection Experiment: Technical Appendix

Run date: November 23, 2026. Read [the beginner-friendly report](PASSAGE_SELECTION_REPORT.md) first.

## Scope and artifact inventory

No production behavior, prompt, model setting, ingestion, or live collection was changed. No packages were added. The experiment imports the pure retrieval module, never the production answer module. Capture opens `test_notes` only in a disposable copy, checks directory hashes before and after copying and after retrieval, and requires the same active source hashes and embedding model digest as the saved gate capture.

| Artifact | Purpose |
| --- | --- |
| `evaluation/experiment_passage_selection.py` | Prepare the deduplicated suite, capture missing candidate lists, evaluate frozen selections and timings. Not imported by production. |
| `tests/passage_selection_cases.json` | 71 requests, expected content, scopes, histories, source-fixture origins, original splits, frozen policy grid and fixture hashes. |
| `tests/passage_selection_annotations.json` | Evidence-unit alternatives and grades for all 1,354 query/candidate pairs. Contains IDs and metadata, no copied raw passages. Bound to the capture hash. |
| `tests/test_passage_selection_experiment.py` | Eight integrity checks, requiring no database or provider. |
| `evaluation/private/selection-prepared-2026-11-23.json` | Prepared corpus and reused lists; 22 missing entries, not a completed evaluation. |
| `evaluation/private/selection-capture-2026-11-23.json` | Complete corpus and 71 frozen candidate/selected lists, source hashes, model digests, original query timings, unchanged-index check. |
| `evaluation/private/selection-results-2026-11-23.json` | Initial exploratory scoring output; retained. |
| `evaluation/private/selection-results-final-2026-11-23.json` | Final results including positive-only relevance counts and candidate-pool coverage. Same policy selections as the initial output. |

Raw corpus text, queries, model metadata and local paths remain in ignored private reports. The public annotations reuse document-specific metadata already present in development fixtures; review them before publishing. Reproduction depends on permitted local reports/corpus and is not an out-of-the-box public benchmark.

## Suite composition and reuse

Start with the 48 relevance-gate cases. Add `tests/answer_cases.json`, `tests/baseline_cases.json`, and `tests/issue_cases.json`. Deduplicate by stripped/case-folded question text, exact course, and complete history; preserve all source origins. Case-folding does not remove punctuation, so similar phrasings can remain separate. These are 71 requests, not 71 independent topics.

The gate capture and November baseline have matching index and active-source fingerprints. Reuse their exact lists for 49 requests. Capture only 22 previously absent requests against a byte-identical temporary copy. The baseline evaluation is not repeated. Resolve reported-issue courses from each file's unique course in the frozen corpus. Preserve question text modulo the deduplication normalization and preserve histories exactly; tests verify every original fixture has one corresponding suite entry.

| Split | Answerable | Without a complete scoped answer | Total |
| --- | ---: | ---: | ---: |
| Original gate calibration | 12 | 12 | 24 |
| Original gate development validation | 12 | 12 | 24 |
| Additional historical regressions | 21 | 2 | 23 |
| Total | 45 | 26 | 71 |

Eight requests include history. All 45 answerable cases have their annotated required units somewhere among the captured candidates. Thus the candidate pool's measured coverage ceiling is 45/45; the current selector's three deficits occur after candidate retrieval.

## Fixed selector configurations

All methods preserve `DEFAULT_DISTANCE_LIMIT = 1.1`, the production exact course filter, up to 20 semantic candidates, five full selected passages, query/history resolution, original text, and source metadata. They apply the same existing best-candidate gate. No gate from the earlier experiment is applied. None can revive a baseline rejection.

### Current

Stable sort by `(-heading_score(text, query), distance)`, then keep five. `heading_score` counts distinct normalized query terms shared with the first four text-bearing lines. Empty and numeric-only lines are ignored. This replay matched all 71 original selected lists exactly.

### Semantic only

Sort by `(distance, passage_id)` and keep five. The passage ID supplies deterministic ordering for exact distance ties. No heading feature is used.

### Bounded heading bonus

For each passage:

```text
heading_fraction = min(heading_score / max(number_of_query_terms, 1), 1)
adjusted_distance = semantic_distance - bonus_cap * heading_fraction
```

Sort by `(adjusted_distance, semantic_distance, passage_id)` and keep five. Caps are `0.05`, `0.10`, `0.20`. Query terms use the unchanged production normalization and stop words. A cap is an absolute distance-unit advantage, not a probability, percentage of confidence, or per-word multiplier. Document/course prefixes can still influence the score; this experiment limits rather than eliminates that approximation.

### Lightweight full-passage lexical reranking

The implementation uses a BM25-style word score over each query's existing candidate pool, not over a newly built index. It counts terms throughout the full passage, weights rarer query terms more, saturates repeated occurrences, and adjusts for length. Tokenization uses Unicode alphabetic words, lowercasing, the production-style simple trailing-s normalization, production stop words, and the fixed additional stop words `explain describe please give mention notes note follow up`.

For `N` candidates, candidate document frequency `df(t)`, passage frequency `tf(t)`, passage length `L`, and mean candidate length `avgL`:

```text
idf(t) = log(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
word_score = sum_t idf(t) * tf(t) * 2.2
                   / (tf(t) + 1.2 * (0.25 + 0.75 * L / max(avgL, 1)))
```

Distinct query terms contribute once each. Convert these scores to a lexical rank; break ties by distance and ID. Combine lexical and semantic ranks using weighted reciprocal-rank fusion:

```text
combined_score = (1 - lexical_weight) / (20 + semantic_rank)
               + lexical_weight / (20 + lexical_rank)
```

Higher combined score is better. Lexical weights are `0.25`, `0.50`, `0.75`; smoothing is fixed at 20. If every lexical score is zero, fall back to semantic order. All scoring work, including tokenization, is included in replay timing. No cross-encoder or answer-model reranking was attempted.

## Annotation and scoring protocol

Annotations were written after inspecting existing expectations and indexed source text, before comparing selector outcomes. Each positive question has one or more required fact units. Each unit names alternative passage IDs that directly supply it. A selected set is sufficient only if it contains at least one annotated alternative for every unit. Matching a file/page alone is not the criterion. For example, the bus/star comparison has five units; the multipart virtualization/clustering/multicore question has three.

Deadlock completeness conservatively requires the explicit combined definitions on lecture page 10. Prevention slides are related, but are not treated as equivalent full definitions. For `p_deadlock`, the inherited four-condition expectation is stricter than the minimum answer to the literal wording; a circular-dependency explanation may still be useful. The notes' system-call pages 10–12 repeat a six-category summary, so any one supplies the category unit; requiring all three reference pages would overstate the evidence requirement.

Each captured candidate also receives a grade: `direct` if it supplies an enumerated required fact, `related` under explicit topic/page mappings, otherwise `irrelevant`. These remaining grades are coarse topic judgments, not independently reviewed human labels for every pair. Supporting IDs may be incomplete. Main-report passage relevance uses **only the 45 positive questions**, avoiding the distorted denominator that would result from including intentionally unsupported requests. Direct-support counts are annotation-dependent coverage indicators, not verified comprehensive semantic precision.

Negative cases have no full-answer units and never enter the completeness denominator. Partial answers and premise corrections remain possible. All methods accept the same 17 negative requests and reject the same nine because the gate is unchanged. This work does not evaluate answer refusal or resolve those false acceptances.

Candidate-list grades cover all 1,354 captured candidates, including those excluded by the gate. There are 310 selected passages across all requests per policy, including 225 across answerable questions. Production and experimental selectors retain all selected passage text unchanged.

## Full measured results

Higher completeness and supporting-passage counts are better. Lower regression counts and selection time are better.

| Policy | Calibration complete | Development validation complete | Additional regressions complete | All complete | Old successes lost | Required-fact passages among positives |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Current | 11/12 | 10/12 | 21/21 | 42/45 (93.3%) | — | 60/225 (26.7%) |
| Semantic | 12/12 | 10/12 | 21/21 | 43/45 (95.6%) | 2/42 | 59/225 (26.2%) |
| Heading cap 0.05 | 12/12 | 11/12 | 21/21 | 44/45 (97.8%) | 1/42 | 60/225 (26.7%) |
| Heading cap 0.10 | 12/12 | 11/12 | 21/21 | 44/45 (97.8%) | 1/42 | 60/225 (26.7%) |
| Heading cap 0.20 | 12/12 | 12/12 | 21/21 | 45/45 (100% of this set) | 0/42 | 61/225 (27.1%) |
| Lexical fusion weight 0.25 | 12/12 | 9/12 | 21/21 | 42/45 (93.3%) | 3/42 | 60/225 (26.7%) |
| Lexical fusion weight 0.50 | 12/12 | 10/12 | 20/21 | 42/45 (93.3%) | 3/42 | 61/225 (27.1%) |
| Lexical fusion weight 0.75 | 12/12 | 10/12 | 21/21 | 43/45 (95.6%) | 2/42 | 61/225 (27.1%) |

The automatic calibration-only rule maximizes sufficient cases, then mean fraction of units covered, then direct-support passages; ties retain the first grid configuration. It selected **heading 0.05** and **fusion 0.25**. Both failed known development-validation regressions. Heading 0.20 is the strongest observed exploratory candidate after examining all results, not the calibration-selected or independently confirmed winner. These distinctions matter for the recommendation to test a frozen configuration on new question families.

### Complete list of incomplete positive contexts

| Policy | Incomplete cases |
| --- | --- |
| Current | `p_peer`, `p_calls`, `p_deadlock` |
| Semantic | `deadlock_natural`, `deadlock_four` |
| Heading 0.05 / 0.10 | `deadlock_natural` |
| Heading 0.20 | None under these annotations |
| Fusion 0.25 | `deadlock_natural`, `deadlock_four`, `deadlock_keywords` |
| Fusion 0.50 | `deadlock_natural`, `deadlock_four`, `answer_cases__q05` |
| Fusion 0.75 | `deadlock_natural`, `deadlock_four` |

Fusion 0.50 retained four of the five comparison units in `answer_cases__q05`: it lost the bus-cable failure fact while retaining bus structure and the star facts. The other listed failures miss their single annotated full-explanation unit. No new generated answers were scored, so these are context deficits, not observed new answer hallucinations or omissions.

### Three omission traces

| Case | Supporting passage | Semantic position | Heading matches | Query terms | Current position | Heading 0.20 position |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `p_peer` | OS Introduction p.27 | 2 | 0 | 7 | 13 | 3 |
| `p_calls` | System Services p.11 | 3 | 2 | 6 | 7 | 5 |
| `p_deadlock` | Deadlocks p.10 | 1 | 2 | 9 | 8 | 1 |

For `p_calls`, p.12 is another candidate supporting the same complete category unit. Distances and full candidate text are preserved in the capture; per-policy selected IDs are in both result files. For the historical `deadlock_natural` case, the complete explanation is semantic position 9: removing heading influence entirely loses it, whereas cap 0.20 selects it at position 4.

### Timing

Twelve complete replay batches per policy; policy order is shuffled each round with seed `20261123`. Each batch times all 71 cases, including rejected requests, and divides elapsed time by 71. Report the median of those batch means. There is no timing assertion or universal speed claim. These measure selector code on in-memory saved candidates, not embedding, database, answer generation, or time to first answer text.

| Policy | Median batch-mean milliseconds per request |
| --- | ---: |
| Current | 2.046 |
| Semantic | 0.011 |
| Heading 0.05 | 1.982 |
| Heading 0.10 | 2.425 |
| Heading 0.20 | 2.276 |
| Fusion 0.25 | 5.488 |
| Fusion 0.50 | 5.084 |
| Fusion 0.75 | 5.569 |

The final replay ran near other test activity. Initial replay timings differed (current about 1.57 ms, heading 0.20 about 1.74 ms), showing runtime variability. The selected IDs and substantive results matched across both replays. No claim of a statistically reliable 0.23 ms slowdown follows. All variants require the same existing single embedding and candidate query; they add no search/model call. Fresh retrieval median over the 22 missing requests was 170.5 ms including current selection, with uncontrolled embedding cache/warm state. Historical saved retrieval timings were not combined with that fresh median or treated as matched per-policy latency experiments.

## Verification and fingerprints

All 61 Python tests passed, including eight new experiment checks: bounded override behavior, useful nearby-heading boosts, rejection/five-passage invariants, body-only lexical support, all-fact sufficiency, unsupported-request denominators, immutable candidates, and fixture/history preservation. The existing suite emits a Starlette/httpx deprecation warning; no dependency changes were made. No frontend/browser checks or new local-model answer checks were run for this tooling-only change.

The final live-directory hash and five active production hashes were rechecked against capture. Source fixture hashes are recorded in the suite. The original reports and previously uncommitted application work were preserved. No staging, commit, push, or deployment occurred.

| Item | SHA-256 |
| --- | --- |
| Live Chroma directory | `abff9e37c773ae3dec19a7da303970cc3aa6abb4cc78ff55b0bb5853ce5d54c0` |
| Selection fixture | `3cde0dc1e489c490e2241a0b9a60a45dd1b8939c9b241ae462cec3593b22c5c2` |
| Selection annotations | `9e7b3f7dd120c8614fd40e32eb72e9271d0715801d6a6abdb6ddb4e7a118900f` |
| Final experiment runner | `ceac0beeea88c24d79a8f7d98c41e6cc4d5ee8a62ffea25b5c348aa477709adf` |
| Complete capture | `ca71a4fc3eaab8dadaae7c74bcf4226d84997c7bc18a9e2f88a0dd33c6e6fedb` |
| Final result file | `796c189582beb17f43ce935ea500587234ce94a3a89c7f2e9081e7c4720640c8` |
| `app/retrieval.py` | `9105674bffcb2be61885a1a7b1b9603d33d6b0a9fef220866ffd880971265978` |
| `app/rag.py` | `e509a34bad4fb123da8f621e19e42ac4df021465d00338845d45c378fd2ced25` |
| `app/chunking.py` | `95779c2b54d4eda2cdb80f1c10afc469fa5de79865eea71d9051f125e409dfd1` |
| `ingest_notes.py` | `af03f2ca5d93740b7bed47a486ac4c527effb725eca00d4f18c0400b49f94430` |
| `app/upload_validation.py` | `388dc859bbbe121889125235b9bd7406cbd56d7acbf512facbe0b3eb6773346f` |

The runner gained annotation validation and additional output metrics after the initial capture/scoring. Its capture hash therefore records the earlier runner version. Selector functions, fixed parameter grid, and annotations did not change between initial and final scoring; selections were compared exactly. Current production-selector parity was also verified for all 71 rows.

## Reproduction

From the repository root, reproduce selection decisions and metrics offline without opening a database or contacting Ollama:

```powershell
.\.venv\Scripts\python.exe evaluation\experiment_passage_selection.py evaluate --input evaluation\private\selection-capture-2026-11-23.json --review tests\passage_selection_annotations.json --output evaluation\private\selection-replay-new.json
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Use a new output name. All recorded selections/counts should match; timing measurements and the result-file hash will vary. The evaluator rejects mismatched annotation/capture hashes, missing rows, incomplete candidate grades, and references to absent corpus IDs.

To reconstruct preparation from the existing private gate and November reports, use a new suite path as well as a new output path:

```powershell
.\.venv\Scripts\python.exe evaluation\experiment_passage_selection.py prepare --cases evaluation\private\selection-cases-new.json --output evaluation\private\selection-prepared-new.json
```

Fresh capture, only when deliberately needed and with ingestion idle:

```powershell
.\.venv\Scripts\python.exe evaluation\experiment_passage_selection.py capture --cases evaluation\private\selection-cases-new.json --input evaluation\private\selection-prepared-new.json --output evaluation\private\selection-capture-new.json
```

The capture requires the existing `nomic-embed-text` model served by local Ollama and the same source/index fingerprints. It refuses a changed index instead of mixing saved candidates from different corpora. Temporary Windows snapshot access may require running outside the restricted sandbox. Chroma can retain snapshot handles until exit, so temporary cleanup is best effort; never clean or rebuild the live collection to reproduce this experiment. A newly captured file needs a separately reviewed annotation file bound to its new hash before scoring; do not silently reuse the old annotation binding.

## Next implementation boundary

Freeze bounded-heading cap 0.20 as the next candidate. Confirm it on new topic families with independently checked units and run actual answer comparisons with unchanged instructions. The proposed eventual production edit is limited to the selection score; preserve the original gate, course scope, candidate/passage counts, text, model and prompt. This experiment authorizes no production edit and stops before that step.
