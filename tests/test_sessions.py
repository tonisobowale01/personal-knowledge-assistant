import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
rag = types.ModuleType('app.rag')
rag.ask_question = Mock(return_value={'answer': 'Saved answer', 'sources': []})
rag.stream_question = Mock()
async def async_stream_question(*args, **kwargs):
    from starlette.concurrency import iterate_in_threadpool
    async for event in iterate_in_threadpool(rag.stream_question(*args, **kwargs)):
        yield event
rag.async_stream_question = async_stream_question
for name in ['get_courses', 'get_documents', 'delete_document']:
    setattr(rag, name, Mock(return_value=[]))
sys.modules['app.rag'] = rag
ingest = types.ModuleType('ingest_notes')
ingest.ingest_file = Mock()
ingest.ingest_documents = Mock()
sys.modules['ingest_notes'] = ingest
import chat_db
from app.main import app
import app.main as main
from fastapi.testclient import TestClient

class Chats(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        chat_db.DB_PATH = Path(self.temp.name) / 'test.db'
        self.original_notes_dir = main.NOTES_DIR
        main.NOTES_DIR = Path(self.temp.name) / 'notes'
        main.NOTES_DIR.mkdir()
        rag.ask_question.reset_mock(side_effect=True)
        rag.stream_question.reset_mock(side_effect=True)
        self.client = TestClient(app)
        self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None, None, None)
        main.NOTES_DIR = self.original_notes_dir
        self.temp.cleanup()
    def test_create_continue_reopen_and_isolate(self):
        first = self.client.post('/chats', json={'title': 'First', 'course': 'OS'}).json()['id']
        second = self.client.post('/chats', json={'title': 'Second'}).json()['id']
        for question in ['One', 'Two']:
            self.assertEqual(self.client.post('/ask', json={'question': question, 'chat_id': first, 'history': [{'role':'user','content':'Wrong chat'}]}).status_code, 200)
        history = rag.ask_question.call_args.kwargs['history']
        self.assertEqual([m.content for m in history], ['One', 'Saved answer'])
        self.assertEqual(len(self.client.get(f'/chats/{first}/messages').json()['messages']), 4)
        self.assertEqual(self.client.get(f'/chats/{second}/messages').json()['messages'], [])
        with TestClient(app) as reopened:
            self.assertEqual(len(reopened.get(f'/chats/{first}/messages').json()['messages']), 4)
            self.assertEqual(len(reopened.get('/chats').json()['chats']), 2)

    def test_release_upload_to_saved_answer_preview_and_document_deletion(self):
        import json
        from unittest.mock import patch
        from app import upload_validation
        catalog={}
        content=b'A bus topology connects devices through a shared main cable.'
        def index(documents, filename, course):
            self.assertIn('shared main cable',documents[0].text)
            catalog[filename]={'file':filename,'course':course,'passage_count':1}
            return 1
        def output(*args, **kwargs):
            self.assertEqual(kwargs['course'],'Demo course')
            yield {'type':'status','message':'Searching uploaded notes'}
            yield {'type':'delta','text':'Devices share a main cable.'}
            yield {'type':'done','answer':'Devices share a main cable.',
                   'sources':[{'file':'demo.txt','page':None}]}
        rag.stream_question.side_effect=output
        with patch.object(upload_validation,'PREVIEW_DIR',Path(self.temp.name)/'previews'), \
             patch.object(main,'ingest_documents',side_effect=index), \
             patch.object(main,'get_documents',side_effect=lambda:list(catalog.values())), \
             patch.object(main,'get_courses',side_effect=lambda:sorted({d['course'] for d in catalog.values()})), \
             patch.object(main,'delete_document',side_effect=lambda filename:catalog.pop(filename,None)):
            preview=self.client.post('/upload/preview',files={'file':('demo.txt',content,'text/plain')})
            self.assertEqual(preview.status_code,200)
            self.assertFalse((main.NOTES_DIR/'demo.txt').exists())
            upload=self.client.post('/upload',data={'course':'Demo course','preview_token':preview.json()['preview_token']})
            self.assertEqual(upload.status_code,200)
            self.assertEqual(self.client.get('/courses').json(),{'courses':['Demo course']})
            self.assertEqual(self.client.get('/documents').json()['documents'][0]['passage_count'],1)
            cid=self.client.post('/chats',json={'title':'Demo bus question','course':'Demo course'}).json()['id']
            response=self.client.post('/ask/stream',json={'question':'What is a bus topology?','course':'Demo course','chat_id':cid})
            done=json.loads(response.text.splitlines()[-1])
            self.assertEqual(done['sources'],[{'file':'demo.txt','page':None}])
            self.assertEqual(len(self.client.get(f'/chats/{cid}/messages').json()['messages']),2)
            self.assertEqual(self.client.get('/documents/demo.txt/preview').content,content)
            self.assertEqual(self.client.delete('/documents/demo.txt').status_code,200)
            self.assertEqual(self.client.get('/documents').json(),{'documents':[]})
            self.assertEqual(self.client.get('/courses').json(),{'courses':[]})
            self.assertFalse((main.NOTES_DIR/'demo.txt').exists())
            self.assertEqual(len(chat_db.get_messages(cid)),2)
    def test_generation_failure_leaves_no_partial_turn(self):
        cid = self.client.post('/chats', json={'title':'Failure'}).json()['id']
        rag.ask_question.side_effect = RuntimeError('Ollama unavailable')
        with self.assertRaises(RuntimeError):
            self.client.post('/ask', json={'question':'Try', 'chat_id':cid})
        self.assertEqual(chat_db.get_messages(cid), [])
    def test_missing_chat_is_rejected(self):
        self.assertEqual(self.client.get('/chats/999/messages').status_code, 404)
        self.assertEqual(self.client.post('/ask', json={'question':'Try', 'chat_id':999}).status_code, 404)
        rag.ask_question.assert_not_called()
    def test_exchange_rolls_back_and_foreign_keys_enforced(self):
        cid = chat_db.create_chat('Atomic')
        with self.assertRaises(Exception):
            chat_db.add_exchange(cid, 'Question', None)
        self.assertEqual(chat_db.get_messages(cid), [])
        with self.assertRaises(Exception):
            chat_db.add_message(999, 'user', 'Orphan')

    def test_rename_preserves_messages_and_course(self):
        cid = chat_db.create_chat('Original', 'OS')
        chat_db.add_exchange(cid, 'Question', 'Answer')
        response = self.client.patch(f'/chats/{cid}', json={'title': '  Renamed  '})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['title'], 'Renamed')
        self.assertEqual(chat_db.get_chat(cid), (cid, 'Renamed', 'OS'))
        self.assertEqual(len(chat_db.get_messages(cid)), 2)
        for title in ['', '   ', '\t']:
            self.assertEqual(self.client.patch(f'/chats/{cid}', json={'title': title}).status_code, 422)
        self.assertEqual(chat_db.get_chat(cid)[1], 'Renamed')
        self.assertEqual(self.client.patch('/chats/999', json={'title':'Missing'}).status_code, 404)

    def test_delete_removes_only_selected_chat_and_messages(self):
        cid = chat_db.create_chat('Delete')
        keep = chat_db.create_chat('Keep')
        chat_db.add_exchange(cid, 'Deleted question', 'Deleted answer')
        chat_db.add_exchange(keep, 'Kept question', 'Kept answer')
        self.assertEqual(self.client.delete(f'/chats/{cid}').status_code, 200)
        self.assertIsNone(chat_db.get_chat(cid))
        self.assertEqual(chat_db.get_messages(cid), [])
        self.assertEqual(len(chat_db.get_messages(keep)), 2)
        self.assertEqual(self.client.get(f'/chats/{cid}/messages').status_code, 404)
        self.assertEqual(self.client.delete(f'/chats/{cid}').status_code, 404)
        with TestClient(app) as reopened:
            self.assertEqual([chat['id'] for chat in reopened.get('/chats').json()['chats']], [keep])

    def test_manual_title_and_legacy_history_survive_continuation_and_restart(self):
        cid = chat_db.create_chat('Legacy conversation', 'Operating Systems')
        chat_db.add_exchange(cid, 'Original question', 'Original answer')
        self.assertEqual(self.client.patch(f'/chats/{cid}',json={'title':'My manually chosen title'}).status_code,200)
        self.assertEqual(self.client.post('/ask',json={'chat_id':cid,'question':'A different follow-up question'}).status_code,200)
        chat_db.initialize_database()
        self.assertEqual(chat_db.get_chat(cid),(cid,'My manually chosen title','Operating Systems'))
        messages = self.client.get(f'/chats/{cid}/messages').json()['messages']
        self.assertEqual([m['content'] for m in messages],
                         ['Original question','Original answer','A different follow-up question','Saved answer'])
        self.assertEqual(len(self.client.get('/chats').json()['chats']),1)
        with TestClient(app) as reopened:
            self.assertEqual(reopened.get('/chats').json()['chats'][0]['title'],'My manually chosen title')

    def test_preview_pdf_text_and_partial_requests(self):
        pdf = b'%PDF-1.7\npreview fixture'
        (main.NOTES_DIR / 'Notes with spaces.pdf').write_bytes(pdf)
        (main.NOTES_DIR / 'sample.txt').write_text('Plain text <script>example</script>')
        response = self.client.get('/documents/Notes%20with%20spaces.pdf/preview')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, pdf)
        self.assertEqual(response.headers['content-type'], 'application/pdf')
        self.assertIn('inline', response.headers['content-disposition'])
        self.assertEqual(response.headers['x-content-type-options'], 'nosniff')
        response = self.client.get('/documents/Notes%20with%20spaces.pdf/preview', headers={'Range':'bytes=0-7'})
        self.assertEqual(response.status_code, 206)
        self.assertEqual(response.content, pdf[:8])
        self.assertIn('bytes 0-7/', response.headers['content-range'])
        response = self.client.get('/documents/sample.txt/preview')
        self.assertTrue(response.headers['content-type'].startswith('text/plain'))
        self.assertIn('<script>', response.text)
        rag.ask_question.assert_not_called()

    def test_document_deletion_keeps_existing_file_scope_and_path_safeguard(self):
        from unittest.mock import patch
        selected=main.NOTES_DIR/'Notes with spaces.pdf'
        other=main.NOTES_DIR/'keep.txt'
        selected.write_bytes(b'Selected test file')
        other.write_text('Keep this file')
        with patch.object(main,'delete_document') as delete:
            response=self.client.delete('/documents/Notes%20with%20spaces.pdf')
            self.assertEqual(response.json(),{'deleted':True,'file':'Notes with spaces.pdf'})
            delete.assert_called_once_with('Notes with spaces.pdf')
            self.assertFalse(selected.exists())
            self.assertEqual(other.read_text(),'Keep this file')
            delete.reset_mock()
            self.assertEqual(self.client.delete('/documents/..%5Coutside.pdf').status_code,400)
            delete.assert_not_called()

    def test_document_index_deletion_failure_keeps_uploaded_file(self):
        from unittest.mock import patch
        selected=main.NOTES_DIR/'keep.txt'
        selected.write_text('Original')
        with patch.object(main,'delete_document',side_effect=RuntimeError('Index unavailable')):
            with self.assertRaisesRegex(RuntimeError,'Index unavailable'):
                self.client.delete('/documents/keep.txt')
        self.assertEqual(selected.read_text(),'Original')

    def test_preview_missing_unsupported_and_path_escape(self):
        self.assertEqual(self.client.get('/documents/missing.pdf/preview').status_code, 404)
        (main.NOTES_DIR / 'unsafe.html').write_text('<script>alert(1)</script>')
        self.assertEqual(self.client.get('/documents/unsafe.html/preview').status_code, 415)
        self.assertEqual(self.client.get('/documents/..%5Ctest.db/preview').status_code, 400)
        self.assertEqual(self.client.get('/documents/C%3A%5Coutside.pdf/preview').status_code, 400)
        self.assertEqual(self.client.get('/documents/.gitkeep/preview').status_code, 404)
        rag.ask_question.assert_not_called()

    def test_stream_saves_once_and_uses_database_history(self):
        import json
        cid = chat_db.create_chat('Stream')
        chat_db.add_exchange(cid, 'Earlier', 'Earlier answer')
        def output(*args, **kwargs):
            yield {'type':'status','message':'Searching'}
            yield {'type':'delta','text':'Saved '}
            yield {'type':'delta','text':'answer'}
            self.assertEqual(len(chat_db.get_messages(cid)), 2)
            yield {'type':'done','answer':'Saved answer','sources':[]}
        rag.stream_question.side_effect = output
        response=self.client.post('/ask/stream',json={'question':'Next','chat_id':cid,'history':[{'role':'user','content':'Wrong'}]})
        events=[json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(response.status_code,200)
        self.assertIn('application/x-ndjson',response.headers['content-type'])
        self.assertEqual([e['type'] for e in events],['status','delta','delta','done'])
        self.assertEqual(len(chat_db.get_messages(cid)),4)
        self.assertEqual([m.content for m in rag.stream_question.call_args.kwargs['history']],['Earlier','Earlier answer'])
        self.assertEqual(self.client.post('/ask/stream',json={'question':'Next','chat_id':999}).status_code,404)

    def test_failed_stream_does_not_save_partial_exchange(self):
        import json
        cid=chat_db.create_chat('Failed stream')
        def output(*args, **kwargs):
            yield {'type':'delta','text':'Partial'}
            raise RuntimeError('Model unavailable')
        rag.stream_question.side_effect=output
        with self.assertLogs('uvicorn.error',level='ERROR'):
            response=self.client.post('/ask/stream',json={'question':'Next','chat_id':cid})
        events=[json.loads(line) for line in response.text.splitlines()]
        self.assertEqual(events[-1]['type'],'error')
        self.assertEqual(chat_db.get_messages(cid),[])

    def test_upload_finishes_ingestion_in_worker_before_acknowledging(self):
        import asyncio
        def process(documents, filename, course):
            self.assertEqual(documents[0].text,'Sample notes')
            self.assertEqual(filename,'sample.txt')
            self.assertEqual(course,'Test course')
            with self.assertRaises(RuntimeError):
                asyncio.get_running_loop()
            return 2
        previous=main.ingest_documents.side_effect
        main.ingest_documents.side_effect=process
        try:
            response=self.client.post('/upload',files={'file':('sample.txt',b'Sample notes','text/plain')},data={'course':'Test course'})
            self.assertEqual(response.status_code,200)
            self.assertEqual(response.json()['chunks_stored'],2)
        finally:
            main.ingest_documents.side_effect=previous

    def test_preview_does_not_save_or_index_and_confirmation_reuses_text(self):
        from unittest.mock import patch
        from app import upload_validation
        with patch.object(upload_validation,'PREVIEW_DIR',Path(self.temp.name)/'previews'),patch.object(main,'ingest_documents',return_value=1) as index:
            response=self.client.post('/upload/preview',files={'file':('sample.txt',b'Useful study notes','text/plain')})
            self.assertEqual(response.status_code,200)
            preview=response.json()
            self.assertIn('Useful study notes',preview['preview'])
            self.assertFalse((main.NOTES_DIR/'sample.txt').exists())
            index.assert_not_called()
            with patch.object(upload_validation,'extract_document',side_effect=AssertionError('extraction must be reused')):
                confirmed=self.client.post('/upload',data={'course':'Course','preview_token':preview['preview_token']})
            self.assertEqual(confirmed.status_code,200)
            self.assertEqual((main.NOTES_DIR/'sample.txt').read_bytes(),b'Useful study notes')
            self.assertEqual(index.call_args.args[0][0].text,'Useful study notes')
            again=self.client.post('/upload',data={'course':'Course','preview_token':preview['preview_token']})
            self.assertEqual(again.status_code,400)

    def test_invalid_upload_never_replaces_original_or_indexes(self):
        from unittest.mock import patch
        original=main.NOTES_DIR/'sample.txt';original.write_text('Original notes')
        with patch.object(main,'ingest_documents') as index:
            for path in ['/upload','/upload/preview']:
                response=self.client.post(path,files={'file':('sample.txt',b'', 'text/plain')},data={'course':'Course'})
                self.assertEqual(response.status_code,400)
                self.assertEqual(original.read_text(),'Original notes')
            response=self.client.post('/upload',files={'file':('file.exe',b'notes','application/octet-stream')},data={'course':'Course'})
            self.assertEqual(response.status_code,400)
            response=self.client.post('/upload',data={'course':'Course','preview_token':'../../outside'})
            self.assertEqual(response.status_code,400)
            index.assert_not_called()

    def test_real_http_disconnect_closes_stream_without_saving_partial(self):
        import json
        import socket
        import threading
        import time
        import urllib.request
        import uvicorn
        import anyio
        from unittest.mock import patch
        cid = chat_db.create_chat('Cancel wire test')
        for partial in (False, True):
            with self.subTest(partial=partial):
                closed = threading.Event()
                async def output(*args, **kwargs):
                    try:
                        yield {'type':'status','message':'Generating an answer…'}
                        if partial:
                            yield {'type':'delta','text':'Partial'}
                        await anyio.sleep_forever()
                    finally:
                        closed.set()
                sock=socket.socket(); sock.bind(('127.0.0.1',0)); sock.listen()
                port=sock.getsockname()[1]
                server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
                worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
                with patch.object(main,'async_stream_question',output):
                    worker.start()
                    try:
                        deadline=time.monotonic()+5
                        while not server.started and time.monotonic()<deadline: time.sleep(.01)
                        self.assertTrue(server.started)
                        req=urllib.request.Request(f'http://127.0.0.1:{port}/ask/stream',
                            data=json.dumps({'question':'Next','chat_id':cid}).encode(),headers={'Content-Type':'application/json'})
                        with urllib.request.urlopen(req,timeout=3) as response:
                            self.assertEqual(json.loads(response.readline())['type'],'status')
                            if partial:
                                self.assertEqual(json.loads(response.readline())['text'],'Partial')
                        self.assertTrue(closed.wait(3),'ASGI disconnect did not close the stream')
                        self.assertEqual(chat_db.get_messages(cid),[])
                    finally:
                        server.should_exit=True; worker.join(timeout=5); sock.close()

    def test_real_http_delivers_delta_before_completion(self):
        import json
        import socket
        import threading
        import time
        import urllib.request
        import uvicorn
        cid=chat_db.create_chat('Wire test')
        finish=threading.Event()
        def output(*args, **kwargs):
            yield {'type':'delta','text':'First words'}
            if not finish.wait(5): raise RuntimeError('Test did not release completion')
            yield {'type':'done','answer':'First words','sources':[]}
        rag.stream_question.side_effect=output
        sock=socket.socket();sock.bind(('127.0.0.1',0));sock.listen()
        port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
        worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        worker.start()
        try:
            deadline=time.monotonic()+5
            while not server.started and time.monotonic()<deadline: time.sleep(.01)
            self.assertTrue(server.started)
            req=urllib.request.Request(f'http://127.0.0.1:{port}/ask/stream',
                data=json.dumps({'question':'Next','chat_id':cid}).encode(),headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=5) as response:
                self.assertEqual(json.loads(response.readline())['text'],'First words')
                self.assertFalse(finish.is_set())
                self.assertEqual(chat_db.get_messages(cid),[])
                finish.set()
                self.assertEqual(json.loads(response.readline())['type'],'done')
            self.assertEqual(len(chat_db.get_messages(cid)),2)
        finally:
            finish.set();server.should_exit=True;worker.join(timeout=5);sock.close()

if __name__ == '__main__': unittest.main()
