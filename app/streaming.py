"""Cancellable streaming transport; reuse answer preparation and model settings."""
from functools import partial
import json
import logging
from time import perf_counter

import anyio
import httpx
import ollama

logger = logging.getLogger('uvicorn.error')


async def generate_answer(prepare, llm, question, course=None, history=None):
    yield {'type':'status', 'message':'Searching uploaded notes…'}
    prompt, sources, retrieval_seconds, _, _ = await anyio.to_thread.run_sync(
        partial(prepare, question, course, history), abandon_on_cancel=True)
    yield {'type':'status', 'message':'Relevant information prepared.'}
    if prompt is None:
        answer = 'I could not find that in the notes.'
        yield {'type':'delta','text':answer}
        yield {'type':'done','answer':answer,'sources':[], 'timings':{'retrieval_seconds':retrieval_seconds}}
        return
    yield {'type':'status','message':'Generating an answer…'}
    # Copy preserves the wrapper's exact options. Only the HTTP connection is request-scoped.
    model = llm.model_copy()
    client = ollama.AsyncClient(host=llm.base_url, timeout=llm.request_timeout)
    model._async_client = client
    started = perf_counter()
    first_text = None
    parts, final, stream = [], None, None
    try:
        stream = await model.astream_complete(prompt)
        async for chunk in stream:
            if chunk.delta:
                if first_text is None:
                    first_text = perf_counter() - started
                    logger.info('Performance generation: first_text=%.3fs', first_text)
                parts.append(chunk.delta)
                yield {'type':'delta','text':chunk.delta}
            if (chunk.raw or {}).get('done'):
                final = chunk.raw
    finally:
        # Shield cleanup from ASGI disconnect cancellation. Closing this client's HTTP
        # transport also closes a response blocked before its first token.
        with anyio.CancelScope(shield=True):
            try:
                if stream is not None and hasattr(stream, 'aclose'):
                    await stream.aclose()
            finally:
                await client.close()
        def duration(field):
            value = (final or {}).get(field)
            return 'n/a' if value is None else f'{value / 1e9:.3f}s'
        logger.info('Performance generation: total=%.3fs completed=%s first_text=%s ollama_load=%s ollama_prompt_eval=%s ollama_generation=%s',
                    perf_counter()-started, bool(final and parts and final.get('done_reason') != 'length'),
                    'n/a' if first_text is None else f'{first_text:.3f}s',
                    duration('load_duration'), duration('prompt_eval_duration'), duration('eval_duration'))
    if not final or not parts or final.get('done_reason') == 'length':
        raise RuntimeError('The model response did not finish normally')
    eval_seconds = (final.get('eval_duration') or 0) / 1e9
    timings = dict(retrieval_seconds=retrieval_seconds, generation_seconds=perf_counter()-started,
                   first_text_seconds=first_text, load_seconds=(final.get('load_duration') or 0)/1e9,
                   prompt_eval_seconds=(final.get('prompt_eval_duration') or 0)/1e9,
                   output_tokens_per_second=(final.get('eval_count') or 0)/eval_seconds if eval_seconds else None)
    yield {'type':'done','answer':''.join(parts),'sources':sources,'timings':timings}


async def response_events(stream, is_disconnected, save_complete):
    async with anyio.create_task_group() as group:
        async def watch_disconnect():
            while True:
                if await is_disconnected():
                    group.cancel_scope.cancel()
                    return
                await anyio.sleep(.1)
        group.start_soon(watch_disconnect)
        try:
            async for event in stream:
                if event['type'] == 'done':
                    save_complete(event)
                yield json.dumps(event, ensure_ascii=False) + '\n'
        except Exception as exc:
            logger.error('Streaming answer failed (%s)', type(exc).__name__)
            if isinstance(exc, (ConnectionError, httpx.ConnectError, httpx.ConnectTimeout)):
                message = 'Ollama is unavailable. Start Ollama and check that llama3.2:3b and nomic-embed-text are installed, then retry. No complete answer was saved.'
            elif isinstance(exc, (TimeoutError, httpx.TimeoutException)):
                message = 'The answer request timed out. Check Ollama and the saved chat before retrying.'
            else:
                message = 'Could not finish the answer. Check that Ollama is running and inspect the saved chat before retrying.'
            yield json.dumps({'type':'error','message':message}) + '\n'
        finally:
            group.cancel_scope.cancel()
            with anyio.CancelScope(shield=True):
                await stream.aclose()
