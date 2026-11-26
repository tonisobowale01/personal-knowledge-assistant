import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('baseline',Path(__file__).resolve().parents[1]/'evaluation/run_baseline.py')
baseline=importlib.util.module_from_spec(spec);spec.loader.exec_module(baseline)

class BaselineMetrics(unittest.TestCase):
    def test_page_labels_duplicates_and_partial_recall(self):
        case={'category':'direct','reference_sources':[{'file':'a.pdf','page':'2'},{'file':'a.pdf','page':'3'}]}
        p={'metadata':{'file_name':'a.pdf','page_label':2}}
        wrong={'metadata':{'file_name':'other.pdf','page_label':'2'}}
        scores=baseline.metrics(case,[p,p,wrong],[wrong,p])
        self.assertEqual(scores['candidate_reference_recall'],.5)
        self.assertEqual(scores['selected_reference_recall'],.5)
        self.assertEqual(scores['selected_reference_mrr'],.5)
        self.assertIsNone(scores['manual_answer_grounding'])

    def test_out_of_scope_is_not_automatically_a_correct_refusal(self):
        scores=baseline.metrics({'category':'out_of_scope'},[],[])
        self.assertIsNone(scores['selected_reference_recall'])
        self.assertFalse(scores['retrieved_for_out_of_scope'])
        self.assertIsNone(scores['manual_answer_grounding'])

    def test_text_source_and_missing_reference(self):
        case={'category':'followup','reference_sources':[{'file':'a.txt','page':None}]}
        scores=baseline.metrics(case,[],[])
        self.assertEqual(scores['selected_reference_recall'],0)
        self.assertEqual(scores['selected_reference_mrr'],0)
        self.assertTrue(baseline.source_matches({'metadata':{'file_name':'a.txt'}},case['reference_sources'][0]))
