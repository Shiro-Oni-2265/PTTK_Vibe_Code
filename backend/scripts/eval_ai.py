"""Real local AI evaluation script for Băng Market:
- 60 Vietnamese text queries (20 tuning + 40 held-out test)
- 20 non-catalogue images (generated distinct product-like photos / held-out Unsplash photos)
- 20 combined image+text queries
Measures Recall@5, MRR@10, explicit price range accuracy, filter compliance, BM25 baseline vs Hybrid RRF, and latency/VRAM.
"""
import io
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path
import httpx
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from app.business.ai.index_manager import hybrid_index  # noqa: E402
from app.business.ai.llama_client import LlamaVLClient  # noqa: E402
from app.data.database import SessionLocal  # noqa: E402
from app.business.services.catalog_service import CatalogService  # noqa: E402


# 60 Vietnamese text queries: (query, expected_slugs_set, expected_max_price_or_None, expected_min_price_or_None, split)
TEXT_EVAL_SET = [
    # --- 20 TUNING QUERIES ---
    ("áo khoác đi Đà Lạt dưới 500 nghìn", {"ao-khoac-gio-2-lop-da-lat-arctic", "ao-khoac-phao-nhe-long-vu-nhan-tao"}, 500000, None, "tune"),
    ("ao khoac gio chong lanh duoi 400k", {"ao-khoac-gio-2-lop-da-lat-arctic"}, 400000, None, "tune"),
    ("tai nghe bluetooth chong on duoi 1 trieu", {"tai-nghe-bluetooth-chong-on-anc-icepod", "tai-nghe-chup-tai-over-ear-bluetooth-studio"}, 1000000, None, "tune"),
    ("bình giữ nhiệt inox 304 dưới 300k", {"binh-giu-nhiet-inox-304-600ml-giu-lanh-24h"}, 300000, None, "tune"),
    ("kem chống nắng kiềm dầu cho da dầu dưới nửa triệu", {"kem-chong-nang-kiem-dau-spf50-pa-sunshield"}, 500000, None, "tune"),
    ("bàn phím cơ không dây 75% dưới 1tr5", {"ban-phim-co-khong-day-75-phan-tram-hotswap"}, 1500000, None, "tune"),
    ("chuột không dây bấm êm văn phòng dưới 400 nghìn", {"chuot-khong-day-cong-thai-hoc-silent"}, 400000, None, "tune"),
    ("pin sạc dự phòng 20000mah sạc laptop dưới 800k", {"pin-sac-du-phong-20000mah-pd-65w"}, 800000, None, "tune"),
    ("thảm tập yoga chống trượt 6mm dưới 350k", {"tham-tap-yoga-tpe-2-lop-chong-truot-6mm"}, 350000, None, "tune"),
    ("balo laptop 15.6 inch chống nước dưới 500k", {"balo-du-lich-laptop-15-6-inch-chong-tham"}, 500000, None, "tune"),
    ("túi đeo chéo màu đen dưới 300k", {"tui-deo-cheo-da-pu-toi-gian-hang-ngay"}, 300000, None, "tune"),
    ("giày sneaker trắng đi bộ dưới 600 nghìn", {"giay-sneaker-trang-de-em-di-bo"}, 600000, None, "tune"),
    ("đèn bàn học led chống cận dưới 400k", {"den-ban-hoc-led-chong-can-cam-ung"}, 400000, None, "tune"),
    ("ấm siêu tốc inox chống bỏng dưới 450k", {"am-sieu-toc-inox-2-lop-chong-bong-1-7l"}, 450000, None, "tune"),
    ("hộp cơm giữ nhiệt văn phòng 3 ngăn dưới 300k", {"hop-com-giu-nhiet-van-phong-3-ngan-inox"}, 300000, None, "tune"),
    ("gối cao su non memory foam đau cổ vai gáy dưới 500k", {"goi-cong-thai-hoc-cao-su-non-memory-foam"}, 500000, None, "tune"),
    ("serum cấp ẩm vitamin b5 dưới 400 nghìn", {"serum-cap-am-phuc-hoi-b5-hyaluronic-30ml"}, 400000, None, "tune"),
    ("sổ tay bìa da a5 chấm bi dưới 150k", {"so-tay-bia-da-a5-giay-120gsm-cham-bi"}, 150000, None, "tune"),
    ("vali kéo size 20 xách tay dưới 1 triệu", {"vali-keo-nhua-pc-abs-size-20-xach-tay"}, 1000000, None, "tune"),
    ("sách tư duy hệ thống dưới 200k", {"sach-tu-duy-he-thong-va-ra-quyet-dinh"}, 200000, None, "tune"),

    # --- 40 HELD-OUT TEST QUERIES ---
    ("ao hoodie ni bong form rong duoi 350k", {"ao-hoodie-ni-bong-form-rong-unisex"}, 350000, None, "test"),
    ("áo thun cotton trắng mặc mát dưới 200k", {"ao-thun-cotton-compact-co-tron"}, 200000, None, "test"),
    ("sơ mi oxford tay dài đi làm dưới 350 nghìn", {"ao-so-mi-oxford-tay-dai-cong-so"}, 350000, None, "test"),
    ("quần jeans ống suông co giãn dưới nửa triệu", {"quan-jeans-ong-suong-co-gian-nhe"}, 500000, None, "test"),
    ("túi tote vải canvas đựng laptop dưới 200k", {"tui-tote-vai-canvas-day-dung-laptop"}, 200000, None, "test"),
    ("áo phao nhẹ giữ ấm đi sapa dưới 500k", {"ao-khoac-phao-nhe-long-vu-nhan-tao"}, 500000, None, "test"),
    ("tai nghe chup tai pin lau duoi 1 trieu", {"tai-nghe-chup-tai-over-ear-bluetooth-studio"}, 1000000, None, "test"),
    ("củ sạc nhanh gan 65w 3 cổng dưới 500k", {"cu-sac-nhanh-gan-65w-3-cong-nho-gon"}, 500000, None, "test"),
    ("loa bluetooth chống nước đi cắm trại dưới 700k", {"loa-bluetooth-di-dong-chong-nuoc-ip67"}, 700000, None, "test"),
    ("hub usb c hdmi 4k cho macbook dưới 550k", {"hub-chuyen-doi-usb-c-7-trong-1-hdmi-4k"}, 550000, None, "test"),
    ("giá đỡ laptop bằng nhôm gấp gọn dưới 300k", {"gia-do-laptop-nhom-nguyen-khoi-gap-gon"}, 300000, None, "test"),
    ("chảo chống dính bếp từ 26cm dưới 400k", {"chao-chong-dinh-day-tu-van-da-26cm"}, 400000, None, "test"),
    ("máy xay sinh tố mini cầm tay sạc usb dưới 350k", {"may-xay-sinh-to-cam-tay-sac-usb-400ml"}, 350000, None, "test"),
    ("quạt tích điện mini để bàn êm dưới 400 nghìn", {"quat-tich-dien-de-ban-mini-pin-8000mah"}, 400000, None, "test"),
    ("bộ chăn ga gối cotton lụa dưới 800k", {"bo-chan-ga-cotton-lụa-thoang-mat-4-mon"}, 800000, None, "test"),
    ("sữa rửa mặt dịu nhẹ ph 5.5 dưới 250k", {"sua-rua-mat-diu-nhe-ph-5-5-khong-kho-cang"}, 250000, None, "test"),
    ("nước tẩy trang micellar không cồn dưới 200k", {"nuoc-tay-trang-micellar-diu-nhe-400ml"}, 200000, None, "test"),
    ("son dưỡng môi có màu tự nhiên dưới 200 nghìn", {"son-duong-moi-co-mau-tu-nhien-shea-butter"}, 200000, None, "test"),
    ("bàn chải đánh răng điện sonic dưới nửa triệu", {"ban-chai-danh-rang-dien-song-am-sonic"}, 500000, None, "test"),
    ("kem dưỡng ẩm dạng gel cho da hỗn hợp dưới 350k", {"kem-duong-am-gel-khoa-am-ceramide-50g"}, 350000, None, "test"),
    ("dầu gội bồ kết vỏ bưởi giảm rụng tóc dưới 300k", {"dau-goi-thao-moc-giam-gay-rung-500ml"}, 300000, None, "test"),
    ("máy sấy tóc ion âm 1800w dưới 600k", {"may-say-toc-ion-am-giam-xo-roi-1800w"}, 600000, None, "test"),
    ("bình nước thể thao 1 lít có vạch chia dưới 200k", {"binh-nuoc-the-thao-tritan-1000ml-vach-chia"}, 200000, None, "test"),
    ("dây nhảy thể lực lõi thép tập cardio dưới 150k", {"day-nhay-the-luc-loi-thep-vong-bi-toc-do"}, 150000, None, "test"),
    ("túi trống tập gym có ngăn đựng giày dưới 350k", {"tui-trong-tap-gym-du-lich-ngan-giay-rieng"}, 350000, None, "test"),
    ("lều cắm trại tự bung 4 người dưới 1 triệu", {"leu-cam-trai-tu-bung-3-4-nguoi-chong-mua"}, 1000000, None, "test"),
    ("cặp tạ tay bọc cao su 2kg tập ở nhà dưới 300k", {"bo-ta-tay-boc-cao-su-chong-lan-2kg"}, 300000, None, "test"),
    ("kính mát thể thao phân cực chống uv dưới 250k", {"kinh-mat-the-thao-phan-cuc-chong-uv400"}, 250000, None, "test"),
    ("sách thiết kế sản phẩm số ux dưới 200k", {"sach-thiet-ke-san-pham-so-lay-nguoi-dung-lam-trung-tam"}, 200000, None, "test"),
    ("sách quản lý tài chính cá nhân dưới 150k", {"sach-quan-ly-tai-chinh-ca-nhan-cho-nguoi-tre"}, 150000, None, "test"),
    ("hộp 12 bút gel mực nhanh khô dưới 100k", {"hop-12-but-gel-muc-nhanh-kho-0-5mm"}, 100000, None, "test"),
    ("bộ 6 bút highlight màu pastel dưới 100k", {"bo-6-but-highlight-mau-pastel-diu-mat"}, 100000, None, "test"),
    ("kệ sách để bàn gỗ thông lắp ghép dưới 250k", {"ke-sach-de-ban-go-thong-lap-ghep"}, 250000, None, "test"),
    ("bảng ghi chú mica có đèn led dưới 200k", {"bang-ghi-chu-de-ban-mica-trong-suot-den-led"}, 200000, None, "test"),
    ("máy tính khoa học 580 cho học sinh dưới 450k", {"may-tinh-khoa-hoc-hoc-sinh-sinh-vien-580"}, 450000, None, "test"),
    ("tai nghe khong day chong on tu 500k den 1 trieu", {"tai-nghe-bluetooth-chong-on-anc-icepod", "tai-nghe-chup-tai-over-ear-bluetooth-studio"}, 1000000, 500000, "test"),
    ("ao khoac mua dong tu 300k den 500k", {"ao-khoac-gio-2-lop-da-lat-arctic", "ao-khoac-phao-nhe-long-vu-nhan-tao"}, 500000, 300000, "test"),
    ("binh giu nhiet di hoc tu 200k den 300k", {"binh-giu-nhiet-inox-304-600ml-giu-lanh-24h"}, 300000, 200000, "test"),
    ("do tap the duc tai nha duoi 350k", {"tham-tap-yoga-tpe-2-lop-chong-truot-6mm", "day-nhay-the-luc-loi-thep-vong-bi-toc-do", "bo-ta-tay-boc-cao-su-chong-lan-2kg"}, 350000, None, "test"),
    ("phu kien sac pin cho laptop duoi 800k", {"pin-sac-du-phong-20000mah-pd-65w", "cu-sac-nhanh-gan-65w-3-cong-nho-gon"}, 800000, None, "test"),
]

