from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from google.auth.exceptions import GoogleAuthError, InvalidValue
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token
from pydantic import BaseModel, Field

from .config import get_settings
from .database import utc_now
from .security import CSRF_COOKIE, SESSION_COOKIE, digest, new_secret, require_csrf

router = APIRouter(prefix="/auth", tags=["auth"])
google_request = google_requests.Request()


class GoogleCredential(BaseModel):
    credential: str = Field(min_length=20, max_length=10000)


def current_user(request: Request) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Sign in required")
    session = request.app.state.db.sessions.find_one({"token_hash": digest(token), "expires_at": {"$gt": utc_now()}})
    if not session:
        raise HTTPException(status_code=401, detail="Session expired")
    user = request.app.state.db.users.find_one({"_id": session["user_id"]}, {"google_sub": 0})
    if not user:
        raise HTTPException(status_code=401, detail="Session user not found")
    return user


@router.get("/csrf")
def issue_csrf(response: Response, request: Request) -> dict:
    token = request.cookies.get(CSRF_COOKIE) or new_secret()
    response.set_cookie(CSRF_COOKIE, token, httponly=False, secure=True,
                        samesite="lax", path="/", max_age=86400)
    return {"csrf_token": token}


@router.post("/google")
def sign_in(payload: GoogleCredential, request: Request, response: Response, _: None = Depends(require_csrf)) -> dict:
    settings = get_settings()
    try:
        claims = id_token.verify_oauth2_token(payload.credential, google_request, settings.google_client_id)
    except (ValueError, GoogleAuthError, InvalidValue) as exc:
        raise HTTPException(status_code=401, detail="Google ID token is invalid") from exc
    subject = claims.get("sub")
    email = claims.get("email")
    if not subject or not email or claims.get("email_verified") is not True:
        raise HTTPException(status_code=401, detail="Google account is missing verified identity details")
    allowed_domain = settings.google_allowed_domain.strip().lower()
    if allowed_domain and claims.get("hd", "").lower() != allowed_domain:
        raise HTTPException(status_code=403, detail="This Google account is outside the allowed domain")

    db = request.app.state.db
    now = utc_now()
    user = db.users.find_one_and_update(
        {"google_sub": subject},
        {"$set": {"email": email, "name": claims.get("name", ""), "picture": claims.get("picture", ""), "updated_at": now},
         "$setOnInsert": {"google_sub": subject, "created_at": now}},
        upsert=True,
        return_document=True,
    )
    raw_session = new_secret()
    expires_at = now + timedelta(hours=settings.session_ttl_hours)
    db.sessions.insert_one({"token_hash": digest(raw_session), "user_id": user["_id"], "created_at": now, "expires_at": expires_at})
    response.set_cookie(SESSION_COOKIE, raw_session, httponly=True, secure=True,
                        samesite="lax", path="/", max_age=settings.session_ttl_hours * 3600)
    return {"id": str(user["_id"]), "email": user["email"], "name": user.get("name", ""), "picture": user.get("picture", "")}


@router.get("/me")
def me(user: dict = Depends(current_user)) -> dict:
    return {"id": str(user["_id"]), "email": user["email"], "name": user.get("name", ""), "picture": user.get("picture", "")}


@router.post("/logout")
def logout(request: Request, response: Response, _: None = Depends(require_csrf)) -> dict:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        request.app.state.db.sessions.delete_one({"token_hash": digest(token)})
    response.delete_cookie(SESSION_COOKIE, path="/", secure=True,
                           httponly=True, samesite="lax")
    return {"ok": True}
