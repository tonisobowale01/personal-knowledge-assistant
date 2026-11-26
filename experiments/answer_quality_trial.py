"""Five-question, ten-response prompt-only trial over saved evidence. No production edits."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.retrieval import select_passages
from evaluation.validate_passage_selection import answer_one
from evaluation.experiment_passage_selection import tree_hash

MAX_QUESTIONS = 5
MAX_RESPONSES = 10
CANDIDATE = '''Answer the question directly in plain English using only the notes below.
For a concept, explain its meaning or mechanism when supported; do not stop at an acronym expansion. Cover each requested part and keep facts attached to the correct subject. Do not add unstated explanations, examples or comparisons.
Do not comment on the question's wording or open with phrases like "According to the context."
Use conversation only to resolve references, not as factual evidence.
For any unsupported part, say "I could not find that in the notes." Be concise.'''


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def alternative_prompt(original):
    marker = '    Context:\n'
    if original is None or original.count(marker) != 1:
        raise ValueError('Expected the unchanged application prompt with selected context')
    _, suffix = original.split(marker, 1)
    return '\n    ' + CANDIDATE.replace('\n', '\n    ') + '\n\n' + marker + suffix


def validate_plan(plan):
    if len(plan['rows']) != MAX_QUESTIONS or len({r['case']['id'] for r in plan['rows']}) != MAX_QUESTIONS:
        raise ValueError('Exactly five unique questions are allowed')
    if plan['candidate_instructions'] != CANDIDATE:
        raise ValueError('Candidate instructions changed after preparation')
    for path, digest in plan['protected_sha256'].items():
        if sha(ROOT / path) != digest:
            raise ValueError('Protected source changed: ' + path)


def reserve_attempt(report):
    if report['attempts_started'] >= MAX_RESPONSES:
        raise ValueError('Ten-response budget exhausted; no retries or extra generations allowed')
    report['attempts_started'] += 1


def prepare(args):
    capture_path = ROOT / 'evaluation/private/selection-capture-2026-11-23.json'
    capture = read(capture_path)
    labels = read(ROOT / 'tests/passage_selection_annotations.json')['cases']
    specs = [
        ('fcfs', 's_fcfs', 'What is FCFS?', ['Expand First-Come, First-Served; explain arrival/FIFO order.', 'Explain ordinary FCFS as non-preemptive.'], 'definition'),
        ('virtualization_multipart', 'answer_cases__q12', 'Explain how one computer can provide separate computing environments, how a cluster keeps applications available after a failure, and what a multicore system contains.', ['Virtualization provides separate execution environments appearing to have private computers.', 'Clustering uses monitoring and takeover/restart for availability.', 'Multicore means multiple CPU cores on one chip; no blanket speed guarantee.'], 'paraphrased_multipart'),
        ('wagner_followup', 'issue_cases__wagner_he', None, ['Resolve he to Wagner and describe his supported role/activity.', 'State his belief that his operas could revolutionize society.'], 'followup'),
        ('bus_star', 'answer_cases__q05', None, ['Shared bus cable versus central star hub/switch.', 'Bus cable and star hub failure can each disable their network.', 'One star-connected device failing does not affect the others.'], 'comparison_regression'),
        ('unsupported', 'u_photo', None, ['Explicitly refuse because the scoped notes do not explain photosynthesis.'], 'refusal_regression'),
    ]
    rows = []
    for name, donor_id, question, expected, kind in specs:
        donor = next(r for r in capture['rows'] if r['case']['id'] == donor_id)
        retrieval = dict(donor['retrieval'])
        retrieval['passages'] = select_passages(retrieval['candidates'], retrieval['queries'][0], 'bounded_020')
        retrieval['selector'] = 'bounded_020'
        if not retrieval['passages']:
            raise ValueError('This trial needs actual selected text for all five pairs')
        ids = {p['id'] for p in retrieval['passages']}
        if donor['case']['answerable'] and not all(ids.intersection(u['passage_ids']) for u in labels[donor_id]['required_units']):
            raise ValueError('Expected source coverage absent: ' + donor_id)
        case = dict(id=name, question=question or donor['case']['question'], course=donor['case']['course'],
                    history=donor['case'].get('history', []), expected_points=expected, kind=kind,
                    donor_id=donor_id, donor_question=donor['case']['question'])
        rows.append(dict(case=case, retrieval=retrieval,
                         policies={p:dict(passages=retrieval['passages']) for p in ('current', 'alternative')}))
    paths = ['app/rag.py','app/retrieval.py','app/chunking.py','ingest_notes.py','requirements.txt',
             'evaluation/frozen_bounded_heading_020.py','ANSWER_PROMPT_TRIAL.md']
    plan = dict(created_utc=datetime.now(timezone.utc).isoformat(), candidate_instructions=CANDIDATE,
                max_questions=MAX_QUESTIONS, max_responses=MAX_RESPONSES,
                driver_sha256=sha(Path(__file__)), source_capture_sha256=sha(capture_path),
                protected_sha256={p:sha(ROOT / p) for p in paths}, index_sha256=tree_hash(ROOT / 'chroma_db'),
                protocol='Prompt-only comparison using identical saved bounded_020 evidence, question and history per pair. FCFS shortened and virtualization paraphrased from donor fixtures; no new query/embedding/search. This is not a paraphrase-retrieval benchmark. One primary attempt per prompt per question; no warm-up, retries, judge model or tuning.', rows=rows)
    validate_plan(plan)
    save(args.output, plan)
    print('Prepared exactly five fixed-evidence pairs; maximum ten generation attempts.', flush=True)


def run(args):
    import chromadb
    import ollama
    plan = read(args.input)
    validate_plan(plan)
    if sha(Path(__file__)) != plan['driver_sha256']:
        raise ValueError('Driver changed after preparation')
    if tree_hash(ROOT / 'chroma_db') != plan['index_sha256']:
        raise ValueError('Live index changed since preparation')
    with patch.object(chromadb, 'PersistentClient', return_value=SimpleNamespace(get_or_create_collection=lambda **kw:None)):
        from app import rag
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(), plan_sha256=sha(args.input),
                  candidate_instructions=CANDIDATE, attempts_started=0, rows=[],
                  models=ollama.Client(timeout=30).list().model_dump(mode='json'),
                  settings=dict(model=rag.llm.model, context_window=rag.llm.context_window,
                                request_timeout=rag.llm.request_timeout, temperature='unchanged application/server default',seed='not fixed'),
                  review_method='Review facts, completeness, naturalness and unsupported claims separately against saved passages. No automatic model judge. Assistant-authored review; small development trial.')
    save(args.output, report)
    prepare_evidence = rag.prepare_evidence
    for number, row in enumerate(plan['rows']):
        c = row['case']
        history = [SimpleNamespace(**m) for m in c['history']]
        with patch.object(rag, 'retrieve', return_value=row['retrieval']):
            base = prepare_evidence(c['question'], c['course'], history)
        prompts = {'current':base[0], 'alternative':alternative_prompt(base[0])}
        if prompts['current'].split('    Context:\n',1)[1] != prompts['alternative'].split('    Context:\n',1)[1]:
            raise AssertionError('Evidence/question/history differ across prompts')
        pair = dict(case_id=c['id'], order=['current','alternative'] if number % 2 == 0 else ['alternative','current'], answers={})
        report['rows'].append(pair)
        for policy in pair['order']:
            reserve_attempt(report)
            save(args.output, report)  # Count the attempt before the model call, including failures.
            evidence = (prompts[policy],) + base[1:]
            with patch.object(rag, 'prepare_evidence', return_value=evidence):
                result = answer_one(rag, row, policy)
            pair['answers'][policy] = result
            save(args.output, report)
            print(json.dumps(dict(case_id=c['id'],policy=policy,status=result['status'],seconds=round(result['wall_seconds'],2)),ensure_ascii=True),flush=True)
    validate_plan(plan)
    report.update(completed=True, live_index_unchanged=tree_hash(ROOT / 'chroma_db') == plan['index_sha256'])
    save(args.output, report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare','run'))
    parser.add_argument('--input', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists; preserve the prior trial. Do not rerun to replace a failed response.')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    {'prepare':prepare,'run':run}[args.mode](args)


if __name__ == '__main__':
    main()
