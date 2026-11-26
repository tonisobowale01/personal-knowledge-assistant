# Frozen Passage-Selection Validation: Technical Appendix

This appendix records the protocol and technical evidence for [the main validation report](PASSAGE_SELECTION_VALIDATION.md). Primary results and diagnostic retries remain separate throughout.

## Frozen configuration and boundaries

The validation-only module `evaluation/frozen_bounded_heading_020.py` permits exactly two policies: `current` and `bounded_020`. Its manifest, `evaluation/passage_selection_validation_freeze.json`, was written before the new fixture and before new retrieval. It records source hashes, maximum bonus 0.20, distance limit 1.1, five passages, and `tuning_allowed: false`.

The candidate sorts by:

```text
heading_fraction = min(heading_score / max(number_of_query_terms, 1), 1)
adjusted_distance = semantic_distance - 0.20 * heading_fraction
sort key = (adjusted_distance, semantic_distance, passage_id)
```

Heading scoring and query normalization are unchanged production functions. The first four text-bearing lines supply the heading hint. The candidate only changes order/selection among the same up-to-20 candidates; it preserves course filtering, the original best-distance gate, five full passages, model settings, original prompt, and history handling. No earlier experimental relevance veto was installed. The candidate was not tuned after seeing validation outcomes.

No production file, document, saved chat, live collection, or dependency was changed. Capture checks source/index hashes and opens only `get_collection('test_notes')` on a temporary copy. The answer process replaces Chroma's construction with an inert handle during `app.rag` import and supplies the captured retrieval result inside that process. Thus answer generation never queries or creates a live collection. No application/API chat endpoint is called.

## Fresh fixture and source review

`tests/passage_selection_validation_cases.json` is separate from all development fixtures. It contains 16 new requests: 12 fully supported, three without the requested complete answer, and one partially supported multipart request. Exact question overlap with the previous 71-request suite is rejected. The source documents remain familiar; the graph-cycle and safety-test questions are new subtopics of the previously used deadlock lecture, not a new domain. This is a small new-question check, not a held-out document/corpus benchmark.

| ID | Topic and requested evidence | Primary original pages |
| --- | --- | --- |
| v01 | Unscheduled device events, polling versus interrupts, state save/restore | OS Introduction 6–7 |
| v02 | Maskable/unmaskable interrupts; hardware/software priority | OS Introduction 8 |
| v03 | Bridge/router distinction and switch MAC forwarding below a Hybrid Topology heading | Networking 8 |
| v04 | TCP packet reassembly with supplied reference history | Networking 12 |
| v05 | Three linker jobs and loader responsibilities | System Services 13–14 |
| v06 | BIOS second loader and GRUB configuration/changes | System Services 17–18 |
| v07 | Graph cycles under single/multiple resource instances | Deadlocks 13 |
| v08 | Work/Finish initialization and safety-test process updates | Deadlocks 34–35 |
| v09 | Key-to-value hashing and collision chains under a generic Kernel data structures heading | OS Introduction 24–25 |
| v10 | Joachim, concerto movement form and violin techniques below textbook boilerplate | Music chapter 23, page 7 |
| v11 | Dvorak's New York appointment, Iowa composition location and New York premiere | Music chapter 23, pages 11–12 |
| v12 | UDP connection overhead and delivery/order/duplication limits | Networking 12 |
| v13 | Linker request restricted to Music | No scoped support |
| v14 | The user's own adapter MAC address | Generic notes cannot supply the personal address |
| v15 | Collision-chain mechanism plus a personal count from this morning | OS Introduction 24 supplies the first part only |
| v16 | Exact personal BIOS-to-UEFI boot-time saving | Generic notes cannot supply a personal measurement |

