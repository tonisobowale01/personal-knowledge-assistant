"""Git boundaries only: never open the live database, notes, or index."""
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('git') and (ROOT/'.git').exists(), 'Git checkout needed for release hygiene checks')
class ReleaseHygiene(unittest.TestCase):
    def test_private_examples_are_ignored(self):
        paths=['.env','.env.local','chat_history.db','chat_history.db-wal','backup.sqlite3',
               'chroma_db/chroma.sqlite3','data/notes/private.pdf','.run/private.log',
               'evaluation/private/answers.json','context_report_reverse.json','cpu_report_trial.json',
               'credentials.json','credentials.local.json','.aws/credentials','.ssh/id_ed25519',
               'private.pem','private.key','private.p12','private.pfx','.netrc','.pypirc',
               'data/extracted/private.txt','data/uploads/private.pdf','data/previews/private.txt',
               'answer_trial.jsonl','retrieval_trial.jsonl','.vscode/settings.json','.idea/workspace.xml',
               'debug.log','scratch.tmp','.DS_Store','.ruff_cache/cache','node_modules/local/package.json']
        result=subprocess.run(['git','check-ignore','--no-index',*paths],cwd=ROOT,capture_output=True,text=True,check=False)
        self.assertEqual(set(result.stdout.splitlines()),set(paths),result.stderr)

    def test_public_code_fixtures_and_guides_remain_visible(self):
        paths=['app/main.py','tests/answer_cases.json','README.md','data/notes/.gitkeep',
               '.env.example','.env.sample','.env.template','.vscode/extensions.json',
               '.vscode/settings.example.json','credentials.example.json','benchmarks/original_rag.py']
        result=subprocess.run(['git','check-ignore','--no-index',*paths],cwd=ROOT,capture_output=True,text=True,check=False)
        self.assertEqual(result.returncode,1,result.stdout+result.stderr)

    def test_no_private_runtime_data_is_already_tracked(self):
        paths=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
        private=[p for p in paths if p and (
            p.startswith(('chroma_db/','.run/','evaluation/private/','.venv/'))
            or (p.startswith('data/notes/') and p!='data/notes/.gitkeep')
            or Path(p).suffix in {'.db','.sqlite','.sqlite3'}
            or (Path(p).name.startswith('.env') and Path(p).name not in {'.env.example','.env.sample','.env.template'}))]
        self.assertEqual(private,[])
        # Ignore patterns also cover sidecars, generated reports and caches whose names vary.
        result=subprocess.run(['git','check-ignore','--no-index','--stdin','-z'],cwd=ROOT,
                              input='\0'.join(p for p in paths if p).encode()+b'\0',capture_output=True,check=False)
        self.assertEqual(result.stdout,b'',result.stdout.decode(errors='replace'))
