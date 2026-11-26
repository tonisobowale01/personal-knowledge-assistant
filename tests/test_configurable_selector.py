"""Portable recorded ranking regressions; no ChromaDB, Ollama or private reports."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from app.retrieval import retrieve, select_passages
from evaluation.frozen_bounded_heading_020 import select as frozen_select

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT / 'tests/configurable_selector_cases.json').read_text(encoding='utf-8'))['cases']


def collection_for(candidates):
    collection = Mock()
    collection.query.return_value = dict(
        ids=[[p['id'] for p in candidates]],
        documents=[[p['text'] for p in candidates]],
        distances=[[p['distance'] for p in candidates]],
        metadatas=[[p['metadata'] for p in candidates]])
    return collection


class ConfigurableSelector(unittest.TestCase):
    def setUp(self):
        setting = patch.dict(os.environ, {'ASH_PASSAGE_SELECTOR': 'current'})
        setting.start()
        self.addCleanup(setting.stop)

    def test_unset_configuration_preserves_default_and_switch_is_reversible(self):
        case = CASES[0]
        collection = collection_for(case['candidates'])
        embed = Mock(return_value=[1])
        del os.environ['ASH_PASSAGE_SELECTOR']
        for setting, expected in [(None, 'current'), ('bounded_020', 'bounded_020'), ('current', 'current')]:
            if setting is not None:
                os.environ['ASH_PASSAGE_SELECTOR'] = setting
            found = retrieve(case['question'], case['course'], collection, embed)
            self.assertEqual(found['selector'], expected)
            self.assertEqual([p['id'] for p in found['passages']], case['expected_ids'][expected])

    def test_invalid_configuration_fails_before_embedding_or_search(self):
        os.environ['ASH_PASSAGE_SELECTOR'] = 'bounded_0.2_typo'
        collection, embed = Mock(), Mock()
        with self.assertRaisesRegex(ValueError, 'ASH_PASSAGE_SELECTOR'):
            retrieve('Question', None, collection, embed)
        collection.query.assert_not_called()
        embed.assert_not_called()

    def test_recorded_omissions_and_existing_topic_followup_regressions(self):
        omissions = {'p_peer', 'p_calls', 'p_deadlock'}
        for case in CASES:
            for selector in ('current', 'bounded_020'):
                with self.subTest(case=case['id'], selector=selector):
                    os.environ['ASH_PASSAGE_SELECTOR'] = selector
                    collection = collection_for(case['candidates'])
                    embed = Mock(return_value=[1])
                    history = [SimpleNamespace(**m) for m in case['history']]
                    found = retrieve(case['question'], case['course'], collection, embed, history)
                    ids = [p['id'] for p in found['passages']]
                    self.assertEqual(ids, case['expected_ids'][selector])
                    self.assertEqual(ids, [p['id'] for p in frozen_select(case['candidates'], case['resolved_query'], selector)])
                    complete = all(set(ids).intersection(group) for group in case['required_reference_groups'])
                    self.assertEqual(complete, selector == 'bounded_020' or case['id'] not in omissions)
                    self.assertEqual(len(found['passages']), 5)
                    embed.assert_called_once_with(case['resolved_query'])
                    options = dict(query_embeddings=[[1]], n_results=20, include=['documents','metadatas','distances'])
                    if case['course']:
                        options['where'] = {'course': case['course']}
                    collection.query.assert_called_once_with(**options)
                    self.assertEqual(found['candidates'], case['candidates'])
                    for p in found['passages']:
                        self.assertEqual(p, next(c for c in case['candidates'] if c['id'] == p['id']))

    def test_both_modes_preserve_empty_distance_boundary_and_full_neighbours(self):
        for selector in ('current', 'bounded_020'):
            with self.subTest(selector=selector):
                os.environ['ASH_PASSAGE_SELECTOR'] = selector
                for distances, count in [([], 0), ([1.1001], 0), ([float('nan')], 0), ([1.1, 1.8], 2)]:
                    candidates = [dict(id=str(i), text='Full stored text', distance=d,
                                       metadata={'file_name':'notes.txt', 'custom_tag':'preserved'}) for i,d in enumerate(distances)]
                    collection = collection_for(candidates)
                    out = retrieve('Question', None, collection, lambda q:[1])
                    self.assertEqual(len(out['passages']), count)
                    self.assertEqual(out['distance_limit'], 1.1)
                    self.assertNotIn('where', collection.query.call_args.kwargs)
                    if count:
                        self.assertEqual(out['passages'], candidates)

    def test_bounded_ties_and_empty_query_match_frozen_implementation(self):
        candidates = [dict(id=i, text='Background', distance=.3, metadata={}) for i in ('z','a','b')]
        for query in ('123', 'What is it?'):
            for selector in ('current', 'bounded_020'):
                self.assertEqual(select_passages(candidates, query, selector), frozen_select(candidates, query, selector))


if __name__ == '__main__':
    unittest.main()
