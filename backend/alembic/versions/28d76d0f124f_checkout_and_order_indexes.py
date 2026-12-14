"""Bind retries to a checkout request and index order history and delivery reports."""
from alembic import op
import sqlalchemy as sa

revision = "28d76d0f124f"
down_revision = "1bc58a66c159"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("checkout_idempotency", sa.Column("request_hash", sa.String(64), nullable=True))
    op.create_index("ix_orders_shop_created", "orders", ["shop_id", "created_at", "id"])
    op.create_index("ix_orders_customer_created", "orders", ["customer_id", "created_at", "id"])
    op.create_index("ix_orders_status_delivered", "orders", ["order_status", "delivered_at"])


def downgrade():
    op.drop_index("ix_orders_status_delivered", table_name="orders")
    op.drop_index("ix_orders_customer_created", table_name="orders")
    op.drop_index("ix_orders_shop_created", table_name="orders")
    with op.batch_alter_table("checkout_idempotency") as batch:
        batch.drop_column("request_hash")
