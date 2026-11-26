"""Validation-only frozen selectors. No tuning interface; never imported by production."""
from app.retrieval import heading_score, heading_terms

BONUS_CAP = 0.20
DISTANCE_LIMIT = 1.1
PASSAGE_LIMIT = 5
POLICIES = ('current', 'bounded_020')


def select(candidates, query, policy):
    if policy not in POLICIES:
        raise ValueError('Only the two frozen selectors are allowed')
    if not candidates or candidates[0]['distance'] > DISTANCE_LIMIT:
        return []
    if policy == 'current':
        return sorted(candidates, key=lambda p: (-heading_score(p['text'], query), p['distance']))[:PASSAGE_LIMIT]
    count = max(len(heading_terms(query)), 1)
    return sorted(candidates, key=lambda p: (
        p['distance'] - BONUS_CAP * min(heading_score(p['text'], query) / count, 1),
        p['distance'], p['id']))[:PASSAGE_LIMIT]
