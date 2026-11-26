"""Async disconnect and HTTP stream cleanup without model inference or a database."""
import asyncio
import json
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx
import ollama
from llama_index.llms.ollama import Ollama
from app.streaming import generate_answer, response_events


class StreamingCancellation(unittest.IsolatedAsyncioTestCase):
    async def test_unavailable_ollama_and_timeouts_have_actionable_private_safe_errors(self):
        for error, expected in [(ConnectionError('PRIVATE endpoint'), 'Ollama is unavailable'),
                                (httpx.ConnectError('PRIVATE endpoint'), 'Ollama is unavailable'),
                                (httpx.ReadTimeout('PRIVATE prompt'), 'timed out')]:
            async def failed():
                yield {'type':'status','message':'Searching uploaded notes'}
                raise error
            saved=Mock()
            events=[json.loads(line) async for line in response_events(failed(),AsyncMock(return_value=False),saved)]
            self.assertIn(expected,events[-1]['message'])
            self.assertNotIn('PRIVATE',events[-1]['message'])
            saved.assert_not_called()
    async def test_cancel_during_preparation_never_starts_model(self):
        import threading
        entered, release = threading.Event(), threading.Event()
        def prepare(*args):
            entered.set()
            release.wait(2)
            return ('PROMPT',[],.1,[],'q')
        llm = Mock()
        async def consume():
            async for _ in generate_answer(prepare,llm,'q'):
                pass
        task = asyncio.create_task(consume())
        try:
            await asyncio.wait_for(asyncio.to_thread(entered.wait,1),2)
            self.assertTrue(entered.is_set())
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            llm.model_copy.assert_not_called()
        finally:
            release.set()

    async def test_progress_completion_and_error(self):
        async def chunks():
            yield SimpleNamespace(delta='Answer', raw={})
            yield SimpleNamespace(delta='', raw={'done':True,'done_reason':'stop','eval_duration':1000000000,'eval_count':2})
        client = SimpleNamespace(close=AsyncMock())
        model = SimpleNamespace(astream_complete=AsyncMock(return_value=chunks()))
        llm = SimpleNamespace(base_url='http://local',request_timeout=180,model_copy=Mock(return_value=model))
        prepare = Mock(return_value=('EXACT PROMPT', [{'file':'notes.pdf','page':'2'}], .2, [], 'q'))
        with patch('app.streaming.ollama.AsyncClient',return_value=client):
            events = [e async for e in generate_answer(prepare,llm,'q')]
        self.assertEqual([e['type'] for e in events], ['status','status','status','delta','done'])
        self.assertEqual(events[0]['message'],'Searching uploaded notes…')
        self.assertEqual(events[1]['message'],'Relevant information prepared.')
        self.assertEqual(events[2]['message'],'Generating an answer…')
        model.astream_complete.assert_awaited_once_with('EXACT PROMPT')
        client.close.assert_awaited_once()
        self.assertEqual(events[-1]['sources'],[{'file':'notes.pdf','page':'2'}])
        self.assertEqual(events[-1]['timings']['output_tokens_per_second'],2)
        saved = Mock()
        async def failed():
            yield {'type':'delta','text':'Partial'}
            raise RuntimeError('PRIVATE ERROR')
        events = [json.loads(e) async for e in response_events(failed(),AsyncMock(return_value=False),saved)]
        self.assertEqual([e['type'] for e in events],['delta','error'])
        self.assertNotIn('PRIVATE',events[-1]['message'])
        saved.assert_not_called()

    async def test_disconnect_before_first_token_and_after_partial_closes_real_http_response(self):
        for partial in (False,True):
            with self.subTest(partial=partial):
                entered, closed = asyncio.Event(), asyncio.Event()
                disconnected = False
                class Body(httpx.AsyncByteStream):
                    async def __aiter__(self):
                        if partial:
                            yield b'{"message":{"role":"assistant","content":"Partial"},"done":false}\n'
                        entered.set()
                        await asyncio.Event().wait()
                    async def aclose(self):
                        closed.set()
                async def transport(request):
                    payload = json.loads(request.content)
                    self.assertEqual(payload['options']['num_ctx'],8192)
                    return httpx.Response(200,stream=Body())
                real_client = ollama.AsyncClient(host='http://test',transport=httpx.MockTransport(transport))
                llm = Ollama(model='llama3.2:3b',context_window=8192,request_timeout=180)
                save = Mock()
                received = []
                async def is_disconnected():
                    return disconnected
                async def consume():
                    stream = generate_answer(lambda *a:('PROMPT',[],.1,[],'q'),llm,'q')
                    async for line in response_events(stream,is_disconnected,save):
                        received.append(json.loads(line))
                with patch('app.streaming.ollama.AsyncClient',return_value=real_client):
                    task = asyncio.create_task(consume())
                    await asyncio.wait_for(entered.wait(),2)
                    disconnected = True
                    await asyncio.wait_for(task,2)
                self.assertTrue(closed.is_set())
                self.assertTrue(real_client._client.is_closed)
                self.assertEqual([e['text'] for e in received if e['type']=='delta'],['Partial'] if partial else [])
                self.assertFalse(any(e['type'] in ('done','error') for e in received))
                save.assert_not_called()

    async def test_complete_is_saved_once_and_stream_closed(self):
        closed = False
        async def stream():
            nonlocal closed
            try:
                yield {'type':'done','answer':'Answer','sources':[]}
            finally:
                closed = True
        save = Mock()
        events = [e async for e in response_events(stream(),AsyncMock(return_value=False),save)]
        self.assertEqual(len(events),1)
        save.assert_called_once_with({'type':'done','answer':'Answer','sources':[]})
        self.assertTrue(closed)


if __name__ == '__main__':
    unittest.main()
