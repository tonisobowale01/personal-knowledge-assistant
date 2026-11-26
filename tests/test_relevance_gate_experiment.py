"""Experiment integrity checks; no embeddings, database, or generation calls."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('gate_experiment', ROOT / 'evaluation/experiment_relevance_gate.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


class GateExperiment(unittest.TestCase):
    def test_error_rates_use_separate_denominators(self):
        rows = [{'case': {'id': 'good', 'answerable': True}},
                {'case': {'id': 'bad1', 'answerable': False}},
                {'case': {'id': 'bad2', 'answerable': False}}]
        score = gate.score(rows, {'good': False, 'bad1': True, 'bad2': False})
        self.assertEqual(score['false_reject_rate'], 1)
        self.assertEqual(score['false_accept_rate'], .5)

    def test_course_gap_uses_only_other_course_and_full_selected_evidence(self):
        p = dict(text='Domain name resolution', metadata={'course': 'Network'}, distance=.8)
        result = {'queries': ['domain name'], 'candidates': [p], 'passages': [p]}
        outside = dict(text='irrelevant', metadata={'course': 'Music'}, distance=.5)
        f = gate.features(result, [p, outside], 'Network', [p, outside])
        self.assertAlmostEqual(f['course_gap'], .3)
        self.assertEqual(f['weighted_coverage'], 1)
        self.assertFalse(gate.accept(f, 'course_relative', margin=.2))
        self.assertTrue(gate.accept(f, 'lexical', coverage=.5))

    def test_no_candidate_policy_can_revive_a_baseline_rejection(self):
        f = dict(baseline_accept=False, weighted_coverage=1, course_gap=-1)
        for policy in ('baseline', 'lexical', 'course_relative', 'combined'):
            self.assertFalse(gate.accept(f, policy))

    def test_validation_labels_do_not_choose_thresholds(self):
        def row(i, split, answerable, coverage):
            return dict(status='ok', case=dict(id=i, split=split, answerable=answerable,
                                               category='supported' if answerable else 'unsupported'),
                        features=dict(baseline_accept=True, weighted_coverage=coverage, course_gap=0))
        rows = [row('c1', 'calibration', True, .8), row('c2', 'calibration', False, .3),
                row('v1', 'validation', True, .4)]
        first = gate.compare({'rows': rows})
        rows[-1]['case']['answerable'] = False
        second = gate.compare({'rows': rows})
        for policy in first:
            self.assertEqual(first[policy]['coverage'], second[policy]['coverage'])
            self.assertEqual(first[policy]['margin'], second[policy]['margin'])

    def test_incomplete_capture_is_not_a_passing_rejection(self):
        with self.assertRaises(ValueError):
            gate.compare({'rows': [{'status': 'error'}]})

    def test_fixture_preserves_regressions_and_balanced_splits(self):
        cases = json.loads((ROOT / 'tests/relevance_gate_cases.json').read_text(encoding='utf-8'))['cases']
        self.assertEqual(len({c['id'] for c in cases}), len(cases))
        for category in ('supported', 'paraphrased', 'unsupported', 'wrong_course'):
            for split in ('calibration', 'validation'):
                self.assertEqual(sum(c['category'] == category and c['split'] == split for c in cases), 6)
        issues = json.loads((ROOT / 'tests/issue_cases.json').read_text(encoding='utf-8'))
        for i in ('calls_three', 'calls_list', 'deadlock_natural', 'deadlock_four', 'deadlock_keywords'):
            case = next(c for c in cases if c['id'] == i)
            self.assertEqual(case['question'], next(c for c in issues if c['id'] == i)['question'])
            self.assertTrue(case['answerable'])


if __name__ == '__main__':
    unittest.main()
