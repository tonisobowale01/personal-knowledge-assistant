# Answer quality trial

Ash sometimes finds useful notes but gives short or awkward explanations. One alternative prompt improved the FCFS explanation and Wagner reply, but introduced an unsupported claim and unnecessary refusal. **Keep the production prompt unchanged.**

## What we tested

A **prompt** is the instruction given to the answer model. The alternative asked for direct, plain-English explanations, coverage of every requested part, correct attachment of facts to subjects, and no commentary about question wording. It also prohibited adding details absent from the notes.

We reused saved `bounded_020` passages, where headings have limited influence on passage order. Both prompts received identical passages, questions, history, and model settings: five questions, ten completed responses, no retries. Retrieval, database, and production prompt remained unchanged.

## What happened

| Question | Existing prompt | Alternative |
| --- | --- | --- |
| What is FCFS? | Only expanded the acronym | Explained arrival order and non-preemptive scheduling: a running process keeps the CPU |
| Virtualization, cluster recovery, and multicore contents | Covered all three topics using the notes | Covered all three, but broadened efficient communication into general system efficiency |
| What did Wagner do or believe? | Resolved “he,” but opened with “Based on the context” | Answered directly; repeated “visionary” |
| Compare bus and star networks | Covered required facts, then added a misleading routing description and unsupported comparisons | Covered required facts without those additions, but ended with an unnecessary refusal |
| Photosynthesis in Operating Systems notes | Appropriately refused | Appropriately refused |

**Grounding** means that the supplied notes support a claim. A plausible statement can still fail this check.

| Separate measure | Existing | Alternative | Better direction |
| --- | --- | --- | --- |
| No clear factual errors | 4/5 (80%) | 5/5 (100%) | Higher |
| All requested information covered | 4/5 (80%) | 5/5 (100%) | Higher |
| Direct, natural reply without boilerplate or stray refusal | 3/5 (60%) | 4/5 (80%) | Higher |
| Answers containing unsupported additions | 1/5 (20%) | 1/5 (20%) | Lower |

These are assistant-authored judgments, not independent review. Neither Wagner response reproduced the earlier criticism of question wording, so that fix remains unproven. The alternative's multicore claim was unsupported, rather than demonstrated false. Its network refusal was a new regression.

Median completion time was 50.3 seconds versus 51.1; median first text was 37.2 versus 44.1 seconds. Five unrepeated pairs cannot establish a speed difference.

## What This Teaches Us About RAG

Finding useful passages and writing a reliable answer are separate steps. Better instructions can recover omitted explanations while also encouraging extra claims. Completeness, factual accuracy, grounding, and style therefore need separate checks.

## Decision

**Do not implement this alternative yet.** Preserve `bounded_020`. Next, test a narrower revision targeting supported explanations and refusal placement under a separately approved budget. This trial does not establish general reliability.

[Technical details and reproduction instructions](ANSWER_QUALITY_TRIAL_DETAILS.md).
