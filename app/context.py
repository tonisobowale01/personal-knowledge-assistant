"""Conservative answer-context cleanup; never select, summarize or clip evidence."""
import os
from pathlib import Path

CODE_SUFFIXES = {'.py', '.js', '.ts', '.c', '.cpp', '.h', '.java', '.json', '.yaml', '.yml', '.sql'}


def compact_text(text, metadata):
    # Whitespace can carry meaning in code, tables, and preformatted layouts.
    if Path(str(metadata.get('file_name') or '')).suffix.lower() in CODE_SUFFIXES:
        return text
    if any(c in text for c in ('```', '~~~', '\f', '\v')):
        return text
    lines = text.splitlines(keepends=True)
    if any('|' in line or (line.strip() and line.startswith(('    ', '\t'))) for line in lines):
        return text
    nonblank = [i for i, line in enumerate(lines) if line.strip(' \t\r\n\u00a0')]
    if not nonblank:
        return text
    result = []
    blank = False
    for line in lines[nonblank[0]:nonblank[-1] + 1]:
        if line.strip(' \t\r\n\u00a0'):
            result.append(line)  # Keep every substantive line byte-for-byte.
            blank = False
        elif not blank:
            result.append('\r\n' if line.endswith('\r\n') else '\n')
            blank = True
    return ''.join(result)


def context_passages(passages):
    size = os.environ.get('ASH_CONTEXT_SIZE', 'full')
    if size == 'full':
        return passages
    if size != 'compact':
        raise ValueError('ASH_CONTEXT_SIZE must be full or compact')
    return [dict(p, text=compact_text(p['text'], p.get('metadata') or {})) for p in passages]
