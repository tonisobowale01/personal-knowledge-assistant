"""Two-request smoke check with saved passages; no retrieval/index access or retries."""
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import chromadb
    from app.retrieval import select_passages
    from app.context import context_passages
    from evaluation.experiment_passage_selection import tree_hash
    from evaluation.validate_passage_selection import answer_one

    output = ROOT/'evaluation/private/context-size-check-2026-11-24.json'
    if output.exists():
        raise SystemExit('Results exist. Do not retry or exceed two generation attempts.')
    capture_path = ROOT/'evaluation/private/selection-capture-2026-11-23.json'
    capture = json.loads(capture_path.read_text(encoding='utf-8'))
    row = next(r for r in capture['rows'] if r['case']['id'] == 's_bus')
    selected = select_passages(row['retrieval']['candidates'], row['retrieval']['queries'][0], 'bounded_020')
    row['retrieval']['passages'] = selected
    row['policies'] = {mode:dict(passages=selected) for mode in ('full', 'compact')}
    with patch.object(chromadb, 'PersistentClient', return_value=SimpleNamespace(get_or_create_collection=lambda **kw:None)):
        from app import rag
    fingerprint = tree_hash(ROOT/'chroma_db')
    report = dict(question=row['case']['question'], course=row['case']['course'],
        case_id=row['case']['id'], selector='bounded_020', context_format='structured',
        capture_sha256=hashlib.sha256(capture_path.read_bytes()).hexdigest(), index_before=fingerprint,
        expected_points=['Devices share a single main cable/bus.', 'Devices transmit over that shared medium.'],
        settings=dict(model=rag.llm.model, context_window=rag.llm.context_window,
                      request_timeout=rag.llm.request_timeout, additional_kwargs=rag.llm.additional_kwargs,
                      temperature='unchanged default', seed='not fixed'),
        protocol='Exactly one attempt per mode; full first, compact second. Identical saved five passages/question; only whitespace differs. No warm-up, model unload, retries, embeddings, or DB access. Cache/load effects uncontrolled; descriptive smoke check only.',
        attempts_started=0, rows=[])
    def save():
        output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    save()
    for mode in ('full', 'compact'):
        with patch.dict(os.environ, {'ASH_CONTEXT_FORMAT':'structured','ASH_CONTEXT_SIZE':mode}):
            prepared = context_passages(selected)
            context = rag.format_context(prepared)
            report['attempts_started'] += 1
            save()
            answer = answer_one(rag, row, mode)
            # The older helper assumes plain full text when removing context; fix its trace only.
            answer['prompt_template'] = answer['prompt'].replace(context, '<FROZEN_CONTEXT>', 1)
            entry = dict(mode=mode, context_characters=len(context),
                         passage_characters=sum(len(p['text']) for p in prepared),
                         prompt_characters=len(answer['prompt']), answer=answer)
            report['rows'].append(entry)
            save()
            print(json.dumps(dict(mode=mode, status=answer['status'],
                                 timings=answer.get('result',{}).get('timings',{})),ensure_ascii=True),flush=True)
    assert report['rows'][0]['answer']['prompt_template'] == report['rows'][1]['answer']['prompt_template']
    report.update(completed=True,index_after=tree_hash(ROOT/'chroma_db'))
    assert report['index_after'] == fingerprint
    save()


if __name__ == '__main__':
    main()
