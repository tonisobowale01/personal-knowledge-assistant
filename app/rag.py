from pathlib import Path
import logging
import os
from time import perf_counter
from app.retrieval import retrieve, history_text
from app.context import context_passages

import chromadb
import ollama
from llama_index.llms.ollama import Ollama


def ollama_thread_options():
    value = os.environ.get("ASH_OLLAMA_THREADS")
    if value is None:
        return {}
    # Avoid oversubscribing the machine or passing malformed options to Ollama.
    limit = os.cpu_count() or 1
    message = f"ASH_OLLAMA_THREADS must be a whole number between 1 and {limit}; unset it for Ollama defaults"
    value = value.strip()
    if not value.isascii() or not value.isdecimal():
        raise ValueError(message)
    try:
        threads = int(value)
    except ValueError:
        raise ValueError(message) from None
    if not 1 <= threads <= limit:
        raise ValueError(message)
    return {"num_thread": threads}


_thread_options = ollama_thread_options()

client = chromadb.PersistentClient(path=str(Path(__file__).resolve().parents[1] / "chroma_db"))

collection = client.get_or_create_collection(name="test_notes")

logger = logging.getLogger("uvicorn.error")

llm = Ollama(
        model="llama3.2:3b",
        base_url="http://127.0.0.1:11434",
        context_window=8192,
        request_timeout=180.0,
        additional_kwargs=_thread_options,
    )

def format_context(passages):
    context_format = os.environ.get("ASH_CONTEXT_FORMAT", "plain")
    if context_format == "plain":
        return "\n\n".join(p["text"] for p in passages)
    if context_format != "structured":
        raise ValueError("ASH_CONTEXT_FORMAT must be plain or structured")
    blocks = []
    for number, passage in enumerate(passages, start=1):
        metadata = passage.get("metadata") or {}
        file_name = metadata.get("file_name") or "unknown"
        page = metadata.get("page_label")
        if page is None or not str(page).strip():
            page = "unknown"
        blocks.append(
            f"[Passage {number} | Document: {file_name} | Page: {page}]\n"
            + passage["text"]
            + f"\n[End passage {number}]"
        )
    return "\n\n".join(blocks)


def prepare_evidence(question, course=None, history=None):
    result = retrieve(
        question, course, collection,
        lambda query: ollama.embed(model="nomic-embed-text", input=query)["embeddings"][0],
        history=history,
    )
    passages = result["passages"]
    logger.info("Retrieval: %.3fs, 1 query, %d selected passages, history context: %s", result["seconds"], len(passages), result["history_used"])
    preparation_started = perf_counter()
    if not passages:
        logger.info("Performance preparation: context_prompt=%.3fs passages=0 model_call=false",
                    perf_counter() - preparation_started)
        return None, [], result["seconds"], [], question
    sources = [{"file": p["metadata"].get("file_name"), "page": p["metadata"].get("page_label")}
               for p in passages]
    prepared_passages = context_passages(passages)
    context = format_context(prepared_passages)
    raw_characters = sum(len(p["text"]) for p in passages)
    sent_characters = sum(len(p["text"]) for p in prepared_passages)
    logger.info("Performance context: raw_passage_chars=%d sent_passage_chars=%d saved_chars=%d",
                raw_characters, sent_characters, raw_characters - sent_characters)
    # Exact original answer prompt for standalone questions.
    prompt = f"""
    Answer the question using only the context below.

    If the answer is not in the context, say:
    "I could not find that in the notes."

    Context:
    {context}

    Question:
    {question}
    """
    # Keep saved-chat references usable without adding a query-rewriting pass.
    if history:
        prompt += "\nConversation (only for understanding references in the question):\n" + history_text(history, question)
    logger.info("Answer context: %d passages, %d characters", len(passages), len(context))
    logger.info("Performance preparation: context_prompt=%.3fs context_chars=%d prompt_chars=%d",
                perf_counter() - preparation_started, len(context), len(prompt))
    return prompt, sources, result["seconds"], passages, question

