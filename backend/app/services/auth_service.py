import re
import unicodedata
from datetime import timedelta
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError, UnauthorizedError, ValidationAppError
from app.core.security import generate_token, hash_password, hash_session_token, verify_password
from app.core.time_utils import utc_now
from app.models.catalog import Shop
from app.models.user import Address, SessionRecord, User
from app.repositories.commerce_repo import CommerceRepository
from app.repositories.user_repo import UserRepository
from app.schemas.auth import (
    AddressCreateRequest,
    AddressUpdateRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserOut,
)


def slugify_vi(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_str = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_str).strip("-")
    return slug or "item"


def to_user_out(user: User, shop: Shop | None = None) -> UserOut:
    s = shop if shop is not None else getattr(user, "shop", None)
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        shop_id=s.id if s else None,
        shop_status=s.status if s else None,
        shop_name=s.name if s else None,
    )


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)
        self.audit_repo = CommerceRepository(db)

    def _issue_session(self, user: User) -> tuple[str, str]:
        raw_token = generate_token(32)
        csrf_token = generate_token(24)
        rec = SessionRecord(
            token_hash=hash_session_token(raw_token),
            user_id=user.id,
            csrf_token=csrf_token,
            expires_at=utc_now() + timedelta(hours=settings.session_ttl_hours),
        )
        self.repo.create_session(rec)
        return raw_token, csrf_token

    def register(self, payload: RegisterRequest) -> tuple[UserOut, str, str]:
        if payload.role not in ("customer", "seller"):
            raise ValidationAppError(
                "Vai trò đăng ký công khai chỉ hỗ trợ Khách hàng hoặc Người bán.",
                field_errors={"role": "Không được phép đăng ký vai trò này."},
            )
        if self.repo.get_by_email(payload.email):
            raise ConflictError("Email này đã được đăng ký.", code="EMAIL_EXISTS")

        user = User(
            email=payload.email.lower().strip(),
            password_hash=hash_password(payload.password),
            full_name=payload.full_name.strip(),
            phone=payload.phone.strip() if payload.phone else None,
            role=payload.role,
        )
        try:
            self.repo.create(user)
        except IntegrityError:
            self.db.rollback()
            if self.repo.get_by_email(payload.email):
                raise ConflictError("Email này đã được đăng ký.", code="EMAIL_EXISTS")
            raise

        shop = None
        if payload.role == "seller":
            sname = (payload.shop_name or f"Gian hàng {user.full_name}").strip()
            base_slug = slugify_vi(sname)
            slug = f"{base_slug}-{user.id}"
            shop = Shop(
                owner_id=user.id,
                slug=slug,
                name=sname,
                city=(payload.shop_city or "TP. Hồ Chí Minh").strip(),
                status="pending",
            )
            self.db.add(shop)
            self.db.flush()

        raw_token, csrf_token = self._issue_session(user)
        self.audit_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="user_registered",
            entity_type="user",
            entity_id=user.id,
        )
        self.db.commit()
        return to_user_out(user, shop), raw_token, csrf_token

    def login(self, payload: LoginRequest) -> tuple[UserOut, str, str]:
        user = self.repo.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Email hoặc mật khẩu không chính xác.")
        if not user.is_active:
            raise UnauthorizedError("Tài khoản đã bị vô hiệu hóa.")

        raw_token, csrf_token = self._issue_session(user)
        self.db.commit()
        return to_user_out(user), raw_token, csrf_token

    def logout(self, session_rec: SessionRecord) -> None:
        self.repo.revoke_session(session_rec, utc_now())
        self.db.commit()

    def update_profile(self, user: User, payload: ProfileUpdateRequest) -> UserOut:
        user.full_name = payload.full_name.strip()
        user.phone = payload.phone.strip() if payload.phone else None
        self.db.commit()
        self.db.refresh(user)
        return to_user_out(user)

    def list_addresses(self, user: User) -> list[Address]:
        return self.repo.list_addresses(user.id)

    def create_address(self, user: User, payload: AddressCreateRequest) -> Address:
        existing = self.repo.list_addresses(user.id)
        make_default = payload.is_default or not any(a.is_default for a in existing)
        if make_default:
            self.repo.clear_default_addresses(user.id)
        addr = Address(
            user_id=user.id,
            recipient_name=payload.recipient_name.strip(),
            phone=payload.phone.strip(),
            province=payload.province.strip(),
            district=payload.district.strip(),
            ward=payload.ward.strip(),
            street_address=payload.street_address.strip(),
            is_default=make_default,
        )
        self.repo.add_address(addr)
        self.db.commit()
        self.db.refresh(addr)
        return addr

    def update_address(self, user: User, address_id: int, payload: AddressUpdateRequest) -> Address:
        addr = self.repo.get_address(address_id, user.id)
        if not addr:
            raise NotFoundError("Không tìm thấy địa chỉ giao hàng.")
        # Editing the current default must not leave checkout without an address.
        make_default = payload.is_default or addr.is_default or not any(
            a.is_default for a in self.repo.list_addresses(user.id)
        )
        if make_default:
            self.repo.clear_default_addresses(user.id)
        addr.recipient_name = payload.recipient_name.strip()
        addr.phone = payload.phone.strip()
        addr.province = payload.province.strip()
        addr.district = payload.district.strip()
        addr.ward = payload.ward.strip()
        addr.street_address = payload.street_address.strip()
        addr.is_default = make_default
        self.db.commit()
        self.db.refresh(addr)
        return addr

    def delete_address(self, user: User, address_id: int) -> None:
        addr = self.repo.get_address(address_id, user.id)
        if not addr:
            raise NotFoundError("Không tìm thấy địa chỉ giao hàng.")
        was_default = addr.is_default
        self.repo.delete_address(addr)
        if was_default:
            remaining = self.repo.list_addresses(user.id)
            if remaining:
                remaining[0].is_default = True
        self.db.commit()
