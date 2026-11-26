"""One semantic search, then heading-aware selection of five full passages."""
from time import perf_counter
import logging
import os
import re

logger = logging.getLogger("uvicorn.error")

DEFAULT_DISTANCE_LIMIT = 1.1
CANDIDATE_LIMIT = 20
PASSAGE_LIMIT = 5
BOUNDED_HEADING_BONUS = 0.20
PASSAGE_SELECTORS = ('current', 'bounded_020')
HEADING_STOP_WORDS = set('a an the what which who whom whose is are was were be been being do does did can could would should will may might to of for in on at by from with and or if then than that this these those how when where why it its he his she her they their we our you your'.split())


def heading_terms(text):
    words = re.findall(r'[^\W\d_]+', text.casefold())
    return {word[:-1] if len(word) > 4 and word.endswith('s') and not word.endswith('ss') else word
            for word in words if word not in HEADING_STOP_WORDS}


def heading_score(text, query):
    # Allow document/course prefixes before the actual section heading.
    # Keep this bounded; it is a heading hint, not full-document keyword ranking.
    lines = [line for line in text.splitlines() if re.search(r'[^\W\d_]', line)]
    return len(heading_terms('\n'.join(lines[:4])) & heading_terms(query))


def passage_selector_setting():
    """Read per request so tests/callers do not depend on import-time environment."""
    selector = os.environ.get('ASH_PASSAGE_SELECTOR', 'current')
    if selector not in PASSAGE_SELECTORS:
        raise ValueError('ASH_PASSAGE_SELECTOR must be current or bounded_020')
    return selector


def select_passages(candidates, query, selector='current'):
    """Keep the original gate and reuse the validated, fixed 0.20 selection rule."""
    if selector not in PASSAGE_SELECTORS:
        raise ValueError('Unknown passage selector: ' + selector)
    if not candidates or not candidates[0]['distance'] <= DEFAULT_DISTANCE_LIMIT:
        return []
    if selector == 'current':
        return sorted(candidates, key=lambda p: (-heading_score(p['text'], query), p['distance']))[:PASSAGE_LIMIT]
    count = max(len(heading_terms(query)), 1)
    return sorted(candidates, key=lambda p: (
        p['distance'] - BOUNDED_HEADING_BONUS * min(heading_score(p['text'], query) / count, 1),
        p['distance'], p['id']))[:PASSAGE_LIMIT]


def history_text(history, question=None):
    recent = (history or [])[-4:]
    text = '\n'.join(f'{m.role}: {m.content}' for m in recent)
    if question is not None:
        query = retrieval_query(question, history)
        if query != question:
            anchor = query.removesuffix(f'\nFollow-up: {question}')
            if not any(m.role == 'user' and m.content.strip()[:600] == anchor for m in recent):
                text = f'user: {anchor}\n{text}'
    return text


def retrieval_query(question, history=None):
    """Supply a prior user topic for references, without generating a rewrite."""
    refers_back = re.compile(r'\b(?:it|its|he|him|his|she|her|hers|they|them|their|this|that|these|those|former|latter)\b|^\s*(?:and\b|also\b|what about\b|how about\b)', re.I)
    if not history or not refers_back.search(question):
        return question
    # Walk back through dependent follow-ups to the latest explicit user topic.
    # Assistant answers are not used as factual search material.
    users = [m.content.strip() for m in history if m.role == 'user' and m.content.strip()]
    anchor = next((text for text in reversed(users) if not refers_back.search(text)), users[-1] if users else '')
    return f'{anchor[:600]}\nFollow-up: {question}' if anchor else question


def retrieve(question, course, collection, embed, history=None):
    started = perf_counter()
    selector = passage_selector_setting()
    query = retrieval_query(question, history)
    embedding_started = perf_counter()
    embedding = embed(query)
    embedding_seconds = perf_counter() - embedding_started
    options = dict(query_embeddings=[embedding], n_results=CANDIDATE_LIMIT,
                   include=['documents', 'metadatas', 'distances'])
    if course:
        options['where'] = {'course': course}
    search_started = perf_counter()
    result = collection.query(**options)
    search_seconds = perf_counter() - search_started
    docs = (result.get('documents') or [[]])[0]
    metadata = (result.get('metadatas') or [[]])[0]
    distances = (result.get('distances') or [[]])[0]
    ids = (result.get('ids') or [[]])[0]
    candidates = [dict(id=ids[i] if i < len(ids) else None, text=text,
                       metadata=meta or {}, distance=float(distance))
                  for i, (text, meta, distance) in enumerate(zip(docs, metadata, distances))]
    passages = select_passages(candidates, query, selector)
    seconds = perf_counter() - started
    logger.info("Performance retrieval: embedding=%.3fs document_search=%.3fs total=%.3fs candidates=%d passages=%d",
                embedding_seconds, search_seconds, seconds, len(candidates), len(passages))
    return dict(queries=[query], history_used=query != question, candidates=candidates, passages=passages,
                seconds=seconds, distance_limit=DEFAULT_DISTANCE_LIMIT, selector=selector)
