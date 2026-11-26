"""Offline descriptive context inspection. No application imports, model or database calls."""
import hashlib
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


def summarize(rows):
    sizes = [len('\n\n'.join(p['text'] for p in ps)) for ps in rows]
    nonempty = [n for n in sizes if n]
    repeated = total = duplicate_passages = 0
    for passages in rows:
        seen_lines, seen_texts = set(), set()
        for p in passages:
            text = p['text']
            duplicate_passages += text in seen_texts
            seen_texts.add(text)
            for line in text.splitlines():
                line = ' '.join(line.split())
                if len(line) < 12:
                    continue
                total += len(line)
                if line in seen_lines:
                    repeated += len(line)
                seen_lines.add(line)
    return dict(requests=len(rows), nonempty=len(nonempty),
                context_characters_min=min(nonempty), context_characters_median=median(nonempty),
                context_characters_max=max(nonempty),
                rough_median_tokens_characters_divided_by_four=median(nonempty)/4,
                duplicate_whole_passages=duplicate_passages,
                repeated_normalized_line_characters=repeated, eligible_line_characters=total,
                repeated_line_character_percent=100*repeated/total)


def inspect():
    paths = ['evaluation/private/selection-capture-2026-11-23.json',
             'evaluation/private/selection-validation-capture-2026-11-23.json',
             'evaluation/private/answer-quality-plan-2026-11-23.json',
             'evaluation/private/answer-quality-responses-2026-11-23.json']
    development, validation, plan, answers = map(read, paths)
    groups = {'development_saved_current': [r['retrieval']['passages'] for r in development['rows']],
              'prompt_trial_bounded_020': [r['retrieval']['passages'] for r in plan['rows']]}
    for policy in ('current', 'bounded_020'):
        groups['validation_' + policy] = [r['policies'][policy]['passages'] for r in validation['rows']]
    examples = []
    for row in plan['rows']:
        pair = next(r for r in answers['rows'] if r['case_id'] == row['case']['id'])
        current = pair['answers']['current']
        examples.append(dict(case_id=row['case']['id'],
                             passage_characters=[len(p['text']) for p in row['retrieval']['passages']],
                             context_characters=len('\n\n'.join(p['text'] for p in row['retrieval']['passages'])),
                             current_prompt_characters=len(current['prompt']),
                             saved_current_timings=current['result']['timings']))
    return dict(method='Saved text only; no model tokenizer. Four characters per token is a rough English heuristic, not an Ollama token count. Nonempty-only size summaries. Exact normalized line repeats >=12 characters within each request; not a safe deletion budget. Groups overlap and must not be pooled.',
                sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths},
                production_sha256={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest()
                                   for p in ['app/rag.py','app/retrieval.py','app/chunking.py']},
                groups={name:summarize(rows) for name,rows in groups.items()}, examples=examples)


if __name__ == '__main__':
    print(json.dumps(inspect(), indent=2, ensure_ascii=True))
