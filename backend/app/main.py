from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from .auth import router as auth_router
from .config import get_settings
from .database import create_client, ensure_chunk_text_index, initialize_indexes, ping_database
from .openalex import router as papers_router
from .papers import router as ingestion_router
from .comparison import router as comparison_router
from .chat import router as chat_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    client = create_client()
    ping_database(client)
    db = client[get_settings().mongodb_database]
    initialize_indexes(db)
    ensure_chunk_text_index(db)
    app.state.mongo = client
    app.state.db = db
    yield
    client.close()


app = FastAPI(title="PaperRAG API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[get_settings().frontend_origin], allow_credentials=True,
                   allow_methods=["GET", "POST", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "X-CSRF-Token"])
app.include_router(auth_router)
app.include_router(papers_router)
app.include_router(ingestion_router)
app.include_router(comparison_router)
app.include_router(chat_router)


@app.get("/health")
def health(request: Request) -> dict:
    request.app.state.mongo.admin.command("ping")
    return {"status": "ok", "database": "connected"}