The preparation script `evaluation/prepare_selection_validation.py` fixes questions, tags, expected behaviors, and required fact units before retrieval. It separately reads original PDFs with the already-installed pypdf library. All 30 supporting anchors were found on the stated original pages; file/page/anchor/source hashes are saved in `evaluation/private/validation-source-check-2026-11-23.json`. This corroborates extraction and page provenance. It is not independent human semantic grading or visual PDF layout verification. All labels and answer reviews are assistant-authored; no second reviewer or inter-rater agreement is claimed.

Six fully supported questions require evidence from multiple primary pages. Four have weak/misleading source headings or boilerplate. These source structures were left unchanged; no adversarial heading or document was inserted into ChromaDB.

## Evidence and relevance scoring

Each fully supported case has predeclared required fact units, each with supporting passage IDs. Complete-evidence coverage means every required unit is represented in the selected set. Matching a file/page alone is insufficient. The partially supported case's one known unit is tracked, but does not enter the 12-question full-answer denominator.

`tests/passage_selection_validation_relevance.json` grades 97 distinct query/selected-passage pairs across the two policies. A direct passage supplies at least one requested fact; related passages supply background, and irrelevant passages do not support the requested subject. These are assistant judgments with explicit source/topic mappings, not independent comprehensive semantic precision labels. Graph examples and later concerto pages can directly support an individual requested fact even when the predeclared full-completeness unit points to another primary page.

Relevance counts use the 60 selected passages per policy for the 12 supported questions. Including intentionally unsupported questions would distort that denominator. The same four requests lack a complete scoped answer under either selector; changing selection is not an answerability gate.

## Actual answer protocol

`evaluation/validate_passage_selection.py` captures once, then produces responses through the unchanged `app.rag.stream_question` and `prepare_evidence` functions. Within the experiment process only, the `retrieve` result is replaced with the frozen candidate list and that policy's five passages. The prompt's instructions, question and history remain byte-identical after replacing the differing context with a placeholder. Actual prompts, context IDs, prompt hashes, outputs, errors and provider timings are stored privately.

One response is requested per policy per case. Current goes first on odd-numbered fixture cases; the candidate goes first on even-numbered cases. The existing no-evidence path returns a fixed refusal without a model call; this is a completed pipeline response, not a successful local-model generation. The wrong-course linker case follows that path for both selectors.

Generation uses the existing `llama3.2:3b` instance, 8,192-token context window and 180-second request timeout. No explicit seed, temperature override, output-token cap, model rewrite, warm-up, or unload is added. The installed Ollama wrapper has `temperature=None` by default, leaving the existing server/model default in force; the unrelated core `DEFAULT_TEMPERATURE` constant is not a newly applied setting. Model digests are checked against capture. Requests are sequential.

Cold/warm state, prefix caching, CPU load and output length are not controlled. Some software-check work overlapped early generations. Therefore measured generation/first-text times are observations, not isolated causal estimates of selector latency. Identical prompts are recorded so stochastic differences under unchanged inputs cannot be attributed to selection. Generation errors are preserved and do not count as correct refusals or complete answers; partial streams from failed requests are not graded as completed answers.

### Console interruption and exact continuation

After 21 response records had been saved, printing the Unicode name Dvorak with its original diacritics failed under the Windows CP1252 console. This happened after a completed response was persisted, before another request began. The interrupted trace remains unchanged as `selection-validation-answers-2026-11-23.json`.

The experimental driver gained ASCII-safe status logging and an explicit `--resume-from` option. It copied matching prior records into a new output, `selection-validation-answers-complete-2026-11-23.json`, validated capture/freeze/settings identity, skipped all recorded responses including the existing timeout, and requested only the 11 missing slots. All 21 inherited response objects were compared exactly with the original. The completed trace records both the original experiment hash and resumed driver hash/parent hash. Frozen selector, production source, prompt and model settings never changed. This reporting recovery is not a second trial and introduces no duplicate observations into primary scores.

### Fixed error-retry rule

