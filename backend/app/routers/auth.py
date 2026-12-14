from fastapi import APIRouter, Cookie, Depends, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import _resolve_session, get_current_session, get_current_user
from app.models.user import SessionRecord, User
from app.schemas.auth import (
    AddressCreateRequest,
    AddressOut,
    AddressUpdateRequest,
    AuthResponse,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserOut,
)
from app.services.auth_service import AuthService, to_user_out

router = APIRouter(prefix="/api/v1", tags=["Auth & Account"])


def _set_auth_cookies(response: Response, raw_token: str, csrf_token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=settings.production,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.production,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


@router.post("/auth/register", response_model=AuthResponse, status_code=201)
def register(payload: RegisterRequest, response: Response, db: Session = Depends(get_db)):
    user_out, raw_token, csrf_token = AuthService(db).register(payload)
    _set_auth_cookies(response, raw_token, csrf_token)
    return AuthResponse(user=user_out, csrf_token=csrf_token)


@router.post("/auth/login", response_model=AuthResponse)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user_out, raw_token, csrf_token = AuthService(db).login(payload)
    _set_auth_cookies(response, raw_token, csrf_token)
    return AuthResponse(user=user_out, csrf_token=csrf_token)


@router.post("/auth/logout")
def logout(
    response: Response,
    pair: tuple[User, SessionRecord] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    AuthService(db).logout(pair[1])
    response.delete_cookie(settings.session_cookie_name, path="/", secure=settings.production)
    response.delete_cookie(settings.csrf_cookie_name, path="/", secure=settings.production)
    return {"ok": True}


@router.get("/auth/session")
def get_session_state(
    db: Session = Depends(get_db),
    bm_session: str | None = Cookie(default=None, alias=settings.session_cookie_name),
):
    resolved = _resolve_session(db, bm_session)
    if not resolved:
        return {"user": None, "csrf_token": None}
    user, rec = resolved
    return {"user": to_user_out(user), "csrf_token": rec.csrf_token}


@router.get("/auth/me", response_model=AuthResponse)
def me(pair: tuple[User, SessionRecord] = Depends(get_current_session)):
    user, rec = pair
    return AuthResponse(user=to_user_out(user), csrf_token=rec.csrf_token)


@router.put("/auth/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AuthService(db).update_profile(user, payload)


@router.get("/addresses", response_model=list[AddressOut])
def list_addresses(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return AuthService(db).list_addresses(user)


@router.post("/addresses", response_model=AddressOut, status_code=201)
def create_address(
    payload: AddressCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AuthService(db).create_address(user, payload)


@router.put("/addresses/{address_id}", response_model=AddressOut)
def update_address(
    address_id: int,
    payload: AddressUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return AuthService(db).update_address(user, address_id, payload)


@router.delete("/addresses/{address_id}")
def delete_address(
    address_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    AuthService(db).delete_address(user, address_id)
    return {"ok": True}
