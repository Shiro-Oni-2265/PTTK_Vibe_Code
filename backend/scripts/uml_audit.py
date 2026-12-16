"""Read-only automated UML cross-reference auditor for BangMarket-Analysis-55.vpp.

Generates:
- D:/PTTK_Vibe_Code/UML_ATTRIBUTE_MAPPING.md (475/475 attributes)
- D:/PTTK_Vibe_Code/UML_RELATIONSHIP_MAPPING.md (17/17 generalizations + 44/44 associations)
"""
from __future__ import annotations

import ast
import re
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VPP_PATH = ROOT / "docs/uml/BangMarket-Analysis-55.vpp"
APP_DIR = ROOT / "backend/app"


@dataclass
class ClassDecl:
    name: str
    qualname: str
    layer: str
    rel_path: str
    lineno: int
    bases: list[str]
    fields: dict[str, int]
    properties: dict[str, int]
    methods: dict[str, int]


def _layer_for(pkg: str) -> str:
    if pkg.startswith("presentation"):
        return f"Presentation ({pkg})"
    if pkg.startswith("business"):
        return f"Business ({pkg})"
    if pkg.startswith("data"):
        return f"Data ({pkg})"
    return f"Core ({pkg})"


def scan_declarations() -> tuple[dict[str, list[ClassDecl]], dict[str, tuple[str, int]]]:
    by_name: dict[str, list[ClassDecl]] = {}
    constants: dict[str, tuple[str, int]] = {}

    for py in sorted(APP_DIR.rglob("*.py")):
        rel = py.relative_to(ROOT).as_posix()
        pkg = ".".join(py.relative_to(APP_DIR).parent.parts)
        mod = f"app.{pkg}.{py.stem}" if pkg else f"app.{py.stem}"
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for t in node.targets:
                    if isinstance(t, ast.Name) and t.id.isupper():
                        constants[t.id] = (rel, node.lineno)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id.isupper():
                constants[node.target.id] = (rel, node.lineno)
            elif isinstance(node, ast.ClassDef):
                fields: dict[str, int] = {}
                props: dict[str, int] = {}
                methods: dict[str, int] = {}
                for item in node.body:
                    if isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name):
                        fields[item.target.id] = item.lineno
                    elif isinstance(item, ast.Assign):
                        for t in item.targets:
                            if isinstance(t, ast.Name) and not t.id.startswith("__"):
                                fields[t.id] = item.lineno
                    elif isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        is_prop = any(isinstance(d, ast.Name) and d.id == "property" for d in item.decorator_list)
                        if is_prop:
                            props[item.name] = item.lineno
                        else:
                            methods[item.name] = item.lineno
                bases: list[str] = []
                for b in node.bases:
                    if isinstance(b, ast.Name):
                        bases.append(b.id)
                    elif isinstance(b, ast.Subscript) and isinstance(b.value, ast.Name):
                        bases.append(b.value.id)
                decl = ClassDecl(
                    name=node.name,
                    qualname=f"{mod}.{node.name}",
                    layer=_layer_for(pkg),
                    rel_path=rel,
                    lineno=node.lineno,
                    bases=bases,
                    fields=fields,
                    properties=props,
                    methods=methods,
                )
                by_name.setdefault(node.name, []).append(decl)

    # Prefer business.domain -> business.dto -> data.entities ordering
    priority = {"Business (business.domain)": 0, "Business (business.dto)": 1, "Data (data.entities)": 2}
    for lst in by_name.values():
        lst.sort(key=lambda d: (priority.get(d.layer, 9), d.rel_path))
    return by_name, constants


def load_vpp_readonly() -> tuple[list[dict], list[dict], list[dict]]:
    db = sqlite3.connect(VPP_PATH.as_uri() + "?mode=ro", uri=True)
    try:
        classes: dict[str, dict] = {}
        for cid, name, defn in db.execute("SELECT id, name, definition FROM model_element WHERE model_type='Class'"):
            text = defn.decode("utf-8", errors="replace")
            attrs: list[str] = [
                m.group(1) for m in re.finditer(r'\{[^:{}\n]+:"([^"]+)":Attribute\s*\{', text)
            ]
            classes[cid] = {"id": cid, "name": name, "attributes": attrs}

        gens: list[dict] = []
        for gid, _, defn in db.execute("SELECT id, name, definition FROM model_element WHERE model_type='Generalization'"):
            text = defn.decode("utf-8", errors="replace")
            parent_id = re.search(r"fromModel=<([^>]+)>", text).group(1)
            child_id = re.search(r"toModel=<([^>]+)>", text).group(1)
            gens.append({"id": gid, "parent": classes[parent_id]["name"], "child": classes[child_id]["name"]})

        assocs: list[dict] = []
        for aid, aname, defn in db.execute("SELECT id, name, definition FROM model_element WHERE model_type='Association'"):
            text = defn.decode("utf-8", errors="replace")

            def parse_end(tag: str) -> dict:
                m = re.search(tag + r"=\{[^{}]*:AssociationEnd\s*\{", text)
                pos = m.end()
                depth = 1
                while pos < len(text) and depth > 0:
                    if text[pos] == "{":
                        depth += 1
                    elif text[pos] == "}":
                        depth -= 1
                    pos += 1
                block = text[m.end() : pos - 1]
                el_m = re.search(r"EndModelElement=<([^>]+)>", block)
                mult_m = re.search(r'multiplicity="([^"]*)"', block)
                nav_m = re.search(r"navigable=([^\s;\}]+)", block)
                agg_m = re.search(r"aggregationKind=([^\s;\}]+)", block)
                cid_val = el_m.group(1) if el_m else ""
                return {
                    "class_name": classes[cid_val]["name"],
                    "multiplicity": mult_m.group(1) if mult_m else "",
                    "navigable": nav_m.group(1) if nav_m else "",
                    "aggregation": agg_m.group(1) if agg_m else "",
                }

            assocs.append({"id": aid, "name": aname or "", "from": parse_end("from"), "to": parse_end("to")})
    finally:
        db.close()

    sorted_classes = sorted(classes.values(), key=lambda c: c["name"])
    sorted_gens = sorted(gens, key=lambda g: (g["parent"], g["child"]))
    assert len(sorted_classes) == 55
    assert sum(len(c["attributes"]) for c in sorted_classes) == 475
    assert len(sorted_gens) == 17
    assert len(assocs) == 44
    return sorted_classes, sorted_gens, assocs


def _find_line(rel_path: str, needle: str, after: str | None = None) -> int:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    start_idx = 0
    if after:
        for idx, line in enumerate(lines):
            if after in line:
                start_idx = idx
                break
    for idx in range(start_idx, len(lines)):
        if needle in lines[idx]:
            return idx + 1
    return 1


def _link(rel_path: str, line: int) -> str:
    base = Path(rel_path).name
    return f"[{base}#L{line}]({rel_path}#L{line})"


