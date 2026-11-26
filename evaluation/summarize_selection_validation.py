"""Aggregate explicit assistant reviews; never automatically judge answer content."""
import argparse
import hashlib
import json
from pathlib import Path
import statistics


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(capture, answers, review):
    rows = {r['case']['id']: r for r in capture['rows']}
    pairs = {r['case_id']: r for r in answers['rows']}
    if set(rows) != set(pairs) or set(rows) != set(review['cases']):
        raise ValueError('Capture, answers and reviews must have exactly the same cases')
    results = {}
    for policy in ('current', 'bounded_020'):
        positives = [i for i, r in rows.items() if r['case']['answerable']]
        negative = [i for i, r in rows.items() if r['case']['kind'] in ('unsupported', 'wrong_course')]
        partial = [i for i, r in rows.items() if r['case']['kind'] == 'partial']
        accepted, completed, factual, unsupported, complete, passed = [], [], [], [], [], []
        refusal_good, partial_good, inappropriate = [], [], []
        generation, first, prompt = [], [], []
        direct, related, irrelevant, passage_count = 0, 0, 0, 0
        for i, row in rows.items():
            generated = pairs[i]['answers'][policy]
            grade = review['cases'][i]['answers'][policy]
            if row['policies'][policy]['passages']:
                accepted.append(i)
            if i in positives:
                for p in row['policies'][policy]['passages']:
                    g = review['cases'][i]['passage_grades'][p['id']]
                    direct += g == 'direct'
                    related += g == 'related'
                    irrelevant += g == 'irrelevant'
                    passage_count += 1
            if len(grade['required_points_present']) != len(row['case']['required_units']):
                raise ValueError('Point review does not match predeclared rubric: ' + i)
            if generated['status'] != 'completed':
                if grade.get('reviewed'):
                    raise ValueError('Cannot grade a generation error as an answer')
                continue
            if not grade['reviewed']:
                raise ValueError('Unreviewed answer: ' + i)
            completed.append(i)
            if grade['factual_errors']:
                factual.append(i)
            if grade['unsupported_claims']:
                unsupported.append(i)
            if i in positives and all(grade['required_points_present']):
                complete.append(i)
            if grade['inappropriate_refusal']:
                inappropriate.append(i)
            if i in negative and grade['appropriate_evidence_boundary']:
                refusal_good.append(i)
            if i in partial and grade['appropriate_evidence_boundary'] and all(grade['required_points_present']):
                partial_good.append(i)
            good_content = (i in complete if i in positives else i in partial_good if i in partial else i in refusal_good)
            if good_content and not grade['factual_errors'] and not grade['unsupported_claims'] and not grade['inappropriate_refusal']:
                passed.append(i)
            timings = generated.get('result', {}).get('timings', {})
            if timings.get('generation_seconds') is not None:
                generation.append(timings['generation_seconds'])
                first.append(timings['first_text_seconds'])
                prompt.append(timings['prompt_eval_seconds'])
        sufficient = [i for i in positives if rows[i]['policies'][policy]['sufficient']]
        results[policy] = dict(total_cases=len(rows), answerable_cases=len(positives),
                               sufficient_ids=sufficient, complete_answer_ids=complete,
                               factual_error_ids=factual, unsupported_claim_ids=unsupported,
                               appropriate_refusal_ids=refusal_good, refusal_cases=len(negative),
                               partial_success_ids=partial_good, partial_cases=len(partial),
                               inappropriate_refusal_ids=inappropriate, passed_ids=passed,
                               completed_ids=completed, accepted_ids=accepted,
                               generation_error_ids=[i for i in rows if pairs[i]['answers'][policy]['status'] != 'completed'],
                               attempted_model_count=len(accepted),
                               median_attempt_wall_seconds=statistics.median(pairs[i]['answers'][policy]['wall_seconds'] for i in rows if 'wall_seconds' in pairs[i]['answers'][policy]) if any('wall_seconds' in pairs[i]['answers'][policy] for i in rows) else None,
                               direct_passages=direct, related_passages=related,
                               irrelevant_passages=irrelevant, positive_selected_passages=passage_count,
                               model_answer_count=len(generation),
                               median_generation_seconds=statistics.median(generation) if generation else None,
                               median_first_text_seconds=statistics.median(first) if first else None,
                               median_prompt_eval_seconds=statistics.median(prompt) if prompt else None)
    cur, new = results['current'], results['bounded_020']
    comparison = dict(evidence_improved=sorted(set(new['sufficient_ids']) - set(cur['sufficient_ids'])),
                      evidence_regressed=sorted(set(cur['sufficient_ids']) - set(new['sufficient_ids'])),
                      answer_improved=sorted(set(new['passed_ids']) - set(cur['passed_ids'])),
                      answer_regressed=sorted(set(cur['passed_ids']) - set(new['passed_ids'])),
                      identical_prompt_ids=[i for i in rows if pairs[i]['answers']['current']['prompt_sha256'] == pairs[i]['answers']['bounded_020']['prompt_sha256']],
                      same_evidence_set_ids=[i for i in rows if set(pairs[i]['answers']['current']['context_ids']) == set(pairs[i]['answers']['bounded_020']['context_ids'])])
    return dict(results=results, comparison=comparison)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--answers', type=Path, required=True)
    parser.add_argument('--review', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--diagnostic-subset', action='store_true', help='Explicitly score only retry cases; never use this for the primary run')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('Output already exists')
    capture, answers, review = read(args.capture), read(args.answers), read(args.review)
    if not answers.get('completed'):
        parser.error('Generation run incomplete')
    if answers['capture_sha256'] != sha(args.capture) or review['answers_sha256'] != sha(args.answers) or review['capture_sha256'] != sha(args.capture):
        parser.error('Input fingerprints do not match')
    if args.diagnostic_subset:
        ids = {r['case_id'] for r in answers['rows']}
        if not ids or not ids <= {r['case']['id'] for r in capture['rows']}:
            parser.error('Invalid diagnostic case IDs')
        capture = {**capture, 'rows': [r for r in capture['rows'] if r['case']['id'] in ids]}
    result = summarize(capture, answers, review)
    result.update(capture_sha256=sha(args.capture), answers_sha256=sha(args.answers), review_sha256=sha(args.review), experiment_sha256=sha(Path(__file__)), diagnostic_subset=args.diagnostic_subset)
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
