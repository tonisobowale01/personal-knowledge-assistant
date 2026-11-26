# Configurable passage selection

Ash keeps the existing heading-first selector as its default. The optional `bounded_020` selector reuses the evaluated maximum heading adjustment of `0.20`.

Semantic search finds passages similar in meaning to your question. A heading hint counts matching words near the beginning of each passage. The default sorts by that heading count first. The optional selector starts with semantic distance and gives heading matches a limited advantage, helping strong meaning matches survive even when their headings are weak.

## Enable the optional method

In PowerShell, from the Ash folder:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Stop-Ash.ps1
$env:ASH_PASSAGE_SELECTOR = "bounded_020"
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-Ash.ps1
```

## Return to the original method

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Stop-Ash.ps1
$env:ASH_PASSAGE_SELECTOR = "current"
powershell -NoProfile -ExecutionPolicy Bypass -File .\Start-Ash.ps1
```

An unset setting also uses `current`. These settings apply to processes started from that PowerShell window; they do not permanently edit your Windows environment. Stop and restart the backend when changing the setting, because the startup helper otherwise reuses a healthy running backend. For manual startup, set the same variable before launching Uvicorn. No `.env` loader or new dependency is required.

Only `current` and `bounded_020` are accepted. A typo raises a configuration error before embedding or searching.

Both modes keep the same course filter, one embedding call, one semantic search over up to 20 candidates, best-distance cutoff of `1.1`, and five full passages. Text and metadata are retained. Answer instructions and models are unchanged. No re-indexing is needed.

The [validation report](../evaluation/PASSAGE_SELECTION_VALIDATION.md) records the limits: better evidence did not guarantee complete answers, and one candidate request timed out. This switch does not fix those answer-generation problems or establish a speed improvement.

The pre-integration retriever is preserved in `benchmarks/retrieval_before_configurable_selector.py` for historical fingerprint tests. Original evaluation reports and their freeze manifest remain unchanged.
