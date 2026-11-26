# Ash documentation

Start with the [project README](../README.md) for setup and current behavior, or [evaluation](../evaluation/README.md) for measured results and their limits. These guides record different stages of development; follow the current README when historical instructions differ.

## Current feature and implementation notes

- [v0.1 release checklist and verification limits](V0_1_RELEASE.md)
- [Response progress and cancellation](CHAT_GENERATION.md)
- [Performance diagnostics](PERFORMANCE_DIAGNOSTICS.md)
- [CPU thread configuration](OLLAMA_THREADS.md)
- [Structured context](CONTEXT_FORMAT.md)
- [Conservative compact context](CONTEXT_SIZE.md)
- [Passage-selection configuration](PASSAGE_SELECTION.md)
- [Document chunking](CHUNKING.md)
- [Document previews](DOCUMENT_PREVIEWS.md)
- [Streaming and CPU measurements](STREAMING.md)
- [Historical version-one acceptance](V1_RELEASE.md)
- [Cleanup review and preserved files](CLEANUP_REVIEW.md)

## Historical decisions and experiments

- [Answer benchmark and review process](ANSWER_BENCHMARK.md)
- [Return to the simple baseline](BASELINE_RESET.md)
- [Earlier retrieval changes](RETRIEVAL.md)
- [Compact-context experiment](COMPACT_CONTEXT.md)
- [Context-window experiment](CONTEXT_TEST.md)
- [Follow-up context fix](FOLLOWUP_FIX.md)
- [Grounded-comparison experiment](GROUNDED_COMPARISONS.md)
- [Reported issues and follow-up work](ISSUES_FOLLOWUP.md)

Original raw outputs remain ignored at the repository root or in `.run/`. No historical report is evidence that the present version has perfect answer accuracy.
