import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import chromadb
import ollama

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.retrieval import heading_terms
import importlib.util
spec=importlib.util.spec_from_file_location('prefix_baseline',ROOT/'benchmarks/retrieval_before_prefix_fix.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)
retrieve=baseline.retrieve
(ROOT/'.run').mkdir(exist_ok=True)
collection=chromadb.PersistentClient(path=str(ROOT/'chroma_db')).get_collection('test_notes')
def fingerprint():
    data=collection.get(include=['documents','metadatas'])
    return hashlib.sha256(json.dumps(sorted(zip(data['ids'],data['documents'],data['metadatas'])),sort_keys=True).encode()).hexdigest()
before=fingerprint()
cases=[]
for name in ['answer_cases','baseline_cases','issue_cases']:
    cases.extend(json.loads((ROOT/f'tests/{name}.json').read_text()))
cases.extend([
 {'id':'calls_three','question':'Give me 3 different types of system calls','course':'Operating Systems'},
 {'id':'calls_list','question':'Mention the types of system calls','course':'Operating Systems'},
 {'id':'deadlock_natural','question':'what are the conditions for deadlocks to happen','course':'Operating Systems'},
 {'id':'deadlock_four','question':'What four conditions are necessary for deadlock to happen?','course':'Operating Systems'},
 {'id':'deadlock_keywords','question':'Deadlock necessary conditions?','course':'Operating Systems'},
])
cache={};rows=[];seen=set()
def embed(q):
    if q not in cache:cache[q]=ollama.embed(model='nomic-embed-text',input=q)['embeddings'][0]
    return cache[q]
def score(p,q):
    import re
    lines=[line for line in p['text'].splitlines() if re.search(r'[^\W\d_]',line)]
    return len(heading_terms('\n'.join(lines[:4]))&heading_terms(q))
for case in cases:
    course=case.get('course')
    if 'course' not in case and case.get('file'):
        metas=collection.get(where={'file_name':case['file']},include=['metadatas'])['metadatas']
        course=metas[0].get('course') if metas else None
    key=(case['question'],course,json.dumps(case.get('history',[]),sort_keys=True))
    if key in seen:continue
    seen.add(key)
    result=retrieve(case['question'],course,collection,embed,history=[SimpleNamespace(**m) for m in case.get('history',[])])
    candidates=result['candidates'] if result['passages'] else []
    corrected=sorted(candidates,key=lambda p:(-score(p,result['queries'][0]),p['distance']))
    mixed=candidates[:3]+[p for p in corrected if p not in candidates[:3]][:2]
    policies={'current':result['passages'],'semantic':candidates[:5],'four_lines':corrected[:5],'semantic_three':mixed}
    row={'case':case,'course':course,'policies':{}}
    for name,passages in policies.items():
        refs=case.get('reference_sources',[])
        hits=[ref for ref in refs if any(p['metadata'].get('file_name')==ref['file'] and (ref.get('page') is None or str(p['metadata'].get('page_label'))==str(ref['page'])) for p in passages)]
        row['policies'][name]={'reference_hits':len(hits),'sources':[(p['metadata'].get('file_name'),p['metadata'].get('page_label')) for p in passages],'passages':passages}
    rows.append(row)
    (ROOT/'.run/selector_prefix_trial.json').write_text(json.dumps({'rows':rows},indent=2),encoding='utf-8')
    print(case['id'],{k:v['reference_hits'] for k,v in row['policies'].items()},flush=True)
print('SUMMARY')
for policy in ['current','semantic','four_lines','semantic_three']:
    print(policy,'reference hits',sum(r['policies'][policy]['reference_hits'] for r in rows),'cases losing reference hits versus current',[r['case']['id'] for r in rows if r['policies'][policy]['reference_hits']<r['policies']['current']['reference_hits']])
for row in rows:
    if row['case']['id'].startswith(('calls_','deadlock_')):
        print('FOCUSED',row['case']['id'],{p:v['sources'] for p,v in row['policies'].items()})
assert before==fingerprint()
print('Corpus unchanged; no generation or application writes.')