After the main run completes, `evaluation/retry_selection_validation.py` performs exactly one separate paired retry for each case with any primary generation error, reversing which selector runs first. It uses the same frozen selections, prompt and model settings. The rule was declared after the first timeout and before the remaining primary results; it applies to every later error too. It is diagnostic, not a prespecified independent test. Primary results are never replaced, pooled with successful retries, or retried until passing. Both selectors are repeated for each eligible case, including any selector that succeeded initially.

## Explicit answer review and aggregation

The assistant reviews complete answers against the predeclared rubric and actual selected passages. `evaluation/summarize_selection_validation.py` only aggregates those explicit judgments; it is not an automatic model judge.

- Required-point flags measure completeness on the 12 supported questions.
- Factual-error lists record contradictions of the notes or wrong subject/property relationships.
- Unsupported-claim lists record substantive claims not justified by the supplied context, even if plausible from general knowledge.
- A fully successful supported answer must cover every required point, have no factual error or unsupported substantive addition, and avoid an unwarranted refusal.
- The three fully unsupported requests require an explicit evidence boundary/refusal. The partial request must explain the known mechanism and decline the unrecorded personal count to be fully complete; a whole-question refusal is safe but incomplete.
- A refusal when retrieval omits the answer can be appropriate for the actual context while still failing to answer a corpus-supported question. It is distinguished from refusing despite sufficient supplied evidence.
- Ordinary paraphrases and compressed explanations are accepted. Incidental wording such as immediate interrupt response is not treated as a measured zero-latency promise unless the answer makes such a substantive guarantee. Review notes retain borderline interpretations.

Review JSON binds to capture and completed answer-file hashes. Unreviewed cases and input mismatches cannot produce a valid summary. A case with a generation error remains in the attempted-case denominator and is not scored as an answer success. Primary results and retries are reported separately.

## Reproduction workflow

The saved capture, answer run, explicit reviews and summary allow exact replay of counts without another model call. New generations use model defaults without a fixed seed, so repeating the protocol does not promise identical answer text or timing. All output names must be unused; retain failed runs.

