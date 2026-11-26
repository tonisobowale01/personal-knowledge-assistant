# Ash Passage Selection: Finding the Right Five Passages

Ash sometimes found the right information in its search results, then left it out of the five passages sent to the answer model. We tested whether changing how Ash chooses those five passages would keep more complete evidence.

The main problem was that matching words near the top of a passage could outweigh a much better match to the question's meaning. A **bounded heading bonus**, which limits how much those words can influence the order, performed best in this experiment. It supplied the annotated facts for **45 of 45 answerable questions**, compared with **42 of 45** for the current method. It recovered all three known omissions and preserved completeness on the existing regression questions.

This is promising development evidence, not a 100% answer-accuracy result. The strongest bonus setting was identified after comparing this familiar test set, and we did not generate or grade new answers. **Next, freeze that setting and test new question families before changing production.** Production behavior and the live ChromaDB collection remain unchanged.

## 1. Where this problem happens in RAG

**Retrieval-augmented generation (RAG)** gives an answer model relevant information from documents instead of asking it to answer from memory alone. Ash's process has several separate steps:

1. Search the notes for up to 20 candidate passages. A **passage** is a stored chunk of document text; a **candidate** is a passage the search might use.
2. Rank those candidates and select five.
3. Put those five passages in the model's **context**: the information supplied alongside the question.
4. Generate an answer from that context.

Our experiment changes only the choice in step 2, in separate experimental code. A search can succeed at step 1 while context selection fails at step 2. For example, finding the page with all four deadlock conditions does not help if Ash sends the model five other pages.

**Passage sufficiency** means that the selected passages contain all the facts needed for the expected answer. For a bus-versus-star comparison, a bus definition alone is insufficient: the context also needs the star structure and the requested failure behavior. Sufficiency concerns the whole selected set, not whether one page mentions the topic.

## 2. What the current selector gets wrong

**Semantic ranking** orders passages by similarity to the question's meaning. Ash represents text numerically and compares distances: a smaller distance indicates a closer match under the existing embedding model. This is a similarity signal, not a probability that the passage answers the question.

Ash then counts question-word matches in each passage's first four text-bearing lines. Those lines act as an approximate heading. The current selector sorts by that count first and uses semantic distance only to break ties. There is no limit on how much a heading match can override semantic order.

The three known failures show the consequence. A position of 1 means first in the list; Ash keeps only positions 1–5.

| Question's needed evidence | Position in semantic search | Position after current heading sort | Position with the strongest bounded bonus |
| --- | ---: | ---: | ---: |
| A peer node can request and provide services | 2 | 13 — omitted | 3 — included |
| Categories of system calls | 3 | 7 — omitted | 5 — included |
| The complete four-condition deadlock explanation | 1 | 8 — omitted | 1 — included |

For the peer question, the right OS page lists computing environments before explaining peer-to-peer roles. Its first four lines have no matching query terms. Less useful pages with “service” near the beginning move ahead of it.

For system-call categories, overview pages match broad words such as “operating,” “system,” and “program.” They displace the more useful category lists. For the deadlock paraphrase, passages about resource requests, recovery, or detection have more matching words near the beginning than the complete conditions page. These were selection failures: the required evidence was already among the candidates.

## 3. How we tested alternatives

First, we reused the existing fixtures and saved search results. We expanded the comparison to **71 requests**: 45 answerable questions and 26 requests without a complete answer in the selected course. They include Networking, Operating Systems, Music, All courses, definitions, comparisons, multipart questions, and eight follow-ups.

We reused **49 saved candidate lists**. Only the 22 missing requests needed fresh retrieval, using a temporary copy of the same index. The existing system-call, deadlock, and follow-up questions and histories were preserved. This was broader than the three known failures.

Second, we annotated the facts each answerable question needed and the passages that supply them. For example, the multipart OS question needs virtualization, clustering, and multicore evidence. Finding only two of those three does not count as complete. These are assistant-authored development labels, not independent human grading. For the deadlock cases, we conservatively require the explicit complete four-condition explanation; a shorter circular-wait explanation could still be useful.

Third, each method chose five passages from the **same candidates**. The course filter, distance acceptance rule, document text, answer model, and answer prompt stayed fixed.

| Method | What it does differently | Why test it? |
| --- | --- | --- |
| Current heading-first method | Heading-word count decides order before semantic distance. | Provides the comparison point. |
| Semantic-only ranking | Keeps the five closest matches by meaning. | Tests whether the heading sort is causing avoidable omissions. |
| Bounded heading bonuses | Starts with semantic distance and gives heading matches a limited advantage. | Keeps useful heading information without allowing it to dominate every other signal. |
| Lightweight full-passage reranking | Scores matching words throughout each passage, then combines that order with semantic order. | Tests whether useful evidence below the heading can help selection without another model. |

**Reranking** means taking an existing search result list and scoring it again before choosing the final passages. The lightweight reranker gives less importance to common words and accounts for passage length. It adds no model calls or dependencies. We tested three heading-bonus limits and three mixtures of semantic and word-based ranking; the exact settings are in the [technical appendix](PASSAGE_SELECTION_APPENDIX.md).

## 4. What happened

Higher completeness is better. A **regression** here means a question whose evidence was complete under the current selector became incomplete under an alternative. These counts concern selected evidence, not generated answers.

