from datetime import datetime, timezone

from pymongo import ASCENDING, MongoClient
from pymongo.errors import OperationFailure
from pymongo.operations import SearchIndexModel
from pymongo.server_api import ServerApi

from .config import get_settings


def create_client() -> MongoClient:
    settings = get_settings()
    return MongoClient(settings.mongodb_uri, server_api=ServerApi("1"), serverSelectionTimeoutMS=5000)


def initialize_indexes(db) -> None:
    db.users.create_index([("google_sub", ASCENDING)], unique=True, name="google_sub_unique")
    db.sessions.create_index([("token_hash", ASCENDING)], unique=True, name="session_token_unique")
    db.sessions.create_index([("expires_at", ASCENDING)], expireAfterSeconds=0, name="session_expiry_ttl")
    db.papers.create_index([("user_id", ASCENDING), ("created_at", -1)], name="papers_by_user_created")
    db.papers.create_index([("user_id", ASCENDING), ("openalex_id", ASCENDING)], unique=True,
                           partialFilterExpression={"openalex_id": {"$type": "string"}}, name="openalex_paper_per_user_unique")
    db.jobs.create_index([("status", ASCENDING), ("available_at", ASCENDING), ("created_at", ASCENDING)], name="ingestion_job_queue")
    db.chunks.create_index([("paper_id", ASCENDING), ("user_id", ASCENDING), ("chunk_index", ASCENDING)], unique=True,
                           name="paper_chunk_unique")
    db.chats.create_index([("user_id", ASCENDING), ("updated_at", -1)], name="chats_by_user_updated")
    db.messages.create_index([("user_id", ASCENDING), ("chat_id", ASCENDING), ("created_at", ASCENDING)],
                             name="messages_by_user_chat_created")
    ensure_chunk_vector_index(db)
    ensure_message_vector_index(db)


def ensure_chunk_vector_index(db) -> None:
    collection = db.chunks
    index_name = "chunks_vector_v1"
    existing = list(collection.list_search_indexes(name=index_name))
    if existing:
        return
    model = SearchIndexModel(
        definition={"fields": [
            {"type": "vector", "path": "embedding", "numDimensions": 384, "similarity": "cosine"},
            {"type": "filter", "path": "paper_id"},
            {"type": "filter", "path": "user_id"},
        ]},
        name=index_name,
        type="vectorSearch",
    )
    try:
        collection.create_search_index(model=model)
    except OperationFailure:
        if not list(collection.list_search_indexes(name=index_name)):
            raise


def ensure_chunk_text_index(db) -> None:
    collection = db.chunks
    index_name = "chunks_text_v1"
    if list(collection.list_search_indexes(name=index_name)):
        return
    model = SearchIndexModel(
        definition={"mappings": {"dynamic": False, "fields": {
            "text": {"type": "string"},
            "paper_id": {"type": "objectId"},
            "user_id": {"type": "objectId"},
        }}},
        name=index_name,
        type="search",
    )
    try:
        collection.create_search_index(model=model)
    except OperationFailure:
        if not list(collection.list_search_indexes(name=index_name)):
            raise


def ensure_message_vector_index(db) -> None:
    collection = db.messages
    index_name = "messages_vector_v1"
    if list(collection.list_search_indexes(name=index_name)):
        return
    model = SearchIndexModel(
        definition={"fields": [
            {"type": "vector", "path": "embedding", "numDimensions": 384, "similarity": "cosine"},
            {"type": "filter", "path": "user_id"},
            {"type": "filter", "path": "chat_id"},
        ]},
        name=index_name,
        type="vectorSearch",
    )
    try:
        collection.create_search_index(model=model)
    except OperationFailure:
        if not list(collection.list_search_indexes(name=index_name)):
            raise


def ping_database(client: MongoClient) -> None:
    client.admin.command("ping")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)
