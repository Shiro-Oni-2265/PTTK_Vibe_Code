"""Separate return request approval from refund settlement, normalize legacy default SKUs, and reconcile payment statuses.

Revision ID: e7a91b3c4d5f
Revises: c4d8e9f01a2b
Create Date: 2026-12-16 14:20:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e7a91b3c4d5f"
down_revision: Union[str, None] = "c4d8e9f01a2b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()

    # 1. Drop old open-return partial unique index before reclassifying return statuses
    bind.execute(sa.text("DROP INDEX IF EXISTS uq_return_requests_one_open_per_order"))

    # 2. Reclassify return_requests marked 'refunded' whose linked refund is not 'succeeded' -> 'approved'
    bind.execute(
        sa.text(
            """
            UPDATE return_requests
            SET status = 'approved',
                refunded_at = NULL
            WHERE status = 'refunded'
              AND EXISTS (
                  SELECT 1 FROM refunds
                  WHERE refunds.return_request_id = return_requests.id
                    AND refunds.status != 'succeeded'
              )
            """
        )
    )

    # 3. Recreate partial unique index allowing a new sequential return once previous reaches 'approved', 'refunded', or 'rejected'
    bind.execute(
        sa.text(
            "CREATE UNIQUE INDEX uq_return_requests_one_open_per_order "
            "ON return_requests(order_id) WHERE status NOT IN ('approved', 'refunded', 'rejected')"
        )
    )

    # 4. Recompute payment_status, order_status, settlement_status, and unsettled fee snapshots on orders with returns/refunds
    order_rows = bind.execute(
        sa.text(
            """
            SELECT id, order_status, payment_method, payment_status, settlement_status,
                   subtotal, COALESCE(voucher_discount, 0), is_legacy, cod_collected_at
            FROM orders
            WHERE order_status != 'cancelled'
              AND (
                  EXISTS (SELECT 1 FROM return_requests WHERE return_requests.order_id = orders.id)
                  OR EXISTS (SELECT 1 FROM refunds WHERE refunds.order_id = orders.id)
              )
            """
        )
    ).fetchall()

    for oid, o_status, pay_method, pay_status, set_status, subtotal, v_disc, is_legacy, cod_col in order_rows:
        gross_net = max(0, int(subtotal or 0) - int(v_disc or 0))
        refund_rows = bind.execute(
            sa.text("SELECT status, merchandise_amount FROM refunds WHERE order_id = :oid"),
            {"oid": oid},
        ).fetchall()
        if refund_rows:
            succeeded_merch = sum(int(r[1] or 0) for r in refund_rows if r[0] == "succeeded")
            has_unsettled_refund = any(r[0] != "succeeded" for r in refund_rows)
        else:
            succeeded_merch = int(
                bind.execute(
                    sa.text(
                        "SELECT COALESCE(SUM(refund_amount), 0) FROM return_requests "
                        "WHERE order_id = :oid AND status = 'refunded'"
                    ),
                    {"oid": oid},
                ).scalar()
                or 0
            )
            has_unsettled_refund = False

        rr_rows = bind.execute(
            sa.text("SELECT id, status FROM return_requests WHERE order_id = :oid"),
            {"oid": oid},
        ).fetchall()
        has_open_return = any(r[1] in ("requested", "seller_responded", "authorized", "shipped", "received") for r in rr_rows)

        item_rows = bind.execute(
            sa.text("SELECT id, quantity FROM order_items WHERE order_id = :oid"),
            {"oid": oid},
        ).fetchall()
        refunded_item_rows = bind.execute(
            sa.text(
                """
                SELECT ri.order_item_id, COALESCE(SUM(ri.quantity), 0)
                FROM return_items ri
                JOIN return_requests rr ON rr.id = ri.return_request_id
                WHERE rr.order_id = :oid AND rr.status = 'refunded'
                GROUP BY ri.order_item_id
                """
            ),
            {"oid": oid},
        ).fetchall()
        ref_qty_map = {int(r[0]): int(r[1]) for r in refunded_item_rows}
        all_units_refunded = bool(item_rows) and all(ref_qty_map.get(int(it[0]), 0) >= int(it[1]) for it in item_rows)

        new_pay_status = pay_status
        was_collected = pay_status in ("paid", "partially_refunded", "refunded") or (pay_method == "cod" and cod_col is not None)
        if was_collected:
            if succeeded_merch <= 0:
                new_pay_status = "paid"
            elif succeeded_merch < gross_net and not all_units_refunded:
                new_pay_status = "partially_refunded"
            else:
                new_pay_status = "refunded"

        new_order_status = o_status
        new_set_status = set_status
        if all_units_refunded and new_pay_status == "refunded":
            new_order_status = "returned"
            if set_status != "settled":
                new_set_status = "blocked"
        elif has_open_return:
            new_order_status = "return_requested"
            if set_status != "settled":
                new_set_status = "blocked"
        elif o_status in ("delivered", "return_requested", "returned"):
            new_order_status = "delivered"
            if set_status != "settled":
                new_set_status = "blocked" if has_unsettled_refund else "pending_window"

        bind.execute(
            sa.text(
                "UPDATE orders SET payment_status = :ps, order_status = :os, settlement_status = :ss WHERE id = :oid"
            ),
            {"ps": new_pay_status, "os": new_order_status, "ss": new_set_status, "oid": oid},
        )
        bind.execute(
            sa.text("UPDATE payments SET status = :ps WHERE order_id = :oid"),
            {"ps": new_pay_status, "oid": oid},
        )
        if not is_legacy and new_set_status != "settled":
            rem_net = max(0, gross_net - succeeded_merch)
            fee = (rem_net * 5) // 100
            payout = max(0, rem_net - fee)
            bind.execute(
                sa.text("UPDATE orders SET platform_fee = :fee, seller_payout_amount = :pay WHERE id = :oid"),
                {"fee": fee, "pay": payout, "oid": oid},
            )

    # 5. Normalize legacy product_variants default SKU invariants (BUG-10)
    bind.execute(sa.text("UPDATE product_variants SET is_default = 0 WHERE is_active = 0 AND is_default = 1"))
    prod_ids = [r[0] for r in bind.execute(sa.text("SELECT id FROM products")).fetchall()]
    for pid in prod_ids:
        active_vars = bind.execute(
            sa.text(
                "SELECT id, is_default FROM product_variants "
                "WHERE product_id = :pid AND is_active = 1 ORDER BY id ASC"
            ),
            {"pid": pid},
        ).fetchall()
        if not active_vars:
            continue
        defaults = [int(v[0]) for v in active_vars if v[1]]
        if len(defaults) == 0:
            bind.execute(
                sa.text("UPDATE product_variants SET is_default = 1 WHERE id = :vid"),
                {"vid": int(active_vars[0][0])},
            )
        elif len(defaults) > 1:
            keep = defaults[0]
            bind.execute(
                sa.text(
                    "UPDATE product_variants SET is_default = CASE WHEN id = :keep THEN 1 ELSE 0 END "
                    "WHERE product_id = :pid AND is_active = 1"
                ),
                {"keep": keep, "pid": pid},
            )

    # 6. Backfill missing payment_retry inventory adjustments ONLY where deterministic evidence exists
    retry_orders = bind.execute(
        sa.text(
            """
            SELECT o.id, o.order_code, o.customer_id, pa.created_at
            FROM orders o
            JOIN payment_attempts pa ON pa.order_id = o.id AND pa.attempt_number = 2
            WHERE o.is_legacy = 0
              AND EXISTS (
                  SELECT 1 FROM inventory_adjustments ia
                  WHERE ia.reference_id = o.id AND ia.reference_type = 'checkout'
              )
              AND EXISTS (
                  SELECT 1 FROM inventory_adjustments ia
                  WHERE ia.reference_id = o.id AND ia.reference_type = 'cancel'
              )
              AND (o.payment_status IN ('paid', 'partially_refunded', 'refunded') OR o.inventory_consumed_at IS NOT NULL)
              AND NOT EXISTS (
                  SELECT 1 FROM inventory_adjustments ia
                  WHERE ia.reference_id = o.id AND ia.reference_type = 'payment_retry'
              )
            """
        )
    ).fetchall()
    for ro_id, ro_code, ro_cust, pa_created in retry_orders:
        ois = bind.execute(
            sa.text("SELECT variant_id, quantity FROM order_items WHERE order_id = :oid"),
            {"oid": ro_id},
        ).fetchall()
        for vid, qty in ois:
            bind.execute(
                sa.text(
                    """
                    INSERT INTO inventory_adjustments
                        (variant_id, actor_id, delta_available, delta_reserved, reason, reference_type, reference_id, created_at)
                    VALUES
                        (:vid, :aid, :da, :dr, :reason, 'payment_retry', :oid, :cat)
                    """
                ),
                {
                    "vid": vid,
                    "aid": ro_cust,
                    "da": -int(qty),
                    "dr": int(qty),
                    "reason": f"Giữ lại tồn khi thanh toán lại đơn {ro_code}",
                    "oid": ro_id,
                    "cat": pa_created,
                },
            )


def downgrade() -> None:
    bind = op.get_bind()
    bind.execute(sa.text("DROP INDEX IF EXISTS uq_return_requests_one_open_per_order"))
    bind.execute(sa.text("UPDATE return_requests SET status = 'refunded' WHERE status = 'approved'"))
    bind.execute(
        sa.text(
            "CREATE UNIQUE INDEX uq_return_requests_one_open_per_order "
            "ON return_requests(order_id) WHERE status NOT IN ('refunded', 'rejected')"
        )
    )
