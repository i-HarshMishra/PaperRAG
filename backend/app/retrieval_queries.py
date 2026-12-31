VECTOR_INDEX_NAME = "chunks_vector_v1"
TEXT_INDEX_NAME = "chunks_text_v1"
CANDIDATE_LIMIT = 40
DISPLAY_LIMIT = 5


def text_search_stage(question: str, user_id, paper_ids: list) -> dict:
    return {"$search": {
        "index": TEXT_INDEX_NAME,
        "compound": {
            "must": [{"text": {"query": question, "path": "text"}}],
            "filter": [
                {"equals": {"path": "user_id", "value": user_id}},
                {"in": {"path": "paper_id", "value": paper_ids}},
            ],
        },
    }}


def vector_search_stage(query_vector: list[float], user_id, paper_ids: list, limit: int) -> dict:
    return {"$vectorSearch": {
        "index": VECTOR_INDEX_NAME,
        "path": "embedding",
        "queryVector": query_vector,
        "exact": True,
        "limit": limit,
        "filter": {"$and": [
            {"user_id": {"$eq": user_id}},
            {"paper_id": {"$in": paper_ids}},
        ]},
    }}


def keyword_pipeline(question: str, user_id, paper_ids: list, limit: int = DISPLAY_LIMIT) -> list[dict]:
    return [text_search_stage(question, user_id, paper_ids),
            {"$project": {"paper_id": 1, "text": 1, "page": 1, "source": 1,
                          "score": {"$meta": "searchScore"}}},
            {"$limit": limit}]


def vector_pipeline(query_vector: list[float], user_id, paper_ids: list, limit: int = DISPLAY_LIMIT) -> list[dict]:
    return [vector_search_stage(query_vector, user_id, paper_ids, limit),
            {"$project": {"paper_id": 1, "text": 1, "page": 1, "source": 1,
                          "score": {"$meta": "vectorSearchScore"}}}]


def hybrid_pipeline(question: str, query_vector: list[float], user_id, paper_ids: list) -> list[dict]:
    return [{"$rankFusion": {
        "input": {"pipelines": {
            "keyword": [text_search_stage(question, user_id, paper_ids), {"$limit": CANDIDATE_LIMIT}],
            "vector": [vector_search_stage(query_vector, user_id, paper_ids, CANDIDATE_LIMIT)],
        }},
        "scoreDetails": True,
    }}, {"$addFields": {"score": {"$meta": "score"}}}, {"$limit": CANDIDATE_LIMIT}]
