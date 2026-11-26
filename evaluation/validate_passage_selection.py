"""Frozen-selector validation: read-only snapshot capture, then paired actual answers."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.frozen_bounded_heading_020 import POLICIES, select
from evaluation.experiment_passage_selection import tree_hash
from app.retrieval import retrieve


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False,
                               default=lambda x: type(x).__name__) + '\n', encoding='utf-8')


def frozen():
    manifest = read(ROOT / 'evaluation/passage_selection_validation_freeze.json')
    for p, h in manifest['sha256'].items():
        if sha(ROOT / p) != h:
            raise ValueError('Frozen source changed: ' + p)
    return manifest


def capture(args):
    import chromadb
    import ollama
    manifest = frozen()
    fixture = read(args.cases)
    if fixture['candidate_freeze_sha256'] != sha(ROOT / 'evaluation/passage_selection_validation_freeze.json'):
        raise ValueError('Fixture predates a different freeze')
    previous = read(ROOT / 'evaluation/private/selection-capture-2026-11-23.json')
    db = ROOT / 'chroma_db'
    before = tree_hash(db)
    if before != previous['index_sha256']:
        raise ValueError('Index changed since development capture; refusing mixed-corpus validation')
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(), fixture_sha256=sha(args.cases),
                  freeze_sha256=sha(ROOT / 'evaluation/passage_selection_validation_freeze.json'),
                  experiment_sha256=sha(Path(__file__)), frozen_manifest=manifest,
                  index_sha256=before, corpus=previous['corpus'], rows=[])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ash-validation-', ignore_cleanup_errors=True) as folder:
        snapshot = Path(folder) / 'chroma'
        shutil.copytree(db, snapshot)
        if tree_hash(db) != before or tree_hash(snapshot) != before:
            raise RuntimeError('Index changed during copy')
        collection = chromadb.PersistentClient(path=str(snapshot)).get_collection('test_notes')
        client = ollama.Client(timeout=60)
        report['models'] = client.list().model_dump(mode='json')
        old_models = {m['model']: m['digest'] for m in previous['models']['models']}
        new_models = {m['model']: m['digest'] for m in report['models']['models']}
        if old_models.get('nomic-embed-text:latest') != new_models.get('nomic-embed-text:latest'):
            raise ValueError('Embedding model changed')
        report['embedding_calls'] = 0
        def embed(q):
            report['embedding_calls'] += 1
            return client.embed(model='nomic-embed-text', input=q)['embeddings'][0]
        for c in fixture['cases']:
            result = retrieve(c['question'], c['course'], collection, embed,
                              history=[SimpleNamespace(**m) for m in c['history']])
            policies = {}
            for policy in POLICIES:
                start = perf_counter()
                selected = select(result['candidates'], result['queries'][0], policy)
                ms = (perf_counter() - start) * 1000
                ids = {p['id'] for p in selected}
                covered = [bool(ids.intersection(u['passage_ids'])) for u in c['required_units']]
                policies[policy] = dict(passages=selected, selection_ms=ms,
                                        covered_units=covered,
                                        sufficient=all(covered) if c['answerable'] else None)
            if [p['id'] for p in policies['current']['passages']] != [p['id'] for p in result['passages']]:
                raise AssertionError('Current selector replay differs from production')
            report['rows'].append(dict(case=c, retrieval=result, policies=policies))
            save(args.output, report)
            print(c['id'], {p: v['sufficient'] for p, v in policies.items()}, flush=True)
        report['live_index_unchanged'] = tree_hash(db) == before
        save(args.output, report)
        if not report['live_index_unchanged']:
            raise RuntimeError('Live index changed during capture')


def answer_one(rag, row, policy):
    c = row['case']
    retrieval = {**row['retrieval'], 'passages': row['policies'][policy]['passages']}
    history = [SimpleNamespace(**m) for m in c['history']]
    # Replace only the retrieval result inside this process. Production code/prompt are executed unchanged.
    with patch.object(rag, 'retrieve', return_value=retrieval):
        prompt, _, _, passages, _ = rag.prepare_evidence(c['question'], c['course'], history)
        context = '\n\n'.join(p['text'] for p in passages)
        start = perf_counter()
        answer = dict(case_id=c['id'], policy=policy, status='error', prompt=prompt,
                      prompt_sha256=hashlib.sha256((prompt or '').encode()).hexdigest(),
                      context_ids=[p['id'] for p in passages],
                      prompt_template=prompt.replace(context, '<FROZEN_CONTEXT>', 1) if prompt and context else prompt)
        try:
            for event in rag.stream_question(c['question'], c['course'], history):
                if event['type'] == 'done':
                    answer.update(status='completed', result=event)
        except Exception as exc:
            answer['error'] = str(exc)
        answer['wall_seconds'] = perf_counter() - start
        return answer


def answers(args):
    import chromadb
    import ollama
    frozen()
    capture = read(args.input)
    if capture.get('live_index_unchanged') is not True:
        raise ValueError('Capture was not validated')
    # app.rag normally opens the live collection at import. Supply an inert handle instead.
    inert_client = SimpleNamespace(get_or_create_collection=lambda **kw: None)
    with patch.object(chromadb, 'PersistentClient', return_value=inert_client):
        from app import rag
    models = ollama.Client(timeout=30).list().model_dump(mode='json')
    prior = {m['model']: m['digest'] for m in capture['models']['models']}
    current = {m['model']: m['digest'] for m in models['models']}
    if not prior.get('llama3.2:3b') or prior['llama3.2:3b'] != current.get('llama3.2:3b'):
        raise ValueError('Answer-model digest changed')
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(), capture_sha256=sha(args.input),
                  experiment_sha256=sha(Path(__file__)), freeze_sha256=capture['freeze_sha256'],
                  settings=dict(model=rag.llm.model, context_window=rag.llm.context_window,
                                timeout=rag.llm.request_timeout, temperature='application default',
                                seed='not fixed', output_cap='application default'),
                  protocol='One actual answer per selector per case; alternating first selector. No warm-up/unload or controlled prefix cache. Only context selection differs. No saved chats or DB access during generation.',
                  models=models, rows=[])
    if args.resume_from:
        previous = read(args.resume_from)
        if previous['capture_sha256'] != sha(args.input) or previous['freeze_sha256'] != report['freeze_sha256'] or previous['settings'] != report['settings']:
            raise ValueError('Resume input/settings do not match frozen run')
        previous.update(resume_parent_sha256=sha(args.resume_from), resumed_utc=datetime.now(timezone.utc).isoformat(),
                        resume_experiment_sha256=sha(Path(__file__)))
        report = previous
    args.output.parent.mkdir(parents=True, exist_ok=True)
    save(args.output, report)
    for number, row in enumerate(capture['rows']):
        order = POLICIES if number % 2 == 0 else tuple(reversed(POLICIES))
        pair = next((p for p in report['rows'] if p['case_id'] == row['case']['id']), None)
        if pair is None:
            pair = dict(case_id=row['case']['id'], order=list(order), answers={})
            report['rows'].append(pair)
        if pair['order'] != list(order):
            raise ValueError('Recorded pair order changed')
        for policy in order:
            if policy in pair['answers']:
                continue  # Preserve successful answers and errors; retries are a separate protocol.
            result = answer_one(rag, row, policy)
            pair['answers'][policy] = result
            save(args.output, report)
            print(json.dumps(dict(case_id=row['case']['id'], policy=policy, status=result['status'],
                                  seconds=round(result['wall_seconds'], 2)), ensure_ascii=True), flush=True)
        templates = [a['prompt_template'] for a in pair['answers'].values()]
        if templates[0] != templates[1]:
            raise AssertionError('Answer instructions/history/question differ beyond context')
    report['completed'] = True
    report['live_index_unchanged_after_answers'] = tree_hash(ROOT / 'chroma_db') == capture['index_sha256']
    frozen()
    save(args.output, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('capture', 'answers'))
    parser.add_argument('--cases', type=Path, default=ROOT / 'tests/passage_selection_validation_cases.json')
    parser.add_argument('--input', type=Path)
    parser.add_argument('--resume-from', type=Path, help='Copy a matching interrupted answer trace to a NEW output and request only missing responses')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists; choose a fresh path')
    if args.resume_from and args.mode != 'answers':
        parser.error('--resume-from is only for answers')
    {'capture': capture, 'answers': answers}[args.mode](args)


if __name__ == '__main__':
    main()
