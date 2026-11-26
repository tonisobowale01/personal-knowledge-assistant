"""One separately reported paired retry for every primary generation-error case."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from evaluation.validate_passage_selection import answer_one, frozen, read, save, sha


def main():
    import chromadb
    import ollama
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--primary', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output exists')
    frozen()
    capture, primary = read(args.capture), read(args.primary)
    if not primary.get('completed') or primary['capture_sha256'] != sha(args.capture):
        parser.error('Primary run must be complete and match the capture')
    failed = [p for p in primary['rows'] if any(a['status'] != 'completed' for a in p['answers'].values())]
    with patch.object(chromadb, 'PersistentClient', return_value=SimpleNamespace(get_or_create_collection=lambda **kw: None)):
        from app import rag
    models = ollama.Client(timeout=30).list().model_dump(mode='json')
    digests = {m['model']: m['digest'] for m in models['models']}
    prior = {m['model']: m['digest'] for m in capture['models']['models']}
    if digests.get('llama3.2:3b') != prior.get('llama3.2:3b'):
        raise ValueError('Model changed')
    report = dict(created_utc=datetime.now(timezone.utc).isoformat(), capture_sha256=sha(args.capture),
                  primary_answers_sha256=sha(args.primary), experiment_sha256=sha(Path(__file__)),
                  protocol='Exactly one paired retry for each primary case with any generation error, opposite first-selector order. Same frozen selectors, prompt, model and settings. Preserve all primary results; do not replace them or retry again.',
                  rows=[])
    for pair in failed:
        row = next(r for r in capture['rows'] if r['case']['id'] == pair['case_id'])
        order = list(reversed(pair['order']))
        out = dict(case_id=pair['case_id'], order=order, answers={})
        report['rows'].append(out)
        for policy in order:
            result = answer_one(rag, row, policy)
            out['answers'][policy] = result
            save(args.output, report)
            print(pair['case_id'], policy, result['status'], round(result['wall_seconds'], 2), flush=True)
    report['completed'] = True
    frozen()
    save(args.output, report)


if __name__ == '__main__':
    main()
