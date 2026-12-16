from fastapi import APIRouter, Cookie, Depends, Response

from app.business.dto.auth import (
    AddressCreateRequest,
    AddressOut,
    AddressUpdateRequest,
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserOut,
)
from app.business.services.address_service import AddressService
from app.business.services.auth_service import AuthService, to_user_out
from app.core.config import settings
from app.presentation.dependencies import (
    SessionRecord,
    User,
    get_current_session,
    get_current_user,
    provide,
)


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


class AuthController:
    @staticmethod
    @router.post("/auth/register", response_model=AuthResponse, status_code=201)
    def register(payload: RegisterRequest, response: Response, service: AuthService = Depends(provide(AuthService))):
        user_out, raw_token, csrf_token = service.register(payload)
        _set_auth_cookies(response, raw_token, csrf_token)
        return AuthResponse(user=user_out, csrf_token=csrf_token)

    @staticmethod
    @router.post("/auth/login", response_model=AuthResponse)
    def login(payload: LoginRequest, response: Response, service: AuthService = Depends(provide(AuthService))):
        user_out, raw_token, csrf_token = service.login(payload)
        _set_auth_cookies(response, raw_token, csrf_token)
        return AuthResponse(user=user_out, csrf_token=csrf_token)

    @staticmethod
    @router.post("/auth/logout")
    def logout(
        response: Response,
        pair: tuple[User, SessionRecord] = Depends(get_current_session),
        service: AuthService = Depends(provide(AuthService)),
    ):
        service.logout(pair[1])
        response.delete_cookie(settings.session_cookie_name, path="/", secure=settings.production)
        response.delete_cookie(settings.csrf_cookie_name, path="/", secure=settings.production)
        return {"ok": True}

    @staticmethod
    @router.get("/auth/session")
    def get_session_state(
        service: AuthService = Depends(provide(AuthService)),
        bm_session: str | None = Cookie(default=None, alias=settings.session_cookie_name),
    ):
        resolved = service.resolve_session(bm_session)
        if not resolved:
            return {"user": None, "csrf_token": None}
        user, rec = resolved
        return {"user": to_user_out(user, db=service.db), "csrf_token": rec.csrf_token}

    @staticmethod
    @router.get("/auth/me", response_model=AuthResponse)
    def me(
        pair: tuple[User, SessionRecord] = Depends(get_current_session),
        service: AuthService = Depends(provide(AuthService)),
    ):
        user, rec = pair
        return AuthResponse(user=service.get_me(user), csrf_token=rec.csrf_token)

    @staticmethod
    @router.put("/auth/profile", response_model=UserOut)
    def update_profile(
        payload: ProfileUpdateRequest,
        user: User = Depends(get_current_user),
        service: AuthService = Depends(provide(AuthService)),
    ):
        return service.update_profile(user, payload)

    @staticmethod
    @router.post("/auth/change-password")
    def change_password(
        payload: ChangePasswordRequest,
        pair: tuple[User, SessionRecord] = Depends(get_current_session),
        service: AuthService = Depends(provide(AuthService)),
    ):
        user, rec = pair
        service.change_password(
            user,
            payload.current_password,
            payload.new_password,
            keep_session_id=rec.id,
        )
        return {"ok": True}

    @staticmethod
    @router.get("/addresses", response_model=list[AddressOut])
    def list_addresses(user: User = Depends(get_current_user), service: AddressService = Depends(provide(AddressService))):
        return service.list_addresses(user)

    @staticmethod
    @router.post("/addresses", response_model=AddressOut, status_code=201)
    def create_address(
        payload: AddressCreateRequest,
        user: User = Depends(get_current_user),
        service: AddressService = Depends(provide(AddressService)),
    ):
        return service.create_address(user, payload)

    @staticmethod
    @router.put("/addresses/{address_id}", response_model=AddressOut)
    def update_address(
        address_id: int,
        payload: AddressUpdateRequest,
        user: User = Depends(get_current_user),
        service: AddressService = Depends(provide(AddressService)),
    ):
        return service.update_address(user, address_id, payload)

    @staticmethod
    @router.delete("/addresses/{address_id}")
    def delete_address(
        address_id: int,
        user: User = Depends(get_current_user),
        service: AddressService = Depends(provide(AddressService)),
    ):
        service.delete_address(user, address_id)
        return {"ok": True}
