"""Verify Alembic upgrade head on both empty DB and populated legacy DB without data loss."""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _run_alembic(db_path: Path, rev: str, cmd: str = "upgrade") -> None:
    env = {"DATABASE_URL": f"sqlite:///{db_path.as_posix()}"}
    import os
    merged = {**os.environ, **env}
    subprocess.run(
        [sys.executable, "-m", "alembic", cmd, rev],
        cwd=BACKEND_DIR,
        env=merged,
        check=True,
    )


def test_alembic_upgrade_empty_and_legacy_populated_db(tmp_path):
    # 1. Empty database upgrade to head
    empty_db = tmp_path / "empty.db"
    _run_alembic(empty_db, "head")
    with sqlite3.connect(empty_db) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        for expected in (
            "vouchers",
            "voucher_usages",
            "checkout_groups",
            "payments",
            "payment_attempts",
            "refunds",
            "shipments",
            "return_items",
            "support_messages",
            "variant_price_history",
        ):
            assert expected in tables

    # 2. Legacy database populated at pre-c4d8e9f01a2b revision (21f01a31853a)
    legacy_db = tmp_path / "legacy.db"
    _run_alembic(legacy_db, "21f01a31853a")

    with sqlite3.connect(legacy_db) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at, updated_at) "
            "VALUES (1, 'adm@t.vn', 'h', 'Admin', 'admin', 1, '2026-11-01 00:00:00', '2026-11-01 00:00:00'), "
            "(2, 'buy@t.vn', 'h', 'Buyer', 'customer', 1, '2026-11-01 00:00:00', '2026-11-01 00:00:00'), "
            "(3, 'sel@t.vn', 'h', 'Seller', 'seller', 1, '2026-11-01 00:00:00', '2026-11-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO categories (id, slug, name, icon_name, sort_order, is_active) "
            "VALUES (1, 'thoi-trang', 'Thời trang', 'Shirt', 1, 1)"
        )
        conn.execute(
            "INSERT INTO shops (id, owner_id, slug, name, city, status, created_at, updated_at) "
            "VALUES (1, 3, 'shop-cu', 'Shop Cũ', 'Hà Nội', 'approved', '2026-11-01 00:00:00', '2026-11-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO products (id, shop_id, category_id, slug, name, brand, short_description, description, specs_json, status, is_featured, is_archived, created_at, updated_at) "
            "VALUES (1, 1, 1, 'ao-cu', 'Áo Cũ', 'B', '', '', '{}', 'approved', 0, 0, '2026-11-01 00:00:00', '2026-11-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO product_variants (id, product_id, sku, name, attributes_json, price, stock_available, stock_reserved, is_active, is_default, created_at, updated_at) "
            "VALUES (1, 1, 'SKU-OLD-1', 'M', '{}', 200000, 10, 0, 1, 1, '2026-11-01 00:00:00', '2026-11-01 00:00:00'), "
            "(2, 1, 'SKU-OLD-2', 'L', '{}', 150000, 8, 0, 1, 0, '2026-11-01 00:00:00', '2026-11-01 00:00:00')"
        )
        addr_snap = json.dumps({"recipient_name": "Buyer", "phone": "090", "province": "HN", "district": "CG", "ward": "DV", "street_address": "1"})
        conn.execute(
            "INSERT INTO orders (id, order_code, customer_id, shop_id, checkout_group_id, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, shipping_fee, platform_fee, total_amount, seller_payout_amount, shipping_address_snapshot_json, delivered_at, created_at, updated_at) "
            "VALUES (1, 'BM-LEGACY-001', 2, 1, 'GRP-OLD-1', 'returned', 'online', 'refunded', 'delivered', 'blocked', 350000, 0, 17500, 350000, 332500, ?, '2026-11-10 00:00:00', '2026-11-08 00:00:00', '2026-11-12 00:00:00')",
            (addr_snap,),
        )
        conn.execute(
            "INSERT INTO order_items (id, order_id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, unit_price_snapshot, quantity, line_total) "
            "VALUES (1, 1, 1, 1, 'Áo Cũ', 'M', 'SKU-OLD-1', 200000, 1, 200000), "
            "(2, 1, 1, 2, 'Áo Cũ', 'L', 'SKU-OLD-2', 150000, 1, 150000)"
        )
        conn.execute(
            "INSERT INTO payment_events (order_id, method, event_type, amount, status, note, actor_id, created_at) "
            "VALUES (1, 'online', 'online_paid', 350000, 'paid', 'Paid ok', 2, '2026-11-08 00:00:00'), "
            "(1, 'online', 'refund_completed', 350000, 'refunded', 'Refunded', 1, '2026-11-12 00:00:00')"
        )
        conn.execute(
            "INSERT INTO shipment_events (order_id, status, description, actor_id, created_at) "
            "VALUES (1, 'delivered', 'Giao xong', 1, '2026-11-10 00:00:00')"
        )
        conn.execute(
            "INSERT INTO return_requests (id, order_id, customer_id, reason, evidence_images_json, status, item_condition, refund_amount, refunded_at, resolved_by, created_at, updated_at) "
            "VALUES (1, 1, 2, 'Rộng quá', '[]', 'refunded', 'good', 350000, '2026-11-12 00:00:00', 1, '2026-11-11 00:00:00', '2026-11-12 00:00:00')"
        )
        conn.execute(
            "INSERT INTO support_tickets (id, user_id, order_id, subject, category, message, status, admin_reply, resolved_by, created_at, updated_at) "
            "VALUES (1, 2, 1, 'Hỏi hoàn tiền', 'refund', 'Khi nào nhận được tiền?', 'resolved', 'Đã hoàn hôm nay', 1, '2026-11-12 01:00:00', '2026-11-12 02:00:00')"
        )
        conn.commit()

    # Upgrade populated legacy DB to head
    _run_alembic(legacy_db, "head")

    with sqlite3.connect(legacy_db) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        row = conn.execute("SELECT order_code, total_amount, is_legacy FROM orders WHERE id = 1").fetchone()
        assert row == ("BM-LEGACY-001", 350000, 1)

        # Verify return_items backfilled from legacy full-order return_request
        ri_rows = conn.execute("SELECT order_item_id, refund_amount, is_legacy FROM return_items ORDER BY order_item_id").fetchall()
        assert ri_rows == [(1, 200000, 1), (2, 150000, 1)]

        # Verify payments, attempts, shipments, refunds, checkout_groups, support_messages backfilled
        assert conn.execute("SELECT method, status, amount, is_legacy FROM payments WHERE order_id = 1").fetchone() == ("online", "refunded", 350000, 1)
        assert conn.execute("SELECT COUNT(*) FROM payment_attempts WHERE order_id = 1").fetchone()[0] == 1
        assert conn.execute("SELECT status, is_legacy FROM shipments WHERE order_id = 1").fetchone() == ("delivered", 1)
        assert conn.execute("SELECT amount, status, is_legacy FROM refunds WHERE order_id = 1").fetchone() == (350000, "succeeded", 1)
        assert conn.execute("SELECT COUNT(*) FROM checkout_groups WHERE id = 'GRP-OLD-1' AND is_legacy = 1").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM support_messages WHERE ticket_id = 1").fetchone()[0] == 2

        # Verify partial unique index allows creating another sequential return ONLY if order wasn't open, while blocking 2 open returns!
        conn.execute(
            "INSERT INTO return_requests (order_id, customer_id, reason, evidence_images_json, status, refund_amount, is_legacy, created_at, updated_at) "
            "VALUES (1, 2, 'Mở mới 1', '[]', 'requested', 10000, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        import pytest
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO return_requests (order_id, customer_id, reason, evidence_images_json, status, refund_amount, is_legacy, created_at, updated_at) "
                "VALUES (1, 2, 'Mở trùng', '[]', 'requested', 10000, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
            )


