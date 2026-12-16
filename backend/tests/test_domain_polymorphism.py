"""Verify all 19+ mandatory domain classes, exact inheritance, mappers, and polymorphic service execution."""
import sys
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.business.domain import (  # noqa: E402
    Address,
    Book,
    Cart,
    CartItem,
    Clothes,
    Customer,
    CustomerNew,
    CustomerRegular,
    CustomerVIP,
    Electronics,
    FeaturePhone,
    FullName,
    Headphone,
    Laptop,
    Mobile,
    Order,
    OrderItem,
    PayCash,
    PayCredit,
    Payment,
    Product,
    Shipping,
    Shoes,
    Smartphone,
    build_product_domain,
)
from app.business.mappers import (  # noqa: E402
    CartOrderMapper,
    CustomerMapper,
    PaymentMapper,
    ProductMapper,
    ShippingMapper,
)
from app.business.services.auth_service import build_customer_domain  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.core.time_utils import utc_now  # noqa: E402
from app.data.database import Base, get_db  # noqa: E402
from app.data.entities.catalog import Category, Product as ProductRecord, ProductImage, ProductVariant, Shop  # noqa: E402
from app.data.entities.user import Address as AddressRecord, User as UserRecord  # noqa: E402
from app.data.repositories.commerce_repo import CommerceRepository  # noqa: E402
from app.main import create_app  # noqa: E402


def test_19_mandatory_classes_and_exact_inheritance():
    # Mandatory 19 classes (plus companion subclasses) all exist & follow exact UML hierarchy
    assert PayCash.__bases__ == (Payment,)
    assert PayCredit.__bases__ == (Payment,)
    assert CustomerNew.__bases__ == (Customer,)
    assert CustomerRegular.__bases__ == (Customer,)
    assert CustomerVIP.__bases__ == (Customer,)
    assert Book.__bases__ == (Product,)
    assert Electronics.__bases__ == (Product,)
    assert Clothes.__bases__ == (Product,)
    assert Shoes.__bases__ == (Product,)
    assert Laptop.__bases__ == (Electronics,)
    assert Mobile.__bases__ == (Electronics,)
    assert Headphone.__bases__ == (Electronics,)
    assert Smartphone.__bases__ == (Mobile,)
    assert FeaturePhone.__bases__ == (Mobile,)

    # FullName preserves Vietnamese diacritics and normalizes whitespace
    fn = FullName("   Nguyễn   Thị   Ánh   Tuyết   ")
    assert str(fn) == "Nguyễn Thị Ánh Tuyết"

    # Typed product polymorphic dispatch
    samples = [
        ("book", Book, {"isbn": "9786041234567", "author": "Nguyễn Nhật Ánh"}),
        ("electronics", Electronics, {"warranty_months": "12 tháng"}),
        ("laptop", Laptop, {"ram": "16GB", "storage": "512GB"}),
        ("mobile", Mobile, {"screen_size": "6.5 inch", "battery": "5000mAh"}),
        ("smartphone", Smartphone, {"os": "Android 15", "screen_size": "6.7 inch"}),
        ("feature_phone", FeaturePhone, {"standby_days": "14 ngày"}),
        ("headphone", Headphone, {"connection_type": "Bluetooth 5.3"}),
        ("clothes", Clothes, {"material": "Cotton 100%", "size": "L"}),
        ("shoes", Shoes, {"size": "42", "sole_material": "Cao su non"}),
        ("general", Product, {"Xuất xứ": "Việt Nam"}),
    ]
    for ptype, expected_cls, specs in samples:
        dom = build_product_domain(
            product_type=ptype,
            name=f"SP {ptype}",
            specs=specs,
            variants=[{"sku": f"SKU-{ptype}", "name": "Mặc định", "price": 100000, "is_active": True, "is_default": True}],
        )
        assert type(dom) is expected_cls
        normalized = dom.validate_and_normalize_specs()
        assert normalized
        assert dom.display_specs() == normalized

    # Pure-Python entities instantiate directly
    addr = Address(
        id=1,
        user_id=10,
        recipient_name=fn,
        phone="0901234567",
        province="TP. Hồ Chí Minh",
        district="Quận 1",
        ward="Bến Nghé",
        street_address="12 Lê Lợi",
        is_default=True,
    )
    assert addr.same_province_as("HCM") is True
    assert addr.same_province_as("Hà Nội") is False

    vip = CustomerVIP(id=10, email="vip@test.vn", full_name=fn, addresses=[addr], valid_order_count=2, net_valid_spend_365d=12_000_000)
    new_c = CustomerNew(id=11, email="new@test.vn", full_name=fn, addresses=[addr], valid_order_count=0, net_valid_spend_365d=0)
    assert vip.quote_shipping(addr, "TP. Hồ Chí Minh") == (20_000, 20_000, 0)
    assert vip.quote_shipping(addr, "Hà Nội") == (35_000, 20_000, 15_000)
    assert new_c.quote_shipping(addr, "TP. Hồ Chí Minh") == (20_000, 0, 20_000)
    assert isinstance(Cart(user_id=10, items=[]), Cart)
    assert isinstance(CartItem(1, 10, 1, 1, 1, "SKU", "P", "V", 1, True, 100000, 100000), CartItem)
    assert isinstance(Order(1, "BM-1", "G1", 10, 1, "placed", "cod", "unpaid", "ready_to_ship", "not_eligible", 100000), Order)
    assert isinstance(OrderItem(1, 1, 1, 1, "P", "V", "SKU", None, 100000, 1, 100000), OrderItem)
    assert isinstance(Shipping(id=1, order_id=1, status="ready_to_ship"), Shipping)


