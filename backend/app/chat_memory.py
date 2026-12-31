from __future__ import annotations

from datetime import datetime, timezone

from bson import ObjectId

from .retrieval import QUERY_PREFIX, get_embedding_model

MEMORY_INDEX_NAME = "messages_vector_v1"
MEMORY_LIMIT = 3
MEMORY_CANDIDATE_LIMIT = 20


def memory_embedding_text(question: str, answer: str, tokenizer) -> str:
    question_tokens = tokenizer.encode(
        question,
        add_special_tokens=False,
        truncation=True,
        max_length=384,
    )
    answer_budget = max(0, 511 - len(question_tokens))
    answer_tokens = tokenizer.encode(
        answer,
        add_special_tokens=False,
        truncation=True,
        max_length=answer_budget,
    ) if answer_budget else []
    return (
        tokenizer.decode(question_tokens, skip_special_tokens=True)
        + "\n"
        + tokenizer.decode(answer_tokens, skip_special_tokens=True)
    )


def build_memory_vector_pipeline(query_vector: list[float], user_id: ObjectId,
                                 current_chat_id: ObjectId) -> list[dict]:
    return [
        {"$vectorSearch": {
            "index": MEMORY_INDEX_NAME,
            "path": "embedding",
            "queryVector": query_vector,
            "exact": True,
            "limit": MEMORY_CANDIDATE_LIMIT,
            "filter": {"$and": [
                {"user_id": {"$eq": user_id}},
                {"chat_id": {"$ne": current_chat_id}},
            ]},
        }},
        {"$project": {
            "chat_id": 1,
            "question": 1,
            "text": 1,
            "created_at": 1,
            "score": {"$meta": "vectorSearchScore"},
        }},
    ]


def _index_ready(db) -> bool:
    indexes = list(db.messages.list_search_indexes(name=MEMORY_INDEX_NAME))
    return bool(indexes and indexes[0].get("queryable"))


def _query_vector(question: str) -> list[float]:
    model = get_embedding_model()
    vector = model.encode(
        [QUERY_PREFIX + question],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )[0]
    return vector.astype("float32", copy=False).tolist()


def search_past_exchanges(db, question: str, user_id: ObjectId,
                          current_chat_id: ObjectId, threshold: float) -> list[dict]:
    if not _index_ready(db):
        return []
    query_vector = _query_vector(question)
    results = list(db.messages.aggregate(
        build_memory_vector_pipeline(query_vector, user_id, current_chat_id)
    ))
    results = [item for item in results if float(item.get("score", 0.0)) >= threshold]
    if not results:
        return []
    chat_ids = list({item["chat_id"] for item in results if item.get("chat_id")})
    chats = {
        chat["_id"]: chat
        for chat in db.chats.find({"_id": {"$in": chat_ids}, "user_id": user_id})
    }
    matches = []
    for item in results:
        chat = chats.get(item.get("chat_id"))
        if not chat:
            continue
        created_at = item.get("created_at")
        if isinstance(created_at, datetime):
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            date = created_at.astimezone(timezone.utc).strftime("%Y-%m-%d")
        else:
            date = "Date unavailable"
        matches.append({
            "chat_id": str(chat["_id"]),
            "title": chat.get("title", "Saved chat"),
            "date": date,
            "score": float(item.get("score", 0.0)),
            "question": item.get("question", ""),
            "answer": item.get("text", ""),
        })
        if len(matches) == MEMORY_LIMIT:
            break
    return matches


def recent_messages(db, user_id: ObjectId, chat_id: ObjectId) -> list[dict]:
    items = list(db.messages.find(
        {"user_id": user_id, "chat_id": chat_id},
        {"role": 1, "text": 1, "created_at": 1},
    ).sort("created_at", -1).limit(6))
    items.reverse()
    return items


def serialize_message(message: dict) -> dict:
    return {
        "id": str(message["_id"]),
        "role": message.get("role", "assistant"),
        "text": message.get("text", ""),
        "citations": message.get("citations", []),
        "memory_chats": message.get("memory_chats", []),
        "created_at": message.get("created_at"),
    }


def persist_exchange_memory(db, user_id: ObjectId, chat_id: ObjectId,
                            question: str, answer: str) -> list[float]:
    model = get_embedding_model()
    text = memory_embedding_text(question, answer, model.tokenizer)
    vector = model.encode(
        [text],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )[0].astype("float32", copy=False).tolist()
    return vector

