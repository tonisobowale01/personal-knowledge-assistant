# Backend performance diagnostics

Timings are logged at INFO level through `uvicorn.error`. View the backend console when
running Uvicorn manually, or `.run/backend.stderr.log` when using `Start-Ash.ps1`.
Restart the backend to load the new code. Search for `Performance` to find the measurements:

```powershell
Get-Content .run/backend.stderr.log -Tail 100 -Wait | Select-String 'Performance'
```

```text
Performance retrieval: embedding=0.120s document_search=0.015s total=0.140s candidates=20 passages=5
Performance preparation: context_prompt=0.001s context_chars=3000 prompt_chars=3200
Performance generation: first_text=25.000s
Performance generation: total=40.000s completed=True first_text=25.000s ollama_load=0.050s ollama_prompt_eval=24.800s ollama_generation=15.000s
```

Numbers above are illustrative, not benchmark results. Embedding measures the question-embedding
call. Document search measures the Chroma query, including returning documents and metadata.
Retrieval total includes both plus query preparation, candidate construction and selection;
do not add it to its component measurements. Context/prompt preparation includes formatting,
source-list construction and conversation assembly after retrieval.

First text is measured from the generation call until the first nonempty streamed text chunk,
not an exact tokenizer-level first-token event or browser display time. It is logged immediately.
Generation total includes loading, processing the prompt and streaming the answer. Ollama's
own load, prompt-evaluation and generation durations are converted from nanoseconds to seconds;
missing fields display `n/a`, while a reported zero remains zero. Do not add provider durations
to generation total. These logs do not change the API's existing timing fields.

Failed or interrupted generation logs elapsed time and completion status; provider durations
may be unavailable. A no-evidence refusal logs that no model call was needed. Earlier
embedding/search failures still propagate normally; there is no completed retrieval timing
line for those failures. No document text, filenames, prompts, questions, answers or history
are included in these diagnostic messages. Concurrent requests can interleave log lines;
for a clean initial diagnosis, inspect one request at a time.

Wall timings may include network, scheduling and streaming-consumer delays. They do not
measure browser rendering or establish a speed improvement. Next, inspect the slowest stage
on ordinary use: if model loading dominates, investigate keeping the model resident; if prompt
evaluation dominates, test conservative context-whitespace cleanup without dropping evidence.
Neither optimization is implemented by this diagnostics change.