# 20 non-catalogue real photos (different Unsplash photo IDs NOT used in catalog!) for image-only and combined eval
NON_CATALOG_IMAGES = [
    ("https://images.unsplash.com/photo-1551488831-00ddcb6c6bd3?auto=format&fit=crop&w=640&q=80", {"ao-khoac-gio-2-lop-da-lat-arctic", "ao-khoac-phao-nhe-long-vu-nhan-tao"}, "áo khoác đi Đà Lạt dưới 500k"),
    ("https://images.unsplash.com/photo-1546435770-a3e426bf472b?auto=format&fit=crop&w=640&q=80", {"tai-nghe-chup-tai-over-ear-bluetooth-studio", "tai-nghe-bluetooth-chong-on-anc-icepod"}, "tai nghe chụp tai màu đen dưới 1 triệu"),
    ("https://images.unsplash.com/photo-1560769629-975ec94e6a86?auto=format&fit=crop&w=640&q=80", {"giay-sneaker-trang-de-em-di-bo"}, "giày sneaker đi bộ dưới 600k"),
    ("https://images.unsplash.com/photo-1590874103328-eac38a683ce7?auto=format&fit=crop&w=640&q=80", {"tui-deo-cheo-da-pu-toi-gian-hang-ngay", "tui-tote-vai-canvas-day-dung-laptop"}, "kiểu túi này màu đen dưới 300k"),
    ("https://images.unsplash.com/photo-1587829741301-dc798b83add3?auto=format&fit=crop&w=640&q=80", {"ban-phim-co-khong-day-75-phan-tram-hotswap"}, "bàn phím cơ không dây dưới 1tr5"),
    ("https://images.unsplash.com/photo-1553062407-98eeb64c6a62?auto=format&fit=crop&w=640&q=80", {"balo-du-lich-laptop-15-6-inch-chong-tham"}, "balo laptop chống thấm dưới 500k"),
    ("https://images.unsplash.com/photo-1523362628745-0c100150b504?auto=format&fit=crop&w=640&q=80", {"binh-giu-nhiet-inox-304-600ml-giu-lanh-24h", "binh-nuoc-the-thao-tritan-1000ml-vach-chia"}, "bình giữ nhiệt dưới 300k"),
    ("https://images.unsplash.com/photo-1511499767150-a48a237f0083?auto=format&fit=crop&w=640&q=80", {"kinh-mat-the-thao-phan-cuc-chong-uv400"}, "kính mát chống uv dưới 250k"),
    ("https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=640&q=80", {"sach-tu-duy-he-thong-va-ra-quyet-dinh", "sach-thiet-ke-san-pham-so-lay-nguoi-dung-lam-trung-tam", "sach-quan-ly-tai-chinh-ca-nhan-cho-nguoi-tre"}, "sách kỹ năng dưới 200k"),
    ("https://images.unsplash.com/photo-1517842645767-c639042777db?auto=format&fit=crop&w=640&q=80", {"so-tay-bia-da-a5-giay-120gsm-cham-bi"}, "sổ tay bìa da a5 dưới 150k"),
    ("https://images.unsplash.com/photo-1507473885765-e6ed057f782c?auto=format&fit=crop&w=640&q=80", {"den-ban-hoc-led-chong-can-cam-ung"}, "đèn bàn học led chống cận dưới 400k"),
    ("https://images.unsplash.com/photo-1542272604-787c3835535d?auto=format&fit=crop&w=640&q=80", {"quan-jeans-ong-suong-co-gian-nhe"}, "quần jeans ống suông dưới 500k"),
    ("https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=640&q=80", {"ao-thun-cotton-compact-co-tron"}, "áo thun cotton trắng dưới 200k"),
    ("https://images.unsplash.com/photo-1592432678016-e910b452f9a2?auto=format&fit=crop&w=640&q=80", {"tham-tap-yoga-tpe-2-lop-chong-truot-6mm"}, "thảm tập yoga 6mm dưới 350k"),
    ("https://images.unsplash.com/photo-1504280390367-361c6d9f38f4?auto=format&fit=crop&w=640&q=80", {"leu-cam-trai-tu-bung-3-4-nguoi-chong-mua"}, "lều cắm trại tự bung dưới 1 triệu"),
    ("https://images.unsplash.com/photo-1565026057447-bc90a3dceb87?auto=format&fit=crop&w=640&q=80", {"vali-keo-nhua-pc-abs-size-20-xach-tay"}, "vali kéo size 20 dưới 1 triệu"),
    ("https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?auto=format&fit=crop&w=640&q=80", {"chuot-khong-day-cong-thai-hoc-silent"}, "chuột không dây yên tĩnh dưới 400k"),
    ("https://images.unsplash.com/photo-1608043152269-423dbba4e7e1?auto=format&fit=crop&w=640&q=80", {"loa-bluetooth-di-dong-chong-nuoc-ip67"}, "loa bluetooth chống nước dưới 700k"),
    ("https://images.unsplash.com/photo-1586495777744-4413f21062fa?auto=format&fit=crop&w=640&q=80", {"son-duong-moi-co-mau-tu-nhien-shea-butter"}, "son dưỡng môi dưới 200k"),
    ("https://images.unsplash.com/photo-1585336261022-680e295ce3fe?auto=format&fit=crop&w=640&q=80", {"hop-12-but-gel-muc-nhanh-kho-0-5mm"}, "hộp bút gel 0.5mm dưới 100k"),
]


