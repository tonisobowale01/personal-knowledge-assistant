"""Thread configuration and installed-wrapper forwarding, without live model or DB calls."""
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


class OllamaThreads(unittest.TestCase):
    def load_rag(self, value):
        environment = dict(os.environ)
        environment.pop('ASH_OLLAMA_THREADS', None)
        if value is not None:
            environment['ASH_OLLAMA_THREADS'] = value
        self.chroma = Mock()
        self.constructor = Mock()
        with patch.dict(os.environ, environment, clear=True), patch('os.cpu_count', return_value=8), \
             patch.dict(sys.modules, {
                 'chromadb': SimpleNamespace(PersistentClient=self.chroma),
                 'ollama': SimpleNamespace(embed=Mock()),
                 'llama_index.llms.ollama': SimpleNamespace(Ollama=self.constructor),
             }):
            spec = importlib.util.spec_from_file_location('thread_config_rag', ROOT/'app/rag.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        return module

    def test_unset_preserves_model_defaults_and_context_window(self):
        self.load_rag(None)
        self.constructor.assert_called_once_with(model='llama3.2:3b',
            base_url='http://127.0.0.1:11434', context_window=8192,
            request_timeout=180.0, additional_kwargs={})

    def test_valid_thread_counts_are_forwarded_at_initialization(self):
        for value, expected in [('1', 1), ('4', 4), ('8', 8), (' 4 ', 4)]:
            with self.subTest(value=value):
                self.load_rag(value)
                self.assertEqual(self.constructor.call_args.kwargs['additional_kwargs'], {'num_thread': expected})
                self.assertEqual(self.constructor.call_args.kwargs['context_window'], 8192)

    def test_invalid_values_fail_before_database_or_model_initialization(self):
        for value in ['', ' ', '0', '-1', '+4', '4.0', 'four', '9', 'true', '４', '9'*5000]:
            with self.subTest(value=value[:20]):
                with self.assertRaisesRegex(ValueError, 'ASH_OLLAMA_THREADS must be a whole number between 1 and 8'):
                    self.load_rag(value)
                self.chroma.assert_not_called()
                self.constructor.assert_not_called()

    def test_unknown_cpu_count_uses_safe_single_thread_limit(self):
        module = self.load_rag(None)
        with patch.dict(os.environ, {'ASH_OLLAMA_THREADS': '1'}), patch('os.cpu_count', return_value=None):
            self.assertEqual(module.ollama_thread_options(), {'num_thread': 1})
            os.environ['ASH_OLLAMA_THREADS'] = '2'
            with self.assertRaisesRegex(ValueError, 'between 1 and 1'):
                module.ollama_thread_options()

    def test_installed_wrapper_sends_num_thread_in_streaming_options(self):
        # Use the real installed wrapper with a fake HTTP client: no Ollama request.
        from llama_index.llms.ollama import Ollama
        for additional in ({}, {'num_thread': 4}, {'num_thread': 8}):
            with self.subTest(options=additional):
                client = Mock()
                client.chat.return_value = iter([dict(model='llama3.2:3b',
                    message={'role':'assistant', 'content':'Answer'}, done=True)])
                llm = Ollama(model='llama3.2:3b', context_window=8192,
                             request_timeout=180, additional_kwargs=additional, client=client)
                chunks = list(llm.stream_complete('Unchanged saved prompt'))
                self.assertTrue(chunks)
                options = client.chat.call_args.kwargs['options']
                self.assertEqual(options, {'temperature': None, 'num_ctx': 8192, **additional})
                self.assertEqual(client.chat.call_args.kwargs['model'], 'llama3.2:3b')
                self.assertTrue(client.chat.call_args.kwargs['stream'])
                self.assertEqual(client.chat.call_args.kwargs['messages'],
                                 [{'role': 'user', 'content': 'Unchanged saved prompt'}])


if __name__ == '__main__':
    unittest.main()