def test_alembic_e7a91b3c4d5f_reclassifies_failed_refund_returns_and_default_sku(tmp_path):
    """Verify migration e7a91b3c4d5f fixes pre-existing failed-refund ReturnRequests and inactive default SKUs."""
    db_file = tmp_path / "pre_e7.db"
    _run_alembic(db_file, "c4d8e9f01a2b")

    addr_snap = json.dumps({"recipient_name": "B", "phone": "090", "province": "HN", "district": "Q1", "ward": "P1", "street_address": "1"})
    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at, updated_at) "
            "VALUES (1, 'a@t.vn', 'h', 'Admin', 'admin', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00'), "
            "(2, 'c@t.vn', 'h', 'Cust', 'customer', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00'), "
            "(3, 's@t.vn', 'h', 'Sell', 'seller', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO categories (id, slug, name, icon_name, default_product_type, sort_order, is_active) "
            "VALUES (1, 'sach', 'Sách', 'Book', 'book', 1, 1)"
        )
        conn.execute(
            "INSERT INTO shops (id, owner_id, slug, name, city, status, created_at, updated_at) "
            "VALUES (1, 3, 'shop-1', 'Shop 1', 'Hà Nội', 'approved', '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO products (id, shop_id, category_id, product_type, slug, name, brand, short_description, description, specs_json, status, is_featured, is_archived, created_at, updated_at) "
            "VALUES (1, 1, 1, 'general', 'sp-1', 'SP 1', 'B', '', '', '{}', 'approved', 0, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        # Broken SKU invariant: SKU 10 is inactive+default, SKU 11 & 12 are active+non-default
        conn.execute(
            "INSERT INTO product_variants (id, product_id, sku, name, attributes_json, price, stock_available, stock_reserved, is_active, is_default, created_at, updated_at) "
            "VALUES (10, 1, 'SKU-INACT-DEF', 'Cũ', '{}', 600000, 0, 0, 0, 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00'), "
            "(11, 1, 'SKU-ACT-LOW', 'Mới 1', '{}', 600000, 5, 0, 1, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00'), "
            "(12, 1, 'SKU-ACT-HIGH', 'Mới 2', '{}', 600000, 5, 0, 1, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        # Order with failed refund that old code wrongly marked payment_status='refunded', order_status='returned', rr.status='refunded'
        conn.execute(
            "INSERT INTO orders (id, order_code, customer_id, shop_id, checkout_group_id, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, voucher_discount, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee, total_amount, seller_payout_amount, customer_tier_snapshot, source_type, shipping_address_snapshot_json, delivered_at, is_legacy, created_at, updated_at) "
            "VALUES (1, 'BM-FIX-REF', 2, 1, 'GRP-FIX', 'returned', 'online', 'refunded', 'delivered', 'blocked', 1200000, 0, 20000, 0, 20000, 60000, 1220000, 1140000, 'new', 'cart', ?, '2026-12-10 00:00:00', 0, '2026-12-09 00:00:00', '2026-12-11 00:00:00')",
            (addr_snap,),
        )
        conn.execute(
            "INSERT INTO order_items (id, order_id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, unit_price_snapshot, quantity, line_total, allocated_voucher_discount, net_line_total) "
            "VALUES (1, 1, 1, 11, 'SP 1', 'Mới 1', 'SKU-ACT-LOW', 600000, 2, 1200000, 0, 1200000)"
        )
        conn.execute(
            "INSERT INTO payments (id, order_id, method, status, amount, paid_at, is_legacy, created_at, updated_at) "
            "VALUES (1, 1, 'online', 'refunded', 1220000, '2026-12-09 00:00:00', 0, '2026-12-09 00:00:00', '2026-12-11 00:00:00')"
        )
        conn.execute(
            "INSERT INTO return_requests (id, order_id, customer_id, reason, evidence_images_json, status, item_condition, refund_amount, refunded_at, resolved_by, is_legacy, created_at, updated_at) "
            "VALUES (1, 1, 2, 'Lỗi 1 chiếc', '[]', 'refunded', 'good', 600000, '2026-12-11 00:00:00', 1, 0, '2026-12-11 00:00:00', '2026-12-11 00:00:00')"
        )
        conn.execute(
            "INSERT INTO return_items (id, return_request_id, order_item_id, quantity, good_quantity, damaged_quantity, item_condition, refund_amount, is_legacy) "
            "VALUES (1, 1, 1, 1, 1, 0, 'good', 600000, 0)"
        )
        conn.execute(
            "INSERT INTO refunds (id, order_id, payment_id, return_request_id, amount, merchandise_amount, shipping_amount, reason, trigger_type, status, attempt_count, last_error, is_legacy, created_at, updated_at) "
            "VALUES (1, 1, 1, 1, 600000, 600000, 0, 'Hoàn đợt 1', 'customer_return', 'failed', 1, 'Gateway error', 0, '2026-12-11 00:00:00', '2026-12-11 00:00:00')"
        )
        conn.commit()

    _run_alembic(db_file, "head")

    with sqlite3.connect(db_file) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        # ReturnRequest reclassified to approved with refunded_at cleared
        rr_status, rr_ref_at = conn.execute("SELECT status, refunded_at FROM return_requests WHERE id = 1").fetchone()
        assert rr_status == "approved"
        assert rr_ref_at is None

        # Order & Payment restored to delivered + paid because 0 VND succeeded refunds exist
        o_status, p_status = conn.execute("SELECT order_status, payment_status FROM orders WHERE id = 1").fetchone()
        assert (o_status, p_status) == ("delivered", "paid")
        assert conn.execute("SELECT status FROM payments WHERE id = 1").fetchone()[0] == "paid"

        # Approved return unblocks opening the next sequential return request on the same order
        conn.execute(
            "INSERT INTO return_requests (order_id, customer_id, reason, evidence_images_json, status, refund_amount, is_legacy, created_at, updated_at) "
            "VALUES (1, 2, 'Trả chiếc thứ 2', '[]', 'requested', 600000, 0, '2026-12-12 00:00:00', '2026-12-12 00:00:00')"
        )

        # Default SKU repaired: inactive 10 cleared, lowest active 11 promoted to default
        skus = conn.execute("SELECT id, is_active, is_default FROM product_variants ORDER BY id").fetchall()
        assert skus == [(10, 0, 0), (11, 1, 1), (12, 1, 0)]


def test_alembic_f8b2c4d6e901_upgrade_and_downgrade_preserves_legacy_nulls(tmp_path):
    """Verify migration f8b2c4d6e901 adds nullable received_at and updated_at, preserves historical NULLs, and supports downgrade."""
    db_file = tmp_path / "f8_test.db"
    _run_alembic(db_file, "e7a91b3c4d5f", cmd="upgrade")

    addr_snap = json.dumps({"recipient_name": "B", "phone": "090", "province": "HN", "district": "Q1", "ward": "P1", "street_address": "1"})
    with sqlite3.connect(db_file) as conn:
        conn.execute("PRAGMA foreign_keys=ON;")
        conn.execute(
            "INSERT INTO users (id, email, password_hash, full_name, role, is_active, created_at, updated_at) "
            "VALUES (1, 'a@t.vn', 'h', 'Admin', 'admin', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00'), "
            "(2, 'c@t.vn', 'h', 'Cust', 'customer', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00'), "
            "(3, 's@t.vn', 'h', 'Sell', 'seller', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO categories (id, slug, name, icon_name, default_product_type, sort_order, is_active) "
            "VALUES (1, 'sach', 'Sách', 'Book', 'book', 1, 1)"
        )
        conn.execute(
            "INSERT INTO shops (id, owner_id, slug, name, city, status, created_at, updated_at) "
            "VALUES (1, 3, 'shop-1', 'Shop 1', 'Hà Nội', 'approved', '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO products (id, shop_id, category_id, product_type, slug, name, brand, short_description, description, specs_json, status, is_featured, is_archived, created_at, updated_at) "
            "VALUES (1, 1, 1, 'general', 'sp-1', 'SP 1', 'B', '', '', '{}', 'approved', 0, 0, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO product_variants (id, product_id, sku, name, attributes_json, price, stock_available, stock_reserved, is_active, is_default, created_at, updated_at) "
            "VALUES (1, 1, 'SKU-1', 'Mặc định', '{}', 200000, 5, 0, 1, 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00')"
        )
        conn.execute(
            "INSERT INTO orders (id, order_code, customer_id, shop_id, checkout_group_id, order_status, payment_method, payment_status, shipment_status, settlement_status, subtotal, voucher_discount, base_shipping_fee, vip_shipping_discount, shipping_fee, platform_fee, total_amount, seller_payout_amount, customer_tier_snapshot, source_type, shipping_address_snapshot_json, delivered_at, is_legacy, created_at, updated_at) "
            "VALUES (1, 'BM-F8-001', 2, 1, 'GRP-F8', 'delivered', 'online', 'paid', 'delivered', 'pending', 200000, 0, 20000, 0, 20000, 10000, 220000, 190000, 'new', 'cart', ?, '2026-12-10 00:00:00', 0, '2026-12-09 00:00:00', '2026-12-10 00:00:00')",
            (addr_snap,),
        )
        conn.execute(
            "INSERT INTO order_items (id, order_id, product_id, variant_id, product_name_snapshot, variant_name_snapshot, sku_snapshot, unit_price_snapshot, quantity, line_total, allocated_voucher_discount, net_line_total) "
            "VALUES (1, 1, 1, 1, 'SP 1', 'Mặc định', 'SKU-1', 200000, 1, 200000, 0, 200000)"
        )
        conn.execute(
            "INSERT INTO return_requests (id, order_id, customer_id, reason, evidence_images_json, status, refund_amount, is_legacy, created_at, updated_at) "
            "VALUES (1, 1, 2, 'Hàng cũ trước migration', '[]', 'rejected', 0, 1, '2026-12-10 01:00:00', '2026-12-10 02:00:00')"
        )
        conn.execute(
            "INSERT INTO reviews (id, order_id, order_item_id, product_id, customer_id, rating, comment, created_at) "
            "VALUES (1, 1, 1, 1, 2, 4, 'Đánh giá cũ trước migration', '2026-12-10 03:00:00')"
        )
        conn.commit()

    # Upgrade to f8b2c4d6e901 (head)
    _run_alembic(db_file, "f8b2c4d6e901", cmd="upgrade")
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        rr_cols = {r[1] for r in conn.execute("PRAGMA table_info(return_requests)").fetchall()}
        rv_cols = {r[1] for r in conn.execute("PRAGMA table_info(reviews)").fetchall()}
        assert "received_at" in rr_cols
        assert "updated_at" in rv_cols

        # Historical rows preserve NULL timestamps without data loss
        assert conn.execute("SELECT reason, received_at FROM return_requests WHERE id = 1").fetchone() == ("Hàng cũ trước migration", None)
        assert conn.execute("SELECT rating, comment, updated_at FROM reviews WHERE id = 1").fetchone() == (4, "Đánh giá cũ trước migration", None)

    # Downgrade back to e7a91b3c4d5f and re-upgrade to head
    _run_alembic(db_file, "e7a91b3c4d5f", cmd="downgrade")
    with sqlite3.connect(db_file) as conn:
        rr_cols_down = {r[1] for r in conn.execute("PRAGMA table_info(return_requests)").fetchall()}
        rv_cols_down = {r[1] for r in conn.execute("PRAGMA table_info(reviews)").fetchall()}
        assert "received_at" not in rr_cols_down
        assert "updated_at" not in rv_cols_down
        assert conn.execute("SELECT rating, comment FROM reviews WHERE id = 1").fetchone() == (4, "Đánh giá cũ trước migration")

    _run_alembic(db_file, "head", cmd="upgrade")
    with sqlite3.connect(db_file) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert conn.execute("SELECT received_at FROM return_requests WHERE id = 1").fetchone() == (None,)
        assert conn.execute("SELECT updated_at FROM reviews WHERE id = 1").fetchone() == (None,)
