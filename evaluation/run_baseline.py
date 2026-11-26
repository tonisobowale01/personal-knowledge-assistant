"""Current-pipeline baseline; the live Chroma directory is only copied/read."""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]


def source_matches(passage, source):
    meta = passage['metadata']
    return meta.get('file_name') == source['file'] and (source.get('page') is None or str(meta.get('page_label')) == str(source['page']))


def metrics(case, candidates, passages):
    refs = case.get('reference_sources', [])
    def hits(items):
        return sum(any(source_matches(p, ref) for p in items) for ref in refs)
    relevant = [i for i,p in enumerate(passages,1) if any(source_matches(p,r) for r in refs)]
    return {
        'reference_count':len(refs),
        'candidate_reference_recall':hits(candidates)/len(refs) if refs else None,
        'selected_reference_recall':hits(passages)/len(refs) if refs else None,
        'selected_reference_mrr':1/min(relevant) if relevant else (0 if refs else None),
        'retrieved_for_out_of_scope':bool(passages) if case['category']=='out_of_scope' else None,
        # Labels are incomplete: never call unlabelled passages irrelevant automatically.
        'manual_relevance':None, 'manual_source_accuracy':None, 'manual_answer_grounding':None,
    }


def tree_hash(path):
    digest=hashlib.sha256()
    for file in sorted(p for p in path.rglob('*') if p.is_file()):
        digest.update(str(file.relative_to(path)).encode())
        digest.update(file.read_bytes())
    return digest.hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases',type=Path,default=ROOT/'tests/retrieval_baseline_cases.json')
    parser.add_argument('--db',type=Path,default=ROOT/'chroma_db')
    parser.add_argument('--output',type=Path,default=ROOT/'evaluation/private/retrieval-baseline.json')
    parser.add_argument('--ids',nargs='+')
    parser.add_argument('--answers',action='store_true',help='Also run the unchanged answer pipeline; slow on CPU.')
    args=parser.parse_args()
    if not (args.db/'chroma.sqlite3').is_file():parser.error('Existing Chroma database not found; no collection will be created.')
    if args.output.exists():parser.error('Output already exists; choose a new filename to preserve earlier evidence.')
    cases=json.loads(args.cases.read_text(encoding='utf-8'))
    if args.ids:
        if set(args.ids)-{c['id'] for c in cases}:parser.error('Unknown case ID')
        cases=[c for c in cases if c['id'] in args.ids]
    sys.path.insert(0,str(ROOT))
    import chromadb
    import ollama
    from app.retrieval import retrieve
    report={'created_utc':datetime.now(timezone.utc).isoformat(),'rows':[], 'answers_requested':args.answers,
        'fixture_sha256':hashlib.sha256(args.cases.read_bytes()).hexdigest(),
        'code_sha256':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ['app/retrieval.py','app/rag.py','app/chunking.py','ingest_notes.py','app/upload_validation.py']},
        'limitations':'Small development set. Reference recall/MRR are incomplete source-label proxies, not semantic relevance or answer accuracy. No automatic answer judge. Single-run cached timings are not a speed comparison.'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    def save():args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False,default=lambda value:type(value).__name__),encoding='utf-8')
    before=tree_hash(args.db)
    with tempfile.TemporaryDirectory(prefix='ash-baseline-',ignore_cleanup_errors=True) as folder:
        snapshot=Path(folder)/'chroma'
        shutil.copytree(args.db,snapshot)
        if before!=tree_hash(args.db):raise RuntimeError('Live index changed while copying. Retry while ingestion is idle.')
        collection=chromadb.PersistentClient(path=str(snapshot)).get_collection('test_notes')
        report.update(index_sha256=before,collection_count=collection.count(),collection_configuration=collection.configuration)
        client=ollama.Client(timeout=30)
        try:report['models']=client.list().model_dump(mode='json')
        except Exception as exc:report['model_inspection_error']=str(exc)
        cache={}
        def embed(query):
            if query not in cache:cache[query]=client.embed(model='nomic-embed-text',input=query)['embeddings'][0]
            return cache[query]
        rag=None
        if args.answers:
            # rag normally opens get_or_create_collection at import; redirect ONLY this evaluator to the snapshot.
            from unittest.mock import patch
            snapshot_client=chromadb.PersistentClient(path=str(snapshot))
            with patch.object(chromadb,'PersistentClient',return_value=snapshot_client):
                from app import rag
            rag.collection=collection
        for case in cases:
            row={'case':case,'status':'error'}
            try:
                history=[SimpleNamespace(**m) for m in case['history']]
                result=retrieve(case['question'],case['course'],collection,embed,history)
                row.update(status='retrieved',retrieval=result,metrics=metrics(case,result['candidates'],result['passages']))
                row['source_files_exist']=[(ROOT/'data/notes'/p['metadata'].get('file_name','')).is_file() for p in result['passages']]
                if rag:
                    row['answer_status']='error'
                    try:
                        for event in rag.stream_question(case['question'],course=case['course'],history=history):
                            if event['type']=='done':row.update(answer_status='completed',answer=event)
                    except Exception as exc:row['answer_error']=str(exc)
            except Exception as exc:row['error']=str(exc)
            report['rows'].append(row);save()
            print(case['id'],row['status'],row.get('metrics',{}),flush=True)
        report['live_index_unchanged']=before==tree_hash(args.db)
        save()
        if not report['live_index_unchanged']:raise RuntimeError('Live index changed during evaluation; results are not a stable-corpus baseline.')


if __name__=='__main__':main()
