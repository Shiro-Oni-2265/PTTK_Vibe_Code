"""Complete 19+ domain tables, vouchers, quote/checkout groups, payments/attempts, refunds, shipping, partial returns, and two-way support."""
from alembic import op
import sqlalchemy as sa

revision = "c4d8e9f01a2b"
down_revision = "21f01a31853a"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Categories: hierarchy + default product type
    op.add_column("categories", sa.Column("parent_id", sa.Integer(), nullable=True))
    op.add_column(
        "categories",
        sa.Column("default_product_type", sa.String(length=40), nullable=False, server_default="general"),
    )
    op.create_index("ix_categories_parent_id", "categories", ["parent_id"], unique=False)

    # 2. Shops: suspended_reason
    op.add_column("shops", sa.Column("suspended_reason", sa.Text(), nullable=True))

    # 3. Products: stable product_type + approved_at
    op.add_column(
        "products",
        sa.Column("product_type", sa.String(length=40), nullable=False, server_default="general"),
    )
    op.add_column("products", sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_products_product_type", "products", ["product_type"], unique=False)
    bind.execute(sa.text("UPDATE products SET approved_at = updated_at WHERE status = 'approved' AND approved_at IS NULL"))

    # 4. Variant price history
    op.create_table(
        "variant_price_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("variant_id", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("old_price", sa.Integer(), nullable=False),
        sa.Column("new_price", sa.Integer(), nullable=False),
        sa.Column("old_original_price", sa.Integer(), nullable=True),
        sa.Column("new_original_price", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variant_id"], ["product_variants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_variant_price_history_variant_id", "variant_price_history", ["variant_id"], unique=False)

    # 5. Shop Vouchers
    op.create_table(
        "vouchers",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shop_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("discount_type", sa.String(length=20), nullable=False),
        sa.Column("discount_value", sa.Integer(), nullable=False),
        sa.Column("min_order_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_discount_amount", sa.Integer(), nullable=True),
        sa.Column("usage_limit_total", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("used_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("usage_limit_per_user", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("discount_value > 0", name="ck_voucher_discount_pos"),
        sa.CheckConstraint("used_count >= 0", name="ck_voucher_used_nonneg"),
        sa.CheckConstraint("used_count <= usage_limit_total", name="ck_voucher_used_le_limit"),
        sa.ForeignKeyConstraint(["shop_id"], ["shops.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("shop_id", "code", name="uq_vouchers_shop_code"),
    )
    op.create_index("ix_vouchers_shop_id", "vouchers", ["shop_id"], unique=False)
    op.create_index("ix_vouchers_code", "vouchers", ["code"], unique=False)

    # 6. Checkout Groups & Idempotency extensions
    op.create_table(
        "checkout_groups",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("customer_id", sa.Integer(), nullable=False),
        sa.Column("customer_tier_snapshot", sa.String(length=20), nullable=False, server_default="new"),
        sa.Column("quote_hash", sa.String(length=64), nullable=True),
        sa.Column("payment_method", sa.String(length=20), nullable=False, server_default="cod"),
        sa.Column("total_subtotal", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_voucher_discount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_shipping_fee", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_vip_shipping_discount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_payable", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["customer_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_checkout_groups_customer_id", "checkout_groups", ["customer_id"], unique=False)

    op.add_column("checkout_idempotency", sa.Column("request_hash", sa.String(length=64), nullable=True))
    op.add_column("checkout_idempotency", sa.Column("checkout_group_id", sa.String(length=64), nullable=True))

    # 7. Orders & OrderItems extensions
    op.add_column("orders", sa.Column("voucher_id", sa.Integer(), nullable=True))
    op.add_column("orders", sa.Column("voucher_code_snapshot", sa.String(length=40), nullable=True))
    op.add_column("orders", sa.Column("voucher_discount", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("orders", sa.Column("base_shipping_fee", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("orders", sa.Column("vip_shipping_discount", sa.Integer(), nullable=False, server_default="0"))
    op.add_column(
        "orders",
        sa.Column("customer_tier_snapshot", sa.String(length=20), nullable=False, server_default="new"),
    )
    op.add_column("orders", sa.Column("source_type", sa.String(length=20), nullable=False, server_default="cart"))
    op.add_column("orders", sa.Column("payment_expires_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("orders", sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")))

    op.add_column("order_items", sa.Column("allocated_voucher_discount", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("order_items", sa.Column("net_line_total", sa.Integer(), nullable=False, server_default="0"))

    # 8. Voucher usages
    op.create_table(
        "voucher_usages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("voucher_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="reserved"),
        sa.Column("discount_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("released_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["voucher_id"], ["vouchers.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id", name="uq_voucher_usage_order"),
    )
    op.create_index("ix_voucher_usages_voucher_id", "voucher_usages", ["voucher_id"], unique=False)
    op.create_index("ix_voucher_usages_user_id", "voucher_usages", ["user_id"], unique=False)
    op.create_index("ix_voucher_usages_status", "voucher_usages", ["status"], unique=False)

    # 9. Payments & PaymentAttempts
    op.create_table(
        "payments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("method", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="unpaid"),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cod_collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index("ix_payments_status", "payments", ["status"], unique=False)

    op.create_table(
        "payment_attempts",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("note", sa.String(length=300), nullable=True),
        sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["actor_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("payment_id", "attempt_number", name="uq_payment_attempt_num"),
    )
    op.create_index("ix_payment_attempts_payment_id", "payment_attempts", ["payment_id"], unique=False)
    op.create_index("ix_payment_attempts_order_id", "payment_attempts", ["order_id"], unique=False)

    # 10. Shipments & ShipmentEvent columns
    op.create_table(
        "shipments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("tracking_code", sa.String(length=80), nullable=True),
        sa.Column("carrier", sa.String(length=80), nullable=False, server_default="Băng Express"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="not_created"),
        sa.Column("delivery_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("handover_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("return_received_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("return_inspected_good_qty", sa.Integer(), nullable=True),
        sa.Column("return_inspection_note", sa.String(length=400), nullable=True),
        sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("order_id"),
    )
    op.create_index("ix_shipments_tracking_code", "shipments", ["tracking_code"], unique=False)
    op.create_index("ix_shipments_status", "shipments", ["status"], unique=False)

    op.add_column("shipment_events", sa.Column("shipment_id", sa.Integer(), nullable=True))
    op.add_column("shipment_events", sa.Column("tracking_code", sa.String(length=80), nullable=True))

    # 11. Rebuild return_requests to drop unique(order_id) and enforce partial unique index for open returns
    bind.execute(sa.text("""
        CREATE TABLE return_requests_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE RESTRICT,
            customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
            reason TEXT NOT NULL,
            evidence_images_json TEXT NOT NULL,
            status VARCHAR(30) NOT NULL,
            instructions TEXT,
            tracking TEXT,
            seller_response TEXT,
            seller_responded_at DATETIME,
            admin_inspection_note TEXT,
            item_condition VARCHAR(20),
            restock_done_at DATETIME,
            refund_amount INTEGER NOT NULL,
            refunded_at DATETIME,
            resolved_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
            is_legacy BOOLEAN NOT NULL DEFAULT 0,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NOT NULL
        )
    """))
    bind.execute(sa.text("""
        INSERT INTO return_requests_new (
            id, order_id, customer_id, reason, evidence_images_json, status,
            instructions, tracking, seller_response, seller_responded_at,
            admin_inspection_note, item_condition, restock_done_at, refund_amount,
            refunded_at, resolved_by, is_legacy, created_at, updated_at
        )
        SELECT
            id, order_id, customer_id, reason, evidence_images_json, status,
            instructions, tracking, seller_response, seller_responded_at,
            admin_inspection_note, item_condition, restock_done_at, refund_amount,
            refunded_at, resolved_by, 1, created_at, updated_at
        FROM return_requests
    """))
    bind.execute(sa.text("DROP TABLE return_requests"))
    bind.execute(sa.text("ALTER TABLE return_requests_new RENAME TO return_requests"))
    op.create_index("ix_return_requests_order_id", "return_requests", ["order_id"], unique=False)
    op.create_index("ix_return_requests_customer_id", "return_requests", ["customer_id"], unique=False)
    op.create_index("ix_return_requests_status", "return_requests", ["status"], unique=False)
    bind.execute(
        sa.text(
            "CREATE UNIQUE INDEX uq_return_requests_one_open_per_order "
            "ON return_requests(order_id) WHERE status NOT IN ('refunded', 'rejected')"
        )
    )

    # 12. Return items & Refunds
    op.create_table(
        "return_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("return_request_id", sa.Integer(), nullable=False),
        sa.Column("order_item_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("good_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("damaged_quantity", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("item_condition", sa.String(length=20), nullable=True),
        sa.Column("inspection_note", sa.String(length=400), nullable=True),
        sa.Column("refund_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.ForeignKeyConstraint(["order_item_id"], ["order_items.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["return_request_id"], ["return_requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("return_request_id", "order_item_id", name="uq_return_item_line"),
    )
    op.create_index("ix_return_items_return_request_id", "return_items", ["return_request_id"], unique=False)
    op.create_index("ix_return_items_order_item_id", "return_items", ["order_item_id"], unique=False)

    op.create_table(
        "refunds",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("order_id", sa.Integer(), nullable=False),
        sa.Column("payment_id", sa.Integer(), nullable=True),
        sa.Column("return_request_id", sa.Integer(), nullable=True),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("merchandise_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("shipping_amount", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reason", sa.String(length=400), nullable=False, server_default=""),
        sa.Column("trigger_type", sa.String(length=40), nullable=False, server_default="customer_return"),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="succeeded"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("last_error", sa.String(length=400), nullable=True),
        sa.Column("processed_by", sa.Integer(), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("is_legacy", sa.Boolean(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["processed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["return_request_id"], ["return_requests.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_refunds_order_id", "refunds", ["order_id"], unique=False)
    op.create_index("ix_refunds_status", "refunds", ["status"], unique=False)

    # 13. Support messages for two-way ticket conversation
    op.create_table(
        "support_messages",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("ticket_id", sa.Integer(), nullable=False),
        sa.Column("sender_id", sa.Integer(), nullable=False),
        sa.Column("sender_role", sa.String(length=20), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["ticket_id"], ["support_tickets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_support_messages_ticket_id", "support_messages", ["ticket_id"], unique=False)

    # 14. Backfill existing legacy data safely & idempotently
    bind.execute(sa.text("UPDATE order_items SET net_line_total = line_total WHERE net_line_total = 0"))
    bind.execute(sa.text("""
        UPDATE orders
        SET base_shipping_fee = shipping_fee,
            is_legacy = 1
        WHERE id IN (SELECT id FROM orders)
    """))

    # Backfill checkout_groups from orders
    bind.execute(sa.text("""
        INSERT OR IGNORE INTO checkout_groups (
            id, customer_id, customer_tier_snapshot, payment_method,
            total_subtotal, total_voucher_discount, total_shipping_fee,
            total_vip_shipping_discount, total_payable, is_legacy, created_at
        )
        SELECT
            checkout_group_id,
            MIN(customer_id),
            'new',
            MIN(payment_method),
            SUM(subtotal),
            SUM(voucher_discount),
            SUM(shipping_fee),
            SUM(vip_shipping_discount),
            SUM(total_amount),
            1,
            MIN(created_at)
        FROM orders
        GROUP BY checkout_group_id
    """))

    # Backfill payments from orders
    bind.execute(sa.text("""
        INSERT INTO payments (
            order_id, method, status, amount, paid_at, cod_collected_at, is_legacy, created_at, updated_at
        )
        SELECT
            id,
            payment_method,
            payment_status,
            total_amount,
            CASE
                WHEN payment_status IN ('paid', 'refunded', 'partially_refunded') THEN COALESCE(cod_collected_at, created_at)
                ELSE NULL
            END,
            cod_collected_at,
            1,
            created_at,
            updated_at
        FROM orders
    """))

    # Backfill payment_attempts for online payment_events
    bind.execute(sa.text("""
        INSERT INTO payment_attempts (
            payment_id, order_id, attempt_number, outcome, amount, actor_id, note, is_legacy, created_at
        )
        SELECT
            p.id,
            pe.order_id,
            ROW_NUMBER() OVER (PARTITION BY p.id ORDER BY pe.created_at, pe.id),
            CASE
                WHEN pe.status IN ('paid', 'refunded') THEN 'paid'
                WHEN pe.status = 'unknown' THEN 'unknown'
                ELSE 'failed'
            END,
            pe.amount,
            pe.actor_id,
            pe.note,
            1,
            pe.created_at
        FROM payment_events pe
        JOIN payments p ON p.order_id = pe.order_id
        WHERE pe.method = 'online' AND pe.event_type != 'refund_completed'
    """))

    # Backfill shipments from orders and link shipment_events
    bind.execute(sa.text("""
        INSERT INTO shipments (
            order_id, tracking_code, carrier, status, delivery_attempts,
            handover_at, delivered_at, is_legacy, created_at, updated_at
        )
        SELECT
            id,
            CASE
                WHEN shipment_status IN ('in_transit', 'delivered', 'delivery_failed', 'returning_to_seller', 'returned_to_seller')
                THEN 'BMX-' || SUBSTR(order_code, -6)
                ELSE NULL
            END,
            'Băng Express',
            shipment_status,
            CASE WHEN shipment_status IN ('delivered', 'delivery_failed') THEN 1 ELSE 0 END,
            inventory_consumed_at,
            delivered_at,
            1,
            created_at,
            updated_at
        FROM orders
    """))
    bind.execute(sa.text("""
        UPDATE shipment_events
        SET shipment_id = (SELECT s.id FROM shipments s WHERE s.order_id = shipment_events.order_id),
            tracking_code = (SELECT s.tracking_code FROM shipments s WHERE s.order_id = shipment_events.order_id)
    """))

    # Backfill legacy full-order return_requests into return_items
    bind.execute(sa.text("""
        INSERT INTO return_items (
            return_request_id, order_item_id, quantity, good_quantity, damaged_quantity,
            item_condition, inspection_note, refund_amount, is_legacy
        )
        SELECT
            rr.id,
            oi.id,
            oi.quantity,
            CASE WHEN rr.status = 'refunded' AND rr.item_condition = 'good' THEN oi.quantity ELSE 0 END,
            CASE WHEN rr.status = 'refunded' AND rr.item_condition = 'damaged' THEN oi.quantity ELSE 0 END,
            rr.item_condition,
            rr.admin_inspection_note,
            CASE WHEN rr.status = 'refunded' THEN oi.line_total ELSE 0 END,
            1
        FROM return_requests rr
        JOIN order_items oi ON oi.order_id = rr.order_id
    """))

    # Backfill refunds from refunded returns and legacy refund events
    bind.execute(sa.text("""
        INSERT INTO refunds (
            order_id, payment_id, return_request_id, amount, merchandise_amount, shipping_amount,
            reason, trigger_type, status, attempt_count, processed_by, processed_at, is_legacy, created_at, updated_at
        )
        SELECT
            rr.order_id,
            (SELECT p.id FROM payments p WHERE p.order_id = rr.order_id),
            rr.id,
            rr.refund_amount,
            rr.refund_amount,
            0,
            rr.reason,
            'customer_return',
            'succeeded',
            1,
            rr.resolved_by,
            COALESCE(rr.refunded_at, rr.updated_at),
            1,
            COALESCE(rr.refunded_at, rr.created_at),
            rr.updated_at
        FROM return_requests rr
        WHERE rr.status = 'refunded' AND rr.refund_amount > 0
    """))
    bind.execute(sa.text("""
        INSERT INTO refunds (
            order_id, payment_id, return_request_id, amount, merchandise_amount, shipping_amount,
            reason, trigger_type, status, attempt_count, processed_by, processed_at, is_legacy, created_at, updated_at
        )
        SELECT
            pe.order_id,
            (SELECT p.id FROM payments p WHERE p.order_id = pe.order_id),
            NULL,
            pe.amount,
            o.subtotal,
            o.shipping_fee,
            COALESCE(pe.note, 'Hoàn tiền đơn hàng phiên bản trước'),
            'cancel_before_delivery',
            'succeeded',
            1,
            pe.actor_id,
            pe.created_at,
            1,
            pe.created_at,
            pe.created_at
        FROM payment_events pe
        JOIN orders o ON o.id = pe.order_id
        WHERE pe.event_type = 'refund_completed'
          AND NOT EXISTS (SELECT 1 FROM return_requests rr WHERE rr.order_id = pe.order_id AND rr.status = 'refunded')
    """))

    # Backfill initial ticket message & admin_reply into support_messages
    bind.execute(sa.text("""
        INSERT INTO support_messages (ticket_id, sender_id, sender_role, body, created_at)
        SELECT st.id, st.user_id, COALESCE((SELECT u.role FROM users u WHERE u.id = st.user_id), 'customer'), st.message, st.created_at
        FROM support_tickets st
    """))
    bind.execute(sa.text("""
        INSERT INTO support_messages (ticket_id, sender_id, sender_role, body, created_at)
        SELECT
            st.id,
            COALESCE(st.resolved_by, (SELECT u.id FROM users u WHERE u.role = 'admin' LIMIT 1), st.user_id),
            'admin',
            st.admin_reply,
            st.updated_at
        FROM support_tickets st
        WHERE st.admin_reply IS NOT NULL AND TRIM(st.admin_reply) != ''
    """))


def downgrade() -> None:
    op.drop_table("support_messages")
    op.drop_table("refunds")
    op.drop_table("return_items")
    op.drop_table("shipments")
    op.drop_table("payment_attempts")
    op.drop_table("payments")
    op.drop_table("voucher_usages")
    op.drop_table("checkout_groups")
    op.drop_table("vouchers")
    op.drop_table("variant_price_history")
