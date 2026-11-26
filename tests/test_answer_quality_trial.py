"""Prompt-only experiment integrity; no model, embeddings or database calls."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('quality_trial', ROOT / 'experiments/answer_quality_trial.py')
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)


class AnswerQualityTrial(unittest.TestCase):
    def test_only_instruction_prefix_changes(self):
        suffix = 'notes with full meaning\n\n    Question:\n    What is it?\nConversation: prior user topic'
        original = 'Old instructions\n\n    Context:\n' + suffix
        proposed = trial.alternative_prompt(original)
        self.assertEqual(proposed.split('    Context:\n',1)[1], suffix)
        self.assertIn('acronym expansion', proposed)
        self.assertIn('For any unsupported part', proposed)

    def test_missing_prompt_or_boundary_is_rejected(self):
        for value in (None, 'Unexpected template'):
            with self.assertRaises(ValueError):
                trial.alternative_prompt(value)

    def test_budget_counts_failed_attempts_and_refuses_an_eleventh(self):
        report = {'attempts_started':0}
        for _ in range(10):
            trial.reserve_attempt(report)
        self.assertEqual(report['attempts_started'], 10)
        with self.assertRaises(ValueError):
            trial.reserve_attempt(report)

    def test_question_count_is_exact(self):
        for count in (0,4,6):
            with self.assertRaises(ValueError):
                trial.validate_plan({'rows':[{'case':{'id':str(i)}} for i in range(count)]})


if __name__ == '__main__':
    unittest.main()
