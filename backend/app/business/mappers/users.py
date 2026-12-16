from app.business.domain.customer import Customer
from app.business.domain.users import Administrator, FullName, Seller, User
from app.data.entities.catalog import Shop
from app.data.entities.user import User as UserRecord


def account_from_record(
    record: UserRecord,
    shop: Shop | None = None,
    *,
    seller_stats: dict[str, int] | None = None,
    admin_stats: dict[str, int] | None = None,
) -> User:
    """Map the account without loading relationships unless explicit role stats are provided."""
    account_type = {
        Customer.role: Customer,
        Seller.role: Seller,
        Administrator.role: Administrator,
    }.get(record.role, User)
    account = account_type(
        id=record.id,
        email=record.email,
        full_name=FullName(record.full_name),
        phone=record.phone,
        is_active=record.is_active,
        avatar_url=record.avatar_url,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )
    if isinstance(account, Seller):
        if shop and account.owns_shop(shop.owner_id):
            account.shop_id = shop.id
            account.shop_name = shop.name
            account.shop_status = shop.status
            account.shop_city = shop.city
            account.approved_at = shop.approved_at
        if seller_stats is not None:
            account.active_listing_count = int(seller_stats.get("active_listing_count", 0))
            account.pending_order_count = int(seller_stats.get("pending_order_count", 0))
    elif isinstance(account, Administrator) and admin_stats is not None:
        account.approved_shop_count = int(admin_stats.get("approved_shop_count", 0))
        account.approved_product_count = int(admin_stats.get("approved_product_count", 0))
        account.resolved_ticket_count = int(admin_stats.get("resolved_ticket_count", 0))
        account.processed_refund_count = int(admin_stats.get("processed_refund_count", 0))
        account.settlement_count = int(admin_stats.get("settlement_count", 0))
    return account
