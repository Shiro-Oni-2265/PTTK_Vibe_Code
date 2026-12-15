from sqlalchemy.orm import Session

from app.business.dto.auth import AddressCreateRequest, AddressUpdateRequest
from app.core.exceptions import NotFoundError
from app.data.entities.user import Address, User
from app.data.repositories.user_repo import UserRepository


class AddressService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = UserRepository(db)

    def list_addresses(self, user: User) -> list[Address]:
        return self.repo.list_addresses(user.id)

    def create_address(self, user: User, payload: AddressCreateRequest) -> Address:
        existing = self.repo.list_addresses(user.id)
        make_default = payload.is_default or len(existing) == 0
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
        self.repo.refresh(addr)
        return addr

    def update_address(self, user: User, address_id: int, payload: AddressUpdateRequest) -> Address:
        addr = self.repo.get_address(address_id, user.id)
        if not addr:
            raise NotFoundError("Không tìm thấy địa chỉ giao hàng.")
        if payload.is_default:
            self.repo.clear_default_addresses(user.id)
        addr.recipient_name = payload.recipient_name.strip()
        addr.phone = payload.phone.strip()
        addr.province = payload.province.strip()
        addr.district = payload.district.strip()
        addr.ward = payload.ward.strip()
        addr.street_address = payload.street_address.strip()
        # Keep the current default until the buyer explicitly selects another address.
        addr.is_default = payload.is_default or addr.is_default
        self.db.commit()
        self.repo.refresh(addr)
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