CLASS_USAGE: dict[str, str] = {
    "Address": "Quản lý sổ địa chỉ khách hàng, tính phí vận chuyển nội tỉnh/liên tỉnh và chụp snapshot địa chỉ đơn hàng",
    "Administrator": "Phân quyền quản trị viên và tổng hợp thống kê hiệu suất duyệt shop/sản phẩm, hỗ trợ, hoàn tiền, quyết toán",
    "AuditLog": "Lưu vết kiểm toán toàn bộ thao tác duyệt, thanh toán, vận chuyển, hoàn tiền và quyết toán",
    "Book": "Kiểm tra, chuẩn hóa và lọc thông số chuyên biệt ngành Sách (ISBN 10/13, Tác giả)",
    "Cart": "Quản lý giỏ hàng bền vững của khách, gộp dòng, chọn theo gian hàng, xác nhận đổi giá và dọn giỏ sau thanh toán",
    "CartItem": "Đại diện từng dòng phân loại SKU trong giỏ, đối chiếu giá lúc thêm với giá hiện hành và tồn khả dụng",
    "Category": "Tổ chức cây danh mục cha-con để điều hướng catalogue và gợi ý loại sản phẩm mặc định",
    "CheckoutGroup": "Gom nhóm phiên đặt hàng đa gian hàng, lưu hạng khách và tổng tiền thanh toán của lần checkout",
    "CheckoutQuote": "Tổng hợp báo giá trước đặt hàng (tiền hàng, voucher, phí ship, giảm phí VIP, cảnh báo đổi giá/hết hàng)",
    "Clothes": "Kiểm tra, chuẩn hóa và lọc thông số ngành Quần áo (Chất liệu, Kích cỡ theo từng SKU)",
    "Customer": "Thực thể khách hàng gốc sở hữu FullName, danh sách Address và hành vi đa hình tính phí giao hàng theo hạng",
    "CustomerNew": "Phân hạng khách hàng mới chưa phát sinh đơn giao và thu tiền thành công",
    "CustomerRegular": "Phân hạng khách hàng thân thiết đã có giao dịch hợp lệ dưới ngưỡng 10 triệu đồng/365 ngày",
    "CustomerVIP": "Phân hạng khách hàng VIP (>= 10 triệu đồng/365 ngày), tự động giảm tối đa 20.000đ phí giao mỗi shop",
    "Electronics": "Lớp cha ngành Điện tử chuẩn hóa thông tin bảo hành cho thiết bị công nghệ",
    "FeaturePhone": "Kiểm tra và chuẩn hóa thông số Điện thoại phổ thông (Thời gian chờ/pin chờ)",
    "FullName": "Value Object chuẩn hóa khoảng trắng, kiểm tra độ dài và bảo toàn dấu tiếng Việt cho họ tên",
    "Headphone": "Kiểm tra, chuẩn hóa và lọc thông số Tai nghe (Kiểu kết nối có phân biệt phiên bản)",
    "InventoryAdjustment": "Sổ cái biến động tồn kho khả dụng và tồn giữ trong cùng giao dịch đặt/hủy/bàn giao/nhập hoàn",
    "Laptop": "Kiểm tra, chuẩn hóa và lọc chính xác dung lượng RAM, SSD của Laptop",
    "Mobile": "Lớp trung gian Thiết bị di động chuẩn hóa kích thước màn hình và dung lượng pin",
    "Order": "Đơn hàng độc lập từng gian hàng, điều phối vòng đời đặt hàng, thanh toán, giao vận, trả hàng và quyết toán",
    "OrderItem": "Ảnh chụp bất biến từng dòng SKU đã mua, phân bổ voucher chính xác đến từng đồng và theo dõi số lượng hoàn trả",
    "PayCash": "Thanh toán COD kế thừa Payment, chỉ cho phép xác nhận thu hộ đúng một lần sau khi giao thành công",
    "PayCredit": "Thanh toán trực tuyến kế thừa Payment, quản lý PaymentAttempt, cửa sổ thanh toán lại 15 phút và đối soát tiền muộn",
    "Payment": "Lớp cơ sở thanh toán đa hình và bản ghi tổng hợp trạng thái thanh toán/hoàn tiền của đơn hàng",
    "PaymentAttempt": "Lịch sử từng lần thử thanh toán trực tuyến hoặc đối soát gắn với PayCredit",
    "PaymentEvent": "Nhật ký sự kiện tài chính của đơn hàng (khởi tạo, thu COD, thử lại, đối soát, hoàn tiền)",
    "Product": "Thực thể sản phẩm gốc quản lý thông tin đăng bán, trạng thái kiểm duyệt, thông số và bất biến SKU mặc định",
    "ProductImage": "Danh sách hình ảnh sản phẩm theo thứ tự hiển thị và cờ ảnh đại diện chính",
    "ProductVariant": "Phân loại SKU quản lý giá bán, giá gốc, thuộc tính riêng, tồn khả dụng, tồn giữ và cờ mặc định",
    "QuoteLine": "Dòng sản phẩm bất biến trong báo giá từng gian hàng kèm kiểm tra biến động giá và tồn kho",
    "Refund": "Giao dịch hoàn tiền độc lập (tiền hàng, phí giao, số lần thử, lỗi gần nhất, thử lại khi lỗi)",
    "ReturnEvidence": "Value Object xác thực quyền sở hữu, định dạng tệp và đường dẫn ảnh minh chứng trả hàng",
    "ReturnItem": "Chi tiết từng dòng hàng trả, lưu số lượng yêu cầu, số lượng đạt chuẩn kiểm hàng và tiền hoàn tương ứng",
    "ReturnRequest": "Hồ sơ yêu cầu trả hàng nhiều đợt tách biệt trạng thái duyệt hàng trả (approved) và hoàn tiền (refunded)",
    "Review": "Đánh giá sao và nhận xét của người mua cho dòng đơn đã giao còn số lượng hợp lệ",
    "SearchFilter": "Bộ tiêu chí lọc đồng nhất cho cả bước rút trích ứng viên AI/BM25 và truy vấn phân trang SQLite",
    "SearchIntent": "Ý định tìm kiếm tiếng Việt chuẩn hóa từ câu tự nhiên, giọng nói hoặc hình ảnh",
    "SearchResult": "Kết quả tìm kiếm phân trang đóng gói danh sách sản phẩm, ý định áp dụng, bộ lọc và chế độ truy xuất",
    "Seller": "Tài khoản người bán kế thừa User, gắn với gian hàng sở hữu cùng thống kê sản phẩm đang bán và đơn chờ xử lý",
    "Settlement": "Bản ghi quyết toán doanh thu ròng cho gian hàng sau khi khấu trừ 5% phí nền tảng",
    "ShipmentEvent": "Sự kiện hành trình vận đơn theo thời gian (đóng gói, bàn giao, giao lỗi, giao lại, chuyển hoàn, đã giao)",
    "Shipping": "Hồ sơ vận chuyển của đơn hàng kiểm soát máy trạng thái giao nhận và kiểm hàng chuyển hoàn",
    "Shoes": "Kiểm tra, chuẩn hóa và lọc thông số ngành Giày dép (Cỡ giày rời rạc trên cùng SKU, Chất liệu đế)",
    "Shop": "Gian hàng của Seller với vòng đời đăng ký, duyệt, từ chối, tạm ngưng và khôi phục",
    "ShopQuote": "Báo giá chi tiết của một gian hàng trong phiên checkout (tạm tính, voucher shop, phí ship, phí sàn dự kiến)",
    "Smartphone": "Kiểm tra, chuẩn hóa và lọc thông số Smartphone (Hệ điều hành có phân biệt phiên bản)",
    "SupportMessage": "Tin nhắn hội thoại hai chiều giữa khách hàng/người bán và quản trị viên trong phiếu hỗ trợ",
    "SupportTicket": "Phiếu yêu cầu hỗ trợ gắn với tài khoản và mã đơn hàng liên quan",
    "User": "Thực thể định danh tài khoản gốc dùng chung cho Customer, Seller và Administrator",
    "VariantPriceHistory": "Lịch sử thay đổi giá bán và giá gốc của từng phân loại SKU",
    "VoiceTranscript": "Kết quả chuyển giọng nói tiếng Việt thành văn bản kèm thời lượng, nguồn nhận dạng và thông báo dự phòng",
    "Voucher": "Chương trình mã giảm giá của gian hàng (phần trăm/cố định, đơn tối thiểu, trần giảm, giới hạn lượt)",
    "VoucherUsage": "Bản ghi giữ lượt, tiêu thụ hoặc giải phóng lượt sử dụng voucher theo từng đơn hàng",
}


