"""Experimental selectors over frozen candidates; never imported by production."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import re
import shutil
import statistics
import sys
import tempfile
from time import perf_counter
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.retrieval import DEFAULT_DISTANCE_LIMIT, HEADING_STOP_WORDS, heading_score, heading_terms, retrieve

POLICIES = ('current', 'semantic', 'heading_0.05', 'heading_0.10', 'heading_0.20',
            'fusion_0.25', 'fusion_0.50', 'fusion_0.75')
STOP = HEADING_STOP_WORDS | set('explain describe please give mention notes note follow up'.split())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hash(path):
    digest = hashlib.sha256()
    for p in sorted(p for p in path.rglob('*') if p.is_file()):
        digest.update(str(p.relative_to(path)).encode())
        digest.update(p.read_bytes())
    return digest.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=lambda x: type(x).__name__)
        f.write('\n')


def case_key(case):
    return (case['question'].strip().casefold(), case.get('course'),
            json.dumps(case.get('history', []), sort_keys=True))


def tokens(text):
    words = re.findall(r'[^\W\d_]+', text.casefold())
    return [w[:-1] if len(w) > 4 and w.endswith('s') and not w.endswith('ss') else w
            for w in words if w not in STOP]


def lexical_scores(candidates, query):
    """BM25-style scores over only the candidate pool: no new index or model."""
    docs = [Counter(tokens(p['text'])) for p in candidates]
    lengths = [sum(d.values()) for d in docs]
    average = sum(lengths) / len(lengths) if lengths else 1
    df = Counter(t for d in docs for t in d)
    scores = []
    for doc, length in zip(docs, lengths):
        score = 0.0
        for term in set(tokens(query)):
            frequency = doc[term]
            if frequency:
                inverse_frequency = math.log(1 + (len(docs) - df[term] + .5) / (df[term] + .5))
                score += inverse_frequency * frequency * 2.2 / (frequency + 1.2 * (.25 + .75 * length / max(average, 1)))
        scores.append(score)
    return scores


def select(candidates, query, policy):
    if not candidates or candidates[0]['distance'] > DEFAULT_DISTANCE_LIMIT:
        return []
    semantic = sorted(candidates, key=lambda p: (p['distance'], p['id']))
    if policy == 'current':
        # Match production's stable ordering, including distance ties.
        return sorted(candidates, key=lambda p: (-heading_score(p['text'], query), p['distance']))[:5]
    if policy == 'semantic':
        return semantic[:5]
    if policy.startswith('heading_'):
        cap = float(policy.split('_')[1])
        count = max(len(heading_terms(query)), 1)
        return sorted(candidates, key=lambda p: (p['distance'] - cap * min(heading_score(p['text'], query) / count, 1),
                                                 p['distance'], p['id']))[:5]
    if policy.startswith('fusion_'):
        weight = float(policy.split('_')[1])
        scores = lexical_scores(candidates, query)
        if not any(scores):
            return semantic[:5]
        lexical = sorted(range(len(candidates)), key=lambda i: (-scores[i], candidates[i]['distance'], candidates[i]['id']))
        lexical_rank = {candidates[i]['id']: rank for rank, i in enumerate(lexical, 1)}
        semantic_rank = {p['id']: rank for rank, p in enumerate(semantic, 1)}
        # Weighted reciprocal-rank fusion. The smoothing constant is fixed at 20.
        return sorted(candidates, key=lambda p: (-(1 - weight) / (20 + semantic_rank[p['id']]) - weight / (20 + lexical_rank[p['id']]),
                                                 p['distance'], p['id']))[:5]
    raise ValueError('Unknown policy: ' + policy)


def prepare(args):
    gate_path = ROOT / 'evaluation/private/gate-capture-2026-11-23.json'
    baseline_path = ROOT / 'evaluation/private/baseline-2026-11-23.json'
    gate, baseline = read(gate_path), read(baseline_path)
    if gate['index_sha256'] != baseline['index_sha256'] or gate['code_sha256'] != baseline['code_sha256']:
        raise ValueError('Saved candidate snapshots are not comparable')
    cases = []
    seen = {}
    for row in gate['rows']:
        c = dict(row['case'])
        c['origins'] = ['tests/relevance_gate_cases.json:' + c['id']]
        seen[case_key(c)] = c
        cases.append(c)
    source_paths = ('tests/answer_cases.json', 'tests/baseline_cases.json', 'tests/issue_cases.json')
    for path in source_paths:
        for original in read(ROOT / path):
            c = dict(original)
            if 'course' not in c:
                courses = {p['metadata'].get('course') for p in gate['corpus'] if p['metadata'].get('file_name') == c.get('file')}
                if len(courses) != 1:
                    raise ValueError('Cannot resolve fixture course')
                c['course'] = courses.pop()
            origin = path + ':' + c['id']
            key = case_key(c)
            if key in seen:
                seen[key]['origins'].append(origin)
                continue
            c['id'] = Path(path).stem + '__' + c['id']
            c['answerable'] = c.get('kind') not in ('unsupported', 'wrong_course', 'empty_course')
            c['split'] = 'regression'
            c['category'] = c.get('kind', 'reported_issue')
            c['expected_evidence'] = c.get('expected', '; '.join(c.get('expected_points', [])))
            c['history'] = c.get('history', [])
            c['origins'] = [origin]
            seen[key] = c
            cases.append(c)
    write_new(args.cases, {'schema_version': 1, 'protocol': 'Frozen policy grid, 48 existing gate cases plus deduplicated original answer/baseline/reported-issue cases. Original gate split retained. Additional cases are regression checks, not tuning data.',
                           'policies': POLICIES, 'source_fixture_sha256': {p: sha(ROOT / p) for p in ('tests/relevance_gate_cases.json',) + source_paths}, 'cases': cases})
    # Reuse exact saved candidate lists. Capture only previously unseen requests.
    available = {case_key(row['case']): row['retrieval'] for report in (baseline, gate) for row in report['rows']}
    rows = [{'case': c, 'status': 'ok' if case_key(c) in available else 'missing',
             'retrieval': available.get(case_key(c))} for c in cases]
    report = {'created_utc': datetime.now(timezone.utc).isoformat(), 'fixture_sha256': sha(args.cases),
              'code_sha256': gate['code_sha256'], 'index_sha256': gate['index_sha256'], 'corpus': gate['corpus'],
              'source_report_sha256': {str(p.relative_to(ROOT)): sha(p) for p in (gate_path, baseline_path)},
              'models': gate['models'], 'rows': rows, 'live_index_unchanged': None}
    write_new(args.output, report)
    print('Cases:', len(cases), 'reused:', sum(r['status'] == 'ok' for r in rows), 'missing:', sum(r['status'] == 'missing' for r in rows))


def capture(args):
    import chromadb
    import ollama
    report = read(args.input)
    if args.output.exists():
        raise ValueError('Output exists')
    for path, h in report['code_sha256'].items():
        if sha(ROOT / path) != h:
            raise ValueError('Production code changed: ' + path)
    if sha(args.cases) != report['fixture_sha256']:
        raise ValueError('Fixture changed')
    db = ROOT / 'chroma_db'
    if not (db / 'chroma.sqlite3').is_file() or tree_hash(db) != report['index_sha256']:
        raise ValueError('Live index does not match saved candidates; do not mix snapshots')
    with tempfile.TemporaryDirectory(prefix='ash-selection-', ignore_cleanup_errors=True) as folder:
        snapshot = Path(folder) / 'chroma'
        shutil.copytree(db, snapshot)
        if tree_hash(db) != report['index_sha256'] or tree_hash(snapshot) != report['index_sha256']:
            raise RuntimeError('Index changed while copying')
        collection = chromadb.PersistentClient(path=str(snapshot)).get_collection('test_notes')
        client = ollama.Client(timeout=60)
        cache = {}
        def embed(q):
            if q not in cache:
                cache[q] = client.embed(model='nomic-embed-text', input=q)['embeddings'][0]
            return cache[q]
        current_models = client.list().model_dump(mode='json')
        prior = {m['model']: m['digest'] for m in report['models']['models']}
        active = {m['model']: m['digest'] for m in current_models['models']}
        if not prior.get('nomic-embed-text:latest') or prior.get('nomic-embed-text:latest') != active.get('nomic-embed-text:latest'):
            raise ValueError('Embedding model digest changed')
        for row in report['rows']:
            if row['status'] == 'ok':
                continue
            c = row['case']
            row['retrieval'] = retrieve(c['question'], c['course'], collection, embed,
                                        history=[SimpleNamespace(**m) for m in c.get('history', [])])
            row['status'] = 'ok'
            print(c['id'], len(row['retrieval']['candidates']), 'candidates', flush=True)
        report.update(live_index_unchanged=tree_hash(db) == report['index_sha256'],
                      capture_experiment_sha256=sha(Path(__file__)), parent_sha256=sha(args.input))
        if not report['live_index_unchanged']:
            raise RuntimeError('Live index changed during capture')
    write_new(args.output, report)


def metrics(rows, selections, annotations):
    good = [r for r in rows if r['case']['answerable']]
    sufficient, coverage, direct, related, irrelevant, count = 0, 0, 0, 0, 0, 0
    failures = []
    for row in rows:
        i = row['case']['id']
        label = annotations[i]
        ids = set(selections[i])
        units = label['required_units']
        covered = sum(bool(ids.intersection(u['passage_ids'])) for u in units)
        if row['case']['answerable']:
            if not units:
                raise ValueError('Answerable case requires evidence units: ' + i)
            coverage += covered / len(units)
            if covered == len(units):
                sufficient += 1
            else:
                failures.append(i)
        for p in ids:
            grade = label['passage_grades'][p]
            count += 1
            direct += grade == 'direct'
            related += grade == 'related'
            irrelevant += grade == 'irrelevant'
    return {'answerable_count': len(good), 'sufficient_count': sufficient,
            'sufficient_rate': sufficient / len(good) if good else None,
            'mean_required_unit_coverage': coverage / len(good) if good else None,
            'incomplete_ids': failures, 'selected_count': count, 'direct_passages': direct,
            'related_passages': related, 'irrelevant_passages': irrelevant,
            'direct_passage_rate': direct / count if count else None}


def evaluate(args):
    report, review = read(args.input), read(args.review)
    if review['capture_sha256'] != sha(args.input):
        raise ValueError('Annotations do not match capture')
    if any(r['status'] != 'ok' for r in report['rows']):
        raise ValueError('Missing/error rows cannot be scored')
    if set(review['cases']) != {r['case']['id'] for r in report['rows']}:
        raise ValueError('Annotation IDs do not match capture')
    corpus_ids = {p['id'] for p in report['corpus']}
    for row in report['rows']:
        label = review['cases'][row['case']['id']]
        if set(label['passage_grades']) != {p['id'] for p in row['retrieval']['candidates']}:
            raise ValueError('Every candidate must have exactly one passage grade')
        if not set(label['passage_grades'].values()) <= {'direct', 'related', 'irrelevant'}:
            raise ValueError('Unknown passage grade')
        if any(not set(u['passage_ids']) <= corpus_ids for u in label['required_units']):
            raise ValueError('Evidence unit references a passage outside the frozen corpus')
    results = {}
    for policy in POLICIES:
        selections = {r['case']['id']: [p['id'] for p in select(r['retrieval']['candidates'], r['retrieval']['queries'][0], policy)] for r in report['rows']}
        results[policy] = {'selections': selections,
                           'splits': {s: metrics([r for r in report['rows'] if r['case']['split'] == s], selections, review['cases']) for s in ('calibration', 'validation', 'regression')},
                           'all': metrics(report['rows'], selections, review['cases']),
                           'answerable_only': metrics([r for r in report['rows'] if r['case']['answerable']], selections, review['cases'])}
    baseline_good = {r['case']['id'] for r in report['rows'] if r['case']['answerable']} - set(results['current']['all']['incomplete_ids'])
    for policy, result in results.items():
        missing = set(result['all']['incomplete_ids'])
        result['regressions'] = sorted(baseline_good & missing)
        result['recoveries'] = sorted(set(results['current']['all']['incomplete_ids']) - missing)
    # Select configurations on calibration completeness, then relevance, then lower complexity.
    def key(p):
        m = results[p]['splits']['calibration']
        return (m['sufficient_count'], m['mean_required_unit_coverage'], m['direct_passages'])
    best_heading = max(POLICIES[2:5], key=key)
    best_fusion = max(POLICIES[5:], key=key)
    # Alternate policy order over repeated replays. Include tokenization/scoring in timing.
    timings = {p: [] for p in POLICIES}
    rng = random.Random(20261123)
    for _ in range(12):
        order = list(POLICIES)
        rng.shuffle(order)
        for policy in order:
            start = perf_counter()
            for row in report['rows']:
                select(row['retrieval']['candidates'], row['retrieval']['queries'][0], policy)
            timings[policy].append((perf_counter() - start) * 1000 / len(report['rows']))
    for p in POLICIES:
        results[p]['timing_ms_per_case'] = {'median_batch_mean': statistics.median(timings[p]), 'batch_means': timings[p]}
    candidate_selections = {r['case']['id']: [p['id'] for p in r['retrieval']['candidates']]
                            for r in report['rows']}
    write_new(args.output, {'input_sha256': sha(args.input), 'review_sha256': sha(args.review), 'experiment_sha256': sha(Path(__file__)),
                            'calibration_selected': {'heading': best_heading, 'fusion': best_fusion},
                            'candidate_pool_coverage': metrics(report['rows'], candidate_selections, review['cases']),
                            'results': results})
    for p, r in results.items():
        print(p, 'sufficient', r['all']['sufficient_count'], '/', r['all']['answerable_count'], 'regressions', r['regressions'], 'recovered', r['recoveries'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'capture', 'evaluate'))
    parser.add_argument('--cases', type=Path, default=ROOT / 'tests/passage_selection_cases.json')
    parser.add_argument('--input', type=Path)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists; use a new name')
    {'prepare': prepare, 'capture': capture, 'evaluate': evaluate}[args.mode](args)


if __name__ == '__main__':
    main()
