"""Run a persistent offline local demo or defense case without modifying dev/prod stores."""
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
DATA = BACKEND_DIR / "data" / "demo"
DEMO_DATA_VERSION = "2026-12-v3"
ORIGIN = "http://127.0.0.1:5190"
API_PORT = 8019
LLAMA_PORT = 8081

LLAMA_SERVER = ROOT / "runtime" / "llama.cpp" / "llama-server.exe"
LLAMA_MODEL = ROOT / "ai_models" / "qwen3-vl-4b" / "Qwen3VL-4B-Instruct-Q4_K_M.gguf"
LLAMA_MMPROJ = ROOT / "ai_models" / "qwen3-vl-4b" / "mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf"

DEFENSE_CASES: dict[str, dict[str, str]] = {
    "UC12-VIP": {
        "title": "Checkout VIP Shipping Discount + 1-Slot Voucher",
        "account": "vip@bangmarket.vn",
        "password": "Customer@123",
        "record_code": "Voucher LASTSLOT (shop bang-tech-official) / User vip@bangmarket.vn",
        "url": f"{ORIGIN}/san-pham/tai-nghe-bluetooth-chong-on-anc-icepod",
        "expected_db": "CheckoutGroup(customer_tier_snapshot='vip'), Order(vip_shipping_discount=20000), Voucher(used_count=10/10), VoucherUsage(status='reserved')",
        "trace": "POST /api/v1/checkout/quote & /api/v1/checkout -> CheckoutService -> CustomerVIP.vip_shipping_discount() & VoucherPolicy.calculate_discount()",
    },
    "UC14-RETRY": {
        "title": "Retry Failed Online Payment within 15-Minute Window",
        "account": "khach1@bangmarket.vn",
        "password": "Customer@123",
        "record_code": "BM-UC14-RETRY",
        "url": f"{ORIGIN}/don-hang",
        "expected_db": "PaymentRecord(status='paid'), PaymentAttemptRecord(attempt_number=2, outcome='paid'), Order(order_status='placed', payment_status='paid'), ProductVariant stock re-reserved",
        "trace": "POST /api/v1/orders/{id}/payments/retry -> CheckoutService.retry_payment() -> PayCredit.can_retry() & apply_attempt()",
    },
    "UC14-UNKNOWN": {
        "title": "Admin Reconcile Unknown Online Payment",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC14-UNKNOWN",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "PaymentRecord(status='paid'|'failed'), PaymentAttemptRecord(+1), Order(order_status='placed'|'cancelled')",
        "trace": "POST /api/v1/admin/orders/{id}/reconcile-payment -> PaymentService.reconcile_payment() -> PayCredit.reconcile()",
    },
    "UC14-LATE": {
        "title": "Admin Late Payment Reconciliation on Cancelled Order",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC14-LATE",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "Order stays cancelled (no restock twice), PaymentRecord(status='refunded'), Refund(trigger_type='late_payment', status='succeeded')",
        "trace": "POST /api/v1/admin/orders/{id}/reconcile-payment -> PaymentService.reconcile_payment() -> PayCredit.reconcile() -> RefundModel",
    },
    "UC16-RETURN": {
        "title": "Partial & Sequential Return Within 7-Day Window",
        "account": "khach1@bangmarket.vn",
        "password": "Customer@123",
        "record_code": "BM-UC16-RETURN",
        "url": f"{ORIGIN}/don-hang",
        "expected_db": "ReturnRequest(status='requested'), ReturnItem(quantity=1..n), Order(order_status='return_requested', settlement_status='blocked')",
        "trace": "POST /api/v1/orders/{id}/return -> ReturnService.create_return_request() -> Order.assert_return_window_open() & OrderItem.unit_refund_amount_range()",
    },
    "UC17-SUPPORT": {
        "title": "Two-Way Support Ticket Thread",
        "account": "khach1@bangmarket.vn",
        "password": "Customer@123",
        "record_code": "Ticket #1 (BM-UC16-RETURN)",
        "url": f"{ORIGIN}/ho-tro",
        "expected_db": "SupportMessage(+1), SupportTicket(status='open' or 'waiting_customer')",
        "trace": "POST /api/v1/support/tickets/{id}/messages -> SupportService.add_message()",
    },
    "UC24-FAILRET": {
        "title": "Seller Inspect & Restock Failed-Delivery Return",
        "account": "seller1@bangmarket.vn",
        "password": "Seller@123456",
        "record_code": "BM-UC24-FAILRET",
        "url": f"{ORIGIN}/kenh-nguoi-ban",
        "expected_db": "ShipmentRecord(status='returned_to_seller'), InventoryAdjustment(reference_type='failed_delivery_restock'), Refund(trigger_type='failed_delivery_return')",
        "trace": "POST /api/v1/seller/orders/{id}/receive-failed-return -> OrderService.seller_receive_failed_return() -> Shipping.confirm_return_received()",
    },
    "UC26-MOD": {
        "title": "Admin Shop & Product Moderation (Pending Queue)",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "Shop goc-nho-handmade + Pending Products",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "Shop(status='approved'|'rejected'), Product(status='approved'|'rejected'), AuditLog",
        "trace": "POST /api/v1/admin/shops/{id}/moderate & /products/{id}/moderate -> AdminPortalService",
    },
    "UC28-TRANSIT": {
        "title": "Admin Simulate Shipment Delivery / Failed Delivery",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC28-TRANSIT",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "ShipmentRecord(status='delivered'|'delivery_failed'), ShipmentEvent(+1), Order(order_status='delivered'|'delivery_failed')",
        "trace": "POST /api/v1/admin/orders/{id}/simulate-shipment -> AdminService.simulate_shipment() -> Shipping.mark_delivered() / mark_delivery_failed()",
    },
    "UC29-COD": {
        "title": "Admin Confirm COD Cash Collection",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC29-COD",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "Order(payment_status='paid', cod_collected_at!=NULL), PaymentRecord(status='paid'), PaymentEvent(event_type='cod_collected')",
        "trace": "POST /api/v1/admin/orders/{id}/collect-cod -> PaymentService.collect_cod() -> PayCash.collect_after_delivery()",
    },
    "UC30-INSPECT": {
        "title": "Admin Return Inspection (Good/Damaged/Mixed) + Restock + Refund",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC30-INSPECT",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "ReturnRequest(status='refunded'), ReturnItem(good_quantity/damaged_quantity), InventoryAdjustment(return_restock), Refund(status='succeeded')",
        "trace": "POST /api/v1/admin/returns/{id}/resolve -> ReturnService.resolve_return()",
    },
    "UC30-REFERR": {
        "title": "Admin Retry Failed Refund",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC30-REFERR",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "Refund(status='succeeded', attempt_count=2), ReturnRequest(status='refunded', refunded_at!=NULL), Order(order_status='returned', payment_status='refunded')",
        "trace": "POST /api/v1/admin/refunds/{id}/retry -> PaymentService.retry_refund() -> RefundModel.retry()",
    },
    "UC31-PAYOUT": {
        "title": "Admin Settlement Payout (>7d Window Elapsed)",
        "account": "admin@bangmarket.vn",
        "password": "Admin@123456",
        "record_code": "BM-UC31-PAYOUT",
        "url": f"{ORIGIN}/quan-tri",
        "expected_db": "Settlement(status='settled'), Order(settlement_status='settled'), AuditLog(action='payout_settled')",
        "trace": "POST /api/v1/admin/orders/{id}/payout -> SettlementService.create_payout() -> SettlementService.eligibility()",
    },
    "UC-AI": {
        "title": "Offline AI Search (Text, Voice WAV, Image JPG)",
        "account": "khach1@bangmarket.vn",
        "password": "Customer@123",
        "record_code": "backend/data/demo_samples/{sample_voice_ao_khoac.wav,sample_product_coat.jpg,sample_product_headphone.jpg}",
        "url": f"{ORIGIN}/tim-kiem",
        "expected_db": "Read-only hybrid search (BM25 + Qwen3-VL / rule fallback + Whisper offline)",
        "trace": "POST /api/v1/search/interpret, /api/v1/search/transcribe, POST /api/v1/search -> SearchService -> HybridSearchIndex",
    },
}