| Method | Questions with complete selected evidence | Previously complete questions made incomplete |
| --- | ---: | ---: |
| Current heading-first method | 42/45 (93.3%) | Comparison point |
| Semantic-only ranking | 43/45 (95.6%) | 2/42 (4.8%) |
| Bounded heading bonus, smaller tested limits | 44/45 (97.8%) | 1/42 (2.4%) |
| Bounded heading bonus, largest tested limit | **45/45 (100% in this set)** | **0/42 (0%)** |
| Full-passage reranking, strongest observed mixture | 43/45 (95.6%) | 2/42 (4.8%) |

Every alternative recovered the three original omissions. That alone would have been an incomplete reason to choose one: several also lost older successes.

The strongest bounded bonus preserved the evidence for both historical system-call questions, all three historical deadlock questions, all eight follow-ups, and all 21 answerable questions added from the older fixtures. Its maximum advantage was `0.20` distance units, scaled by the fraction of question terms matched near the passage's beginning. That number is a tested setting, not “20% confidence.”

### Concrete failures and regressions

- **Semantic-only:** “what are the conditions for deadlocks to happen” lost the complete conditions page, which was semantic result 9. It selected definition, prevention, and handling material instead. The older “what four conditions are necessary…” question also became incomplete. Removing heading help entirely fixed the new paraphrase but weakened these older phrasings.
- **Smaller bounded bonuses:** both recovered the three original omissions, but did not give the complete conditions page enough help for the natural-language deadlock question. The larger tested bonus retained that page while still recovering the new paraphrases.
- **Full-passage reranking:** every tested mixture lost completeness on at least two previously successful deadlock questions. One mixture also dropped the bus-cable failure evidence from “Compare bus and star topologies.” It kept related topology passages, but lacked a required comparison fact. The extra word matching did not reliably identify the most complete explanation.

### Were the individual passages more relevant?

We separately counted passages annotated as supplying at least one required fact. Higher counts are better, but a passage can supply one fact while leaving the rest of the answer unsupported.

| Method | Passages supplying a required fact, out of 225 selected for answerable questions |
| --- | ---: |
| Current | 60/225 (26.7%) |
| Semantic-only | 59/225 (26.2%) |
| Strongest bounded heading bonus | 61/225 (27.1%) |
| Strongest observed full-passage mixture | 61/225 (27.1%) |

The improvement was mainly **covering the missing facts in the right questions**, not filling every context slot with directly useful text. Many remaining passages were related background. These are counts against our explicit supporting-passage labels; they are not an independent measurement of semantic precision, and unlisted valid support may exist.

### What about unsupported questions and incomplete answers?

Changing selection did not change which requests passed the existing acceptance rule. **17 of the 26 requests without complete scoped support still received five passages under every method.** Selection completeness and evidence rejection remain separate problems.

No new model answers were generated or graded. The alternative contexts listed above can be incomplete, but we did not observe new generated-answer omissions in this experiment. Earlier answer reviews recorded omitted OS responsibilities and omitted clustering takeover behavior even when relevant notes were supplied. This work does not establish that those answer-generation problems are fixed.

## 5. How much time did selection take?

Lower selection time is better. We repeatedly replayed the saved candidates and varied the order in which methods were timed. The measurements include each method's text scoring.

| Method | Approximate selection time per request |
| --- | ---: |
| Current | 2.05 milliseconds |
| Semantic-only | 0.01 milliseconds |
| Strongest bounded heading bonus | 2.28 milliseconds |
| Strongest observed full-passage mixture | 5.57 milliseconds |

The strongest bounded bonus added about **0.23 milliseconds** to the measured selection step. It requires no extra search, embedding, or answer-model call. The 22 fresh retrievals took about 171 milliseconds at the median, including their existing selection step; that was a separate, single-run diagnostic measurement. We did not measure full answer latency or prove a user-visible speed difference. These times can vary with the machine and runtime state.

## 6. Findings, uncertainty, and recommendation

**What the tests demonstrated:** the heading-first sort can discard highly ranked supporting passages. A limited heading advantage recovered those passages while preserving annotated completeness across this development set. The semantic-only and lightweight word-based alternatives introduced clear regressions. All 61 Python tests passed, including eight new experiment integrity checks.

**What remains uncertain:** the 71 requests share topics and include familiar examples. Labels came from the assistant, and supporting passages were explicitly enumerated rather than independently graded by multiple people. The original calibration subset favored the smaller bonus, which later failed a known deadlock regression. The larger setting is therefore the best observed development candidate, not a winner confirmed on unseen data. We also have no new answer-quality measurements.

**Recommendation:** carry forward the bounded heading approach with the maximum bonus fixed at `0.20`. Before implementation, test it on new question families and independently review the evidence labels. Include multi-topic questions, headings that are missing or misleading, and answers spread across several passages. Then run matched answer checks with the original prompt to see whether improved context actually improves completeness without introducing unsupported claims.

## What This Teaches Us About RAG

- **Retrieval finds possibilities.** Having the correct page among 20 results shows that the index and semantic search can find it.
- **Ranking decides priorities.** A heading rule can help explicit topic questions and hurt paraphrases. A useful signal needs an appropriate limit.
- **Context selection decides what the model can see.** Five related passages can still omit the one fact needed to answer a question. Count coverage of requested facts, not just matching file names or topics.
- **Answer generation is another test.** Complete evidence gives the model an opportunity to answer correctly. It does not guarantee that the model will use every fact or avoid adding unsupported claims.

## Decision

**The bounded heading approach is the recommended next implementation candidate, but it is not ready for production promotion yet.** Freeze the `0.20` setting, confirm it on new question families with reviewed labels, and check actual answers using the unchanged prompt. This experiment is complete; production retrieval, the answer prompt, and the live ChromaDB collection were preserved.