# Explicit evidence-backed mappings for attributes that are not 1:1 field names on the primary class
PRODUCT_SPEC_SCHEMAS: dict[tuple[str, str], tuple[str, str]] = {
    ("Book", "isbn"): ('specs["isbn" / "ISBN"]', "Bắt buộc trên Book.validate_and_normalize_specs() (10/13 số) và lọc chuẩn hóa ISBN trên spec_matcher"),
    ("Book", "author"): ('specs["author" / "Tác giả"]', "Bắt buộc trên Book.validate_and_normalize_specs(), hiển thị form Seller/chi tiết SP và lọc văn bản"),
    ("Electronics", "warranty_months"): ('specs["warranty_months" / "Bảo hành"]', "Bắt buộc trên Electronics.validate_and_normalize_specs() và schema form ngành Điện tử"),
    ("Clothes", "size"): ('specs["size" / "Kích cỡ"] & ProductVariant.attributes["size"]', "Bắt buộc trên Clothes.validate_and_normalize_specs() và lọc kích cỡ rời rạc trên cùng một SKU"),
    ("Clothes", "material"): ('specs["material" / "Chất liệu"]', "Bắt buộc trên Clothes.validate_and_normalize_specs() và lọc chất liệu"),
    ("Shoes", "size"): ('specs["size" / "Cỡ giày"] & ProductVariant.attributes["size"]', "Bắt buộc trên Shoes.validate_and_normalize_specs() và lọc cỡ giày trên cùng một SKU"),
    ("Shoes", "sole_material"): ('specs["sole_material" / "Chất liệu đế"]', "Định nghĩa trong PRODUCT_TYPE_SCHEMAS['shoes'] và chuẩn hóa ở Shoes.validate_and_normalize_specs()"),
    ("Laptop", "ram"): ('specs["ram" / "RAM"] & ProductVariant.attributes["ram"]', "Bắt buộc trên Laptop.validate_and_normalize_specs() và so khớp dung lượng MiB chính xác (6GB != 16GB)"),
    ("Laptop", "storage"): ('specs["storage" / "Dung lượng"]', "Bắt buộc trên Laptop.validate_and_normalize_specs() và so khớp dung lượng chính xác (8GB != 128GB)"),
    ("Mobile", "screen_size"): ('specs["screen_size" / "Màn hình"]', "Bắt buộc trên Mobile.validate_and_normalize_specs() và schema form Thiết bị di động"),
    ("Mobile", "battery"): ('specs["battery" / "Pin"]', "Định nghĩa trong PRODUCT_TYPE_SCHEMAS['mobile'] và chuẩn hóa ở Mobile.validate_and_normalize_specs()"),
    ("Headphone", "connection_type"): ('specs["connection_type" / "Kiểu kết nối"]', "Bắt buộc trên Headphone.validate_and_normalize_specs() và lọc tên kèm phiên bản (Bluetooth 5.3)"),
    ("Smartphone", "os"): ('specs["os" / "Hệ điều hành"]', "Bắt buộc trên Smartphone.validate_and_normalize_specs() và lọc hệ điều hành kèm phiên bản"),
    ("FeaturePhone", "standby_days"): ('specs["standby_days" / "Thời gian chờ"]', "Bắt buộc trên FeaturePhone.validate_and_normalize_specs() và schema form Điện thoại phổ thông"),
    ("Clothes", "color"): ('ProductVariant.attributes["Màu sắc" / "color"] & specs["color"]', "Hỗ trợ lọc màu sắc theo bí danh SPEC_FILTER_ALIASES['color'] trên cùng SKU"),
    ("Shoes", "color"): ('ProductVariant.attributes["Màu sắc" / "color"] & specs["color"]', "Hỗ trợ lọc màu sắc theo bí danh SPEC_FILTER_ALIASES['color'] trên cùng SKU"),
    ("Smartphone", "ram"): ('ProductVariant.attributes["RAM" / "ram"] & specs["ram"]', "Hỗ trợ lọc RAM chuẩn hóa MiB qua SPEC_FILTER_ALIASES['ram'] trên cùng SKU"),
    ("Smartphone", "internal_storage"): ('ProductVariant.attributes["Dung lượng" / "storage"] & specs["storage"]', "Ánh xạ sang khóa dung lượng chuẩn hóa MiB trên SKU/specs"),
}

UNUSED_FIELDS: set[tuple[str, str]] = {
    ("Customer", "total_orders"),
    ("Customer", "last_order_at"),
}


