"""Conservative context cleanup and real backend integration, without inference."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from app.context import compact_text, context_passages

ROOT = Path(__file__).resolve().parents[1]


class ContextSize(unittest.TestCase):
    def test_default_full_and_explicit_full_preserve_original_objects(self):
        passages = [{'text':'\n\nHeading\n\n\nDefinition\n', 'metadata': {}}]
        with patch.dict(os.environ):
            os.environ.pop('ASH_CONTEXT_SIZE', None)
            self.assertIs(context_passages(passages), passages)
            os.environ['ASH_CONTEXT_SIZE'] = 'full'
            self.assertIs(context_passages(passages), passages)

    def test_removes_only_surplus_blank_whitespace(self):
        original = '\n \nHeading\r\n\u00a0\r\n\n\nDefinition and qualification.\r\n\n- First condition\n- Second condition\n\n\n'
        compact = compact_text(original, {})
        self.assertEqual(compact, 'Heading\r\n\r\nDefinition and qualification.\r\n\n- First condition\n- Second condition\n')
        self.assertEqual([l for l in original.splitlines(True) if l.strip()],
                         [l for l in compact.splitlines(True) if l.strip()])
        self.assertLess(len(compact), len(original))

    def test_falls_back_for_tables_code_preformatted_and_unknown_controls(self):
        for text, filename in [('| Algorithm |\n\n\n| FCFS |\n', 'notes.txt'),
                               ('```\n\n\ntext\n```', 'notes.md'),
                               ('    code\n\n\nmore', 'notes.txt'),
                               ('print(1)\n\n\nprint(2)', 'code.py'),
                               ('Page\f\n\n\nText', 'notes.pdf'),
                               ('\n \n\n', 'notes.txt')]:
            with self.subTest(filename=filename, text=text):
                self.assertEqual(compact_text(text, {'file_name':filename}), text)

    def test_no_length_limit_or_topic_filtering_even_for_multipart(self):
        text = ('Definition and exception\n- Necessary condition\n' * 1000
                + '\n\n\nNetworking\nBridge and router qualifications\nMulticore\nCommunication efficiency only\n')
        compact = compact_text(text, {})
        self.assertEqual([l for l in text.splitlines(True) if l.strip()],
                         [l for l in compact.splitlines(True) if l.strip()])
        self.assertIn('Networking\nBridge and router qualifications', compact)

    def test_deadlock_system_call_and_networking_facts_stay_complete(self):
        sections = [
            'Deadlock\nAll four conditions are necessary:\n- Mutual exclusion\n- Hold and wait\n- No preemption\n- Circular wait\nA cycle alone is not sufficient with multiple resource instances.\n',
            'System calls\n- Process control\n- File management\n- Device management\n- Information maintenance\n- Communications\n- Protection\n',
            'Network devices\nBridges connect LANs using the same protocol.\nRouters connect different networks.\nSwitches forward using MAC addresses.\nBus cable failure disables the network.\nStar hub failure disables the network; one endpoint failure does not.\n',
        ]
        for text in sections:
            with self.subTest(section=text.splitlines()[0]):
                self.assertEqual(compact_text('\n\n' + text + '\n\n', {}), text)

    def test_order_metadata_and_selected_regression_passages_preserved(self):
        fixtures = json.loads((ROOT/'tests/configurable_selector_cases.json').read_text(encoding='utf-8'))
        with patch.dict(os.environ, {'ASH_CONTEXT_SIZE':'compact'}):
            for case in fixtures['cases']:
                passages = case['candidates']
                before = copy.deepcopy(passages)
                prepared = context_passages(passages)
                self.assertEqual(passages, before)
                self.assertEqual([p['id'] for p in prepared], [p['id'] for p in passages])
                for original, compact in zip(passages, prepared):
                    self.assertIs(compact['metadata'], original['metadata'])
                    self.assertEqual(compact['text'], original['text'])

    def test_invalid_setting_and_empty_evidence(self):
        with patch.dict(os.environ, {'ASH_CONTEXT_SIZE':'typo'}):
            with self.assertRaisesRegex(ValueError, 'ASH_CONTEXT_SIZE'):
                context_passages([])
        with patch.dict(os.environ, {'ASH_CONTEXT_SIZE':'compact'}):
            self.assertEqual(context_passages([]), [])

    def test_backend_only_context_changes_including_structured_labels(self):
        model = Mock()
        with patch.dict(sys.modules, {
            'chromadb':SimpleNamespace(PersistentClient=Mock(return_value=SimpleNamespace(get_or_create_collection=Mock()))),
            'ollama':SimpleNamespace(embed=Mock()),
            'llama_index.llms.ollama':SimpleNamespace(Ollama=Mock(return_value=model)),
        }):
            spec = importlib.util.spec_from_file_location('size_rag', ROOT/'app/rag.py')
            rag = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(rag)
        passages = [dict(id='first', text='Heading\n\n\nDefinition\n\u00a0\n\nException\n',
                         metadata={'file_name':'notes.pdf','page_label':'2'}),
                    dict(id='second', text='Another required part\n', metadata={'file_name':'other.txt'})]
        result = dict(passages=passages, seconds=.1, history_used=True)
        history = [SimpleNamespace(role='user', content='Explain system calls and deadlocks.')]
        with patch.object(rag, 'retrieve', return_value=result) as retrieve, \
             patch.dict(os.environ, {'ASH_CONTEXT_FORMAT':'structured','ASH_CONTEXT_SIZE':'full'}):
            full = rag.prepare_evidence('And their conditions?', history=history)
            os.environ['ASH_CONTEXT_SIZE'] = 'compact'
            with self.assertLogs('uvicorn.error', level='INFO') as logs:
                compact = rag.prepare_evidence('And their conditions?', history=history)
            self.assertEqual(full[1:], compact[1:])
            self.assertIs(compact[3], passages)
            full_context = rag.format_context(passages)
            compact_context = rag.format_context(context_passages(passages))
            self.assertEqual(full[0].replace(full_context, '<CONTEXT>'),
                             compact[0].replace(compact_context, '<CONTEXT>'))
            self.assertIn('[Passage 2 | Document: other.txt | Page: unknown]', compact[0])
            self.assertIn('saved_chars=', '\n'.join(logs.output))
            self.assertEqual(retrieve.call_count, 2)
            os.environ['ASH_CONTEXT_SIZE'] = 'full'
            self.assertEqual(rag.prepare_evidence('And their conditions?', history=history), full)


if __name__ == '__main__':
    unittest.main()
