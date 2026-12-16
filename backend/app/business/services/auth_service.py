import re
import unicodedata
from datetime import timedelta
from sqlalchemy.orm import Session

from app.business.domain.customer import (
    Customer as DomainCustomer,
    DomainRuleError,
    FullName as DomainFullName,
    VIP_THRESHOLD_VND,
    VIP_WINDOW_DAYS,
)
from app.business.domain.users import Administrator, Seller
from app.business.dto.auth import LoginRequest, ProfileUpdateRequest, RegisterRequest, UserOut
from app.business.mappers import CustomerMapper
from app.business.mappers.users import account_from_record
from app.core.config import settings
from app.core.exceptions import ConflictError, UnauthorizedError, ValidationAppError
from app.core.security import generate_token, hash_password, hash_session_token, verify_password
from app.core.time_utils import ensure_utc, utc_now
from app.data.entities.catalog import Shop
from app.data.entities.user import SessionRecord, User
from app.data.repositories.catalog_repo import CatalogRepository
from app.data.repositories.commerce_repo import CommerceRepository
from app.data.repositories.report_repo import ReportRepository
from app.data.repositories.user_repo import UserRepository


def slugify_vi(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    ascii_str = "".join(c for c in nfkd if not unicodedata.combining(c)).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_str).strip("-")
    return slug or "item"


def build_customer_domain(db: Session, user: User) -> DomainCustomer:
    user_repo = UserRepository(db)
    addrs = user_repo.list_addresses(user.id)
    since = utc_now() - timedelta(days=VIP_WINDOW_DAYS)
    valid_cnt, net_spend = user_repo.customer_spend_stats_365d(user.id, since)
    return CustomerMapper.user_to_domain(
        user,
        addrs,
        valid_order_count=valid_cnt,
        net_valid_spend_365d=net_spend,
    )


def to_user_out(
    user: User,
    shop: Shop | None = None,
    *,
    db: Session | None = None,
    customer_domain: DomainCustomer | None = None,
    include_role_stats: bool = False,
) -> UserOut:
    s = shop if shop is not None else getattr(user, "shop", None)
    if s is None and db is not None and user.role == "seller":
        s = CatalogRepository(db).get_shop_by_owner(user.id)
    cd = customer_domain
    if cd is None and db is not None and user.role == "customer":
        cd = build_customer_domain(db, user)

    seller_stats = None
    admin_stats = None
    if include_role_stats and db is not None:
        rep = ReportRepository(db)
        if user.role == "seller" and s is not None:
            seller_stats = rep.seller_activity_stats(s.id)
        elif user.role == "admin":
            admin_stats = rep.admin_activity_stats(user.id)

    account = cd or account_from_record(
        user,
        s,
        seller_stats=seller_stats,
        admin_stats=admin_stats,
    )
    seller = account if isinstance(account, Seller) else None
    admin_dom = account if isinstance(account, Administrator) else None
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        shop_id=seller.shop_id if seller else None,
        shop_status=seller.shop_status if seller else None,
        shop_name=seller.shop_name if seller else None,
        active_listing_count=seller.active_listing_count if seller else None,
        pending_order_count=seller.pending_order_count if seller else None,
        approved_shop_count=admin_dom.approved_shop_count if admin_dom else None,
        approved_product_count=admin_dom.approved_product_count if admin_dom else None,
        resolved_ticket_count=admin_dom.resolved_ticket_count if admin_dom else None,
        processed_refund_count=admin_dom.processed_refund_count if admin_dom else None,
        settlement_count=admin_dom.settlement_count if admin_dom else None,
        customer_tier=cd.tier_code() if cd else ("new" if user.role == "customer" else user.role),
        customer_tier_label=cd.tier_label() if cd else ("Khách hàng mới" if user.role == "customer" else user.role.title()),
        net_valid_spend_365d=cd.net_valid_spend_365d if cd else 0,
        vip_threshold=VIP_THRESHOLD_VND,
    )


class AuthService:
    @staticmethod
    def can_access(user: User, *roles: str) -> bool:
        return account_from_record(user).can_access(*roles)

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
        try:
            normalized_name = str(DomainFullName(payload.full_name))
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, field_errors={"full_name": exc.message})

        user = User(
            email=payload.email.lower().strip(),
            password_hash=hash_password(payload.password),
            full_name=normalized_name,
            phone=payload.phone.strip() if payload.phone else None,
            role=payload.role,
        )
        self.repo.create(user)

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
            CatalogRepository(self.db).add(shop)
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
        return to_user_out(user, shop, db=self.db), raw_token, csrf_token

    def login(self, payload: LoginRequest) -> tuple[UserOut, str, str]:
        user = self.repo.get_by_email(payload.email)
        if not user or not verify_password(payload.password, user.password_hash):
            raise UnauthorizedError("Email hoặc mật khẩu không chính xác.")
        if not user.is_active:
            raise UnauthorizedError("Tài khoản đã bị vô hiệu hóa.")

        raw_token, csrf_token = self._issue_session(user)
        self.db.commit()
        return to_user_out(user, db=self.db), raw_token, csrf_token

    def logout(self, session_rec: SessionRecord) -> None:
        self.repo.revoke_session(session_rec, utc_now())
        self.db.commit()

    def update_profile(self, user: User, payload: ProfileUpdateRequest) -> UserOut:
        try:
            normalized_name = str(DomainFullName(payload.full_name))
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, field_errors={"full_name": exc.message})
        user.full_name = normalized_name
        user.phone = payload.phone.strip() if payload.phone else None
        self.db.commit()
        self.repo.refresh(user)
        return to_user_out(user, db=self.db)

    def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str,
        keep_session_id: int | None = None,
    ) -> None:
        if not verify_password(current_password, user.password_hash):
            raise ValidationAppError(
                "Mật khẩu hiện tại không chính xác.",
                field_errors={"current_password": "Mật khẩu hiện tại không đúng."},
            )
        if len(new_password) < 8:
            raise ValidationAppError(
                "Mật khẩu mới phải có ít nhất 8 ký tự.",
                field_errors={"new_password": "Tối thiểu 8 ký tự."},
            )
        if current_password == new_password:
            raise ValidationAppError(
                "Mật khẩu mới phải khác mật khẩu hiện tại.",
                field_errors={"new_password": "Vui lòng chọn mật khẩu khác."},
            )
        user.password_hash = hash_password(new_password)
        self.repo.revoke_other_sessions(user.id, keep_session_id, utc_now())
        self.audit_repo.add_audit(
            actor_id=user.id,
            actor_role=user.role,
            action="user_password_changed",
            entity_type="user",
            entity_id=user.id,
        )
        self.db.commit()

    def get_me(self, user: User) -> UserOut:
        return to_user_out(user, db=self.db, include_role_stats=True)

    def resolve_session(
        self,
        session_cookie: str | None,
    ) -> tuple[User, SessionRecord] | None:
        if not session_cookie:
            return None
        repo = self.repo
        rec = repo.get_session_by_token_hash(hash_session_token(session_cookie))
        if not rec or rec.revoked_at is not None:
            return None
        if ensure_utc(rec.expires_at) <= utc_now():
            return None
        user = repo.get_by_id(rec.user_id)
        if not user or not user.is_active:
            return None
        return user, rec
