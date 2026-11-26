"""Deterministic diagnostics checks, with no database or model requests."""
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from app import retrieval

ROOT = Path(__file__).resolve().parents[1]


class PerformanceDiagnostics(unittest.TestCase):
    def setUp(self):
        settings = patch.dict(os.environ, {'ASH_CONTEXT_FORMAT': 'plain', 'ASH_PASSAGE_SELECTOR': 'current'})
        settings.start()
        self.addCleanup(settings.stop)
        self.model = Mock()
        with patch.dict(sys.modules, {
            'chromadb': SimpleNamespace(PersistentClient=Mock(return_value=SimpleNamespace(
                get_or_create_collection=Mock(return_value=Mock())))),
            'ollama': SimpleNamespace(embed=Mock()),
            'llama_index.llms.ollama': SimpleNamespace(Ollama=Mock(return_value=self.model)),
        }):
            spec = importlib.util.spec_from_file_location('diagnostics_rag', ROOT/'app/rag.py')
            self.rag = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.rag)

    def test_embedding_and_search_measured_separately_without_response_changes(self):
        collection, embed = Mock(), Mock(return_value=[1])
        collection.query.return_value = dict(ids=[['id']], documents=[['PRIVATE_DOCUMENT']],
            metadatas=[[{'file_name': 'PRIVATE_FILENAME'}]], distances=[[.2]])
        with patch.object(retrieval, 'perf_counter', side_effect=[0, 1, 3, 4, 7, 8]), \
             self.assertLogs('uvicorn.error', level='INFO') as logs:
            result = retrieval.retrieve('PRIVATE_QUESTION', None, collection, embed)
        embed.assert_called_once_with('PRIVATE_QUESTION')
        collection.query.assert_called_once_with(query_embeddings=[[1]], n_results=20,
            include=['documents', 'metadatas', 'distances'])
        self.assertEqual(result['seconds'], 8)
        self.assertEqual(set(result), {'queries','history_used','candidates','passages','seconds','distance_limit','selector'})
        self.assertIn('embedding=2.000s document_search=3.000s total=8.000s', logs.output[0])
        self.assertNotIn('PRIVATE_', '\n'.join(logs.output))

    def test_preparation_duration_and_privacy(self):
        passage = dict(text='PRIVATE_DOCUMENT', metadata={'file_name': 'PRIVATE_FILENAME'})
        result = dict(passages=[passage], seconds=.5, history_used=True)
        history = [SimpleNamespace(role='user', content='PRIVATE_CHAT')]
        with patch.object(self.rag, 'retrieve', return_value=result), \
             patch.object(self.rag, 'perf_counter', side_effect=[2, 2.25]), \
             self.assertLogs('uvicorn.error', level='INFO') as logs:
            prepared = self.rag.prepare_evidence('PRIVATE_QUESTION', history=history)
        self.assertIn('context_prompt=0.250s', '\n'.join(logs.output))
        self.assertNotIn('PRIVATE_', '\n'.join(logs.output))
        self.assertIn('PRIVATE_DOCUMENT', prepared[0])
        self.assertIn('PRIVATE_CHAT', prepared[0])
        self.assertEqual(prepared[1], [{'file': 'PRIVATE_FILENAME', 'page': None}])

    def test_stream_logs_first_text_and_provider_durations_preserving_api(self):
        self.model.stream_complete.return_value = iter([
            SimpleNamespace(delta='PRIVATE_ANSWER', raw={}),
            SimpleNamespace(delta='', raw=dict(done=True, done_reason='stop',
                load_duration=1000000000, prompt_eval_duration=2000000000,
                eval_duration=3000000000, eval_count=6)),
        ])
        with patch.object(self.rag, 'prepare_evidence', return_value=('PRIVATE_PROMPT', [], .5, [], 'question')), \
             patch.object(self.rag, 'perf_counter', side_effect=[0, 4, 8, 8]), \
             self.assertLogs('uvicorn.error', level='INFO') as logs:
            stream = self.rag.stream_question('PRIVATE_QUESTION')
            next(stream)
            next(stream)
            self.assertEqual(next(stream), {'type':'delta', 'text':'PRIVATE_ANSWER'})
            self.assertIn('first_text=4.000s', '\n'.join(logs.output))
            done = list(stream)[-1]
        self.model.stream_complete.assert_called_once_with('PRIVATE_PROMPT')
        self.assertEqual(set(done), {'type','answer','sources','timings'})
        self.assertEqual(done['timings'], dict(retrieval_seconds=.5, generation_seconds=8,
            first_text_seconds=4, load_seconds=1, prompt_eval_seconds=2, output_tokens_per_second=2))
        text = '\n'.join(logs.output)
        self.assertIn('total=8.000s completed=True', text)
        self.assertIn('ollama_load=1.000s ollama_prompt_eval=2.000s ollama_generation=3.000s', text)
        self.assertNotIn('PRIVATE_', text)

    def test_failed_stream_logs_elapsed_without_exception_or_prompt_content(self):
        self.model.stream_complete.side_effect = RuntimeError('PRIVATE_PROVIDER_ERROR')
        with patch.object(self.rag, 'prepare_evidence', return_value=('PRIVATE_PROMPT', [], .5, [], 'question')), \
             patch.object(self.rag, 'perf_counter', side_effect=[0, 3]), \
             self.assertLogs('uvicorn.error', level='INFO') as logs:
            with self.assertRaisesRegex(RuntimeError, 'PRIVATE_PROVIDER_ERROR'):
                list(self.rag.stream_question('PRIVATE_QUESTION'))
        text = '\n'.join(logs.output)
        self.assertIn('total=3.000s completed=False first_text=n/a', text)
        self.assertIn('ollama_generation=n/a', text)
        self.assertNotIn('PRIVATE_', text)

    def test_missing_provider_fields_are_unavailable_not_zero_in_logs(self):
        self.assertEqual(self.rag.provider_seconds({}, 'eval_duration'), 'n/a')
        self.assertEqual(self.rag.provider_seconds({'eval_duration':0}, 'eval_duration'), '0.000s')

    def test_no_evidence_skips_model_and_preserves_refusal_response(self):
        with patch.object(self.rag, 'retrieve', return_value=dict(passages=[], seconds=.5, history_used=False)), \
             self.assertLogs('uvicorn.error', level='INFO') as logs:
            done = list(self.rag.stream_question('PRIVATE_QUESTION'))[-1]
        self.assertEqual(done, dict(type='done', answer='I could not find that in the notes.',
                                    sources=[], timings={'retrieval_seconds': .5}))
        self.model.stream_complete.assert_not_called()
        self.assertIn('passages=0 model_call=false', '\n'.join(logs.output))


if __name__ == '__main__':
    unittest.main()
