# Optional structured context

The default `plain` format joins retrieved passage text with blank lines, exactly as before.
To enable passage boundaries and source labels, set this environment variable before starting
the backend from the same PowerShell session:

```powershell
$env:ASH_CONTEXT_FORMAT = "structured"
```

Restart an already running backend so it inherits the setting. The result looks like:

```text
[Passage 1 | Document: OS.pdf | Page: 7]
<complete original passage text>
[End passage 1]

[Passage 2 | Document: notes.txt | Page: unknown]
<complete original passage text>
[End passage 2]
```

Missing, null, or blank page labels display as `unknown`; page numbers are never inferred.
The original passage text, order, metadata, and returned source citations remain unchanged.
Only the context representation changes; answer instructions, conversation handling, retrieval,
embeddings, and the collection are unchanged. This setting works independently of
`ASH_PASSAGE_SELECTOR`, including `bounded_020`.

To disable, set `$env:ASH_CONTEXT_FORMAT = "plain"` or remove the variable and restart the backend.
Only `plain` and `structured` are accepted; other values raise a configuration error when
formatting context. Labels add some input text. This change has automated integration coverage,
but no new model evaluation establishes an answer-quality or speed benefit.
