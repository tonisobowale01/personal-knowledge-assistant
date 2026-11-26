# Ash: Does Better Passage Selection Produce Better Answers?

We tested whether Ash's proposed passage selector works on new questions and whether better-selected notes lead to better actual answers. The candidate kept its heading adjustment fixed at **0.20** throughout; we did not tune it using these results.

The candidate supplied complete evidence for **12/12 supported questions**, compared with **11/12** for production. In the primary answer run, **13/16 candidate responses** met all review criteria, compared with **11/16 current responses**. Three pairs improved and one became incomplete under our documented grading. However, the candidate also timed out once. On a separate retry, it answered part of that question but still overlooked a fact present in its context.

**Decision: keep production unchanged for now.** The retrieval improvement is measured and worth retaining, but consistent use of the supplied evidence and reliable completion still need focused confirmation. This was a small, assistant-reviewed experiment, not a general accuracy or speed benchmark.

## What we changed—and what stayed fixed

**Semantic ranking** orders passages by similarity to a question's meaning. A **passage** is a stored piece of note text. A **heading bonus** gives a passage an advantage when words near its beginning match the question.

The current selector lets heading matches decide the order first. The proposed selector starts with semantic distance and gives heading matches a limited advantage. This helps a relevant passage stay in the final five even when its opening lines describe a different section.

Both methods used the same document collection, candidate passages, course scope, answer prompt, model and settings. Only the choice and order of the five passages changed. No production retrieval code, answer instructions, notes, or live ChromaDB data were changed.

## How we tested it

1. **Freeze the candidate.** We recorded its code hashes and fixed maximum adjustment before creating the new questions. A hash is a file fingerprint that helps detect later changes.
2. **Create a separate question set.** The 16 new requests cover interrupts, linkers/loaders, booting, graph cycles, a safety algorithm, hashing, TCP/UDP, and later Romantic music. They include paraphrases, multipart questions, a follow-up, misleading headings, and answers spread across pages. They were not added to the old development set.
3. **Write the expected facts before retrieval.** Twelve questions have complete support in the selected course, three lack the requested answer, and one combines a supported explanation with an unavailable personal measurement. We checked all 30 expected supporting-text anchors against original PDF pages.
4. **Compare the evidence.** Both selectors chose from each question's same search results. We checked whether every required fact reached the final context—the text supplied to the model.
5. **Generate and review actual answers.** Each method was used once per request, alternating which method went first. We reviewed correctness, missing points, unsupported additions, and refusals against the notes and actual supplied passages.

All expected labels and answer reviews were authored by the assistant. Original-PDF checks corroborated the source pages; they were not an independent human review. The documents remain the same familiar collection, and the graph questions use new subtopics of the already-used deadlock lecture. This tests new questions, not a new corpus.

## Evidence selection results

**Complete evidence** means the selected passages contain all the facts needed for the expected answer. It does not mean the model used those facts correctly. Higher coverage and supporting-passage counts are better; fewer lost successes are better.

| Evidence check | Current selector | Frozen candidate |
| --- | ---: | ---: |
| Supported questions with complete evidence | 11/12 (91.7%) | **12/12 (100% of this set)** |
| Previously complete questions made incomplete | — | **0/11 (0%)** |
| Selected passages supplying a requested fact | 21/60 (35.0%) | 23/60 (38.3%) |
| Selected passages graded irrelevant to the requested answer | 15/60 (25.0%) | 10/60 (16.7%) |

The extra complete case asked how bridges differ from routers and which address a switch uses. The needed Networking passage starts with **“Hybrid Topology”**, then discusses connection devices farther down. The current heading-first sort left it out. The candidate retained it through its stronger semantic match.

The individual-passage grades are assistant judgments, not independently established relevance measurements. We also replayed both frozen selectors on all 71 previous requests: all 142 selections matched the earlier experiment, preserving its existing system-call, deadlock and follow-up evidence checks.