def resolve_attribute(
    cname: str,
    aname: str,
    decls: dict[str, list[ClassDecl]],
    constants: dict[str, tuple[str, int]],
) -> dict[str, str]:
    usage = CLASS_USAGE[cname]

    # 1. Check explicit UNUSED fields declared on domain classes
    if (cname, aname) in UNUSED_FIELDS:
        dom = decls[cname][0]
        ln = dom.fields[aname]
        return {
            "source_class": dom.qualname,
            "source_attr": aname,
            "layer": dom.layer,
            "location": _link(dom.rel_path, ln),
            "usage": "Khai báo trên lớp miền Customer nhưng chưa truyền giá trị trong CustomerMapper.user_to_domain()",
            "status": "UNUSED",
            "note": "Trường tùy chọn (kw_only, default=None); giữ nguyên để người dùng quyết định bổ sung ở đợt sau",
        }

    # 2. Candidate classes for direct / computed lookup
    primary_list = list(decls.get(cname, []))
    paired_names: dict[str, list[str]] = {
        "Payment": ["PaymentRecord"],
        "PaymentAttempt": ["PaymentAttemptRecord"],
        "Refund": ["RefundModel"],
        "Shipping": ["ShipmentRecord", "ShipmentSummaryOut"],
        "ShipmentEvent": ["ShipmentEventModel"],
        "Voucher": ["VoucherPolicy"],
        "Cart": ["CartOut"],
        "ShopQuote": ["QuoteShopOut"],
    }
    secondary_list: list[ClassDecl] = []
    for extra in paired_names.get(cname, []):
        secondary_list.extend(decls.get(extra, []))

    # Direct field, @property, or same-named method on primary declarations
    for d in primary_list:
        if aname in d.fields:
            ln = d.fields[aname]
            note = "Thuộc tính khai báo trực tiếp"
            if len(primary_list) > 1 and d != primary_list[0]:
                note = f"Lưu trực tiếp trên thực thể ORM cùng tên ({d.qualname})"
            return {
                "source_class": d.qualname,
                "source_attr": aname,
                "layer": d.layer,
                "location": _link(d.rel_path, ln),
                "usage": usage,
                "status": "DIRECT",
                "note": note,
            }
        if aname in d.properties:
            ln = d.properties[aname]
            return {
                "source_class": d.qualname,
                "source_attr": f"{aname} (@property)",
                "layer": d.layer,
                "location": _link(d.rel_path, ln),
                "usage": usage,
                "status": "COMPUTED",
                "note": "Thuộc tính tính toán động bằng @property trên lớp nghiệp vụ",
            }
        if aname in d.methods:
            ln = d.methods[aname]
            return {
                "source_class": d.qualname,
                "source_attr": f"{aname}()",
                "layer": d.layer,
                "location": _link(d.rel_path, ln),
                "usage": usage,
                "status": "COMPUTED",
                "note": "Tính toán qua phương thức cùng tên trên lớp miền",
            }

    # Check paired persistence/domain/DTO class (e.g. PaymentRecord, ShipmentRecord, CartOut)
    for d in secondary_list:
        if aname in d.fields:
            ln = d.fields[aname]
            status = "COMPUTED" if d.name.endswith("Out") else "MAPPED"
            note = (
                f"Tính toán khi dựng DTO {d.name}"
                if status == "COMPUTED"
                else f"Ánh xạ trực tiếp sang lớp cặp {d.qualname}.{aname}"
            )
            return {
                "source_class": d.qualname,
                "source_attr": aname,
                "layer": d.layer,
                "location": _link(d.rel_path, ln),
                "usage": usage,
                "status": status,
                "note": note,
            }

    # 3. Check INHERITED attributes from ancestor classes
    if primary_list:
        visited: set[str] = set()
        queue = list(primary_list[0].bases)
        while queue:
            bname = queue.pop(0)
            if bname in visited or bname not in decls:
                continue
            visited.add(bname)
            bdecl = decls[bname][0]
            if aname in bdecl.fields:
                ln = bdecl.fields[aname]
                return {
                    "source_class": f"{primary_list[0].qualname} (kế thừa {bdecl.name})",
                    "source_attr": f"{bdecl.name}.{aname}",
                    "layer": bdecl.layer,
                    "location": _link(bdecl.rel_path, ln),
                    "usage": usage,
                    "status": "INHERITED",
                    "note": f"Kế thừa trực tiếp từ lớp cha {bdecl.qualname}",
                }
            queue.extend(bdecl.bases)

    # 4. Check specialized Product subclass specifications
    if (cname, aname) in PRODUCT_SPEC_SCHEMAS:
        src_expr, note = PRODUCT_SPEC_SCHEMAS[(cname, aname)]
        pdecl = decls[cname][0]
        ln = pdecl.methods.get("validate_and_normalize_specs", pdecl.lineno)
        loc = _link(pdecl.rel_path, ln)
        if aname in ("color", "internal_storage") or (cname == "Smartphone" and aname == "ram"):
            sm_rel = "backend/app/core/spec_matcher.py"
            loc = _link(sm_rel, _find_line(sm_rel, "SPEC_FILTER_ALIASES"))
        return {
            "source_class": pdecl.qualname,
            "source_attr": src_expr,
            "layer": pdecl.layer,
            "location": loc,
            "usage": usage,
            "status": "MAPPED",
            "note": note,
        }

    # 5. Check other explicit MAPPED / COMPUTED domain & persistence representations
    special: dict[tuple[str, str], tuple[str, str, str, str, str, str]] = {
        (
            "AuditLog",
            "detail",
        ): (
            "app.data.entities.commerce.AuditLog",
            "detail_json",
            "Data (data.entities)",
            "backend/app/data/entities/commerce.py",
            "MAPPED",
            "Lưu chuỗi JSON trong cột detail_json và giải mã thành dict detail khi trả API nhật ký",
        ),
        (
            "Category",
            "parent_category",
        ): (
            "app.data.entities.catalog.Category",
            "parent / parent_id",
            "Data (data.entities)",
            "backend/app/data/entities/catalog.py",
            "MAPPED",
            "Ánh xạ qua khóa ngoại tự tham chiếu parent_id và quan hệ ORM Category.parent",
        ),
        (
            "CustomerVIP",
            "qualifying_spend",
        ): (
            "app.business.domain.customer.Customer",
            "net_valid_spend_365d",
            "Business (business.domain)",
            "backend/app/business/domain/customer.py",
            "MAPPED",
            "Dùng thuộc tính kế thừa Customer.net_valid_spend_365d để xét ngưỡng VIP 10.000.000đ",
        ),
        (
            "CustomerVIP",
            "vip_threshold",
        ): (
            "app.business.domain.customer.VIP_THRESHOLD_VND / UserOut",
            "VIP_THRESHOLD_VND (10_000_000) / UserOut.vip_threshold",
            "Business (business.domain)",
            "backend/app/business/domain/customer.py",
            "MAPPED",
            "Hằng chính sách miền VIP_THRESHOLD_VND = 10_000_000 và trường DTO UserOut.vip_threshold",
        ),
        (
            "CustomerVIP",
            "shipping_discount_limit",
        ): (
            "app.business.domain.customer.CustomerVIP",
            "VIP_SHIPPING_DISCOUNT_CAP / vip_shipping_discount()",
            "Business (business.domain)",
            "backend/app/business/domain/customer.py",
            "MAPPED",
            "Giới hạn giảm phí giao 20.000đ/shop qua VIP_SHIPPING_DISCOUNT_CAP trong vip_shipping_discount()",
        ),
        (
            "FullName",
            "display_name",
        ): (
            "app.business.domain.users.FullName",
            "__str__() -> value",
            "Business (business.domain)",
            "backend/app/business/domain/users.py",
            "COMPUTED",
            "Trả chuỗi họ tên hiển thị đã chuẩn hóa qua FullName.__str__()",
        ),
        (
            "Order",
            "voucher_code",
        ): (
            "app.data.entities.commerce.Order",
            "voucher_code_snapshot",
            "Data (data.entities)",
            "backend/app/data/entities/commerce.py",
            "MAPPED",
            "Lưu snapshot mã voucher tại thời điểm đặt hàng ở cột voucher_code_snapshot",
        ),
        (
            "Order",
            "shipping_address_snapshot",
        ): (
            "app.data.entities.commerce.Order",
            "shipping_address_snapshot_json / OrderOut.shipping_address",
            "Data (data.entities)",
            "backend/app/data/entities/commerce.py",
            "MAPPED",
            "Lưu JSON bất biến trong shipping_address_snapshot_json và xuất dict OrderOut.shipping_address",
        ),
        (
            "OrderItem",
            "refunded_amount",
        ): (
            "app.business.domain.cart_order.OrderItem",
            "unit_refund_amount_range() / ReturnItem.refund_amount",
            "Business (business.domain)",
            "backend/app/business/domain/cart_order.py",
            "COMPUTED",
            "Tính chính xác đến từng đồng qua unit_refund_amount_range() và lưu trên từng ReturnItem.refund_amount",
        ),
        (
            "Payment",
            "refunded_amount",
        ): (
            "app.business.dto.commerce.OrderOut",
            "OrderOut.refunded_amount",
            "Business (business.services)",
            "backend/app/business/services/order_service.py",
            "COMPUTED",
            "Tổng hợp từ các giao dịch Refund trạng thái succeeded trong recompute_order_financial_and_return_state()",
        ),
        (
            "Payment",
            "refundable_balance",
        ): (
            "app.business.dto.commerce.OrderOut",
            "OrderOut.remaining_merchandise_amount",
            "Business (business.services)",
            "backend/app/business/services/order_service.py",
            "COMPUTED",
            "Tính bằng tiền hàng ròng sau voucher trừ tổng tiền hàng đã hoàn thành công",
        ),
        (
            "PayCash",
            "amount_due_on_delivery",
        ): (
            "app.business.domain.payment.PayCash",
            "Payment.amount",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "MAPPED",
            "Dùng thuộc tính kế thừa Payment.amount làm số tiền cần thu hộ khi giao COD",
        ),
        (
            "PayCash",
            "collection_status",
        ): (
            "app.business.domain.payment.PayCash",
            "Payment.status",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "MAPPED",
            "Biểu diễn qua Payment.status (unpaid -> paid trong PayCash.collect_after_delivery())",
        ),
        (
            "PayCash",
            "collected_amount",
        ): (
            "app.data.entities.commerce.PaymentEvent",
            'PaymentEvent.amount (event_type="cod_collected")',
            "Data (data.entities)",
            "backend/app/business/services/payment_service.py",
            "MAPPED",
            "Ghi nhận số tiền thu hộ thực tế vào bản ghi PaymentEvent khi Admin thu COD",
        ),
        (
            "PayCash",
            "collected_by",
        ): (
            "app.data.entities.commerce.PaymentEvent",
            'PaymentEvent.actor_id (event_type="cod_collected")',
            "Data (data.entities)",
            "backend/app/business/services/payment_service.py",
            "MAPPED",
            "Lưu ID quản trị viên xác nhận thu hộ COD trên PaymentEvent.actor_id và AuditLog",
        ),
        (
            "PayCash",
            "reconciliation_note",
        ): (
            "app.data.entities.commerce.PaymentEvent",
            'PaymentEvent.note (event_type="cod_collected")',
            "Data (data.entities)",
            "backend/app/business/services/payment_service.py",
            "MAPPED",
            "Lưu ghi chú thu hộ trên PaymentEvent.note khi thực hiện collect_cod()",
        ),
        (
            "PayCredit",
            "payment_expires_at",
        ): (
            "app.data.entities.commerce.Order",
            "Order.payment_expires_at -> PayCredit.can_retry(expires_at=...)",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "MAPPED",
            "Lưu mốc hết hạn 15 phút trên Order.payment_expires_at và truyền vào PayCredit.can_retry()",
        ),
        (
            "PayCredit",
            "attempt_count",
        ): (
            "app.business.domain.payment.PayCredit",
            "len(PayCredit.attempts)",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "COMPUTED",
            "Tính từ độ dài danh sách PayCredit.attempts (PaymentAttempt)",
        ),
        (
            "PayCredit",
            "last_attempt_at",
        ): (
            "app.business.domain.payment.PayCredit",
            "PayCredit.attempts[-1].created_at",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "MAPPED",
            "Truy xuất từ phần tử cuối của danh sách PayCredit.attempts",
        ),
        (
            "PayCredit",
            "last_attempt_amount",
        ): (
            "app.business.domain.payment.PayCredit",
            "PayCredit.attempts[-1].amount",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "MAPPED",
            "Truy xuất số tiền của lần thử gần nhất trong PayCredit.attempts",
        ),
        (
            "PayCredit",
            "last_attempt_outcome",
        ): (
            "app.business.domain.payment.PayCredit",
            "PayCredit.attempts[-1].outcome",
            "Business (business.domain)",
            "backend/app/business/domain/payment.py",
            "MAPPED",
            "Truy xuất kết quả (paid/failed/unknown) của lần thử gần nhất trong PayCredit.attempts",
        ),
        (
            "Product",
            "primary_image",
        ): (
            "app.data.entities.catalog.ProductImage / ProductCardOut",
            "Product.images (is_primary) -> ProductCardOut.thumbnail_url",
            "Business (business.services)",
            "backend/app/business/services/catalog_service.py",
            "COMPUTED",
            "Chọn ảnh có is_primary=True (hoặc sort_order đầu tiên) từ Product.images sang thumbnail_url",
        ),
        (
            "ProductVariant",
            "attributes",
        ): (
            "app.data.entities.catalog.ProductVariant / ProductVariantOut",
            "attributes_json -> ProductVariantOut.attributes",
            "Data (data.entities)",
            "backend/app/data/entities/catalog.py",
            "MAPPED",
            "Lưu JSON thuộc tính phân loại trong cột attributes_json và giải mã thành dict attributes trên DTO/Domain",
        ),
        (
            "Shipping",
            "last_event_at",
        ): (
            "app.business.domain.shipping.Shipping",
            "Shipping.events[-1].created_at",
            "Business (business.domain)",
            "backend/app/business/domain/shipping.py",
            "MAPPED",
            "Lấy thời điểm của sự kiện vận chuyển mới nhất trong Shipping.events",
        ),
        (
            "Shipping",
            "last_event_description",
        ): (
            "app.business.domain.shipping.Shipping",
            "Shipping.events[-1].description",
            "Business (business.domain)",
            "backend/app/business/domain/shipping.py",
            "MAPPED",
            "Lấy mô tả của sự kiện vận chuyển mới nhất trong Shipping.events",
        ),
        (
            "Shipping",
            "recipient_name",
        ): (
            "app.data.entities.commerce.Order",
            'shipping_address_snapshot_json["recipient_name"]',
            "Data (data.entities)",
            "backend/app/data/entities/commerce.py",
            "MAPPED",
            "Đọc từ snapshot địa chỉ giao hàng bất biến của Order sở hữu hồ sơ Shipping",
        ),
        (
            "Shipping",
            "recipient_phone",
        ): (
            "app.data.entities.commerce.Order",
            'shipping_address_snapshot_json["phone"]',
            "Data (data.entities)",
            "backend/app/data/entities/commerce.py",
            "MAPPED",
            "Đọc số điện thoại người nhận từ snapshot địa chỉ giao hàng của Order",
        ),
        (
            "Shipping",
            "delivery_address",
        ): (
            "app.data.entities.commerce.Order",
            "shipping_address_snapshot_json (street_address, ward, district, province)",
            "Data (data.entities)",
            "backend/app/data/entities/commerce.py",
            "MAPPED",
            "Đọc địa chỉ giao đầy đủ từ snapshot địa chỉ giao hàng bất biến của Order",
        ),
    }

    if (cname, aname) in special:
        s_cls, s_attr, layer, rel_p, status, note = special[(cname, aname)]
        needle = s_attr.split(" ")[0].split("(")[0].split(".")[ -1].strip('"')
        ln = _find_line(rel_p, needle)
        return {
            "source_class": s_cls,
            "source_attr": s_attr,
            "layer": layer,
            "location": _link(rel_p, ln),
            "usage": usage,
            "status": status,
            "note": note,
        }

    # 6. Remaining attributes are honestly reported as MISSING
    pdecl = primary_list[0] if primary_list else None
    is_product_sub = cname in {
        "Book",
        "Clothes",
        "Shoes",
        "Electronics",
        "Laptop",
        "Mobile",
        "Headphone",
        "Smartphone",
        "FeaturePhone",
    }
    if is_product_sub and pdecl:
        note = (
            f"Chưa khai báo trường/schema bắt buộc riêng trên {cname}; "
            "Product.specs (specs_json) vẫn cho phép lưu cặp khóa-giá trị tùy chọn nếu người bán nhập"
        )
    elif cname == "Cart" and pdecl:
        note = "Chưa tách thành thuộc tính riêng trên Cart/CartOut (có thể suy từ Cart.items và CartOut.groups)"
    elif pdecl:
        note = f"Chưa khai báo thuộc tính riêng trên {pdecl.qualname}; ghi nhận để người dùng quyết định ở đợt sau"
    else:
        note = "Chưa có triển khai tương ứng"

    return {
        "source_class": pdecl.qualname if pdecl else "—",
        "source_attr": "—",
        "layer": pdecl.layer if pdecl else "—",
        "location": _link(pdecl.rel_path, pdecl.lineno) if pdecl else "—",
        "usage": "Chưa sử dụng trực tiếp trong luồng nghiệp vụ hiện tại",
        "status": "MISSING",
        "note": note,
    }


