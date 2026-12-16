from sqlalchemy.orm import Session

from app.business.domain.customer import DomainRuleError, FullName as DomainFullName
from app.business.dto.auth import AddressCreateRequest, AddressUpdateRequest
from app.business.services.auth_service import build_customer_domain
from app.core.exceptions import NotFoundError, ValidationAppError
from app.data.entities.user import Address, User
from app.data.repositories.user_repo import UserRepository


class AddressService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)

    def list_addresses(self, user: User) -> list[Address]:
        return self.repo.list_addresses(user.id)

    def create_address(self, user: User, payload: AddressCreateRequest) -> Address:
        try:
            recipient = str(DomainFullName(payload.recipient_name))
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, field_errors={"recipient_name": exc.message})
        existing = self.repo.list_addresses(user.id)
        make_default = payload.is_default or len(existing) == 0
        if make_default:
            self.repo.clear_default_addresses(user.id)
        addr = Address(
            user_id=user.id,
            recipient_name=recipient,
            phone=payload.phone.strip(),
            province=payload.province.strip(),
            district=payload.district.strip(),
            ward=payload.ward.strip(),
            street_address=payload.street_address.strip(),
            is_default=make_default,
        )
        self.repo.add_address(addr)
        self.db.commit()
        self.repo.refresh(addr)
        return addr

    def update_address(self, user: User, address_id: int, payload: AddressUpdateRequest) -> Address:
        addr = self.repo.get_address(address_id, user.id)
        if not addr:
            raise NotFoundError("Không tìm thấy địa chỉ giao hàng.")
        try:
            recipient = str(DomainFullName(payload.recipient_name))
        except DomainRuleError as exc:
            raise ValidationAppError(exc.message, field_errors={"recipient_name": exc.message})
        if payload.is_default:
            self.repo.clear_default_addresses(user.id)
        addr.recipient_name = recipient
        addr.phone = payload.phone.strip()
        addr.province = payload.province.strip()
        addr.district = payload.district.strip()
        addr.ward = payload.ward.strip()
        addr.street_address = payload.street_address.strip()
        # Keep the current default until the buyer explicitly selects another address.
        all_addrs = self.repo.list_addresses(user.id)
        has_other_default = any(a.id != addr.id and a.is_default for a in all_addrs)
        addr.is_default = bool(payload.is_default or addr.is_default or not has_other_default)
        self.db.commit()
        self.repo.refresh(addr)
        return addr

    def delete_address(self, user: User, address_id: int) -> None:
        addr = self.repo.get_address(address_id, user.id)
        if not addr:
            raise NotFoundError("Không tìm thấy địa chỉ giao hàng.")
        customer_dom = build_customer_domain(self.db, user)
        next_default_id = customer_dom.resolve_default_address_after_delete(address_id)
        self.repo.delete_address(addr)
        if next_default_id is not None:
            for rem in self.repo.list_addresses(user.id):
                rem.is_default = (rem.id == next_default_id)
        self.db.commit()