## Actual answer results

An **unsupported claim** is a substantive addition that the supplied passages do not justify, even if it sounds plausible. An answer met all criteria only if it covered the required content, avoided factual errors and unsupported additions, and handled missing evidence appropriately.

These are primary-run results. The separate retry does not replace the timeout or improve these totals.

| Answer check | Current selector | Frozen candidate | Better direction |
| --- | ---: | ---: | --- |
| Requested responses that completed | 16/16 (100%) | 15/16 (93.8%) | Higher |
| All review criteria met, including refusal cases | 11/16 (68.8%) | **13/16 (81.3%)** | Higher |
| Supported questions covering all required answer points | 9/12 (75.0%) | 9/12 (75.0%) | Higher |
| Supported questions answered completely, correctly and with source support | 8/12 (66.7%) | 9/12 (75.0%) | Higher |
| Completed responses containing factual errors | 2/16 (12.5%) | 1/15 (6.7%) | Lower |
| Completed responses containing unsupported additions | 1/16 (6.3%) | 0/15 (0%) | Lower |
| Appropriate refusals on the three fully unsupported requests | 3/3 (100%) | 3/3 (100%) | Higher |
| Mixed request answered within its evidence limits | 0/1 (0%) | 1/1 (100%) | Higher |

The error/addition rows use completed-response denominators. The failed candidate generation was ungraded and failed the all-criteria measure; it was not counted as a correct or error-free answer. Two of the 32 primary response attempts—the wrong-course question under each method—were automatic no-evidence refusals without model calls. There were 30 model requests, of which 29 completed.

The candidate had a better observed all-criteria count, but it **did not increase the number of fully covered answers across the 12 supported questions**. That distinction matters: better source selection and better answer completeness are separate outcomes.

## Which questions improved or became worse?

### Clearer improvements in the observed pairs

- **Safety algorithm:** both contexts contained the correct safety-test pages. Current selection also included a detection-algorithm page using similar variables. Its answer borrowed `Request ≤ Work`; the requested safety test uses `Need ≤ Work`. The candidate excluded that distracting page and gave the correct rule. In plain language, these are different tests with different comparisons, even though some variable names match.
- **TCP ordering:** the current answer added a rule about discarding or resending a packet with an unexpected sequence number. The supplied text did not establish that rule. The candidate explained numbered-packet reassembly and missing-packet retransmission using its selected notes.
- **Mixed hash-collision request:** the current answer refused the whole question, omitting the available linked-list explanation. The candidate supplied that explanation while limiting its response to the information in the context. Its blanket opening refusal was awkward, but it did not invent the personal count.

These are observed differences from one answer per method. They do not prove that selection caused every difference. In the safety example, the wrong rule can be traced to a specific distracting passage; the other pairs can also reflect ordinary model variation.

### A completeness regression and a shared factual error

The candidate's graph-cycle answer correctly contrasted single and multiple resource instances, but omitted the requested implication of **no cycle**. The current answer called a cycle necessary, which we credited as logically equivalent to saying no cycle rules out deadlock. A stricter requirement for explicit wording would mark both incomplete; this grading choice is disclosed in the appendix.

Both methods confused maskable and unmaskable interrupt roles in another answer. Their prompts were identical. That error cannot be credited or blamed on a selector change: the model had the same evidence and still misused it.

The candidate's Dvořák answer also had an awkward location-binding sentence. We credited its explicit reference to Spillville, Iowa, but recorded the ambiguity. These judgment calls are another reason not to treat the counts as independently verified accuracy.

### The improved-evidence case still failed to become a complete answer

The bridge/router case is particularly important:

| Attempt | Current selector | Frozen candidate |
| --- | --- | --- |
| Primary run | Refused; its context lacked the needed explanation | Request timed out at 180 seconds |
| One separate paired retry | Again refused the whole question | Correct bridge/router explanation, but wrongly said the switch-address information was absent |

