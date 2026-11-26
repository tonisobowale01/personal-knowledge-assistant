"""Offline gate experiment. Never imported by production; capture uses a disposable DB copy."""
import argparse
import hashlib
import json
import math
import shutil
import statistics
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.retrieval import heading_terms, retrieve

# Fixed before capture. No topic names, per-course thresholds, or answer rules.
EXTRA_STOP = set('explain describe give mention list different type happen happens necessary condition about please according notes note exact specific provide tell me many much using use does'.split())
COVERAGE_GRID = (0.25, 0.5, 0.75, 1.0)
MARGIN_GRID = (0.0, 0.05, 0.10, 0.20)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree_hash(path):
    digest = hashlib.sha256()
    for file in sorted(p for p in path.rglob('*') if p.is_file()):
        digest.update(str(file.relative_to(path)).encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()


def terms(text):
    return heading_terms(text) - EXTRA_STOP


def features(result, global_candidates, course, corpus):
    query = result['queries'][0]
    query_terms = terms(query)
    # IDF is estimated from the frozen selected-course corpus, not question labels.
    scoped = [p for p in corpus if not course or p['metadata'].get('course') == course]
    df = Counter(t for p in scoped for t in terms(p['text']))
    weights = {t: 1 + math.log((len(scoped) + 1) / (df[t] + 1)) for t in query_terms}
    evidence_terms = set().union(*(terms(p['text']) for p in result['passages']))
    coverage = sum(w for t, w in weights.items() if t in evidence_terms) / sum(weights.values()) if weights else 0.0
    scoped_best = min((p['distance'] for p in result['candidates']), default=None)
    other_best = min((p['distance'] for p in global_candidates if p['metadata'].get('course') != course), default=None) if course else None
    return {'baseline_accept': bool(result['passages']), 'weighted_coverage': coverage,
            'query_terms': sorted(query_terms), 'missing_terms': sorted(query_terms - evidence_terms),
            'scoped_best': scoped_best, 'other_course_best': other_best,
            'course_gap': scoped_best - other_best if scoped_best is not None and other_best is not None else 0.0}


def accept(f, policy, coverage=0.0, margin=1e9):
    if not f['baseline_accept']:
        return False
    if policy in ('lexical', 'combined') and f['weighted_coverage'] < coverage:
        return False
    if policy in ('course_relative', 'combined') and f['course_gap'] > margin:
        return False
    return True


def score(rows, decisions):
    positives = [r for r in rows if r['case']['answerable']]
    negatives = [r for r in rows if not r['case']['answerable']]
    fa = sum(decisions[r['case']['id']] for r in negatives)
    fr = sum(not decisions[r['case']['id']] for r in positives)
    return {'false_accepts': fa, 'negative_count': len(negatives),
            'false_accept_rate': fa / len(negatives) if negatives else None,
            'false_rejects': fr, 'positive_count': len(positives),
            'false_reject_rate': fr / len(positives) if positives else None,
            'false_accept_ids': [r['case']['id'] for r in negatives if decisions[r['case']['id']]],
            'false_reject_ids': [r['case']['id'] for r in positives if not decisions[r['case']['id']]]}


def compare(report):
    rows = report['rows']
    if any(r['status'] != 'ok' for r in rows):
        raise ValueError('Incomplete capture; errors must not be scored as rejections')
    calibration = [r for r in rows if r['case']['split'] == 'calibration']
    policies = {'baseline': [(0.0, 1e9)], 'lexical': [(c, 1e9) for c in COVERAGE_GRID],
                'course_relative': [(0.0, m) for m in MARGIN_GRID],
                'combined': [(c, m) for c in COVERAGE_GRID for m in MARGIN_GRID]}
    results = {}
    for policy, configs in policies.items():
        trials = []
        for coverage, margin in configs:
            decisions = {r['case']['id']: accept(r['features'], policy, coverage, margin) for r in rows}
            metrics = score(calibration, decisions)
            # Preserve legitimate questions first; then minimize false acceptance.
            key = (metrics['false_rejects'], metrics['false_accepts'], coverage, -margin)
            trials.append((key, coverage, margin, decisions, metrics))
        _, coverage, margin, decisions, _ = min(trials, key=lambda t: t[0])
        start = perf_counter()
        for _ in range(200):
            for row in rows:
                accept(row['features'], policy, coverage, margin)
        elapsed = perf_counter() - start
        results[policy] = {'coverage': coverage, 'margin': margin,
                           'decision_microseconds': elapsed * 1e6 / (200 * len(rows)),
                           'decisions': decisions,
                           'calibration_grid': [{'coverage': t[1], 'margin': t[2], **t[4]} for t in trials],
                           'splits': {s: score([r for r in rows if r['case']['split'] == s], decisions) for s in ('calibration', 'validation')},
                           'categories': {c: score([r for r in rows if r['case']['category'] == c], decisions) for c in ('supported', 'paraphrased', 'unsupported', 'wrong_course')}}
    return results


def reviewed_scores(report, comparison, review):
    labels = review['cases']
    if set(labels) != {r['case']['id'] for r in report['rows']}:
        raise ValueError('Review IDs must exactly match captured cases')
    rows = []
    for row in report['rows']:
        label = labels[row['case']['id']]
        if label['selected_evidence'] not in ('sufficient', 'partial', 'irrelevant', 'empty'):
            raise ValueError('Invalid evidence review label')
        selected_ids = {p['id'] for p in row['retrieval']['passages']}
        if not set(label['supporting_selected_ids']).issubset(selected_ids):
            raise ValueError('Reviewed supporting passage is absent from selection')
        rows.append({**row, 'case': {**row['case'], 'answerable': label['selected_evidence'] == 'sufficient'}})
    return {name: {split: score([r for r in rows if r['case']['split'] == split], policy['decisions'])
                   for split in ('calibration', 'validation')}
            for name, policy in comparison.items()}


def capture(args):
    import chromadb
    import ollama
    db = ROOT / 'chroma_db'
    if not (db / 'chroma.sqlite3').is_file():
        raise ValueError('Existing database missing; refusing to create a live collection')
    cases = json.loads(args.cases.read_text(encoding='utf-8'))['cases']
    before = tree_hash(db)
    report = {'created_utc': datetime.now(timezone.utc).isoformat(), 'fixture_sha256': sha(args.cases),
              'experiment_sha256': sha(Path(__file__)), 'code_sha256': {p: sha(ROOT / p) for p in ('app/retrieval.py', 'app/rag.py', 'app/chunking.py', 'ingest_notes.py', 'app/upload_validation.py')},
              'rows': [], 'index_sha256': before}
    def save():
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False,
                                         default=lambda value: type(value).__name__), encoding='utf-8')
    with tempfile.TemporaryDirectory(prefix='ash-gate-', ignore_cleanup_errors=True) as folder:
        snapshot = Path(folder) / 'chroma'
        shutil.copytree(db, snapshot)
        if before != tree_hash(db) or before != tree_hash(snapshot):
            raise RuntimeError('Index changed while copying; stop writes and capture again')
        collection = chromadb.PersistentClient(path=str(snapshot)).get_collection('test_notes')
        data = collection.get(include=['documents', 'metadatas'])
        corpus = [dict(id=i, text=t, metadata=m or {}) for i, t, m in zip(data['ids'], data['documents'], data['metadatas'])]
        report.update(collection_count=len(corpus), corpus=corpus, collection_configuration=collection.configuration)
        client = ollama.Client(timeout=60)
        report['models'] = client.list().model_dump(mode='json')
        cache = {}
        def embed(query):
            if query not in cache:
                cache[query] = client.embed(model='nomic-embed-text', input=query)['embeddings'][0]
            return cache[query]
        for case in cases:
            row = {'case': case, 'status': 'error'}
            try:
                result = retrieve(case['question'], case['course'], collection, embed,
                                  history=[SimpleNamespace(**m) for m in case.get('history', [])])
                start = perf_counter()
                # Extra global search diagnoses whether another course is a substantially better match.
                global_result = collection.query(query_embeddings=[embed(result['queries'][0])], n_results=min(20, len(corpus)), include=['documents', 'metadatas', 'distances'])
                global_candidates = [dict(text=t, metadata=m or {}, distance=float(d)) for t, m, d in zip(global_result['documents'][0], global_result['metadatas'][0], global_result['distances'][0])]
                row.update(status='ok', retrieval=result, global_candidates=global_candidates,
                           extra_query_seconds=perf_counter() - start)
                start = perf_counter()
                row['features'] = features(result, global_candidates, case['course'], corpus)
                row['feature_seconds'] = perf_counter() - start
            except Exception as exc:
                row['error'] = str(exc)
            report['rows'].append(row)
            save()
            print(case['id'], row['status'], row.get('features'), flush=True)
        report['live_index_unchanged'] = before == tree_hash(db)
        save()
        if not report['live_index_unchanged']:
            raise RuntimeError('Live index changed during capture; results invalid')
    report['comparison'] = compare(report)
    save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, default=ROOT / 'tests/relevance_gate_cases.json')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--replay', type=Path, help='Score saved traces without Ollama or Chroma')
    parser.add_argument('--review', type=Path, help='Optional assistant evidence audit bound to replay SHA-256')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists; choose a new name')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.replay:
        report = json.loads(args.replay.read_text(encoding='utf-8'))
        result = {'input_sha256': sha(args.replay), 'experiment_sha256': sha(Path(__file__)), 'comparison': compare(report)}
        if args.review:
            review = json.loads(args.review.read_text(encoding='utf-8'))
            if review['capture_sha256'] != result['input_sha256']:
                parser.error('Review belongs to a different capture')
            result.update(review_sha256=sha(args.review), selected_evidence_scores=reviewed_scores(report, result['comparison'], review))
        args.output.write_text(json.dumps(result, indent=2), encoding='utf-8')
    else:
        if args.review:
            parser.error('--review requires --replay; review follows capture')
        capture(args)


if __name__ == '__main__':
    main()