def test_real_mapper_polymorphism_and_tier_transitions(tmp_path, monkeypatch):
    from app.business.ai.index_manager import hybrid_index
    from app.core.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path / "uploads"))
    monkeypatch.setattr(hybrid_index, "index_dir", tmp_path / "ai_index")
    monkeypatch.setattr(hybrid_index, "docs_path", tmp_path / "ai_index/docs.json")
    monkeypatch.setattr(hybrid_index, "emb_path", tmp_path / "ai_index/embeddings.npy")
    monkeypatch.setattr(hybrid_index, "_loaded", False)

    db_file = tmp_path / "poly.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(engine, "connect")
    def _pragma(conn, _):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON;")
        cur.close()

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with Session() as db:
        admin = UserRecord(email="admin@p.vn", password_hash=hash_password("Admin@123"), full_name="Admin", role="admin")
        buyer = UserRecord(email="buyer@p.vn", password_hash=hash_password("Pass@1234"), full_name="Lê   Minh   Khôi", role="customer")
        seller = UserRecord(email="seller@p.vn", password_hash=hash_password("Pass@1234"), full_name="Shop Owner", role="seller")
        db.add_all([admin, buyer, seller])
        db.flush()
        addr = AddressRecord(user_id=buyer.id, recipient_name="Lê Minh Khôi", phone="0909111222", province="TP. Hồ Chí Minh", district="Quận 1", ward="BN", street_address="1 Lê Lợi", is_default=True)
        db.add(addr)
        cat_book = Category(slug="sach", name="Sách", icon_name="BookOpen", default_product_type="book", sort_order=1, is_active=True)
        cat_lap = Category(slug="laptop", name="Laptop", icon_name="Laptop", default_product_type="laptop", sort_order=2, is_active=True)
        db.add_all([cat_book, cat_lap])
        db.flush()
        shop = Shop(owner_id=seller.id, slug="tech-book", name="Tech & Book", city="TP. Hồ Chí Minh", status="approved")
        db.add(shop)
        db.flush()

        p_book = ProductRecord(
            shop_id=shop.id,
            category_id=cat_book.id,
            product_type="book",
            slug="sach-clean-code",
            name="Clean Code Bản Việt",
            brand="NXB Trẻ",
            specs_json='{"ISBN": "9786041234567", "Tác giả": "Robert C. Martin"}',
            status="approved",
        )
        p_lap = ProductRecord(
            shop_id=shop.id,
            category_id=cat_lap.id,
            product_type="laptop",
            slug="laptop-bangbook-14",
            name="BăngBook Pro 14",
            brand="BăngTech",
            specs_json='{"RAM": "16GB", "Dung lượng": "512GB"}',
            status="approved",
        )
        db.add_all([p_book, p_lap])
        db.flush()
        db.add_all([
            ProductImage(product_id=p_book.id, url="/static/a.jpg", alt_text="a", sort_order=0, is_primary=True),
            ProductImage(product_id=p_lap.id, url="/static/b.jpg", alt_text="b", sort_order=0, is_primary=True),
        ])
        v_book = ProductVariant(product_id=p_book.id, sku="BK-01", name="Bìa mềm", price=250_000, stock_available=20, is_active=True, is_default=True)
        v_lap = ProductVariant(product_id=p_lap.id, sku="LP-14", name="16GB/512GB", price=11_000_000, stock_available=10, is_active=True, is_default=True)
        db.add_all([v_book, v_lap])
        db.commit()
        ids = {"buyer_id": buyer.id, "addr_id": addr.id, "v_book": v_book.id, "v_lap": v_lap.id, "p_book": p_book.id, "p_lap": p_lap.id}

    # Verify ProductMapper returns exact subclasses
    with Session() as db:
        repo_b = db.get(ProductRecord, ids["p_book"])
        repo_l = db.get(ProductRecord, ids["p_lap"])
        assert isinstance(ProductMapper.to_domain(repo_b), Book)
        assert isinstance(ProductMapper.to_domain(repo_l), Laptop)

    app = create_app()

    def override_get_db():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    c_buy, c_sel, c_adm = TestClient(app), TestClient(app), TestClient(app)

    def login(cl, email, pw):
        res = cl.post("/api/v1/auth/login", json={"email": email, "password": pw})
        assert res.status_code == 200
        cl.headers.update({"X-CSRF-Token": res.json()["csrf_token"]})
        return res.json()["user"]

    u0 = login(c_buy, "buyer@p.vn", "Pass@1234")
    assert u0["customer_tier"] == "new"
    assert u0["id"] == ids["buyer_id"]
    login(c_sel, "seller@p.vn", "Pass@1234")
    login(c_adm, "admin@p.vn", "Admin@123")

    # Quote while CustomerNew: 20,000 shipping fee
    q0 = c_buy.post("/api/v1/checkout/quote", json={"buy": f"{ids['v_book']}:1", "address_id": ids["addr_id"]}).json()
    assert q0["customer_tier"] == "new"
    assert q0["shops"][0]["shipping_fee"] == 20_000

    # Place COD book order & deliver + collect -> tier transitions to CustomerRegular!
    o1 = c_buy.post("/api/v1/checkout", json={
        "buy": f"{ids['v_book']}:1",
        "address_id": ids["addr_id"],
        "payment_method": "cod",
        "idempotency_key": "poly-cod-1",
    }).json()[0]
    for act in ("confirm", "pack", "handover"):
        assert c_sel.post(f"/api/v1/seller/orders/{o1['id']}/{act}").status_code == 200
    assert c_adm.post(f"/api/v1/admin/orders/{o1['id']}/simulate-shipment", json={"outcome": "delivered"}).status_code == 200
    assert c_adm.post(f"/api/v1/admin/orders/{o1['id']}/collect-cod").status_code == 200

    with Session() as db:
        u_db = db.get(UserRecord, ids["buyer_id"])
        dom_c = build_customer_domain(db, u_db)
        assert type(dom_c) is CustomerRegular
        assert dom_c.id == ids["buyer_id"]
        o_db = CommerceRepository(db).get_order_by_id(o1["id"])
        assert type(PaymentMapper.to_domain(o_db)) is PayCash
        assert type(ShippingMapper.to_domain(o_db)) is Shipping

    # Buy Laptop (11,000,000 VND online paid) & deliver -> CustomerVIP!
    o2 = c_buy.post("/api/v1/checkout", json={
        "buy": f"{ids['v_lap']}:1",
        "address_id": ids["addr_id"],
        "payment_method": "online",
        "online_outcome": "paid",
        "idempotency_key": "poly-vip-2",
    }).json()[0]
    for act in ("confirm", "pack", "handover"):
        assert c_sel.post(f"/api/v1/seller/orders/{o2['id']}/{act}").status_code == 200
    assert c_adm.post(f"/api/v1/admin/orders/{o2['id']}/simulate-shipment", json={"outcome": "delivered"}).status_code == 200

    with Session() as db:
        u_db = db.get(UserRecord, ids["buyer_id"])
        dom_vip = build_customer_domain(db, u_db)
        assert type(dom_vip) is CustomerVIP
        assert dom_vip.id == ids["buyer_id"]
        o2_db = CommerceRepository(db).get_order_by_id(o2["id"])
        assert type(PaymentMapper.to_domain(o2_db)) is PayCredit

    # Quote as CustomerVIP -> same-province shipping 20,000 discounted by 20,000 -> 0!
    q_vip = c_buy.post("/api/v1/checkout/quote", json={"buy": f"{ids['v_book']}:1", "address_id": ids["addr_id"]}).json()
    assert q_vip["customer_tier"] == "vip"
    assert q_vip["shops"][0]["vip_shipping_discount"] == 20_000
    assert q_vip["shops"][0]["shipping_fee"] == 0

    # Full return of Laptop drops net 365d spend back below 10M -> CustomerRegular again, keeping ID/addresses/orders!
    ret = c_buy.post(f"/api/v1/orders/{o2['id']}/return", json={"reason": "Đổi cấu hình khác", "items": []}).json()
    assert c_sel.post(f"/api/v1/returns/{ret['id']}/progress", json={"action": "authorize", "note": "Kho HCM"}).status_code == 200
    assert c_buy.post(f"/api/v1/returns/{ret['id']}/progress", json={"action": "ship", "note": "TRACK-VIP"}).status_code == 200
    assert c_sel.post(f"/api/v1/returns/{ret['id']}/progress", json={"action": "receive", "note": ""}).status_code == 200
    assert c_adm.post(f"/api/v1/admin/returns/{ret['id']}/resolve", json={
        "action": "approve_refund",
        "item_condition": "good",
        "inspection_note": "Đạt chuẩn",
    }).status_code == 200

    u_after = c_buy.get("/api/v1/auth/me").json()["user"]
    assert u_after["id"] == ids["buyer_id"]
    assert u_after["customer_tier"] == "regular"
    assert len(c_buy.get("/api/v1/addresses").json()) == 1
    assert len(c_buy.get("/api/v1/orders").json()) == 2
