# Optional CPU inference threads

Ash leaves Ollama's thread selection unchanged by default. To request four CPU inference
threads, set this before starting the backend from the same PowerShell window:

```powershell
$env:ASH_OLLAMA_THREADS = "4"
```

Use `"8"` to request eight threads, provided the machine reports at least eight logical CPUs.
Restart an already running backend to inherit a changed environment setting. Disable the
override by removing it, then restarting:

```powershell
Remove-Item Env:ASH_OLLAMA_THREADS -ErrorAction SilentlyContinue
```

The value must be a decimal whole number from 1 through the logical CPU count reported by
Python. Zero, negative, blank, fractional, nonnumeric and larger values fail startup with a
clear configuration error before opening Chroma or initializing the model. Surrounding
whitespace is accepted. If CPU detection is unavailable, the safe maximum is one.
Logical CPUs can include hardware threads; they are not necessarily separate physical cores.

The installed LlamaIndex Ollama integration merges `additional_kwargs` into model options
and passes those options to its streaming `client.chat` call. Ash uses `num_thread` there;
the installed Ollama client's options type supports that integer field. Tests exercise the
real installed wrapper with a stubbed HTTP client, so no inference is required to verify
forwarding. When unset, Ash passes no `num_thread` option.

This changes only answer-model inference thread count. It does not change the embedding
model or its options, retrieval, passage count, prompt, context formatting, the 8192-token
window, sampling settings, or API responses. Existing performance diagnostics remain active.
See [timing instructions](PERFORMANCE_DIAGNOSTICS.md) for the backend log and metric definitions.

More threads are not automatically faster: physical-core count, memory bandwidth, thermals,
and other programs can affect CPU inference. No quality or speed improvement is established
by configuration-forwarding tests.

## Performance comparison status

No live model-generation requests were made for this change. A reliable default/four/eight
comparison needs equivalent prompt-cache and model-load states. Three consecutive requests
with an identical saved prompt can reuse earlier prompt computation; that would confound the
prompt-processing bottleneck with thread count. This task does not reset or unload a user's
running models or add benchmark/cache-control infrastructure. The three-request allowance is
therefore unused, and no measured speed improvement is claimed.

The practical next step is a separately controlled comparison of four versus default/eight
using the existing diagnostic durations, after establishing equivalent cache/load conditions.
Do not change the default on the basis of a faster cached follow-up. Configuration support
does not demonstrate answer quality, server-side scheduling, or a particular actual worker
count; those require live observations.
