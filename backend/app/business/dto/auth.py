from typing import Literal
from pydantic import BaseModel, Field, field_validator

from app.core.time_utils import UtcDateTime


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    role: Literal["customer", "seller"] = "customer"
    shop_name: str | None = Field(default=None, max_length=150)
    shop_city: str | None = Field(default="TP. Hồ Chí Minh", max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Email không hợp lệ.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    phone: str | None = Field(default=None, max_length=20)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None
    avatar_url: str | None
    role: str
    is_active: bool
    created_at: UtcDateTime
    shop_id: int | None = None
    shop_status: str | None = None
    shop_name: str | None = None
    active_listing_count: int | None = None
    pending_order_count: int | None = None
    approved_shop_count: int | None = None
    approved_product_count: int | None = None
    resolved_ticket_count: int | None = None
    processed_refund_count: int | None = None
    settlement_count: int | None = None
    customer_tier: str = "new"
    customer_tier_label: str = "Khách hàng mới"
    net_valid_spend_365d: int = 0
    vip_threshold: int = 10_000_000


class AuthResponse(BaseModel):
    user: UserOut
    csrf_token: str


class AddressCreateRequest(BaseModel):
    recipient_name: str = Field(..., min_length=2, max_length=120)
    phone: str = Field(..., min_length=8, max_length=20)
    province: str = Field(..., min_length=2, max_length=100)
    district: str = Field(..., min_length=2, max_length=100)
    ward: str = Field(..., min_length=1, max_length=100)
    street_address: str = Field(..., min_length=3, max_length=255)
    is_default: bool = False


class AddressUpdateRequest(AddressCreateRequest):
    pass


class AddressOut(BaseModel):
    id: int
    recipient_name: str
    phone: str
    province: str
    district: str
    ward: str
    street_address: str
    is_default: bool
    created_at: UtcDateTime
