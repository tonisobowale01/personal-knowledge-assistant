# Heading-prefix correction — October 28, 2026

## Reproduced failure

The system-call categories were correctly extracted and indexed on pages 10–12 of the System Services lecture. For “Give me 3 different types of system calls,” those passages ranked 1–3 in the semantic candidates; for “Mention the types of system calls,” they ranked 2–4. This held under both All courses and Operating Systems.

The first-two-line selector dropped all three passages. Their first lines were a course/document prefix and a broad section title; “Types of system calls” appeared on line three. Less relevant passages with “System Calls” in their first two lines displaced the list. The initial search and best-distance gate were not the cause.

## Compared policies

A read-only comparison covered 40 distinct question/course/history combinations from the answer, baseline, and issue fixtures plus focused system-call/deadlock questions. It compared the existing selector, plain semantic top five, a first-four-line hint, and a policy retaining three semantic candidates before filling two heading-selected slots.

All policies retained the same 24 recorded reference hits across those cases; no individual case lost a recorded reference hit with the four-line version. Many issue fixtures have qualitative expectations rather than reference-page annotations, so this does not establish their answer correctness. The four-line version changed the ordered source selection in 15 of 40 cases. Selected passages and their order were unchanged for the earlier three deadlock phrasings.

Plain semantic ranking recovered the system-call evidence but did not preserve every earlier deadlock selection. The four-line hint recovered the system-call lists while preserving those focused deadlock selections, so it was chosen as the smallest correction. This comparison does not establish that four lines is optimal for other documents.

## Applied change

The heading hint considers the first four text-bearing lines rather than two. Numeric-only and blank lines remain excluded. The bounded rule contains no system-call keywords, canned answers, or question-specific exceptions. It still uses one embedding call, one semantic query over up to 20 candidates, the same distance gate, and five full passages. Model, prompt, history handling, corpus, and ingestion were not changed by this correction.

## Actual answer checks

Two local-model checks reproduced the saved preceding user/assistant history when present, without saving new messages:

- “Give me 3 different types of system calls” returned process control, file management, and communications.
- “Mention the types of system calls” returned process control, file management, device management, information maintenance, communications, and protection.

Both answers are supported by the retrieved list. This is two targeted checks, not a full answer benchmark, independent evaluation, or a speed measurement. Other omissions, invented claims, and ambiguous references remain possible. No claim of general accuracy improvement or speed preservation is made.

## Evidence and reproduction

- `.run/selector_prefix_trial.json`: private candidate/passage comparison; contains excerpts.
- `.run/selector_prefix_answers.json`: private targeted outputs and timing records.
- `benchmarks/retrieval_before_prefix_fix.py`: frozen pre-correction selector.
- `experiments/check_selector_prefixes.py`: read-only evidence comparison; run from the project root with Ollama active and the original documents indexed.
- `tests/test_retrieval.py`: generic course-prefix and bounded-window regression checks.
- `tests/issue_cases.json`: the two reported questions and review expectations.

Run `python experiments/check_selector_prefixes.py` from the repository root using the project's virtual environment. It queries the current corpus and current fixtures, so results can differ after documents or fixtures change. It does not generate answers, reindex documents, or update saved chats. The original baseline reports remain unchanged.
