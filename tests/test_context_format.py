"""Exercise actual answer preparation with database and model interfaces stubbed."""
import copy
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class ContextFormat(unittest.TestCase):
    def setUp(self):
        setting = patch.dict(os.environ, {'ASH_CONTEXT_FORMAT': 'plain'})
        setting.start()
        self.addCleanup(setting.stop)
        self.model = Mock()
        with patch.dict(sys.modules, {
            'chromadb': SimpleNamespace(PersistentClient=Mock(return_value=SimpleNamespace(
                get_or_create_collection=Mock(return_value=Mock())))),
            'ollama': SimpleNamespace(embed=Mock()),
            'llama_index.llms.ollama': SimpleNamespace(Ollama=Mock(return_value=self.model)),
        }):
            spec = importlib.util.spec_from_file_location('context_format_rag', ROOT/'app/rag.py')
            self.rag = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(self.rag)
        self.passages = [
            {'id': 'a', 'text': '  Full first text\r\n| Header |\n| Value |\n',
             'metadata': {'file_name': 'OS.pdf', 'page_label': '7', 'custom': 'retain'}},
            {'id': 'b', 'text': '\nSecond passage: Ω\n',
             'metadata': {'file_name': 'notes.txt'}},
        ]

    def test_default_plain_is_exact_and_switch_is_reversible(self):
        del os.environ['ASH_CONTEXT_FORMAT']
        expected = '\n\n'.join(p['text'] for p in self.passages)
        self.assertEqual(self.rag.format_context(self.passages), expected)
        os.environ['ASH_CONTEXT_FORMAT'] = 'structured'
        self.assertIn('[Passage 1 |', self.rag.format_context(self.passages))
        os.environ['ASH_CONTEXT_FORMAT'] = 'plain'
        self.assertEqual(self.rag.format_context(self.passages), expected)

    def test_structured_preserves_exact_text_order_and_metadata(self):
        os.environ['ASH_CONTEXT_FORMAT'] = 'structured'
        original = copy.deepcopy(self.passages)
        self.assertEqual(self.rag.format_context(self.passages),
            '[Passage 1 | Document: OS.pdf | Page: 7]\n' + self.passages[0]['text']
            + '\n[End passage 1]\n\n[Passage 2 | Document: notes.txt | Page: unknown]\n'
            + self.passages[1]['text'] + '\n[End passage 2]')
        self.assertEqual(self.passages, original)

    def test_missing_empty_and_numeric_page_labels(self):
        os.environ['ASH_CONTEXT_FORMAT'] = 'structured'
        for value in (None, '', '  ', 0, 12, 'iv'):
            with self.subTest(page=value):
                metadata = {'page_label': value}
                page = 'unknown' if value is None or not str(value).strip() else str(value)
                self.assertIn(f'Document: unknown | Page: {page}]',
                              self.rag.format_context([{'text': 'Evidence', 'metadata': metadata}]))
        self.assertIn('Page: unknown]', self.rag.format_context([{'text': 'Evidence'}]))

    def test_empty_context_and_invalid_configuration(self):
        for value in ('plain', 'structured'):
            os.environ['ASH_CONTEXT_FORMAT'] = value
            self.assertEqual(self.rag.format_context([]), '')
        os.environ['ASH_CONTEXT_FORMAT'] = 'typo'
        with self.assertRaisesRegex(ValueError, 'ASH_CONTEXT_FORMAT'):
            self.rag.format_context(self.passages)

    def test_actual_stream_receives_formatted_context_and_unchanged_sources(self):
        retrieval = dict(passages=self.passages, seconds=.1, history_used=True)
        history = [SimpleNamespace(role='user', content='Explain FCFS.')]
        with patch.object(self.rag, 'retrieve', return_value=retrieval) as retrieve:
            plain = self.rag.prepare_evidence('What is its order?', 'Operating Systems', history)
            os.environ['ASH_CONTEXT_FORMAT'] = 'structured'
            structured = self.rag.prepare_evidence('What is its order?', 'Operating Systems', history)
            # Only context changes, including for conversational follow-ups.
            plain_context = '\n\n'.join(p['text'] for p in self.passages)
            self.assertEqual(plain[0].replace(plain_context, '<CONTEXT>'),
                             structured[0].replace(self.rag.format_context(self.passages), '<CONTEXT>'))
            self.assertEqual(plain[1:], structured[1:])
            self.assertIs(structured[3], self.passages)
            self.assertEqual(structured[1], [{'file': 'OS.pdf', 'page': '7'},
                                             {'file': 'notes.txt', 'page': None}])
            self.model.stream_complete.return_value = iter([
                SimpleNamespace(delta='Answer', raw={}),
                SimpleNamespace(delta='', raw={'done': True, 'done_reason': 'stop'}),
            ])
            events = list(self.rag.stream_question('What is its order?', 'Operating Systems', history))
            self.model.stream_complete.assert_called_once_with(structured[0])
            self.assertEqual(events[-1]['sources'], plain[1])
            self.assertEqual(retrieve.call_count, 3)
            for call in retrieve.call_args_list:
                self.assertEqual(call.args[:2], ('What is its order?', 'Operating Systems'))
                self.assertIs(call.kwargs['history'], history)


if __name__ == '__main__':
    unittest.main()
