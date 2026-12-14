from datetime import datetime
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator


FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    full_name: FullName
    phone: str | None = Field(default=None, max_length=20)
    role: Literal["customer", "seller"] = "customer"
    shop_name: str | None = Field(default=None, max_length=150)
    shop_city: str | None = Field(default="TP. Hồ Chí Minh", max_length=100)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        local, _, domain = v.partition("@")
        if (not local or "@" in domain or "." not in domain or any(not part for part in domain.split("."))
                or any(c.isspace() for c in v)):
            raise ValueError("Email không hợp lệ.")
        return v


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: FullName
    phone: str | None = Field(default=None, max_length=20)


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    phone: str | None
    avatar_url: str | None
    role: str
    is_active: bool
    created_at: datetime
    shop_id: int | None = None
    shop_status: str | None = None
    shop_name: str | None = None


class AuthResponse(BaseModel):
    user: UserOut
    csrf_token: str


class AddressCreateRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    recipient_name: FullName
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
    created_at: datetime
