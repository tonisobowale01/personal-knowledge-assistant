"""Selection experiment integrity, with no database or provider calls."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('selection_experiment', ROOT / 'evaluation/experiment_passage_selection.py')
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


def passage(i, text, distance):
    return dict(id=str(i), text=text, distance=distance, metadata={})


class PassageSelectionExperiment(unittest.TestCase):
    def test_heading_hint_cannot_override_a_large_semantic_gap(self):
        strongest = passage(0, 'Context\nBackground\nOverview\nDetails\nResource categories include several supported requests.', .1)
        weak = passage(1, 'Resource categories', .8)
        self.assertEqual(trial.select([strongest, weak], 'Resource categories', 'current')[0]['id'], '1')
        self.assertEqual(trial.select([strongest, weak], 'Resource categories', 'heading_0.20')[0]['id'], '0')

    def test_heading_hint_can_help_nearby_candidates(self):
        generic = passage(0, 'General information', .3)
        specific = passage(1, 'Resource categories', .35)
        self.assertEqual(trial.select([generic, specific], 'Resource categories', 'heading_0.20')[0]['id'], '1')

    def test_all_policies_preserve_rejection_and_five_passage_limit(self):
        candidates = [passage(i, 'Evidence', .1 + i * .01) for i in range(20)]
        for policy in trial.POLICIES:
            self.assertEqual(len(trial.select(candidates, 'Evidence', policy)), 5)
            self.assertEqual(trial.select([passage(0, 'Evidence', 1.2)], 'Evidence', policy), [])
            self.assertEqual(trial.select([], 'Evidence', policy), [])

    def test_fusion_can_use_body_evidence_beyond_heading_window(self):
        candidates = [passage(i, 'General overview', .3 + i * .01) for i in range(5)]
        candidates.append(passage(5, 'Course\nSession\nOverview\nBackground\nResource categories explain the available requests.', .36))
        self.assertNotIn('5', [p['id'] for p in trial.select(candidates, 'Resource categories', 'semantic')])
        self.assertIn('5', [p['id'] for p in trial.select(candidates, 'Resource categories', 'fusion_0.75')])

    def test_full_sufficiency_requires_all_facts_not_one_related_page(self):
        row = {'case': {'id': 'comparison', 'answerable': True}}
        labels = {'comparison': {'required_units': [{'passage_ids': ['bus']}, {'passage_ids': ['star']}],
                                 'passage_grades': {'bus': 'direct', 'star': 'direct', 'tree': 'related'}}}
        incomplete = trial.metrics([row], {'comparison': ['bus', 'tree']}, labels)
        self.assertEqual(incomplete['sufficient_count'], 0)
        self.assertEqual(incomplete['mean_required_unit_coverage'], .5)
        complete = trial.metrics([row], {'comparison': ['bus', 'star']}, labels)
        self.assertEqual(complete['sufficient_count'], 1)

    def test_negative_questions_are_not_scored_as_sufficient(self):
        row = {'case': {'id': 'unsupported', 'answerable': False}}
        labels = {'unsupported': {'required_units': [], 'passage_grades': {'os': 'irrelevant'}}}
        m = trial.metrics([row], {'unsupported': ['os']}, labels)
        self.assertEqual(m['sufficient_count'], 0)
        self.assertIsNone(m['sufficient_rate'])

    def test_selection_does_not_mutate_candidate_text_or_order(self):
        candidates = [passage(i, 'Evidence ' + str(i), .2 + .1 * i) for i in range(6)]
        before = json.dumps(candidates)
        for policy in trial.POLICIES:
            trial.select(candidates, 'Evidence', policy)
        self.assertEqual(json.dumps(candidates), before)

    def test_original_cases_and_histories_are_preserved(self):
        suite = json.loads((ROOT / 'tests/passage_selection_cases.json').read_text(encoding='utf-8'))['cases']
        for name in ('answer_cases', 'baseline_cases', 'issue_cases'):
            original = json.loads((ROOT / f'tests/{name}.json').read_text(encoding='utf-8'))
            for case in original:
                origin = f'tests/{name}.json:' + case['id']
                matches = [c for c in suite if origin in c['origins']]
                self.assertEqual(len(matches), 1, origin)
                self.assertEqual(matches[0]['question'].strip().casefold(), case['question'].strip().casefold())
                self.assertEqual(matches[0]['history'], case.get('history', []))


if __name__ == '__main__':
    unittest.main()
