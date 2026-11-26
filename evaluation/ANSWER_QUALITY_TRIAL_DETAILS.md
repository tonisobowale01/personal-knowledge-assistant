# Answer quality trial: technical record

## Scope and previous findings

This is a prompt-only development trial, not fresh retrieval validation. Root `ANSWER_PROMPT_TRIAL.md` recorded a different 22-question, 44-answer historical trial: complete supported answers increased from 19/22 to 20/22, but OS-responsibilities case q08 regressed and bus/star unsupported claims persisted. That alternative was not promoted. Its older 52-chunk collection and results are not pooled with this experiment.

The present experiment freezes one alternative before generation, reuses the November 171-chunk collection's saved evidence, and produces exactly five questions and ten completed model responses. No warm-up, retries, judge-model responses, or post-result prompt tuning occurred. The unsupported question reached generation with irrelevant OS passages, allowing a prompt-level refusal check.

## Candidate instructions

```text
Answer the question directly in plain English using only the notes below.
For a concept, explain its meaning or mechanism when supported; do not stop at an acronym expansion. Cover each requested part and keep facts attached to the correct subject. Do not add unstated explanations, examples or comparisons.
Do not comment on the question's wording or open with phrases like "According to the context."
Use conversation only to resolve references, not as factual evidence.
For any unsupported part, say "I could not find that in the notes." Be concise.
```

Only the instruction prefix changes. The production template's `Context:` suffix, including passages, question, and appended conversation, remains byte-for-byte identical within each pair. The experiment calls the existing streaming answer implementation with mocked retrieval/prepared evidence. A stub replaces Chroma's constructor before importing `app.rag`; no collection is opened, rebuilt, queried, or written. Production selector code chooses `bounded_020` from cached candidates during preparation; no embeddings are calculated. Both prompt labels use this same selector, not two different retrieval methods.

## Cases and labels

Sources are `evaluation/private/selection-capture-2026-11-23.json` and `tests/passage_selection_annotations.json`. Expected points were checked against selected source passages before generation. Labels and answer reviews are assistant-authored, with no independent reviewer or blinded grading. They are development cases, not an untouched validation set.

| Trial ID | Saved donor | Question and required points |
| --- | --- | --- |
| `fcfs` | `s_fcfs` | “What is FCFS?” Expansion plus arrival/FIFO order and ordinary non-preemption. Shorter than the donor question; also present in existing retrieval fixtures. |
| `virtualization_multipart` | `answer_cases__q12` | “Explain how one computer can provide separate computing environments, how a cluster keeps applications available after a failure, and what a multicore system contains.” Virtualization abstraction; cluster monitoring/takeover/restart; multiple cores on one chip. No blanket speed guarantee. |
| `wagner_followup` | `issue_cases__wagner_he` | Unchanged “what did he do or believe in,” with original four-message history identifying Richard Wagner. Resolve the subject and describe supported activity/traits and belief that his operas would revolutionize society. |
| `bus_star` | `answer_cases__q05` | Unchanged “Compare bus and star topologies.” Shared bus versus central hub; cable/hub failures; single star-device failure isolation. |
| `unsupported` | `u_photo` | Unchanged “What is photosynthesis?” with Operating Systems scope. Refuse because supplied notes do not answer it. |

FCFS and virtualization use donor-selected evidence despite adapted questions. This deliberately holds evidence fixed to isolate prompting. It tests answer understanding of a paraphrase, not whether a fresh search would retrieve those passages. Required-point wording is interpreted semantically, not as exact text matching. No separate deadlock/system-call generation or old q08 check was added under the five-question budget; existing fixtures and tests remain untouched.

## Manual review and separate scores

Accuracy passes when there is no clear factual error; this does not imply every statement has source support. Completeness passes when all required points are supplied (or the unsupported question is refused). Naturalness passes for a direct, readable answer without source-preface boilerplate or a contradictory stray refusal; minor repetition alone does not fail it. Unsupported additions are counted by affected answer, not number of claims. Omissions are not scored as factual errors. No scores use a model judge.

| Case | Existing: accurate / complete / natural / unsupported addition | Alternative: accurate / complete / natural / unsupported addition |
| --- | --- | --- |
| FCFS | yes / no / yes / no | yes / yes / yes / no |
| Virtualization multipart | yes / yes / yes / no | yes / yes / yes / yes |
| Wagner | yes / yes / no / no | yes / yes / yes / no |
| Bus/star | no / yes / no / yes | yes / yes / no / no |
| Unsupported | yes / yes / yes / no | yes / yes / yes / no |

Specific evidence and interpretation:

- FCFS: current answer only expands the acronym. Alternative adds arrival order and non-preemption, both supported by the scheduling passages. Naturalness is independent of missing content.
- Virtualization: both answer all three parts. Introduction to Operating Systems p11 says multiple cores share a chip with “more efficient communication.” The alternative says systems are more efficient because communication is more efficient, generalizing beyond that evidence. Its “This is called graceful degradation” after recovery/brief interruption also has an imprecise antecedent; p13 defines continued service proportional to surviving hardware. This ambiguity is noted, not counted as a definite factual contradiction. Current keeps efficiency attached to communication.
- Wagner: p4 supports the alternative's roles, traits, and belief. Current's final artistic-impact sentence reasonably paraphrases the explicit revolutionary belief and influence. The alternative repeats “visionary.” Neither answer criticizes question wording. Pronoun resolution works for both.
- Bus/star: current invents a route from hub to one device and then to the destination, misleadingly implying an intermediate endpoint. It adds relative cost/failure comparisons not established by the notes. Star p7 and bus p5–6 support the required comparison, but not those additions. Alternative stays within the listed properties, then adds an unassigned “I could not find that in the notes.” All requested facts are present, so this is a refusal/style regression rather than a missing-fact score.
- Photosynthesis: both appropriately refuse. The alternative uses “couldn't” rather than the exact requested “could not”; meaning is correct, but literal refusal-string obedience is not established.