def prepare_question(question, course=None, history=None):
    prompt, sources, seconds, _, _ = prepare_evidence(question, course, history)
    return prompt, sources, seconds


def provider_seconds(raw, field):
    """Readable Ollama nanosecond durations; missing is not a measured zero."""
    value = raw.get(field)
    return "n/a" if value is None else f"{value / 1e9:.3f}s"


def stream_question(question, course=None, history=None):
    yield {"type": "status", "message": "Finding relevant notes..."}
    prompt, sources, retrieval_seconds, evidence, resolved_question = prepare_evidence(question, course, history)
    if prompt is None:
        answer = "I could not find that in the notes."
        yield {"type": "delta", "text": answer}
        yield {"type": "done", "answer": answer, "sources": [], "timings": {"retrieval_seconds": retrieval_seconds}}
        return
    yield {"type": "status", "message": "Reading notes and preparing the answer..."}
    started = perf_counter()
    first_text = None
    parts = []
    final = None
    stream = None
    try:
        stream = llm.stream_complete(prompt)
        for chunk in stream:
            raw = chunk.raw or {}
            if chunk.delta:
                if first_text is None:
                    first_text = perf_counter() - started
                    logger.info("Performance generation: first_text=%.3fs", first_text)
                parts.append(chunk.delta)
                yield {"type": "delta", "text": chunk.delta}
            if raw.get("done"):
                final = raw
    finally:
        if hasattr(stream, "close"):
            stream.close()
        logger.info("Performance generation: total=%.3fs completed=%s first_text=%s ollama_load=%s ollama_prompt_eval=%s ollama_generation=%s",
                    perf_counter() - started,
                    bool(final is not None and parts and final.get("done_reason") != "length"),
                    "n/a" if first_text is None else f"{first_text:.3f}s",
                    provider_seconds(final or {}, "load_duration"),
                    provider_seconds(final or {}, "prompt_eval_duration"),
                    provider_seconds(final or {}, "eval_duration"))
    if final is None or not parts or final.get("done_reason") == "length":
        raise RuntimeError("The model response did not finish normally")
    generation_seconds = perf_counter() - started
    eval_seconds = (final.get("eval_duration") or 0) / 1e9
    timings = {"retrieval_seconds": retrieval_seconds, "generation_seconds": generation_seconds,
               "first_text_seconds": first_text, "load_seconds": (final.get("load_duration") or 0) / 1e9,
               "prompt_eval_seconds": (final.get("prompt_eval_duration") or 0) / 1e9,
               "output_tokens_per_second": (final.get("eval_count") or 0) / eval_seconds if eval_seconds else None}
    logger.info("Answer timings: %s", timings)
    yield {"type": "done", "answer": "".join(parts), "sources": sources, "timings": timings}

def ask_question(question, course=None, history=None):
    for event in stream_question(question, course, history):
        if event["type"] == "done":
            return {"answer": event["answer"], "sources": event["sources"]}
    raise RuntimeError("Missing final answer")


def async_stream_question(question, course=None, history=None):
    from app.streaming import generate_answer
    return generate_answer(prepare_evidence, llm, question, course, history)

def get_courses():
    data = collection.get(include=["metadatas"])

    courses = set()

    for metadata in data["metadatas"]:
        course = metadata.get("course")

        if course:
            courses.add(course)

    return sorted(courses)

def get_documents():
    data = collection.get(include=["metadatas"])

    files = {}

    for metadata in data["metadatas"]:
        file_name = metadata.get("file_name")
        course = metadata.get("course")

        if file_name:
            document = files.setdefault(file_name, {"file":file_name, "passage_count":0})
            document["course"] = course
            document["passage_count"] += 1
            # Only expose document-level metadata already stored in the index.
            for field in ("file_type", "file_size", "last_modified_date"):
                value = metadata.get(field)
                if value is not None and value != "":
                    document.setdefault(field, value)

    return [document for _, document in sorted(files.items())]

def delete_document(file_name):
    collection.delete(where={"file_name": file_name})