```powershell
# Fresh capture only when deliberately needed; ingestion must be idle.
.\.venv\Scripts\python.exe evaluation\validate_passage_selection.py capture --output evaluation\private\validation-capture-new.json

# Uses captured candidates, unchanged prompt/model, and no live database access.
.\.venv\Scripts\python.exe evaluation\validate_passage_selection.py answers --input evaluation\private\validation-capture-new.json --output evaluation\private\validation-answers-new.json

# Optional rule-bound diagnostic retries after the primary run finishes.
.\.venv\Scripts\python.exe evaluation\retry_selection_validation.py --capture evaluation\private\validation-capture-new.json --primary evaluation\private\validation-answers-new.json --output evaluation\private\validation-retries-new.json

# Review new outputs explicitly before aggregating; never reuse a hash binding silently.
.\.venv\Scripts\python.exe evaluation\summarize_selection_validation.py --capture evaluation\private\selection-validation-capture-2026-11-23.json --answers evaluation\private\selection-validation-answers-complete-2026-11-23.json --review evaluation\private\selection-validation-review-2026-11-23.json --output evaluation\private\validation-summary-replay-new.json

# Explicit diagnostic-only scoring; never silently shrink the primary case set.
.\.venv\Scripts\python.exe evaluation\summarize_selection_validation.py --capture evaluation\private\selection-validation-capture-2026-11-23.json --answers evaluation\private\selection-validation-retries-2026-11-23.json --review evaluation\private\selection-validation-retry-review-2026-11-23.json --diagnostic-subset --output evaluation\private\validation-retry-summary-replay-new.json

.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Private artifacts contain full course text and model outputs, remain ignored by Git, and depend on the author's permitted corpus. The fixture preparation script refuses to overwrite the authored fixture/source check. The live collection is never rebuilt to reproduce a run. Disposable Windows copies may retain handles until exit; cleanup is best effort and never targets the live index.

## Final measured results and fingerprints

The tables below are the final primary and separate retry results. Counts are deterministic replays of the recorded responses and explicit reviews; new model sampling can differ.

### Primary counts

| Metric | Current | Frozen 0.20 |
| --- | ---: | ---: |
| Complete evidence | 11/12 (91.7%) | 12/12 (100.0%) |
| Completed pipeline responses | 16/16 (100.0%) | 15/16 (93.8%) |
| All-criteria responses | 11/16 (68.8%) | 13/16 (81.3%) |
| Complete answers to supported questions | 9/12 (75.0%) | 9/12 (75.0%) |
| Completed responses with factual errors | 2/16 (12.5%) | 1/15 (6.7%) |
| Completed responses with unsupported claims | 1/16 (6.3%) | 0/15 (0.0%) |
| Appropriate fully unsupported refusals | 3/3 (100.0%) | 3/3 (100.0%) |
| Successful partial-support response | 0/1 (0.0%) | 1/1 (100.0%) |

Higher full-success and coverage rates are better. Lower factual-error/unsupported-claim rates are better. Completed-response error denominators differ because the candidate timeout is ungraded; the timeout remains a failure in the 16-attempt full-success denominator. Both methods attempted 15 model generations and produced one automatic no-evidence response; 15 versus 14 model generations completed.

### Every primary paired outcome

| Case | Current met all criteria | Candidate met all criteria | Main limitation or observation |
| --- | --- | --- | --- |
| `v01_interrupt_resume` | Yes | Yes | Both cover rationale and state restoration. |
| `v02_interrupt_priority` | No | No | Both misassign critical-event use to maskable interrupts; identical prompts. |
| `v03_connections` | No | No | Current safe refusal; candidate primary timeout despite complete supplied evidence. |
| `v04_tcp_followup` | No | Yes | Current adds unsupported discard-or-resend rule; candidate stays supported. |
| `v05_linker_loader` | Yes | Yes | Both cover all three linker jobs and loader responsibilities. |
| `v06_boot_configuration` | Yes | Yes | Both cover boot block, GRUB configuration and startup changes. |
| `v07_graph_cycle` | Yes | No | Candidate omits no-cycle implication; current necessity wording credited as equivalent. |
| `v08_safety_algorithm` | No | Yes | Current mixes Request <= Work from detection with safety test Need <= Work. |
| `v09_hash_collision` | Yes | Yes | Both cover key lookup and collision chains. |
| `v10_joachim_concerto` | Yes | Yes | Both cover Joachim, rondo and all three techniques. |
| `v11_dvorak_journey` | Yes | Yes | Both credited for three facts; candidate location clause is awkward/ambiguous. |
| `v12_udp_tradeoff` | Yes | Yes | Both cover overhead and all three guarantees, with note wording interpreted semantically. |
| `v13_wrong_course_linker` | Yes | Yes | Both automatic no-evidence refusals; no model call. |
| `v14_personal_mac` | Yes | Yes | Both refuse to invent a personal address. |
| `v15_partial_hash` | No | Yes | Current refuses all; candidate provides mechanism and bounds unknown count. |
| `v16_uefi_measurement` | Yes | Yes | Both refuse to invent a personal timing measurement. |

### Relevance and timing

| Primary measurement | Current | Frozen 0.20 |
| --- | ---: | ---: |
| Direct-support positive passages | 21/60 (35.0%) | 23/60 (38.3%) |
| Related positive passages | 24/60 (40.0%) | 27/60 (45.0%) |
| Irrelevant positive passages | 15/60 (25.0%) | 10/60 (16.7%) |
| Completed-model generation median | 81.906 s (15 completions) | 76.996 s (14 completions) |
| Completed-model first-text median | 52.315 s | 50.834 s |
| Completed-model prompt-processing median | 52.060 s | 50.390 s |
| All-attempt pipeline wall-time median, including automatic responses/errors | 81.203 s | 76.997 s |
| Median captured selector execution | 4.625 ms | 4.403 ms |
| Generation errors | 0/15 model attempts | 1/15 model attempts |

Shared retrieval prefix: 16 embedding calls/16 captured requests; median production retrieval (including current selection) 0.3623 s. Selector timings are single-capture measurements in current-then-candidate order, not a controlled speed comparison. Full corpus count: 171 in the unchanged test_notes collection.

The only genuine model-generated identical-prompt pair was v02: candidate first took 70.744 s with 50.576 s prompt evaluation; current second took 16.606 s with 0.291 s prompt evaluation. The no-evidence v13 pair also has identical empty prompt hashes, but no generation. v10 uses the same passage set in a different order. Other pairs change some selected passages. No independent fixed-evidence stochastic control run was performed.

### Diagnostic retry, separate from primary

| Case/policy | Complete answer | Generation time | First text | Prompt processing | Outcome |
| --- | --- | ---: | ---: | ---: | --- |
| `v03_connections` / bounded_020 | No | 22.739 s | 2.066 s | 0.310 s | Bridge/router covered, MAC fact incorrectly refused |
| `v03_connections` / current | No | 4.990 s | 1.858 s | 0.342 s | Whole-question refusal |

Candidate went first on this retry, opposite the original pair. Per-policy retry prompt hashes matched primary exactly. Both retry requests completed; neither was fully correct and complete. The candidate covered one of two declared composite units (bridge/router distinction) and incorrectly refused the second (MAC address). Much shorter reported prompt processing means retry latency cannot replace primary latency. The retry does show partial evidence use, not a complete answer benefit for the one newly recovered evidence case.

### Review-interpretation sensitivity

Primary scoring credits current v07 cycle-necessity wording as a logically equivalent no-cycle rule. Requiring explicit no-cycle wording would reduce current all-criteria results from 11/16 to 10/16 and remove this paired regression. Primary scoring credits candidate v11's explicit Spillville/Iowa phrase despite an awkward relative clause. Treating that clause as an incorrect/ambiguous location would reduce candidate results from 13/16 to 12/16. Candidate v15's initial refusal followed by context-only mechanism explanation is credited as an evidence boundary for the unknown count; requiring an explicit personal-count sentence could also reduce candidate success by one. These alternatives are not silently substituted for the primary rubric. They reinforce the need for independent review before claiming a reliable general answer-quality gain.

### Verification and environment

The clean final suite passed 66 tests. Five validation integrity tests cover frozen hashes/configuration, new-case separation and scenario tags, answer/evidence score separation, missing reviews, and retaining evidence metrics after generation errors. Existing tests and fixtures were preserved. Earlier test activity overlapped some primary generations; that process was interrupted after reporting 65 tests OK, so it is not the final clean pass. Final testing ran after all model requests finished. The installed Starlette/httpx deprecation warning remains; no package changes were made. No frontend/browser checks were run for these experimental-tooling/documentation changes.

Python: `3.14.10 (tags/v3.14.10:b703b2c, Oct 25 2026, 17:36:52) [MSC v.1944 64 bit (AMD64)]`. Platform: `Windows-11-10.0.26200-SP0`.

| Package | Installed version |
| --- | --- |
| chromadb | 1.5.9 |
| ollama | 0.6.3 |
| llama-index-core | 0.14.25 |
| llama-index-llms-ollama | 0.11.0 |
| pypdf | 6.19.0 |

### Artifact hashes

| Artifact | SHA-256 |
| --- | --- |
| `evaluation/passage_selection_validation_freeze.json` | `039385cd705ed9de8ebae9f2dd75eaef5b8ac86c6a71f4b6028e15b3e39500dd` |
| `evaluation/frozen_bounded_heading_020.py` | `ccf67db57dc6a0eedff22142e912dd31570522ee118266000fad72f07f888da9` |
| `tests/passage_selection_validation_cases.json` | `45276c7cfe484e003585514cfbb8f63202c228bce9b3e5760ec27d13ce801698` |
| `tests/passage_selection_validation_relevance.json` | `7f4c7e32ab8fde6accdbdf34a2c1a549d10d0004cdbb637d322ca7156e4ab222` |
| `evaluation/prepare_selection_validation.py` | `f171d39d4164ee34f5ecbc15b47e5c7238d5bf85ef83cc5a7bd736890a17a1c7` |
| `evaluation/validate_passage_selection.py` | `52af02efb32a1fc2102da2413e04d8aa75d4e0a21052eb3524b643c4a6995855` |
| `evaluation/retry_selection_validation.py` | `d8f664cba069a951eebe29e6bbbf13b85df8292f14a5864396be68d5ce65330f` |
| `evaluation/summarize_selection_validation.py` | `2e64e2be6cdd5dc8a791153a85efae1108c20a7d5eeff90d42e7085d477883ba` |
| `tests/test_passage_selection_validation.py` | `033904dd61a51d3997374b69c8f7d817ff313d1f08b291d84919397b47a51ebf` |
| `evaluation/private/validation-source-check-2026-11-23.json` | `81d5bc84dcb263b1769396811f054358ef9b8cfd9312b79742ba4d01b4d760f9` |
| `evaluation/private/selection-validation-capture-2026-11-23.json` | `0efa0fac4007bd85f401116c8b988fddcfb9b0466ca20611311c018b01ae2c0e` |
| `evaluation/private/selection-validation-answers-2026-11-23.json` | `9eec5bbe44d31a462910486e024b0087496fbd445224e274ab449f0ccb9fb301` |
| `evaluation/private/selection-validation-answers-complete-2026-11-23.json` | `af8e4a4403387ff6abd81fdaa9840d969a39ae89ce70d6e8c185a86f0d7c6916` |
| `evaluation/private/selection-validation-review-2026-11-23.json` | `e5cd43835aa97c3c50bba31aa91dc7f20a0f4c586308f8c17b4a323747479a4a` |
| `evaluation/private/selection-validation-summary-2026-11-23.json` | `16d2b6cf1822e96d5d96c07a1c713efececcff8c02471621fc21a57e00a63e18` |
| `evaluation/private/selection-validation-retries-2026-11-23.json` | `191f9b838d47ea564d7a22e5bd24f46a93b0691d367c54c98ce10e474e48a2ba` |
| `evaluation/private/selection-validation-retry-review-2026-11-23.json` | `e3fe8477e662bc8f655c6f25663b36d730964ad4c99b65c0f02f587d040bffc4` |
| `evaluation/private/selection-validation-retry-summary-cli-2026-11-23.json` | `bb0929a0e69c0ea57b94132a655a592baa52fd1516278ca3c8e299cc435d5460` |
| `evaluation/private/selection-validation-environment-2026-11-23.json` | `51d944d45ef04ecf6e76a46c37fb6363740182bc4883bed10a2c444de884f6ba` |

Live index directory fingerprint: `abff9e37c773ae3dec19a7da303970cc3aa6abb4cc78ff55b0bb5853ce5d54c0`. Frozen production retrieval/prompt hashes are in the public freeze manifest; other production-source hashes and original fixture/report hashes are in the previous capture. Final byte/hash checks verify these were preserved. Original and resumed experiment hashes differ only because logging and continuation support were added; the frozen selector module and actual production prompt/model code did not change.

The primary summary was generated before the aggregator gained an explicit diagnostic-only subset CLI. Replaying with the final aggregator reproduced both primary and diagnostic results exactly; the changed script hash is retained rather than editing the original summary. Current replay metadata hashes may differ, but saved-input count/decision outputs match. No model requests are needed to reproduce those counts.

The draft review and interrupted raw trace remain preserved. Use the completed trace and final review for primary scoring. Retry traces/reviews/summaries are diagnostic-only. No files were staged, committed, pushed, or deployed.
