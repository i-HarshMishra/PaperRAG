import threading
import time
from typing import Any

from bson import ObjectId

from .database import ensure_chunk_text_index
from .retrieval_queries import (DISPLAY_LIMIT, TEXT_INDEX_NAME, VECTOR_INDEX_NAME,
                                hybrid_pipeline, keyword_pipeline, vector_pipeline)

EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"
RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

_model_lock = threading.Lock()
_embedding_model = None
_reranker_model = None


def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        with _model_lock:
            if _embedding_model is None:
                from sentence_transformers import SentenceTransformer

                _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME, device="cpu")
    return _embedding_model


def get_reranker_model():
    global _reranker_model
    if _reranker_model is None:
        with _model_lock:
            if _reranker_model is None:
                from sentence_transformers import CrossEncoder

                _reranker_model = CrossEncoder(RERANKER_MODEL_NAME, device="cpu")
    return _reranker_model


def _search_results(db, question: str, user_id: ObjectId, paper_ids: list[ObjectId], limit: int) -> list[dict]:
    return list(db.chunks.aggregate(keyword_pipeline(question, user_id, paper_ids, limit)))


def _vector_results(db, query_vector: list[float], user_id: ObjectId,
                    paper_ids: list[ObjectId], limit: int) -> list[dict]:
    return list(db.chunks.aggregate(vector_pipeline(query_vector, user_id, paper_ids, limit)))


def _hybrid_candidates(db, question: str, query_vector: list[float], user_id: ObjectId,
                       paper_ids: list[ObjectId]) -> list[dict]:
    return list(db.chunks.aggregate(hybrid_pipeline(question, query_vector, user_id, paper_ids)))


def _present_results(results: list[dict], paper_by_id: dict[ObjectId, dict], score_name: str) -> list[dict]:
    visible = []
    for rank, chunk in enumerate(results[:DISPLAY_LIMIT], start=1):
        paper = paper_by_id.get(chunk.get("paper_id"), {})
        visible.append({
            "rank": rank,
            "score": float(chunk.get(score_name, chunk.get("score", 0.0))),
            "text": chunk.get("text", ""),
            "page": chunk.get("page"),
            "source": chunk.get("source", "pdf"),
            "paper_title": paper.get("title", "Paper"),
            "file_name": paper.get("file_name"),
        })
    return visible


def _index_ready(db, name: str) -> bool:
    indexes = list(db.chunks.list_search_indexes(name=name))
    return bool(indexes and indexes[0].get("queryable"))


def compare_retrieval(db, question: str, paper_docs: list[dict], user_id: ObjectId) -> dict[str, Any]:
    paper_ids = [paper["_id"] for paper in paper_docs]
    paper_by_id = {paper["_id"]: paper for paper in paper_docs}
    if not _index_ready(db, VECTOR_INDEX_NAME) or not _index_ready(db, TEXT_INDEX_NAME):
        ensure_chunk_text_index(db)
        raise RuntimeError("Atlas search indexes are still building. Try the comparison again shortly.")

    embedding_started = time.perf_counter()
    embedding_model = get_embedding_model()
    vector = embedding_model.encode([QUERY_PREFIX + question], normalize_embeddings=True,
                                    convert_to_numpy=True, show_progress_bar=False)[0]
    query_vector = vector.astype("float32", copy=False).tolist()
    embedding_ms = (time.perf_counter() - embedding_started) * 1000

    started = time.perf_counter()
    keyword_docs = _search_results(db, question, user_id, paper_ids, DISPLAY_LIMIT)
    keyword_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    vector_docs = _vector_results(db, query_vector, user_id, paper_ids, DISPLAY_LIMIT)
    vector_ms = (time.perf_counter() - started) * 1000 + embedding_ms

    started = time.perf_counter()
    hybrid_docs = _hybrid_candidates(db, question, query_vector, user_id, paper_ids)
    hybrid_ms = (time.perf_counter() - started) * 1000 + embedding_ms

    reranked_docs = []
    rerank_model_ms = 0.0
    if hybrid_docs:
        started = time.perf_counter()
        reranker = get_reranker_model()
        pairs = [(question, chunk["text"]) for chunk in hybrid_docs]
        scores = reranker.predict(pairs, batch_size=16, show_progress_bar=False)
        rerank_model_ms = (time.perf_counter() - started) * 1000
        reranked_docs = [dict(chunk, rerank_score=float(score)) for chunk, score in zip(hybrid_docs, scores)]
        reranked_docs.sort(key=lambda chunk: chunk["rerank_score"], reverse=True)

    return {
        "question": question,
        "paper_count": len(paper_docs),
        "methods": {
            "keyword": {"latency_ms": round(keyword_ms, 2), "score_label": "MongoDB Search score",
                        "results": _present_results(keyword_docs, paper_by_id, "score")},
            "vector": {"latency_ms": round(vector_ms, 2), "score_label": "Cosine similarity score",
                       "results": _present_results(vector_docs, paper_by_id, "score")},
            "hybrid": {"latency_ms": round(hybrid_ms, 2), "score_label": "Reciprocal rank fusion score",
                       "results": _present_results(hybrid_docs, paper_by_id, "score")},
            "hybrid_rerank": {"latency_ms": round(hybrid_ms + rerank_model_ms, 2),
                              "score_label": "Cross-encoder score",
                              "results": _present_results(reranked_docs, paper_by_id, "rerank_score")},
        },
    }


def retrieve_chat_context(db, question: str, paper_docs: list[dict], user_id: ObjectId) -> tuple[list[dict], float]:
    if not _index_ready(db, VECTOR_INDEX_NAME) or not _index_ready(db, TEXT_INDEX_NAME):
        ensure_chunk_text_index(db)
        raise RuntimeError("Atlas search indexes are still building. Try again shortly.")
    paper_ids = [paper["_id"] for paper in paper_docs]
    embedding_started = time.perf_counter()
    vector = get_embedding_model().encode([QUERY_PREFIX + question], normalize_embeddings=True,
                                          convert_to_numpy=True, show_progress_bar=False)[0]
    query_vector = vector.astype("float32", copy=False).tolist()
    embedding_ms = (time.perf_counter() - embedding_started) * 1000
    started = time.perf_counter()
    candidates = _hybrid_candidates(db, question, query_vector, user_id, paper_ids)
    retrieval_ms = (time.perf_counter() - started) * 1000 + embedding_ms
    if not candidates:
        return [], retrieval_ms
    reranker = get_reranker_model()
    scores = reranker.predict([(question, chunk["text"]) for chunk in candidates],
                              batch_size=16, show_progress_bar=False)
    ranked = [dict(chunk, rerank_score=float(score)) for chunk, score in zip(candidates, scores)]
    ranked.sort(key=lambda chunk: chunk["rerank_score"], reverse=True)
    return ranked[:DISPLAY_LIMIT], retrieval_ms
