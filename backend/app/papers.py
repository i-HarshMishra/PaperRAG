import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from .auth import current_user
from .config import get_settings
from .openalex_metadata import normalize_work
from .security import require_csrf

router = APIRouter(prefix="/papers", tags=["papers"])
PDF_SIGNATURE = b"%PDF-"
UPLOAD_CHUNK_BYTES = 1024 * 1024
MAX_PDF_BYTES = 30 * 1024 * 1024


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class IngestSelection(BaseModel):
    paper_ids: list[str] = Field(min_length=1, max_length=3)


def enqueue_paper(db, paper_id, user_id) -> None:
    now = now_utc()
    db.jobs.insert_one({
        "type": "ingest_paper", "paper_id": paper_id, "user_id": user_id,
        "status": "queued", "attempts": 0, "created_at": now, "available_at": now,
    })


@router.get("/mine")
def list_my_papers(request: Request, user: dict = Depends(current_user)) -> dict:
    papers = request.app.state.db.papers.find({"user_id": user["_id"]}).sort("created_at", -1).limit(100)
    results = []
    for paper in papers:
        results.append({
            "id": str(paper["_id"]), "title": paper.get("title", "Untitled paper"),
            "authors": paper.get("authors", []), "year": paper.get("year"),
            "license": paper.get("license", "Not reported"), "source_link": paper.get("source_link"),
            "file_name": paper.get("file_name"), "kind": paper.get("kind"),
            "status": paper.get("status"), "status_message": paper.get("status_message"),
            "summary": paper.get("summary"), "chunk_count": paper.get("chunk_count", 0),
            "created_at": paper.get("created_at").isoformat() if paper.get("created_at") else None,
        })
    return {"papers": results}


@router.post("/ingest")
async def ingest_selection(
    payload: IngestSelection,
    request: Request,
    user: dict = Depends(current_user),
    _: None = Depends(require_csrf),
) -> dict:
    if len(set(payload.paper_ids)) != len(payload.paper_ids):
        raise HTTPException(status_code=422, detail="Selected paper IDs must be unique")
    papers = []
    settings = get_settings()
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=False) as client:
        for raw_id in payload.paper_ids:
            openalex_id = raw_id.rstrip("/").rsplit("/", 1)[-1]
            if not re.fullmatch(r"W\d+", openalex_id):
                raise HTTPException(status_code=422, detail="One of the selected OpenAlex IDs is invalid")
            existing = request.app.state.db.papers.find_one({"user_id": user["_id"], "openalex_id": openalex_id})
            if existing:
                if existing.get("status") == "failed":
                    request.app.state.db.papers.update_one(
                        {"_id": existing["_id"], "user_id": user["_id"]},
                        {"$set": {"status": "queued", "status_message": "Retry queued.", "updated_at": now_utc()},
                         "$unset": {"summary": "", "summary_status": "", "chunk_count": "", "last_error": ""}},
                    )
                    enqueue_paper(request.app.state.db, existing["_id"], user["_id"])
                    papers.append({"id": str(existing["_id"]), "status": "queued", "title": existing["title"]})
                    continue
                papers.append({"id": str(existing["_id"]), "status": existing["status"], "title": existing["title"]})
                continue
            url = f"{settings.openalex_works_url.rstrip('/')}/{quote(openalex_id)}"
            try:
                response = await client.get(url, params={"api_key": settings.openalex_api_key} if settings.openalex_api_key else None)
                response.raise_for_status()
                work = response.json()
            except (httpx.HTTPError, ValueError) as exc:
                raise HTTPException(status_code=502, detail="Could not retrieve selected paper metadata from OpenAlex") from exc
            metadata = normalize_work(work)
            if not metadata["pdf_url"] and not metadata["abstract"]:
                paper = {
                    "user_id": user["_id"], "kind": "openalex", "openalex_id": openalex_id,
                    "title": metadata["title"], "authors": metadata["authors"], "year": metadata["year"],
                    "license": metadata["license"], "source_link": metadata["source_link"],
                    "status": "failed", "status_message": "No open PDF or abstract is available for this paper.",
                    "created_at": now_utc(),
                }
                result = request.app.state.db.papers.insert_one(paper)
                papers.append({"id": str(result.inserted_id), "status": "failed", "title": paper["title"]})
                continue
            paper = {
                "user_id": user["_id"], "kind": "openalex", "openalex_id": openalex_id,
                "title": metadata["title"], "authors": metadata["authors"], "year": metadata["year"],
                "abstract": metadata["abstract"], "license": metadata["license"],
                "source_link": metadata["source_link"], "pdf_url": metadata["pdf_url"],
                "status": "queued", "status_message": "Waiting for the ingestion worker.", "created_at": now_utc(),
            }
            result = request.app.state.db.papers.insert_one(paper)
            enqueue_paper(request.app.state.db, result.inserted_id, user["_id"])
            papers.append({"id": str(result.inserted_id), "status": "queued", "title": paper["title"]})
    return {"papers": papers}


@router.post("/upload")
async def upload_pdf(
    request: Request,
    file: UploadFile = File(...),
    user: dict = Depends(current_user),
    _: None = Depends(require_csrf),
) -> dict:
    settings = get_settings()
    maximum = MAX_PDF_BYTES
    uploads = Path(settings.upload_dir).resolve()
    uploads.mkdir(parents=True, exist_ok=True)
    file_path = uploads / f"{uuid.uuid4().hex}.pdf"
    total = 0
    first_bytes = b""
    try:
        with file_path.open("xb") as destination:
            while block := await file.read(UPLOAD_CHUNK_BYTES):
                if not first_bytes:
                    first_bytes = block[:16]
                total += len(block)
                if total > maximum:
                    raise HTTPException(status_code=413, detail="PDF files must be 30 MB or smaller")
                destination.write(block)
        if total == 0 or not first_bytes.startswith(PDF_SIGNATURE):
            raise HTTPException(status_code=415, detail="The uploaded file is not a PDF")
    except Exception:
        file_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    filename = Path(file.filename or "upload.pdf").name.replace("\x00", "").strip() or "upload.pdf"
    paper = {
        "user_id": user["_id"], "kind": "upload", "file_name": filename,
        "title": filename, "authors": [], "status": "queued",
        "status_message": "Waiting for the ingestion worker.", "created_at": now_utc(),
    }
    paper_id = None
    try:
        result = request.app.state.db.papers.insert_one(paper)
        paper_id = result.inserted_id
        request.app.state.db.jobs.insert_one({
            "type": "ingest_paper", "paper_id": result.inserted_id, "user_id": user["_id"],
            "uploaded_pdf_path": str(file_path), "status": "queued", "attempts": 0,
            "created_at": now_utc(), "available_at": now_utc(),
        })
    except Exception:
        if paper_id is not None:
            request.app.state.db.papers.delete_one({"_id": paper_id, "user_id": user["_id"]})
        file_path.unlink(missing_ok=True)
        raise
    return {"paper": {"id": str(result.inserted_id), "title": filename, "status": "queued"}}