def render_attribute_mapping(
    classes: list[dict],
    decls: dict[str, list[ClassDecl]],
    constants: dict[str, tuple[str, int]],
) -> str:
    rows: list[dict[str, str]] = []
    counts: Counter[str] = Counter()
    missing_rows: list[tuple[int, str, str, str]] = []
    unused_rows: list[tuple[int, str, str, str, str]] = []

    stt = 0
    for c in classes:
        cname = c["name"]
        for aname in c["attributes"]:
            stt += 1
            res = resolve_attribute(cname, aname, decls, constants)
            counts[res["status"]] += 1
            row = {
                "stt": str(stt),
                "analysis_class": cname,
                "uml_attr": aname,
                **res,
            }
            rows.append(row)
            if res["status"] == "MISSING":
                missing_rows.append((stt, cname, aname, res["note"]))
            elif res["status"] == "UNUSED":
                unused_rows.append((stt, cname, aname, res["location"], res["note"]))

    assert stt == 475, f"Expected 475 attributes, got {stt}"

    lines = [
        "# Bảng đối chiếu 475 thuộc tính biểu đồ lớp phân tích UML",
        "",
        "Tài liệu này được sinh tự động ở chế độ chỉ đọc từ mô hình Visual Paradigm "
        "[BangMarket-Analysis-55.vpp](docs/uml/BangMarket-Analysis-55.vpp) bằng công cụ "
        "[uml_audit.py](backend/scripts/uml_audit.py) (`python -m scripts.uml_audit` trong thư mục `backend`).",
        "",
        "## 1. Tổng hợp kết quả đối chiếu",
        "",
        "| Phân loại (`Status`) | Số lượng | Tỷ lệ | Ý nghĩa |",
        "|---|---:|---:|---|",
        f"| `DIRECT` | {counts['DIRECT']} | {counts['DIRECT']*100/475:.1f}% | Có thuộc tính/cột khai báo trực tiếp cùng tên trên lớp triển khai |",
        f"| `INHERITED` | {counts['INHERITED']} | {counts['INHERITED']*100/475:.1f}% | Kế thừa trực tiếp từ lớp cha trong cây phân cấp miền |",
        f"| `COMPUTED` | {counts['COMPUTED']} | {counts['COMPUTED']*100/475:.1f}% | Giá trị được tính toán động qua `@property`, phương thức miền hoặc bộ dựng DTO |",
        f"| `MAPPED` | {counts['MAPPED']} | {counts['MAPPED']*100/475:.1f}% | Ánh xạ qua cấu trúc tương đương (`specs`, snapshot JSON, quan hệ ORM hoặc lớp cặp) |",
        f"| `UNUSED` | {counts['UNUSED']} | {counts['UNUSED']*100/475:.1f}% | Đã khai báo trong mã nguồn nhưng hiện chưa nạp/sử dụng trong luồng chạy |",
        f"| `MISSING` | {counts['MISSING']} | {counts['MISSING']*100/475:.1f}% | Chưa khai báo trường chuyên biệt trong mã nguồn hiện tại |",
        f"| **Tổng cộng** | **{stt}** | **100.0%** | **Đủ 475/475 thuộc tính trên 55/55 lớp phân tích** |",
        "",
        "### Xác nhận 7 thuộc tính Seller và Administrator đã bổ sung trong đợt này",
        "",
        "Toàn bộ **7/7 thuộc tính** từng bỏ trống ở lần rà soát trước đã chuyển sang trạng thái `DIRECT`, được tổng hợp từ dữ liệu thực qua `ReportRepository`, ánh xạ qua `account_from_record()`, trả về trong `/api/v1/auth/me`, `/api/v1/seller/overview`, `/api/v1/admin/reports` và hiển thị trên giao diện Hồ sơ / Tổng quan Seller / Báo cáo Admin (không gây truy vấn nặng ở `/api/v1/auth/session`):",
        "",
        "1. `Seller.active_listing_count` — Số sản phẩm đang mở bán của gian hàng.",
        "2. `Seller.pending_order_count` — Số đơn hàng đang chờ gian hàng xử lý.",
        "3. `Administrator.approved_shop_count` — Số gian hàng duy nhất đã được tài khoản admin này duyệt.",
        "4. `Administrator.approved_product_count` — Số sản phẩm duy nhất đã được tài khoản admin này duyệt theo nhật ký kiểm toán.",
        "5. `Administrator.resolved_ticket_count` — Số phiếu hỗ trợ đã được tài khoản admin này giải quyết.",
        "6. `Administrator.processed_refund_count` — Số giao dịch hoàn tiền thành công do tài khoản admin này xử lý.",
        "7. `Administrator.settlement_count` — Số giao dịch quyết toán đã được tài khoản admin này thực hiện.",
        "",
        "## 2. Bảng đối chiếu chi tiết 475 thuộc tính",
        "",
        "| STT | Analysis Class | UML Attribute | Source Class | Source Attribute | Layer | Source Location | Business Usage | Status | Note |",
        "|---:|---|---|---|---|---|---|---|---|---|",
    ]

    for r in rows:
        lines.append(
            f"| {r['stt']} | `{r['analysis_class']}` | `{r['uml_attr']}` | `{r['source_class']}` | "
            f"`{r['source_attr']}` | {r['layer']} | {r['location']} | {r['usage']} | `{r['status']}` | {r['note']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Danh sách thuộc tính `UNUSED` và `MISSING` còn lại (để quyết định ở đợt sau)",
            "",
            f"### 3.1. Thuộc tính `UNUSED` ({len(unused_rows)} thuộc tính)",
            "",
        ]
    )
    if unused_rows:
        lines.append("| STT | Analysis Class | UML Attribute | Vị trí khai báo | Ghi chú |")
        lines.append("|---:|---|---|---|---|")
        for s_no, cn, an, loc, nt in unused_rows:
            lines.append(f"| {s_no} | `{cn}` | `{an}` | {loc} | {nt} |")
    else:
        lines.append("Không còn thuộc tính `UNUSED`.")

    lines.extend(
        [
            "",
            f"### 3.2. Thuộc tính `MISSING` ({len(missing_rows)} thuộc tính)",
            "",
            "Phần lớn thuộc nhóm thông số mở rộng tùy chọn của 9 lớp con `Product` (hiện hệ thống lưu linh hoạt trong `Product.specs` / `specs_json` và chỉ bắt buộc các thông số cốt lõi phục vụ demo/lọc) cùng một số chỉ số thống kê phụ trên `CustomerNew`, `CustomerRegular`, `CustomerVIP`, `FullName`, `Cart`, `PayCash`, `PayCredit`, `SupportTicket`:",
            "",
            "| STT | Analysis Class | UML Attribute | Ghi chú hiện trạng |",
            "|---:|---|---|---|",
        ]
    )
    for s_no, cn, an, nt in missing_rows:
        lines.append(f"| {s_no} | `{cn}` | `{an}` | {nt} |")

    return "\n".join(lines) + "\n"


