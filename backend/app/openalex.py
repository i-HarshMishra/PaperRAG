import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request

from .auth import current_user
from .config import get_settings
from .openalex_metadata import normalize_work

router = APIRouter(prefix="/papers", tags=["papers"])
PAGE_SIZE = 10


@router.get("/search")
async def search_papers(
    request: Request,
    q: str = Query(min_length=1, max_length=200),
    page: int = Query(default=1, ge=1, le=1000),
    user: dict = Depends(current_user),
) -> dict:
    query = q.strip()
    if not query:
        raise HTTPException(status_code=422, detail="Enter a search term")
    settings = get_settings()
    params: dict[str, str | int] = {"search": query, "page": page, "per_page": PAGE_SIZE}
    if settings.openalex_api_key:
        params["api_key"] = settings.openalex_api_key
    try:
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=False) as client:
            response = await client.get(settings.openalex_works_url, params=params)
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "")
            headers = {"Retry-After": retry_after} if retry_after.isdigit() else None
            raise HTTPException(status_code=503, detail="OpenAlex is rate limiting searches. Try again shortly.", headers=headers)
        response.raise_for_status()
        payload = response.json()
    except HTTPException:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="OpenAlex search is temporarily unavailable") from exc
    works = payload.get("results") or []
    return {
        "results": [normalize_work(work) for work in works],
        "page": page,
        "has_more": len(works) == PAGE_SIZE,
    }
