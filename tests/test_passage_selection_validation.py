"""No database or generation calls: validate freeze, new suite, and scoring boundaries."""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


frozen = module('frozen_selection', 'evaluation/frozen_bounded_heading_020.py')
summary = module('validation_summary', 'evaluation/summarize_selection_validation.py')


class FrozenValidation(unittest.TestCase):
    def test_frozen_source_hashes_and_configuration(self):
        manifest = json.loads((ROOT / 'evaluation/passage_selection_validation_freeze.json').read_text())
        self.assertFalse(manifest['tuning_allowed'])
        self.assertEqual(frozen.BONUS_CAP, .20)
        self.assertEqual(frozen.DISTANCE_LIMIT, 1.1)
        self.assertEqual(frozen.PASSAGE_LIMIT, 5)
        for path, expected in manifest['sha256'].items():
            # Evaluated sources are archived when production gains opt-in behavior.
            # Keep verifying the historical fingerprint without freezing production forever.
            archives = {
                'app/retrieval.py': 'benchmarks/retrieval_before_configurable_selector.py',
                'app/rag.py': 'benchmarks/rag_before_structured_context.py',
            }
            source = ROOT / archives.get(path, path)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected, path)
        with self.assertRaises(ValueError):
            frozen.select([], 'Question', 'heading_0.10')

    def test_new_questions_separate_and_cover_required_scenarios(self):
        old = json.loads((ROOT / 'tests/passage_selection_cases.json').read_text(encoding='utf-8'))['cases']
        new = json.loads((ROOT / 'tests/passage_selection_validation_cases.json').read_text(encoding='utf-8'))['cases']
        self.assertFalse({c['question'].casefold().strip() for c in old} & {c['question'].casefold().strip() for c in new})
        tags = {t for c in new for t in c['tags']}
        self.assertTrue({'paraphrase', 'multipart', 'multiple_passages', 'misleading_heading', 'followup', 'wrong_course', 'unsupported_detail', 'partial_support'} <= tags)
        self.assertEqual(sum(c['answerable'] for c in new), 12)
        for case in new:
            if 'multiple_passages' in case['tags']:
                self.assertGreater(len({(u['file'], u['page']) for u in case['required_units']}), 1)

    def test_answer_and_evidence_scores_are_separate(self):
        def row(i, answerable, kind):
            return dict(case=dict(id=i, answerable=answerable, kind=kind, required_units=[{}] if answerable else []),
                        policies={p:dict(sufficient=True if answerable else None, passages=[]) for p in frozen.POLICIES})
        capture = {'rows': [row('supported', True, 'supported'), row('unsupported', False, 'unsupported')]}
        answers = {'rows': []}
        review = {'cases': {}}
        for i in ('supported', 'unsupported'):
            answers['rows'].append(dict(case_id=i, answers={p:dict(status='completed', prompt_sha256='same', context_ids=[], result={'timings': {}}) for p in frozen.POLICIES}))
            review['cases'][i] = dict(passage_grades={}, answers={p:dict(reviewed=True, required_points_present=[False] if i == 'supported' else [], factual_errors=[], unsupported_claims=[], inappropriate_refusal=i == 'supported', appropriate_evidence_boundary=i == 'unsupported') for p in frozen.POLICIES})
        out = summary.summarize(capture, answers, review)['results']['current']
        self.assertEqual(out['sufficient_ids'], ['supported'])
        self.assertEqual(out['complete_answer_ids'], [])
        self.assertEqual(out['appropriate_refusal_ids'], ['unsupported'])
        self.assertEqual(out['passed_ids'], ['unsupported'])

    def test_missing_answer_reviews_are_not_counted_as_success(self):
        with self.assertRaises(ValueError):
            summary.summarize({'rows': [{'case': {'id': 'missing'}}]}, {'rows': []}, {'cases': {}})

    def test_generation_failure_does_not_remove_retrieval_evidence(self):
        capture = {'rows': [dict(case=dict(id='a', answerable=True, kind='supported', required_units=[{}]),
                                policies={p:dict(sufficient=True, passages=[{'id':'source'}]) for p in frozen.POLICIES})]}
        answers = {'rows': [dict(case_id='a', answers={p:dict(status='error', prompt_sha256='same', context_ids=['source']) for p in frozen.POLICIES})]}
        review = {'cases': {'a': dict(passage_grades={'source':'direct'}, answers={p:dict(reviewed=False, required_points_present=[False]) for p in frozen.POLICIES})}}
        out = summary.summarize(capture, answers, review)['results']['current']
        self.assertEqual(out['sufficient_ids'], ['a'])
        self.assertEqual(out['positive_selected_passages'], 1)
        self.assertEqual(out['direct_passages'], 1)
        self.assertEqual(out['passed_ids'], [])
        self.assertEqual(out['generation_error_ids'], ['a'])


if __name__ == '__main__':
    unittest.main()
