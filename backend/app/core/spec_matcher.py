"""Pure-Python deterministic specification matcher shared by SQLite SKU filters and search."""
import re
import unicodedata


SPEC_FILTER_ALIASES: dict[str, tuple[str, ...]] = {
    "size": ("size", "Kích cỡ", "Cỡ", "Cỡ giày"),
    "color": ("color", "Màu sắc", "Màu"),
    "ram": ("ram", "RAM"),
    "storage": ("storage", "Dung lượng", "Ổ cứng", "Dung lượng SSD"),
    "os": ("os", "Hệ điều hành"),
    "connection_type": ("connection_type", "Kiểu kết nối", "Kết nối"),
    "author": ("author", "Tác giả"),
    "isbn": ("isbn", "ISBN", "Mã ISBN"),
    "material": ("material", "Chất liệu", "Chất liệu đế", "sole_material"),
    "warranty_months": ("warranty_months", "Bảo hành", "Bảo hành (tháng)"),
    "screen_size": ("screen_size", "Màn hình"),
    "standby_days": ("standby_days", "Thời gian chờ", "Pin chờ"),
}

_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _canon, _aliases in SPEC_FILTER_ALIASES.items():
    _ALIAS_TO_CANONICAL[_canon.lower()] = _canon
    for _al in _aliases:
        _ALIAS_TO_CANONICAL[_al.lower()] = _canon


def canonical_spec_key(raw_key: str) -> tuple[str, tuple[str, ...]]:
    clean = (raw_key or "").strip()
    canon = _ALIAS_TO_CANONICAL.get(clean.lower())
    if canon:
        return canon, SPEC_FILTER_ALIASES[canon]
    return "text", (clean,)


def _strip_vi(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def _extract_capacity_mb_tokens(raw: str) -> set[int]:
    """Extract normalized capacity values in MiB (e.g. '16GB' -> 16384, '1TB' -> 1048576, '512 MB' -> 512)."""
    s = raw.strip().lower().replace(",", ".")
    tokens: set[int] = set()
    for m in re.finditer(r"(?<![0-9a-z])(\d+(?:\.\d+)?)\s*(tb|gb|mb)\b", s):
        num = float(m.group(1))
        unit = m.group(2)
        mult = 1024 * 1024 if unit == "tb" else (1024 if unit == "gb" else 1)
        tokens.add(int(round(num * mult)))
    if not tokens and re.fullmatch(r"\d+", s):
        # Bare integer query like "16" defaults to GB
        tokens.add(int(s) * 1024)
    return tokens


def _normalize_size_token(token: str) -> str:
    t = token.strip().lower()
    t = re.sub(r"^(?:size|cỡ|co|kích cỡ|kich co)\s*[:\-]?\s*", "", t).strip()
    return t


def _extract_size_tokens(raw: str) -> set[str]:
    parts = re.split(r"[,/;|]+", raw)
    out: set[str] = set()
    for p in parts:
        clean = _normalize_size_token(p)
        if not clean:
            continue
        # Handle whitespace-separated discrete size lists like "S M L XL" or "39 40 41"
        sub = clean.split()
        if len(sub) > 1 and all(
            re.fullmatch(r"(?:\d{1,2}(?:\.5)?|xxs|xs|s|m|l|xl|xxl|2xl|3xl|4xl|freesize)", tok)
            for tok in sub
        ):
            out.update(sub)
        else:
            out.add(clean)
    return out


def _normalize_isbn(raw: str) -> str:
    return re.sub(r"[\s\-\.]", "", raw.strip()).lower()


def _match_versioned_name(candidate: str, query: str) -> bool:
    cand_norm = _strip_vi(candidate)
    q_norm = _strip_vi(query).strip()
    if not q_norm:
        return False
    # Split candidate on '/' or ',' when multiple options are listed (e.g. "Android 15 / iOS 18", "Bluetooth 5.3 / USB-C")
    segments = [seg.strip() for seg in re.split(r"[/,;]+", cand_norm) if seg.strip()] or [cand_norm]
    q_tokens = re.findall(r"[a-z0-9]+(?:\.[0-9]+)*", q_norm)
    if not q_tokens:
        return False
    for seg in segments:
        seg_tokens = set(re.findall(r"[a-z0-9]+(?:\.[0-9]+)*", seg))
        # Every token (including version numbers like '15', '18', '5.3') must match as a discrete token
        if all(qt in seg_tokens for qt in q_tokens):
            return True
    return False


def bm_spec_match(kind: str | None, candidate: str | None, target: str | None) -> int:
    """Return 1 if candidate satisfies target under canonical spec rules, else 0."""
    if candidate is None or target is None:
        return 0
    cand_str = str(candidate).strip()
    targ_str = str(target).strip()
    if not cand_str or not targ_str:
        return 0

    k = (kind or "text").strip().lower()
    if k in ("ram", "storage"):
        cand_caps = _extract_capacity_mb_tokens(cand_str)
        targ_caps = _extract_capacity_mb_tokens(targ_str)
        if targ_caps and cand_caps:
            return 1 if bool(cand_caps & targ_caps) else 0
        return 1 if cand_str.lower() == targ_str.lower() else 0

    if k == "size":
        cand_sizes = _extract_size_tokens(cand_str)
        targ_sizes = _extract_size_tokens(targ_str)
        if not targ_sizes:
            return 0
        return 1 if bool(cand_sizes & targ_sizes) else 0

    if k == "isbn":
        c_isbn = _normalize_isbn(cand_str)
        t_isbn = _normalize_isbn(targ_str)
        return 1 if (c_isbn and c_isbn == t_isbn) else 0

    if k in ("os", "connection_type"):
        return 1 if _match_versioned_name(cand_str, targ_str) else 0

    # Text attributes (author, material, color, warranty, general text)
    c_low = cand_str.lower()
    t_low = targ_str.lower()
    if t_low in c_low:
        return 1
    return 1 if _strip_vi(targ_str) in _strip_vi(cand_str) else 0