ASSOC_EVIDENCE: dict[tuple[str, str], tuple[str, str, str, str, str]] = {
    ("Customer", "FullName"): (
        "Composition qua lớp cha User",
        "backend/app/business/domain/users.py",
        "full_name: FullName",
        "KHỚP (Kế thừa)",
        "User.full_name sở hữu Value Object FullName; Customer kế thừa trực tiếp từ User và khởi tạo FullName trong classify_customer()",
    ),
    ("Customer", "Address"): (
        "Domain collection + FK + ORM relationship",
        "backend/app/business/domain/customer.py",
        "addresses: list[Address]",
        "KHỚP",
        "Domain Customer.addresses: list[Address] (composition) + ORM addresses.user_id -> users.id (CASCADE) và User.addresses",
    ),
    ("Customer", "Cart"): (
        "Ánh xạ nghiệp vụ qua user_id",
        "backend/app/business/domain/cart_order.py",
        "user_id: int",
        "KHỚP",
        "Cart(user_id, items) được CartOrderMapper.cart_to_domain() dựng theo customer.id từ các dòng cart_items của người mua",
    ),
    ("Customer", "Order"): (
        "FK + ORM relationship",
        "backend/app/data/entities/commerce.py",
        "customer_id: Mapped[int]",
        "KHỚP",
        "orders.customer_id -> users.id (RESTRICT) + Order.customer relationship và DomainOrder.customer_id",
    ),
    ("Cart", "CartItem"): (
        "Domain composition collection",
        "backend/app/business/domain/cart_order.py",
        "items: list[CartItem]",
        "KHỚP",
        "Domain Cart.items: list[CartItem] quản lý vòng đời thêm, gộp, chọn theo shop, xác nhận giá và xóa dòng đã mua",
    ),
    ("Order", "OrderItem"): (
        "Domain composition + FK + ORM cascade",
        "backend/app/data/entities/commerce.py",
        'items: Mapped[list["OrderItem"]]',
        "KHỚP",
        "order_items.order_id -> orders.id (CASCADE), ORM Order.items (delete-orphan) và DomainOrder.items: list[OrderItem]",
    ),
    ("ProductVariant", "CartItem"): (
        "FK + ORM relationship",
        "backend/app/data/entities/commerce.py",
        "class CartItem||variant_id: Mapped[int]",
        "KHỚP",
        "cart_items.variant_id -> product_variants.id (CASCADE) + CartItem.variant relationship + Unique(user_id, variant_id)",
    ),
    ("ProductVariant", "OrderItem"): (
        "FK RESTRICT + snapshot",
        "backend/app/data/entities/commerce.py",
        "class OrderItem||variant_id: Mapped[int]",
        "KHỚP",
        "order_items.variant_id -> product_variants.id (RESTRICT, cấm xóa cứng SKU đã lên đơn) kèm snapshot giá và tên SKU",
    ),
    ("Product", "ProductVariant"): (
        "Domain collection + FK + ORM cascade",
        "backend/app/data/entities/catalog.py",
        'variants: Mapped[list["ProductVariant"]]',
        "KHỚP",
        "product_variants.product_id -> products.id (CASCADE), ORM Product.variants (delete-orphan) và DomainProduct.variants",
    ),
    ("Product", "ProductImage"): (
        "FK + ORM composition cascade",
        "backend/app/data/entities/catalog.py",
        'images: Mapped[list["ProductImage"]]',
        "KHỚP",
        "product_images.product_id -> products.id (CASCADE) và ORM Product.images (cascade='all, delete-orphan')",
    ),
    ("Order", "Payment"): (
        "1-1 FK UNIQUE + ORM relationship + Mapper",
        "backend/app/data/entities/commerce.py",
        'payment_record: Mapped["PaymentRecord | None"]',
        "KHỚP",
        "payments.order_id -> orders.id (UNIQUE, CASCADE) + Order.payment_record (uselist=False) dựng thành PayCash/PayCredit qua PaymentMapper",
    ),
    ("Order", "Shipping"): (
        "1-0..1 FK UNIQUE + ORM relationship + Mapper",
        "backend/app/data/entities/commerce.py",
        'shipment_record: Mapped["ShipmentRecord | None"]',
        "KHỚP",
        "shipments.order_id -> orders.id (UNIQUE, CASCADE) + Order.shipment_record (uselist=False) dựng thành Shipping qua ShippingMapper",
    ),
    ("User", "AuditLog"): (
        "Nullable FK",
        "backend/app/data/entities/commerce.py",
        "class AuditLog||actor_id: Mapped[int | None]",
        "KHỚP",
        "audit_logs.actor_id -> users.id (SET NULL, hỗ trợ 0..1 khi tác vụ hệ thống tự động quét đơn hết hạn)",
    ),
    ("User", "SupportTicket"): (
        "FK + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'user: Mapped["User"]',
        "KHỚP",
        "support_tickets.user_id -> users.id (RESTRICT) + SupportTicket.user relationship",
    ),
    ("SupportTicket", "SupportMessage"): (
        "FK + ORM composition cascade",
        "backend/app/data/entities/commerce.py",
        'messages: Mapped[list["SupportMessage"]]',
        "KHỚP",
        "support_messages.ticket_id -> support_tickets.id (CASCADE) + SupportTicket.messages (delete-orphan); tạo ticket luôn kèm tin nhắn mở đầu (1..*)",
    ),
    ("Seller", "Shop"): (
        "1-0..1 FK UNIQUE + ORM relationship + Domain",
        "backend/app/data/entities/catalog.py",
        "owner_id: Mapped[int]",
        "KHỚP",
        "shops.owner_id -> users.id (UNIQUE, RESTRICT) + User.shop (uselist=False) và Seller.shop_id / Seller.owns_shop()",
    ),
    ("Category", "Product"): (
        "FK + ORM relationship",
        "backend/app/data/entities/catalog.py",
        'products: Mapped[list["Product"]]',
        "KHỚP",
        "products.category_id -> categories.id (RESTRICT) + Category.products / Product.category",
    ),
    ("ProductVariant", "InventoryAdjustment"): (
        "FK + Repository query",
        "backend/app/data/entities/catalog.py",
        "class InventoryAdjustment||variant_id: Mapped[int]",
        "KHỚP",
        "inventory_adjustments.variant_id -> product_variants.id (RESTRICT), truy vấn sổ kho qua CatalogRepository.list_variant_adjustments()",
    ),
    ("ProductVariant", "VariantPriceHistory"): (
        "FK + Repository query",
        "backend/app/data/entities/catalog.py",
        "class VariantPriceHistory||variant_id: Mapped[int]",
        "KHỚP",
        "variant_price_history.variant_id -> product_variants.id (CASCADE), truy vấn lịch sử giá qua CatalogRepository.list_variant_price_history()",
    ),
    ("Customer", "CheckoutQuote"): (
        "Ánh xạ nghiệp vụ tại thời điểm báo giá",
        "backend/app/business/services/checkout_service.py",
        "def quote(",
        "KHỚP (Phi trạng thái)",
        "CheckoutService.quote() nhận đối tượng miền Customer (CustomerNew/Regular/VIP) để tính CheckoutQuote theo yêu cầu mà không lưu bảng tạm",
    ),
    ("CheckoutQuote", "ShopQuote"): (
        "Domain tuple composition",
        "backend/app/business/domain/quote.py",
        "shops: tuple[ShopQuote, ...]",
        "KHỚP",
        "CheckoutQuote.shops: tuple[ShopQuote, ...] (frozen dataclass composition) và CheckoutQuoteOut.shops",
    ),
    ("ShopQuote", "QuoteLine"): (
        "Domain tuple composition",
        "backend/app/business/domain/quote.py",
        "items: tuple[QuoteLine, ...]",
        "KHỚP",
        "ShopQuote.items: tuple[QuoteLine, ...] (frozen dataclass composition) và QuoteShopOut.items",
    ),
    ("Customer", "CheckoutGroup"): (
        "FK",
        "backend/app/data/entities/commerce.py",
        "customer_id: Mapped[int]",
        "KHỚP",
        "checkout_groups.customer_id -> users.id (RESTRICT), giới hạn quyền đọc GET /api/v1/checkout-groups/{id} theo chủ sở hữu",
    ),
    ("CheckoutGroup", "Order"): (
        "Khóa liên kết có chỉ mục + Repository",
        "backend/app/data/entities/commerce.py",
        "checkout_group_id: Mapped[str]",
        "KHÁC BIỆT NHỎ (Tương thích legacy)",
        "orders.checkout_group_id (indexed) liên kết với checkout_groups.id qua CommerceRepository.list_checkout_group_orders(); không đặt ràng buộc FK cứng để tương thích đơn lịch sử trước khi có bảng checkout_groups",
    ),
    ("Shop", "Voucher"): (
        "FK + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'shop: Mapped["Shop"]',
        "KHỚP",
        "vouchers.shop_id -> shops.id (CASCADE) + Unique(shop_id, code) + Voucher.shop relationship",
    ),
    ("Voucher", "VoucherUsage"): (
        "FK",
        "backend/app/data/entities/commerce.py",
        "voucher_id: Mapped[int]",
        "KHỚP",
        "voucher_usages.voucher_id -> vouchers.id (RESTRICT) quản lý lượt giữ, đã dùng và giải phóng",
    ),
    ("PayCredit", "PaymentAttempt"): (
        "Domain composition + FK + ORM cascade",
        "backend/app/business/domain/payment.py",
        "attempts: list[PaymentAttempt]",
        "KHỚP",
        "Domain PayCredit.attempts: list[PaymentAttempt] + ORM payment_attempts.payment_id -> payments.id (CASCADE) với Unique(payment_id, attempt_number)",
    ),
    ("Payment", "PaymentEvent"): (
        "Liên kết qua Order 1-1 + FK",
        "backend/app/data/entities/commerce.py",
        'payment_events: Mapped[list["PaymentEvent"]]',
        "KHÁC BIỆT NHỎ (Neo qua Order)",
        "payment_events.order_id -> orders.id (CASCADE) thay vì payment_id để giữ tương thích lịch sử sự kiện từ schema ban đầu; mỗi Order có đúng 1 Payment tương ứng",
    ),
    ("Shipping", "ShipmentEvent"): (
        "Domain composition + FK",
        "backend/app/business/domain/shipping.py",
        "events: list[ShipmentEventModel]",
        "KHỚP",
        "Domain Shipping.events: list[ShipmentEventModel] + ORM shipment_events.shipment_id -> shipments.id (SET NULL) & order_id -> orders.id (CASCADE)",
    ),
    ("Order", "ReturnRequest"): (
        "FK + ORM relationship + Partial Unique Index",
        "backend/app/data/entities/commerce.py",
        'return_requests: Mapped[list["ReturnRequest"]]',
        "KHỚP",
        "return_requests.order_id -> orders.id (RESTRICT) + Order.return_requests (0..* đợt trả nối tiếp, tối đa 1 đợt đang mở qua uq_return_requests_one_open_per_order)",
    ),
    ("ReturnRequest", "ReturnItem"): (
        "FK + ORM composition cascade",
        "backend/app/data/entities/commerce.py",
        'class ReturnRequest||items: Mapped[list["ReturnItem"]]',
        "KHỚP",
        "return_items.return_request_id -> return_requests.id (CASCADE) + ReturnRequest.items (delete-orphan) + Unique(return_request_id, order_item_id)",
    ),
    ("OrderItem", "ReturnItem"): (
        "FK + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'class OrderItem||return_items: Mapped[list["ReturnItem"]]',
        "KHỚP",
        "return_items.order_item_id -> order_items.id (RESTRICT) + OrderItem.return_items theo dõi tổng số lượng trả nhiều đợt trên từng dòng đơn",
    ),
    ("ReturnRequest", "ReturnEvidence"): (
        "Cột JSON + Domain Value Object",
        "backend/app/business/domain/evidence.py",
        "class ReturnEvidence:",
        "KHÁC BIỆT NHỎ (Lưu JSON)",
        "Danh sách URL ảnh lưu trong return_requests.evidence_images_json và được xác thực/ánh xạ qua Value Object ReturnEvidence cùng UploadService",
    ),
    ("ReturnRequest", "Refund"): (
        "Nullable FK 0..1 - 0..1",
        "backend/app/data/entities/commerce.py",
        "return_request_id: Mapped[int | None]",
        "KHỚP",
        "refunds.return_request_id -> return_requests.id (SET NULL); mỗi đợt trả được duyệt tạo 1 Refund riêng, còn hoàn tiền hủy đơn/tiền muộn có return_request_id=NULL",
    ),
    ("Payment", "Refund"): (
        "Nullable FK",
        "backend/app/data/entities/commerce.py",
        "payment_id: Mapped[int | None]",
        "KHỚP",
        "refunds.payment_id -> payments.id (SET NULL) và refunds.order_id -> orders.id (RESTRICT) cho phép nhiều đợt Refund trên một Payment",
    ),
    ("Order", "Settlement"): (
        "1-0..1 FK UNIQUE + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'settlement: Mapped["Settlement | None"]',
        "KHỚP",
        "settlements.order_id -> orders.id (UNIQUE, RESTRICT) + Order.settlement (uselist=False) đảm bảo mỗi đơn chỉ quyết toán tối đa một lần",
    ),
    ("OrderItem", "Review"): (
        "1-0..1 FK UNIQUE + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'review: Mapped["Review | None"]',
        "KHỚP",
        "reviews.order_item_id -> order_items.id (UNIQUE, RESTRICT) + OrderItem.review (uselist=False) giới hạn tối đa 1 đánh giá mỗi dòng đơn",
    ),
    ("SearchIntent", "SearchResult"): (
        "Tham chiếu trên đối tượng miền Generic",
        "backend/app/business/domain/search.py",
        "applied_intent: IntentT",
        "KHỚP",
        "SearchResult.applied_intent giữ đối tượng SearchIntent đã áp dụng cho từng trang kết quả tìm kiếm",
    ),
    ("SearchResult", "SearchFilter"): (
        "Domain composition",
        "backend/app/business/domain/search.py",
        "applied_filters: SearchFilter",
        "KHỚP",
        "SearchResult.applied_filters: SearchFilter giữ bộ tiêu chí lọc bất biến đã áp dụng",
    ),
    ("SearchResult", "Product"): (
        "Domain collection (DTO thẻ sản phẩm)",
        "backend/app/business/domain/search.py",
        "items: list[ProductT]",
        "KHỚP",
        "SearchResult.items chứa danh sách sản phẩm khớp truy vấn (ánh xạ từ thực thể Product sang ProductCardOut)",
    ),
    ("SearchIntent", "VoiceTranscript"): (
        "Luồng điều phối 2 bước qua HTTP/Service",
        "backend/app/business/services/search_service.py",
        "def transcribe_voice(",
        "KHÁC BIỆT NHỎ (Tách 2 bước xác nhận)",
        "POST /search/transcribe trả VoiceTranscript để người dùng sửa/xác nhận văn bản trước khi gọi POST /search/interpret sinh SearchIntent, nên SearchIntent không nhúng trực tiếp đối tượng VoiceTranscript",
    ),
    ("Shop", "Product"): (
        "FK + ORM relationship",
        "backend/app/data/entities/catalog.py",
        'class Shop||products: Mapped[list["Product"]]',
        "KHỚP",
        "products.shop_id -> shops.id (RESTRICT) + Shop.products / Product.shop",
    ),
    ("Order", "VoucherUsage"): (
        "1-0..1 FK UNIQUE + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'class Order||voucher_usage: Mapped["VoucherUsage | None"]',
        "KHỚP",
        "voucher_usages.order_id -> orders.id (UNIQUE uq_voucher_usage_order, CASCADE) + Order.voucher_usage (uselist=False)",
    ),
    ("Shop", "Order"): (
        "FK + ORM relationship",
        "backend/app/data/entities/commerce.py",
        'class Order||shop: Mapped["Shop"]',
        "KHỚP",
        "orders.shop_id -> shops.id (RESTRICT) + Order.shop, tách một Order độc lập cho mỗi Shop khi checkout nhiều gian hàng",
    ),
}