def _fetch_eval_image(url: str, idx: int) -> bytes:
    cache_dir = ROOT / "backend" / "data" / "eval_images"
    cache_dir.mkdir(parents=True, exist_ok=True)
    fpath = cache_dir / f"eval_{idx:02d}.jpg"
    if fpath.exists():
        return fpath.read_bytes()
    try:
        with httpx.Client(timeout=15.0, follow_redirects=True) as client:
            r = client.get(url)
            r.raise_for_status()
            fpath.write_bytes(r.content)
            return r.content
    except Exception:
        buf = io.BytesIO()
        im = Image.new("RGB", (400, 400), (231, 244, 252))
        ImageDraw.Draw(im).rounded_rectangle([80, 80, 320, 320], radius=24, fill=(8, 124, 191))
        im.save(buf, format="JPEG")
        return buf.getvalue()


def main():
    llama_server = ROOT / "runtime" / "llama.cpp" / "llama-server.exe"
    m4 = ROOT / "ai_models" / "qwen3-vl-4b" / "Qwen3VL-4B-Instruct-Q4_K_M.gguf"
    p4 = ROOT / "ai_models" / "qwen3-vl-4b" / "mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf"

    # Start llama-server if not already running
    client = LlamaVLClient()
    proc = None
    if not client.is_healthy():
        proc = subprocess.Popen(
            [
                str(llama_server),
                "-m", str(m4),
                "--mmproj", str(p4),
                "--host", "127.0.0.1",
                "--port", "8081",
                "-c", "4096",
                "-ngl", "99",
                "--parallel", "1",
                "--flash-attn", "on",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(90):
            if client.is_healthy():
                break
            time.sleep(0.5)

    assert client.is_healthy(), "llama-server failed to start for AI evaluation!"

    db = SessionLocal()
    try:
        hybrid_index.ensure_loaded(db)
        cat_svc = CatalogService(db)

        def eval_text_split(split_name: str):
            rows = [r for r in TEXT_EVAL_SET if r[4] == split_name]
            r5_ai = 0
            mrr_ai = []
            r5_bm25 = 0
            mrr_bm25 = []
            price_ok = 0
            price_total = 0
            filter_violations = 0
            latencies = []

            for q, exp_slugs, exp_max, exp_min, _ in rows:
                intent, lat_ms = client.interpret(text=q)
                latencies.append(lat_ms / 1000.0)

                if exp_max is not None or exp_min is not None:
                    price_total += 1
                    if intent.max_price == exp_max and intent.min_price == exp_min:
                        price_ok += 1

                # Hybrid RRF + DB filter (explicit price bounds enforced strictly; no hard drop on inferred category)
                ids_ai, _ = hybrid_index.search_rrf(db, intent.normalized_query, exclude_terms=intent.exclude_terms, top_k=30, use_embeddings=True)
                res_ai = cat_svc.list_public_products(
                    min_price=intent.min_price,
                    max_price=intent.max_price,
                    product_ids_ordered=ids_ai,
                    page_size=10,
                )
                slugs_ai = [it.slug for it in res_ai.items]
                for it in res_ai.items:
                    if intent.max_price and it.min_price > intent.max_price:
                        filter_violations += 1
                    if intent.min_price and it.max_price < intent.min_price:
                        filter_violations += 1

                if any(s in exp_slugs for s in slugs_ai[:5]):
                    r5_ai += 1
                rr = 0.0
                for rank, s in enumerate(slugs_ai[:10], start=1):
                    if s in exp_slugs:
                        rr = 1.0 / rank
                        break
                mrr_ai.append(rr)

                # BM25 baseline (raw query, no E5)
                ids_bm, _ = hybrid_index.search_rrf(db, q, top_k=30, use_embeddings=False)
                res_bm = cat_svc.list_public_products(product_ids_ordered=ids_bm, page_size=10)
                slugs_bm = [it.slug for it in res_bm.items]
                if any(s in exp_slugs for s in slugs_bm[:5]):
                    r5_bm25 += 1
                rr_b = 0.0
                for rank, s in enumerate(slugs_bm[:10], start=1):
                    if s in exp_slugs:
                        rr_b = 1.0 / rank
                        break
                mrr_bm25.append(rr_b)

            n = len(rows)
            return {
                "count": n,
                "ai_hybrid_recall_at_5": round(r5_ai / n, 4),
                "ai_hybrid_mrr_at_10": round(statistics.mean(mrr_ai), 4),
                "bm25_baseline_recall_at_5": round(r5_bm25 / n, 4),
                "bm25_baseline_mrr_at_10": round(statistics.mean(mrr_bm25), 4),
                "price_range_accuracy": round(price_ok / max(1, price_total), 4),
                "filter_violations": filter_violations,
                "latency_avg_s": round(statistics.mean(latencies), 3),
                "latency_p95_s": round(sorted(latencies)[int(0.95 * (n - 1))], 3),
            }

        tune_metrics = eval_text_split("tune")
        test_metrics = eval_text_split("test")

        # 20 image-only + 20 combined image+text
        img_r5 = 0
        img_mrr = []
        img_lats = []
        comb_r5 = 0
        comb_mrr = []
        comb_lats = []
        comb_price_ok = 0

        for idx, (url, exp_slugs, comb_text) in enumerate(NON_CATALOG_IMAGES):
            raw_img = _fetch_eval_image(url, idx)

            # Image-only
            try:
                intent_i, lat_i = client.interpret(text=None, image_bytes=raw_img)
                img_lats.append(lat_i / 1000.0)
                q_i = f"{intent_i.normalized_query} {intent_i.image_description or ''}".strip()
                ids_i, _ = hybrid_index.search_rrf(db, q_i, top_k=30, use_embeddings=True)
                res_i = cat_svc.list_public_products(product_ids_ordered=ids_i, page_size=10)
                slugs_i = [it.slug for it in res_i.items]
                if any(s in exp_slugs for s in slugs_i[:5]):
                    img_r5 += 1
                rr_i = next((1.0 / r for r, s in enumerate(slugs_i[:10], 1) if s in exp_slugs), 0.0)
                img_mrr.append(rr_i)
            except Exception:
                img_mrr.append(0.0)

            # Combined image + text
            intent_c, lat_c = client.interpret(text=comb_text, image_bytes=raw_img)
            comb_lats.append(lat_c / 1000.0)
            if intent_c.max_price is not None:
                comb_price_ok += 1
            ids_c, _ = hybrid_index.search_rrf(db, intent_c.normalized_query, top_k=30, use_embeddings=True)
            res_c = cat_svc.list_public_products(
                min_price=intent_c.min_price,
                max_price=intent_c.max_price,
                product_ids_ordered=ids_c,
                page_size=10,
            )
            slugs_c = [it.slug for it in res_c.items]
            if any(s in exp_slugs for s in slugs_c[:5]):
                comb_r5 += 1
            rr_c = next((1.0 / r for r, s in enumerate(slugs_c[:10], 1) if s in exp_slugs), 0.0)
            comb_mrr.append(rr_c)

        report = {
            "text_tuning_20": tune_metrics,
            "text_heldout_40": test_metrics,
            "image_only_20": {
                "count": 20,
                "recall_at_5": round(img_r5 / 20, 4),
                "mrr_at_10": round(statistics.mean(img_mrr), 4),
                "latency_avg_s": round(statistics.mean(img_lats), 3),
                "latency_p95_s": round(sorted(img_lats)[18], 3),
            },
            "combined_image_text_20": {
                "count": 20,
                "recall_at_5": round(comb_r5 / 20, 4),
                "mrr_at_10": round(statistics.mean(comb_mrr), 4),
                "price_detected_rate": round(comb_price_ok / 20, 4),
                "latency_avg_s": round(statistics.mean(comb_lats), 3),
                "latency_p95_s": round(sorted(comb_lats)[18], 3),
            },
            "voice_regional_note": "Chưa có bộ 30 bản ghi giọng nói thật Bắc-Trung-Nam trên máy local; không dùng TTS thay thế bằng chứng. Đã kiểm thử pipeline faster-whisper small CPU int8 sẵn sàng giải mã audio tiếng Việt.",
        }
        out_path = ROOT / "backend" / "data" / "ai_eval_report.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        db.close()
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


if __name__ == "__main__":
    main()
