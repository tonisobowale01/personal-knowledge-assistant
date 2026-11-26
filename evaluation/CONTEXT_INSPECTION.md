# Context inspection

Ash sends complete passages with little organization. Repeated headings and unrelated sections do **not** explain every incomplete answer. First test clearer passage boundaries and source labels, preserving all evidence.

## How notes reach the model

**Context** is evidence supplied alongside the question. Ash joins up to five full passages with blank lines inside the answer instructions. Recent conversation follows for follow-up references. Ollama receives this input and streams an answer.

File/page information returns separately for interface citations. The model receives no passage IDs or file/page labels. There is no shortening, duplicate removal, or explicit input-size budget. The model window holds 8,192 tokens—text pieces shared by input and output.

## What the saved data shows

Sizes exclude instructions, question, history, and output. Token estimates assume four characters per token; actual counts differ.

| Saved group | Nonempty requests | Median context characters | Rough median tokens |
| --- | ---: | ---: | ---: |
| Development, existing selector | 62/71 | 2,984 | 746 |
| Validation, existing selector | 15/16 | 3,403 | 851 |
| Validation, `bounded_020` | 15/16 | 3,728 | 932 |

The largest validation context was 9,828 characters, roughly 2,457 tokens. Overflow is not demonstrated.

Confirmed examples:

- **Bridge/router:** the needed 1,686-character passage begins with “Hybrid Topology.” Its MAC-address fact appears about 600 characters in. A saved answer overlooked it despite receiving it.
- **FCFS:** its definition and scheduling rules are already in the first passage. Other passages add SJF, Round Robin, and metrics. The acronym-only answer therefore was not caused by missing evidence or a late definition.
- **Multicore:** the relevant 209-character passage comes fifth after virtualization and clustering. The notes say communication is more efficient; the answer's broader efficiency claim cannot be explained by absent evidence.
- **Bus/star:** tree and hybrid sections precede the requested topology descriptions. Token-ring/FDDI text, diagram captions, and URLs add distractions.

No identical whole-passage duplicates were found. Repeated long lines account for about 4–8% of measured line characters across the larger groups, often headings. Database metadata is not dumped into the prompt; excess metadata is not the problem.

## Ranked recommendations

Benefits are predictions, not measured improvements.

| Priority | Narrow change | Expected benefit | Difficulty / regression risk |
| --- | --- | --- | --- |
| 1 | Label passage boundaries with source file/page; retain text and order | Clearer attribution and separation | Low / low |
| 2 | Normalize surplus blank lines and extraction whitespace | Modest input reduction | Low / low if tables remain intact |
| 3 | Extract complete relevant sections with source mapping | Potentially largest distraction reduction | Medium / higher: may omit multipart evidence |

**Test recommendation 1 first.** It preserves evidence but adds text. Context processing contributed substantially to saved waits; caching, model load, and output length also matter. No speed or accuracy improvement is established. No production changes or model calls were made.

[Measurement details](CONTEXT_INSPECTION_DETAILS.md).