The candidate's supplied passage explicitly says that local switches forward using **MAC addresses**. Finding that line did not make the model use it. Neither retry answer met every required point, so the retry was not counted as a full answer success for either method.

## Performance and latency

The selectors themselves took about **4–5 milliseconds** per question in the capture. The middle measured retrieval time was about **0.36 seconds**. Model generation took much longer.

The **median** is the middle measured time. For completed model responses, it was about **81.9 seconds currently** and **77.0 seconds with the candidate**. Median first text was **52.3 versus 50.8 seconds**. Failed requests and automatic no-model refusals are excluded from those timing medians; the candidate's 180-second timeout remains a separate failure.

**This does not establish a speed improvement.** Warm-up, server caching, output length and machine load were not controlled. For the identical interrupt-priority prompt, one response took about 70.7 seconds and the other 16.6 seconds. The server reported dramatically less prompt-processing time on the second request despite identical input. Cached work can change timings without any selector improvement.

The bridge candidate prompt was also longer: 10,150 characters versus 8,837. Five passages can contain different amounts of text. Its retry completed much faster, but reported only about 0.3 seconds of prompt processing, so those conditions cannot replace the primary latency results.

A Windows console-printing error interrupted the experiment after 21 saved records. Logging was corrected, those records were preserved exactly, and only missing responses were requested in a new output file. No selector, prompt or model setting changed during recovery. The [appendix](PASSAGE_SELECTION_VALIDATION_APPENDIX.md) retains the provenance and all reproduction details.

## Findings versus recommendation

**Demonstrated:** the frozen candidate improved new-question evidence coverage by one case, lost no previously complete evidence cases, and had three better observed answer outcomes versus one documented completeness regression. It reduced factual-error and unsupported-addition counts in this primary run. All 66 Python tests passed in the clean final check.

**Not demonstrated:** a repeatable general answer-quality gain, a speed improvement, or reliable use of every supplied fact. The one newly recovered evidence case timed out initially and remained incomplete on retry. Labels and reviews were assistant-authored, some grading interpretations matter, and each primary pair was sampled only once.

**Recommendation:** retain `0.20` as the leading retrieval candidate, but keep current production behavior for now. The next focused work should investigate the bridge-case timeout and missing MAC-address answer, then repeat the observed answer failures under matched, documented cache/load conditions. Review the borderline answer judgments independently where possible. If failures persist with complete context, investigate answer completeness/grounding separately instead of tuning this selector against these validation questions.

The eventual production edit under consideration remains narrow: replace the heading-first sort with the frozen bounded score while keeping course filtering, distance gate, passage count, model, prompt and collection intact. That edit has not been applied. A context-size budget is a reasonable next experiment for the measured latency risk, but this run does not validate any particular budget or justify deploying one.

## What This Teaches Us About RAG

- **Retrieval finds possibilities; selection decides what the model sees.** The candidate recovered useful text hidden below an unrelated heading.
- **Complete evidence is an opportunity, not a correct answer.** The model still omitted the MAC-address fact when it was present.
- **Distracting context can matter even when the correct pages are included.** The safety answer mixed rules from two algorithms that used similar variable names.
- **A safe refusal can still be incomplete.** Missing a personal measurement should not require discarding a supported explanation of hash collisions.
- **Correctness, completeness and completion are different checks.** An answer may finish but be wrong, be correct but omit a part, or fail to finish at all.
- **Timing and answer variation need careful interpretation.** A faster repeated request may reuse cached work; one better answer is not proof that the selector caused it.

## Decision

**The candidate is not ready for production promotion yet.** Its retrieval improvement is supported by this validation, but the specific end-to-end failure and mixed answer results need focused confirmation. Keep the configuration frozen, preserve these cases as regressions, and investigate answer completeness and context-processing limits before changing production. The baseline does not need to be repeated, and ChromaDB does not need to be rebuilt.