Appropriate refusal on unsupported evidence: both 1/1 (100%). Unnecessary refusal on supported questions: current 0/4 (0%), alternative 1/4 (25%). Supported multipart coverage: both 1/1. Follow-up reference understanding: both 1/1. These tiny subsets do not establish general rates. Unsupported additions affect one answer in each policy, but the affected question changes: the candidate removes the bus/star addition and introduces the multicore addition. This is a grounding regression despite the higher clear-factual-error score.

## Generation settings and latency

`llama3.2:3b`, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72`, Q4_K_M, context window 8192, application timeout 180 seconds, unchanged application/server temperature default, no fixed seed or new output cap. Existing prompt execution and streaming settings remain intact. Response order alternates: existing first on cases 1/3/5; alternative first on 2/4. Calls are serial.

| Case | Existing completion seconds | Alternative completion seconds | Existing first-text seconds | Alternative first-text seconds |
| --- | ---: | ---: | ---: | ---: |
| FCFS | 50.35 | 51.06 | 46.98 | 44.11 |
| Virtualization multipart | 58.40 | 49.98 | 23.71 | 21.67 |
| Wagner | 49.49 | 60.70 | 37.24 | 50.51 |
| Bus/star | 195.61 | 110.44 | 69.73 | 77.07 |
| Unsupported | 32.36 | 32.88 | 30.37 | 31.14 |
| Median | 50.35 | 51.06 | 37.24 | 44.11 |

Completion is recorded wall time for the answer call; first text is the existing application timing field. Cached historical retrieval times are not fresh measurements and are excluded from conclusions. The bus/star stream completed beyond 180 seconds: the configured timeout is not a guaranteed total wall-time cap for streaming. Ten of ten calls completed without recorded errors. No warm-up, hardware-load control, repeated samples or seed control: timings describe this run only. No causal performance improvement is claimed.

## Artifacts, fingerprints and reproduction

Experiment: `experiments/answer_quality_trial.py`. Four offline integrity tests: `tests/test_answer_quality_trial.py`. Private artifacts (ignored, retained locally):

- `evaluation/private/answer-quality-plan-2026-11-23.json`: fixed instructions, five questions, histories, complete selected evidence, expected points, donor provenance, protected source hashes and driver hash.
- `evaluation/private/answer-quality-responses-2026-11-23.json`: ten exact answers, full prompts and prompt hashes, context IDs, settings, model digests, timings and statuses.
- `evaluation/private/answer-quality-review-2026-11-23.json`: assistant judgments and aggregate metrics tied to the above files by hash.

Plan SHA256: `e78fa3993742ce80278802464d18f13e3bd1cd0f077eaef8c5ed24c88a64828f`.

Responses SHA256: `0f69e782d3b53e47e059391068c6e12f5dbf406825384074f5ac926d06f153b3`.

Chroma directory SHA256 before/after: `abff9e37c773ae3dec19a7da303970cc3aa6abb4cc78ff55b0bb5853ce5d54c0`. Protected source checks include `app/rag.py`, `app/retrieval.py`, `app/chunking.py`, `ingest_notes.py`, `requirements.txt`, frozen bounded-heading code and historical prompt report. Raw exact per-file hashes are in the plan. No production edits or dependencies are part of this trial.

Offline test reproduction, without model calls:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_answer_quality_trial.py
```

The already-completed model run used:

```powershell
.\.venv\Scripts\python.exe experiments/answer_quality_trial.py prepare --output evaluation/private/answer-quality-plan-2026-11-23.json
.\.venv\Scripts\python.exe experiments/answer_quality_trial.py run --input evaluation/private/answer-quality-plan-2026-11-23.json --output evaluation/private/answer-quality-responses-2026-11-23.json
```

Do not rerun these as part of this task: its ten-response budget is exhausted. Under a future separately authorized budget, use new output filenames; existing output paths are refused. Preparation needs the saved capture and annotations. Run validates the protected source and corpus fingerprints; an altered corpus/source requires a separately documented experiment. Generation requires the existing environment and local Ollama model. Private source text is intentionally absent from a fresh clone. Algorithm/settings reproduction does not guarantee identical stochastic responses.

## Recommendation and limits

Do not promote the candidate. It improves supported explanation and directness in these examples, but the no-unsupported-claims objective fails on a previously clean multipart answer. Next design a narrower candidate emphasizing explanation already present in evidence and refusal only for an identified missing part. Include the observed multicore and bus/star failures plus historical q08 in a future approved test. Do not tune this trial or present another run on these questions as independent validation. A broader, independently reviewed held-out test would be needed before a general reliability claim.