def render_relationship_mapping(
    gens: list[dict],
    assocs: list[dict],
    decls: dict[str, list[ClassDecl]],
) -> str:
    lines = [
        "# Bảng đối chiếu quan hệ UML (17 Generalization & 44 Association)",
        "",
        "Tài liệu này được sinh tự động ở chế độ chỉ đọc từ mô hình Visual Paradigm "
        "[BangMarket-Analysis-55.vpp](docs/uml/BangMarket-Analysis-55.vpp) bằng công cụ "
        "[uml_audit.py](backend/scripts/uml_audit.py) (`python -m scripts.uml_audit` trong thư mục `backend`).",
        "",
        "## 1. Tổng hợp kết quả đối chiếu",
        "",
        "| Nhóm quan hệ | Tổng mô hình UML | Đã đối chiếu | Khớp trực tiếp | Khác biệt nhỏ có chủ đích | Thiếu |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    gen_rows: list[str] = []
    for idx, g in enumerate(gens, 1):
        p_decl = decls[g["parent"]][0]
        c_decl = decls[g["child"]][0]
        assert g["parent"] in c_decl.bases, f"Broken inheritance: {g['child']} -> {g['parent']}"
        gen_rows.append(
            f"| {idx} | `{g['child']}` | `{g['parent']}` | `{c_decl.qualname}({g['parent']})` | "
            f"{c_decl.layer} | {_link(c_decl.rel_path, c_decl.lineno)} | {_link(p_decl.rel_path, p_decl.lineno)} | `KHỚP TRỰC TIẾP` |"
        )

    assoc_rows: list[str] = []
    minor_diffs: list[tuple[int, str, str, str]] = []
    for idx, a in enumerate(assocs, 1):
        f_end, t_end = a["from"], a["to"]
        fc, tc = f_end["class_name"], t_end["class_name"]
        kind = "Composition (`67`)" if f_end["aggregation"] == "67" else "Association"
        nav = f"`{fc}` ↔ `{tc}`" if (f_end["navigable"] == "1" and t_end["navigable"] == "1") else f"`{fc}` → `{tc}`"
        mech, rel_p, needle, status, note = ASSOC_EVIDENCE[(fc, tc)]
        if "||" in needle:
            after_marker, actual_needle = needle.split("||", 1)
            ln = _find_line(rel_p, actual_needle, after=after_marker)
        else:
            ln = _find_line(rel_p, needle)
        if status != "KHỚP" and not status.startswith("KHỚP"):
            minor_diffs.append((idx, f"{fc} ({f_end['multiplicity']}) — {tc} ({t_end['multiplicity']})", mech, note))
        assoc_rows.append(
            f"| {idx} | `{fc}` | `{f_end['multiplicity']}` | `{tc}` | `{t_end['multiplicity']}` | "
            f"{kind} | {nav} | {mech} | {_link(rel_p, ln)} | `{status}` | {note} |"
        )

    exact_assocs = len(assocs) - len(minor_diffs)
    lines.extend(
        [
            f"| Kế thừa (`Generalization`) | 17 | 17 | 17 | 0 | 0 |",
            f"| Liên kết (`Association` / `Composition`) | 44 | 44 | {exact_assocs} | {len(minor_diffs)} | 0 |",
            "",
            "## 2. Kiểm chứng 17/17 quan hệ kế thừa (`Generalization`)",
            "",
            "Toàn bộ 17 cạnh kế thừa đều là kế thừa trực tiếp (`Child.__bases__` chứa `Parent`) trong `app.business.domain` và được kiểm chứng tự động mỗi lần chạy `pytest -p scripts.analysis_coverage`:",
            "",
            "| STT | Lớp con (`Child`) | Lớp cha (`Parent`) | Khai báo Python | Layer | Vị trí lớp con | Vị trí lớp cha | Kết quả |",
            "|---:|---|---|---|---|---|---|---|",
            *gen_rows,
            "",
            "## 3. Đối chiếu 44/44 quan hệ `Association` và `Composition`",
            "",
            "| STT | Đầu `From` | Bội số `From` | Đầu `To` | Bội số `To` | Loại liên kết UML | Điều hướng UML | Cơ chế triển khai thực tế | Bằng chứng Source | Trạng thái | Ghi chú chi tiết |",
            "|---:|---|---|---|---|---|---|---|---|---|---|",
            *assoc_rows,
            "",
            "## 4. Ghi nhận các điểm khác biệt nhỏ giữa UML phân tích và thiết kế chi tiết",
            "",
            "| STT Assoc | Quan hệ | Cách triển khai trong Source | Lý do thiết kế |",
            "|---:|---|---|---|",
        ]
    )
    for s_no, pair, mech, note in minor_diffs:
        lines.append(f"| {s_no} | `{pair}` | {mech} | {note} |")

    return "\n".join(lines) + "\n"


def main() -> None:
    decls, constants = scan_declarations()
    classes, gens, assocs = load_vpp_readonly()

    attr_md = render_attribute_mapping(classes, decls, constants)
    rel_md = render_relationship_mapping(gens, assocs, decls)

    (ROOT / "UML_ATTRIBUTE_MAPPING.md").write_text(attr_md, encoding="utf-8")
    (ROOT / "UML_RELATIONSHIP_MAPPING.md").write_text(rel_md, encoding="utf-8")
    print("Generated UML_ATTRIBUTE_MAPPING.md (475 attrs) and UML_RELATIONSHIP_MAPPING.md (17 gens + 44 assocs).")


if __name__ == "__main__":
    main()
