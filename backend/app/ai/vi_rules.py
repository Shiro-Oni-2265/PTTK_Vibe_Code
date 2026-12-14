import re
import unicodedata
from typing import Any

from app.schemas.ai_search import SearchIntent


CATEGORY_KEYWORDS: dict[str, list[str]] = {
    "thoi-trang": [
        "ao", "quan", "vay", "dam", "ao khoac", "hoodie", "giay", "dep", "tui", "tui xach",
        "balo", "vi", "mu", "non", "thoi trang", "da lat", "mac", "giu am", "jeans", "so mi",
        "polo", "sneaker", "the thao", "kinh mat",
    ],
    "dien-tu-phu-kien": [
        "tai nghe", "chuot", "ban phim", "loa", "sac", "cap sac", "pin du phong", "webcam",
        "hub", "usb", "bluetooth", "dien thoai", "laptop", "phu kien", "cong nghe", "may tinh",
        "ssd", "den ban", "gia do",
    ],
    "nha-cua-doi-song": [
        "binh giu nhiet", "ly", "coc", "noi", "chao", "bep", "den ngu", "goi", "chan",
        "men", "hop com", "ke", "may xay", "am sieu toc", "gia dung", "nha cua", "phong ngu",
        "quat", "may loc", "khan",
    ],
    "sac-dep-cham-soc": [
        "kem chong nang", "sua rua mat", "serum", "toner", "son", "nuoc hoa", "dau goi",
        "sua tam", "duong am", "tay trang", "mat na", "my pham", "cham soc da", "ban chai dien",
    ],
    "the-thao-du-lich": [
        "tham tap", "yoga", "ta tay", "day nhay", "vali", "leu", "cam trai", "binh nuoc",
        "tui du lich", "gang tay", "vot", "cau long", "chay bo", "the thao", "du lich", "ngoai troi",
    ],
    "sach-van-phong-pham": [
        "sach", "so tay", "but", "vo", "giay note", "kep tai lieu", "bang viet", "van phong pham",
        "hoc tap", "ghi chu", "truyen", "ky nang", "kinh te", "lich", "balo hoc sinh",
    ],
}

COLOR_MAP: dict[str, str] = {
    "den": "Đen",
    "trang": "Trắng",
    "xanh duong": "Xanh dương",
    "xanh navy": "Xanh navy",
    "xanh la": "Xanh lá",
    "xanh": "Xanh",
    "do": "Đỏ",
    "hong": "Hồng",
    "vang": "Vàng",
    "nau": "Nâu",
    "xam": "Xám",
    "ghi": "Xám",
    "be": "Be",
    "kem": "Kem",
    "tim": "Tím",
    "cam": "Cam",
    "bac": "Bạc",
}


def strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def _parse_vn_amount(raw: str) -> int | None:
    s = strip_accents(raw).strip().replace(",", ".")
    s = re.sub(r"\s*(?:dong|vnd|d)$", "", s)
    if s == "nua trieu":
        return 500_000
    s = re.sub(r"\s+ruoi$", "5", s)
    # Pattern like 1tr5 or 1 trieu 5 or 1.5tr
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(?:trieu|tr)\s*(\d)?$", s)
    if m:
        val = float(m.group(1)) * 1_000_000
        if m.group(2):
            val += int(m.group(2)) * 100_000
        return int(round(val))
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(?:k|nghin|ngan)$", s)
    if m:
        return int(round(float(m.group(1)) * 1_000))
    m = re.match(r"^(\d{1,3}(?:\.\d{3})+|\d{4,12})\s*(?:d|vnd|dong)?$", s)
    if m:
        digits = m.group(1).replace(".", "")
        return int(digits)
    return None


def extract_price_bounds_vi(text: str) -> tuple[int | None, int | None, str]:
    """Extract explicit Vietnamese price range (min_price, max_price) and return cleaned text."""
    norm = strip_accents(text)
    min_p: int | None = None
    max_p: int | None = None
    cleaned = norm

    # Long units must precede their prefixes ("trieu" before "tr", "dong" before "d").
    amt = (
        r"(?<!\w)(?:nua\s+trieu|\d{1,6}(?:[.,]\d{1,3})?\s*(?:trieu|tr)(?:\s*(?:\d|ruoi))?"
        r"|\d{1,6}(?:[.,]\d{1,3})?\s*(?:k|nghin|ngan)|\d{1,3}(?:[.,]\d{3}){1,3}|\d{4,12})"
        r"(?:\s*(?:dong|vnd|d))?(?!\w)"
    )

    # Range: "tu X den Y" / "X - Y" / "trong khoang X den Y"
    range_pat = rf"(?:\btu|\btrong khoang|\bkhoang)?\s*({amt})\s*(?:den|toi|[-–~])\s*({amt})"
    m = re.search(range_pat, cleaned)
    if m:
        v1 = _parse_vn_amount(m.group(1))
        v2 = _parse_vn_amount(m.group(2))
        if v1 and v2:
            min_p, max_p = min(v1, v2), max(v1, v2)
            cleaned = cleaned[: m.start()] + " " + cleaned[m.end() :]
            return min_p, max_p, re.sub(r"\s+", " ", cleaned).strip()

    # Max: "duoi X", "<= X", "khong qua X", "toi da X", "tam X tro xuong"
    max_pat = rf"(?:duoi|khong qua|toi da|<=|<|nho hon|re hon|tam|ngan sach|gia duoi)\s*({amt})(?:\s*tro xuong)?"
    m = re.search(max_pat, cleaned)
    if m:
        v = _parse_vn_amount(m.group(1))
        if v:
            max_p = v
            cleaned = cleaned[: m.start()] + " " + cleaned[m.end() :]

    # Min: "tren X", "tu X tro len", ">= X", "toi thieu X"
    min_pat = rf"(?:tren|>=|>|lon hon|toi thieu|tu)\s*({amt})(?:\s*tro len)?"
    m = re.search(min_pat, cleaned)
    if m:
        v = _parse_vn_amount(m.group(1))
        if v:
            min_p = v
            cleaned = cleaned[: m.start()] + " " + cleaned[m.end() :]

    # Standalone "X tro xuong"
    if max_p is None:
        m = re.search(rf"({amt})\s*tro xuong", cleaned)
        if m:
            v = _parse_vn_amount(m.group(1))
            if v:
                max_p = v
                cleaned = cleaned[: m.start()] + " " + cleaned[m.end() :]

    if min_p is None:
        m = re.search(rf"({amt})\s*tro len\b", cleaned)
        if m:
            min_p = _parse_vn_amount(m.group(1))
            cleaned = cleaned[:m.start()] + " " + cleaned[m.end():]

    return min_p, max_p, re.sub(r"\s+", " ", cleaned).strip()