def _configure_env(folder: Path, *, disable_warmup: bool = False) -> None:
    dbfile = folder / "demo.db"
    os.environ.update(
        APP_ENV="test",
        DATABASE_URL=f"sqlite:///{dbfile.as_posix()}",
        AI_INDEX_DIR=str(folder / "index"),
        UPLOAD_DIR=str(folder / "uploads"),
        FRONTEND_ORIGIN=ORIGIN,
        HF_HUB_OFFLINE="1",
        LOCAL_AI_ENABLED="true",
        GEMINI_API_KEY="",
        INTERPRET_PROVIDER="auto",
        STT_PROVIDER="auto",
        AI_WARMUP_ON_STARTUP="false" if disable_warmup else "true",
        SESSION_COOKIE_NAME="bm_demo_session",
        CSRF_COOKIE_NAME="bm_demo_csrf",
    )


def _is_snapshot_v2(dbfile: Path) -> bool:
    if not dbfile.is_file():
        return False
    import sqlite3

    try:
        with sqlite3.connect(dbfile) as conn:
            row = conn.execute(
                "SELECT detail_json FROM audit_logs WHERE action='demo_ready' ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if not row or not row[0]:
                return False
            data = json.loads(row[0])
            return data.get("version") == DEMO_DATA_VERSION
    except Exception:
        return False


def _prepare_snapshot(folder: Path) -> Path:
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import text

    folder.mkdir(parents=True, exist_ok=True)
    dbfile = folder / "demo.db"
    _configure_env(folder, disable_warmup=True)

    from app.data.database import SessionLocal, engine
    from app.business.ai.index_manager import hybrid_index
    from scripts.demo_data import populate
    from scripts.seed import seed

    t0 = time.perf_counter()
    command.upgrade(Config("alembic.ini"), "head")
    seed()
    with SessionLocal() as db:
        populate(db)
        hybrid_index.rebuild(db, compute_embeddings=False)
        if not db.scalar(text("select count(*) from audit_logs where action='demo_ready'")):
            raise RuntimeError("Incomplete demo setup")
        if db.execute(text("pragma foreign_key_check")).first():
            raise RuntimeError("Invalid foreign keys")
    engine.dispose()
    elapsed = round(time.perf_counter() - t0, 2)
    print(f"Prepared demo snapshot at {folder} in {elapsed}s", flush=True)
    return dbfile


def _ensure_base_snapshot(*, force_fresh: bool = False) -> Path:
    DATA.mkdir(exist_ok=True, parents=True)
    pointer = DATA / "current"
    need_create = force_fresh or not pointer.exists()
    if not need_create:
        try:
            key = uuid.UUID(pointer.read_text(encoding="utf-8").strip()).hex
            folder = DATA / key
            if not _is_snapshot_v2(folder / "demo.db"):
                print("Existing demo snapshot is outdated or incomplete; creating fresh v2 snapshot (previous kept intact)...")
                need_create = True
        except Exception:
            need_create = True

    if need_create:
        key = uuid.uuid4().hex
        folder = DATA / key
        _prepare_snapshot(folder)
        tmp = DATA / f"{key}.tmp"
        tmp.write_text(key, encoding="utf-8")
        tmp.replace(pointer)
    else:
        key = uuid.UUID(pointer.read_text(encoding="utf-8").strip()).hex
        folder = DATA / key
        _upgrade_snapshot_if_needed(folder)
    return folder


def _upgrade_snapshot_if_needed(folder: Path) -> None:
    """Apply any pending Alembic migrations in-place while preserving existing demo data."""
    dbfile = folder / "demo.db"
    if not dbfile.is_file():
        return
    import sqlite3
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    head_rev = ScriptDirectory.from_config(cfg).get_current_head()
    with sqlite3.connect(dbfile) as conn:
        row = conn.execute("SELECT version_num FROM alembic_version LIMIT 1").fetchone()
        cur_rev = row[0] if row else None
    if cur_rev != head_rev:
        prev_db = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = f"sqlite:///{dbfile.as_posix()}"
        try:
            command.upgrade(cfg, "head")
        finally:
            if prev_db is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = prev_db


def _refresh_case_timestamps(folder: Path) -> None:
    """Keep time-sensitive defense case records fresh inside an isolated case copy."""
    import sqlite3
    from app.core.time_utils import utc_now

    now = utc_now()
    dbfile = folder / "demo.db"
    with sqlite3.connect(dbfile) as conn:
        conn.execute(
            "UPDATE orders SET created_at=?, updated_at=?, inventory_released_at=?, payment_expires_at=? WHERE order_code='BM-UC14-RETRY'",
            (
                (now - timedelta(minutes=2)).isoformat(),
                (now - timedelta(minutes=2)).isoformat(),
                (now - timedelta(minutes=2)).isoformat(),
                (now + timedelta(minutes=13)).isoformat(),
            ),
        )
        conn.execute(
            "UPDATE orders SET delivered_at=?, updated_at=? WHERE order_code='BM-UC16-RETURN'",
            ((now - timedelta(days=1, hours=12)).isoformat(), (now - timedelta(days=1, hours=12)).isoformat()),
        )
        conn.execute(
            "UPDATE orders SET delivered_at=?, updated_at=? WHERE order_code='BM-UC31-PAYOUT'",
            ((now - timedelta(days=9)).isoformat(), (now - timedelta(days=9)).isoformat()),
        )
        conn.execute(
            "UPDATE vouchers SET ends_at=? WHERE code IN ('LASTSLOT', 'USERLIMIT1', 'BANGTECH10', 'BACCUC30K', 'TOAMXANH15', 'SUONGMAI25K')",
            ((now + timedelta(days=30)).isoformat(),),
        )
        conn.commit()


def _prepare_case_snapshot(case_id: str, *, force_fresh: bool = False) -> tuple[str, Path]:
    canonical = next((k for k in DEFENSE_CASES if k.lower() == case_id.strip().lower()), None)
    if not canonical:
        available = ", ".join(DEFENSE_CASES.keys())
        raise SystemExit(f"Unknown case '{case_id}'. Available cases: {available}")
    base_folder = _ensure_base_snapshot(force_fresh=False)
    case_folder = DATA / "cases" / canonical
    if force_fresh and case_folder.exists():
        shutil.rmtree(case_folder, ignore_errors=True)
    if not (case_folder / "demo.db").is_file() or not _is_snapshot_v2(case_folder / "demo.db"):
        case_folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(base_folder / "demo.db", case_folder / "demo.db")
        if (base_folder / "index").is_dir():
            shutil.copytree(base_folder / "index", case_folder / "index", dirs_exist_ok=True)
        (case_folder / "uploads").mkdir(exist_ok=True)
    _upgrade_snapshot_if_needed(case_folder)
    _refresh_case_timestamps(case_folder)
    return canonical, case_folder


def _print_case_card(case_id: str) -> None:
    info = DEFENSE_CASES[case_id]
    print("\n" + "=" * 72)
    print(f"DEFENSE CASE: {case_id} — {info['title']}")
    print("=" * 72)
    print(f"  Demo Account : {info['account']} / {info['password']}")
    print(f"  Target Record: {info['record_code']}")
    print(f"  Direct URL   : {info['url']}")
    print(f"  Expected DB  : {info['expected_db']}")
    print(f"  Code Trace   : {info['trace']}")
    print("=" * 72 + "\n", flush=True)


def _list_cases() -> None:
    print("Available Băng Market Defense Cases:")
    print("-" * 72)
    for cid, info in DEFENSE_CASES.items():
        print(f"  {cid:<14} | {info['title']}")
        print(f"                 Account: {info['account']} / {info['password']}")
        print(f"                 Record : {info['record_code']}")
        print(f"                 URL    : {info['url']}")
        print(f"                 Trace  : {info['trace']}")
        print("-" * 72)


def _run_checks(folder: Path) -> int:
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from alembic.runtime.migration import MigrationContext
    from fastapi.testclient import TestClient
    from sqlalchemy import create_engine, text

    _configure_env(folder, disable_warmup=True)
    dbfile = folder / "demo.db"
    failures: list[str] = []

    print("=== Băng Market Demo Verification ===", flush=True)

    # 1. Migration at head + PRAGMA foreign_key_check
    cfg = Config("alembic.ini")
    expected_head = ScriptDirectory.from_config(cfg).get_current_head()
    check_engine = create_engine(f"sqlite:///{dbfile.as_posix()}")
    try:
        with check_engine.connect() as conn:
            rev = MigrationContext.configure(conn).get_current_revision()
            if rev != expected_head:
                failures.append(f"Alembic revision mismatch: {rev} != {expected_head}")
            else:
                print(f"[PASS] Alembic revision at head: {rev}")

            fk_rows = conn.execute(text("PRAGMA foreign_key_check")).fetchall()
            if fk_rows:
                failures.append(f"Foreign key violations: {fk_rows[:5]}")
            else:
                print("[PASS] PRAGMA foreign_key_check: 0 violations")

            # 2. Required table counts
            thresholds = [
                ("shops", "SELECT COUNT(*) FROM shops", 15),
                ("customers", "SELECT COUNT(*) FROM users WHERE role='customer'", 100),
                ("products", "SELECT COUNT(*) FROM products", 200),
                ("product_variants", "SELECT COUNT(*) FROM product_variants", 500),
                ("orders", "SELECT COUNT(*) FROM orders", 1000),
                ("reviews", "SELECT COUNT(*) FROM reviews", 500),
                ("vouchers", "SELECT COUNT(*) FROM vouchers", 30),
                ("support_tickets", "SELECT COUNT(*) FROM support_tickets", 50),
                ("return_requests", "SELECT COUNT(*) FROM return_requests", 50),
            ]
            for label, sql, min_req in thresholds:
                cnt = int(conn.execute(text(sql)).scalar() or 0)
                if cnt < min_req:
                    failures.append(f"Count '{label}' too low: {cnt} < {min_req}")
                else:
                    print(f"[PASS] {label}: {cnt} (>= {min_req})")

            # 3. Verify all 10 product_types present
            expected_types = {
                "general", "book", "clothes", "shoes", "electronics",
                "laptop", "mobile", "smartphone", "feature_phone", "headphone",
            }
            found_types = {
                r[0] for r in conn.execute(text("SELECT DISTINCT product_type FROM products")).fetchall()
            }
            missing_types = expected_types - found_types
            if missing_types:
                failures.append(f"Missing product_types: {sorted(missing_types)}")
            else:
                print(f"[PASS] All 10 product_type classes present: {sorted(found_types)}")

            # 4. Verify defense case aliases
            required_orders = [
                "BM-20261125-PAY001", "BM-UC14-RETRY", "BM-UC14-UNKNOWN", "BM-UC14-LATE",
                "BM-UC16-RETURN", "BM-UC24-FAILRET", "BM-UC28-TRANSIT", "BM-UC29-COD",
                "BM-UC30-INSPECT", "BM-UC30-REFERR", "BM-UC31-PAYOUT",
            ]
            found_orders = {
                r[0] for r in conn.execute(
                    text("SELECT order_code FROM orders WHERE order_code IN (" + ",".join(f"'{c}'" for c in required_orders) + ")")
                ).fetchall()
            }
            missing_orders = set(required_orders) - found_orders
            if missing_orders:
                failures.append(f"Missing defense order aliases: {sorted(missing_orders)}")
            else:
                print(f"[PASS] All {len(required_orders)} defense order aliases present")

            lastslot = conn.execute(
                text("SELECT usage_limit_total - used_count FROM vouchers WHERE code='LASTSLOT'")
            ).fetchone()
            if not lastslot or lastslot[0] != 1:
                failures.append(f"Voucher LASTSLOT remaining slots expected 1, got {lastslot}")
            else:
                print("[PASS] Voucher LASTSLOT has 1 remaining slot")

            # 5. Verify every catalog image path exists on disk
            img_urls: set[str] = set()
            for q_sql in (
                "SELECT url FROM product_images WHERE url IS NOT NULL",
                "SELECT logo_url FROM shops WHERE logo_url IS NOT NULL",
                "SELECT banner_url FROM shops WHERE banner_url IS NOT NULL",
                "SELECT image_url FROM categories WHERE image_url IS NOT NULL",
                "SELECT image_url_snapshot FROM order_items WHERE image_url_snapshot IS NOT NULL",
            ):
                for (u,) in conn.execute(text(q_sql)).fetchall():
                    if u:
                        img_urls.add(u)
            missing_imgs = []
            catalog_root = BACKEND_DIR / "static" / "catalog"
            for u in sorted(img_urls):
                if u.startswith("/static/catalog/"):
                    rel = u[len("/static/catalog/"):]
                    if not (catalog_root / rel).is_file():
                        missing_imgs.append(u)
                else:
                    missing_imgs.append(u)
            if missing_imgs:
                failures.append(f"Missing/invalid image files ({len(missing_imgs)}): {missing_imgs[:5]}")
            else:
                print(f"[PASS] All {len(img_urls)} unique image URLs verified on disk")
    finally:
        check_engine.dispose()

    # 6. Check frontend/dist/index.html & demo_samples
    dist_index = FRONTEND_DIR / "dist" / "index.html"
    if not dist_index.is_file():
        failures.append(f"Missing frontend build: {dist_index}")
    else:
        print(f"[PASS] Built frontend present: {dist_index}")

    samples_dir = BACKEND_DIR / "data" / "demo_samples"
    for fname in ("sample_voice_ao_khoac.wav", "sample_product_coat.jpg", "sample_product_headphone.jpg"):
        p = samples_dir / fname
        if not p.is_file() or p.stat().st_size == 0:
            failures.append(f"Missing offline AI sample: {p}")
    if not any("Missing offline AI sample" in f for f in failures):
        print(f"[PASS] Offline AI samples present in {samples_dir}")

    # 7. HTTP smoke test via FastAPI TestClient
    from app.main import app
    from app.data.database import engine as app_engine

    try:
        with TestClient(app) as client:
            for endpoint in ("/api/v1/health", "/api/v1/ready", "/api/v1/search/capabilities", "/api/v1/products"):
                resp = client.get(endpoint)
                if resp.status_code != 200:
                    failures.append(f"GET {endpoint} returned {resp.status_code}: {resp.text[:200]}")
                else:
                    if endpoint == "/api/v1/search/capabilities":
                        cap = resp.json()
                        print(f"[PASS] GET {endpoint} -> 200 (docs={cap.get('index_document_count')}, stt={cap.get('stt_provider')}, msg={cap.get('message')})")
                    elif endpoint == "/api/v1/products":
                        pdata = resp.json()
                        print(f"[PASS] GET {endpoint} -> 200 (total={pdata.get('total')}, returned={len(pdata.get('items', []))})")
                    else:
                        print(f"[PASS] GET {endpoint} -> 200")
    finally:
        app_engine.dispose()

    # 8. Offline AI benchmark/status summary
    print("\n--- Offline AI Benchmark & Runtime Summary ---")
    print(f"  llama-server.exe : {'FOUND' if LLAMA_SERVER.is_file() else 'MISSING'} ({LLAMA_SERVER})")
    print(f"  Qwen3-VL GGUF    : {'FOUND' if LLAMA_MODEL.is_file() else 'MISSING'} ({LLAMA_MODEL.name})")
    print(f"  Qwen3-VL mmproj  : {'FOUND' if LLAMA_MMPROJ.is_file() else 'MISSING'} ({LLAMA_MMPROJ.name})")
    bench_file = BACKEND_DIR / "data" / "benchmark_qwen3vl.json"
    if bench_file.is_file():
        b = json.loads(bench_file.read_text(encoding="utf-8"))
        print(f"  Qwen3-VL Bench   : cold={b.get('cold_start_s')}s | text_p95={b.get('text_warm_p95_s')}s | img_p95={b.get('image_text_warm_p95_s')}s | vram={b.get('vram_used_mib')}/{b.get('vram_total_mib')} MiB | targets={b.get('meets_targets')}")
    eval_file = BACKEND_DIR / "data" / "ai_eval_report.json"
    if eval_file.is_file():
        ev = json.loads(eval_file.read_text(encoding="utf-8"))
        th = ev.get("text_heldout_40", {})
        im = ev.get("image_only_20", {})
        cb = ev.get("combined_image_text_20", {})
        print(f"  AI Eval Heldout40: BM25 R@5={th.get('bm25_baseline_recall_at_5')} | Hybrid R@5={th.get('ai_hybrid_recall_at_5')} | PriceAcc={th.get('price_range_accuracy')}")
        print(f"  AI Eval Vision   : Image R@5={im.get('recall_at_5')} | Combined R@5={cb.get('recall_at_5')}")

    if failures:
        print("\nVERIFICATION FAILED:")
        for err in failures:
            print(f"  [FAIL] {err}")
        return 1
    print("\nALL DEMO CHECKS PASSED.")
    return 0


def _port_is_open(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.35):
            return True
    except OSError:
        return False


def _ensure_frontend_built() -> None:
    dist_index = FRONTEND_DIR / "dist" / "index.html"
    if dist_index.is_file():
        return
    print("frontend/dist/index.html missing — running `npm run build`...", flush=True)
    npm_cmd = shutil.which("npm.cmd") or shutil.which("npm") or "npm"
    subprocess.run([npm_cmd, "run", "build"], cwd=FRONTEND_DIR, check=True)


def _maybe_start_llama(folder: Path) -> subprocess.Popen | None:
    if _port_is_open("127.0.0.1", LLAMA_PORT):
        print(f"Local llama-server already listening on :{LLAMA_PORT}.", flush=True)
        return None
    if not (LLAMA_SERVER.is_file() and LLAMA_MODEL.is_file() and LLAMA_MMPROJ.is_file()):
        print("Local llama.cpp / Qwen3-VL files not found — continuing with BM25 + Vietnamese rule fallback.", flush=True)
        return None
    cmd = [
        str(LLAMA_SERVER),
        "-m", str(LLAMA_MODEL),
        "--mmproj", str(LLAMA_MMPROJ),
        "--host", "127.0.0.1",
        "--port", str(LLAMA_PORT),
        "-c", "4096",
        "-ngl", "99",
        "--parallel", "1",
        "--flash-attn", "on",
    ]
    try:
        log_path = folder / "llama-server.log"
        with open(log_path, "w", encoding="utf-8") as log_f:
            proc = subprocess.Popen(cmd, cwd=LLAMA_SERVER.parent, stdout=log_f, stderr=subprocess.STDOUT)
        print(f"Started local Qwen3-VL llama-server on http://127.0.0.1:{LLAMA_PORT} (log: {log_path})", flush=True)
        return proc
    except Exception as exc:
        print(f"Warning: could not launch llama-server ({exc}); continuing cleanly in BM25 keyword fallback.", flush=True)
        return None


def _start_servers(folder: Path) -> None:
    _ensure_frontend_built()
    _configure_env(folder, disable_warmup=False)
    llama_proc = _maybe_start_llama(folder)

    import uvicorn
    from app.data.database import engine

    server = uvicorn.Server(uvicorn.Config("app.main:app", host="127.0.0.1", port=API_PORT, access_log=False))
    sock = server.config.bind_socket()
    frontend = subprocess.Popen(
        ["node", "node_modules/vite/bin/vite.js", "preview", "--host", "127.0.0.1", "--port", "5190", "--strictPort"],
        cwd=FRONTEND_DIR,
        env={**os.environ, "VITE_API_TARGET": f"http://127.0.0.1:{API_PORT}"},
    )

    def watch():
        frontend.wait()
        server.should_exit = True

    threading.Thread(target=watch, daemon=True).start()
    print(f"\nBăng Market Offline Demo Ready!")
    print(f"  Storefront : {ORIGIN}")
    print(f"  API Docs   : http://127.0.0.1:{API_PORT}/api/docs")
    print(f"  Demo DB    : {folder / 'demo.db'}")
    print("  Accounts   : admin@bangmarket.vn / Admin@123456 | seller1@bangmarket.vn / Seller@123456")
    print("               khach1@bangmarket.vn / Customer@123 | vip@bangmarket.vn / Customer@123 | newcust@bangmarket.vn / Customer@123")
    print("  AI Samples : backend/data/demo_samples/\n", flush=True)
    try:
        server.run(sockets=[sock])
    finally:
        if frontend.poll() is None:
            frontend.terminate()
            frontend.wait()
        if llama_proc is not None and llama_proc.poll() is None:
            llama_proc.terminate()
            try:
                llama_proc.wait(timeout=5)
            except Exception:
                llama_proc.kill()
        engine.dispose()


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Băng Market Offline Demo & Defense Runner")
    parser.add_argument("--fresh", action="store_true", help="Start a new demo copy while retaining the previous one")
    parser.add_argument("--prepare", action="store_true", help="Prepare the demo database/index and exit")
    parser.add_argument("--case", type=str, default=None, help="Open an isolated snapshot for defense case ID (e.g. UC14-RETRY)")
    parser.add_argument("--list-cases", action="store_true", help="List available defense case IDs and exit")
    parser.add_argument("--check", action="store_true", help="Run offline verification checks and exit")
    args = parser.parse_args()

    os.chdir(BACKEND_DIR)
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    if args.list_cases:
        _list_cases()
        return

    if args.case:
        canonical, folder = _prepare_case_snapshot(args.case, force_fresh=args.fresh)
        _print_case_card(canonical)
    else:
        folder = _ensure_base_snapshot(force_fresh=args.fresh)

    if args.check:
        raise SystemExit(_run_checks(folder))

    if args.prepare:
        print("Database:", folder / "demo.db", flush=True)
        return

    _start_servers(folder)


if __name__ == "__main__":
    main()
