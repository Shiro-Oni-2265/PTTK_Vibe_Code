import pytest

from app.business.domain.customer import Customer, CustomerVIP
from app.business.domain.users import Administrator, FullName, Seller, User
from app.business.mappers.users import account_from_record
from app.core.exceptions import ForbiddenError
from app.data.entities.catalog import Shop
from app.data.entities.user import User as UserRecord
from app.presentation.dependencies import require_roles


@pytest.mark.parametrize("role, kind", [("customer", Customer), ("seller", Seller), ("admin", Administrator)])
def test_portal_permissions(role, kind):
    record = UserRecord(id=1, email="account@example.com", full_name="An Nguyen", role=role, is_active=True)
    account = account_from_record(record)
    assert isinstance(account, User) and isinstance(account, kind)
    assert require_roles(role)(record) is record
    with pytest.raises(ForbiddenError):
        require_roles("seller" if role == "admin" else "admin")(record)
    record.is_active = False
    with pytest.raises(ForbiddenError):
        require_roles(role)(record)


def test_unknown_role_has_no_permissions():
    record = UserRecord(id=1, email="account@example.com", full_name="An Nguyen", role="other", is_active=True)
    with pytest.raises(ForbiddenError):
        require_roles("other")(record)


def test_seller_only_receives_own_shop():
    record = UserRecord(id=1, email="seller@example.com", full_name="An Nguyen", role="seller", is_active=True)
    shop = Shop(id=3, owner_id=1, name="An", city="Hue", status="pending")
    seller = account_from_record(record, shop)
    assert (seller.shop_id, seller.shop_name, seller.shop_city, seller.shop_status) == (3, "An", "Hue", "pending")
    shop.owner_id = 2
    assert account_from_record(record, shop).shop_id is None


def test_vip_inherits_customer_permissions():
    vip = CustomerVIP(1, "vip@example.com", FullName("An Nguyen"))
    assert vip.can_access("customer", "seller")
    assert not vip.can_access("admin")