def rule_parse_intent(text: str, source: str = "rule_fallback", fallback_notice: str | None = None) -> SearchIntent:
    min_p, max_p, cleaned = extract_price_bounds_vi(text)
    # Keep exclusions out of the positive search and price ranges out of color detection.
    exclusion = r"\b(?:khong lay|khong can|tru|bo qua)\s+(.+?)(?=,|;|\b(?:khong lay|khong can|tru|bo qua)\b|$)"
    excludes = list(dict.fromkeys(m.group(1).strip() for m in re.finditer(exclusion, cleaned)))
    norm = re.sub(exclusion, " ", cleaned).strip(" ,;")
    norm = re.sub(r"^(?:toi muon|toi can|cho minh|minh muon|minh can|tim|mua)\s+", "", norm)
    norm = re.sub(r"^(?:tim|mua)\s+", "", norm)

    # Detect category
    cat_slug = None
    best_hits = 0
    for slug, kws in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in kws if re.search(rf"(?:^|\b){re.escape(kw)}(?:\b|$)", norm))
        if hits > best_hits:
            best_hits = hits
            cat_slug = slug

    # Detect color attribute
    attrs: dict[str, str] = {}
    # Accents distinguish "đèn" from "đen", "tìm" from "tím", and "đồ" from "đỏ".
    for key, label in COLOR_MAP.items():
        explicit = re.search(rf"\bmau\s+{re.escape(key)}\b", norm)
        if explicit or (re.search(rf"\b{re.escape(key)}\b", norm)
                        and re.search(rf"\b{re.escape(label.lower())}\b", text.lower())
                        and not (key == "kem" and norm.startswith("kem "))):
            attrs["Màu sắc"] = label
            break

    # Synonym expansion for normalized query
    q_norm = norm
    if "da lat" in norm and "ao" in norm:
        q_norm = f"{q_norm} ao khoac giu am"

    return SearchIntent(
        normalized_query=q_norm.strip(),
        category_slug=cat_slug,
        attributes=attrs,
        min_price=min_p,
        max_price=max_p,
        exclude_terms=excludes,
        source=source,
        fallback_notice=fallback_notice,
    )


def build_intent_chips(intent: SearchIntent) -> list[dict[str, Any]]:
    chips: list[dict[str, Any]] = []
    if intent.normalized_query:
        chips.append({"key": "query", "label": f"Từ khóa: {intent.normalized_query}", "value": intent.normalized_query})
    if intent.category_slug:
        cat_names = {
            "thoi-trang": "Thời trang",
            "dien-tu-phu-kien": "Điện tử & Phụ kiện",
            "nha-cua-doi-song": "Nhà cửa & Đời sống",
            "sac-dep-cham-soc": "Sắc đẹp & Chăm sóc",
            "the-thao-du-lich": "Thể thao & Du lịch",
            "sach-van-phong-pham": "Sách & Văn phòng phẩm",
        }
        chips.append({
            "key": "category_slug",
            "label": f"Danh mục: {cat_names.get(intent.category_slug, intent.category_slug)}",
            "value": intent.category_slug,
        })
    for k, v in intent.attributes.items():
        chips.append({"key": f"attr:{k}", "label": f"{k}: {v}", "value": v})
    if intent.min_price is not None:
        chips.append({"key": "min_price", "label": f"Giá từ {intent.min_price:,}₫".replace(",", "."), "value": intent.min_price})
    if intent.max_price is not None:
        chips.append({"key": "max_price", "label": f"Dưới {intent.max_price:,}₫".replace(",", "."), "value": intent.max_price})
    for ex in intent.exclude_terms:
        chips.append({"key": f"exclude:{ex}", "label": f"Loại trừ: {ex}", "value": ex})
    return chips
