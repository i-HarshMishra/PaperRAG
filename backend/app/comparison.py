from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from pymongo.errors import OperationFailure
from bson import ObjectId

from .auth import current_user
from .config import get_settings
from .retrieval import compare_retrieval
from .security import require_csrf

router = APIRouter(prefix="/papers", tags=["comparison"])


class ComparisonRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    paper_ids: list[str] = Field(min_length=1, max_length=3)


@router.post("/compare")
def compare_papers(payload: ComparisonRequest, request: Request, user: dict = Depends(current_user),
                   _: None = Depends(require_csrf)) -> dict:
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Enter a question to compare retrieval methods")
    if len(set(payload.paper_ids)) != len(payload.paper_ids) or any(not ObjectId.is_valid(item) for item in payload.paper_ids):
        raise HTTPException(status_code=422, detail="Select between one and three valid papers")
    ids = [ObjectId(item) for item in payload.paper_ids]
    papers = list(request.app.state.db.papers.find({"_id": {"$in": ids}, "user_id": user["_id"]}))
    if len(papers) != len(ids):
        raise HTTPException(status_code=404, detail="One or more selected papers are unavailable")
    if any(paper.get("status") != "ready" for paper in papers):
        raise HTTPException(status_code=409, detail="Wait for each selected paper to finish ingestion before comparing")
    try:
        return compare_retrieval(request.app.state.db, question, papers, user["_id"])
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except OperationFailure as exc:
        raise HTTPException(status_code=503, detail="MongoDB retrieval is unavailable. Check Atlas Search index status.") from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Retrieval models could not run. Check model installation and Atlas status.") from exc
