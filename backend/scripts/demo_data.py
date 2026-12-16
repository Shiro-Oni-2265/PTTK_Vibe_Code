"""Full-scale Vietnamese marketplace fixtures for offline defense and demo."""
import json
import random
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.business.domain.cart_order import Order as DomainOrder
from app.business.domain.products import build_product_domain
from app.core.config import settings
from app.core.security import hash_password
from app.core.time_utils import utc_now
from app.data.entities.catalog import (
    Category,
    InventoryAdjustment,
    Product,
    ProductImage,
    ProductVariant,
    Shop,
    VariantPriceHistory,
)
from app.data.entities.commerce import (
    AuditLog,
    CartItem,
    CheckoutGroup,
    Order,
    OrderItem,
    PaymentAttemptRecord,
    PaymentEvent,
    PaymentRecord,
    Refund,
    ReturnItem,
    ReturnRequest,
    Review,
    Settlement,
    ShipmentEvent,
    ShipmentRecord,
    SupportMessage,
    SupportTicket,
    Voucher,
    VoucherUsage,
)
from app.data.entities.user import Address, User
from scripts.seed_data import PRODUCTS

DEMO_DATA_VERSION = "2026-12-v3"
ROOT = Path(__file__).resolve().parents[2]
CATALOG_PRODUCTS_DIR = ROOT / "backend" / "static" / "catalog" / "products"

EXTRA_SHOPS = [
    ("seller5", "Trần Mai Chi", "may-studio", "Mây Studio", "Đà Nẵng", "approved", "Thời trang dạo phố, áo khoác và phụ kiện phối đồ thanh lịch.", "/static/catalog/shops/bac-cuc-fashion.jpg", "/static/catalog/banners/hero-main.jpg"),
    ("seller6", "Lê Gia Minh", "goc-lam-viec", "Góc Làm Việc", "Hà Nội", "approved", "Phụ kiện công nghệ, bàn phím cơ, laptop và thiết bị làm việc hiệu suất cao.", "/static/catalog/shops/bang-tech-official.jpg", "/static/catalog/banners/hero-side-1.jpg"),
    ("seller7", "Phan Thảo Vy", "nha-moc", "Nhà Mộc", "Cần Thơ", "approved", "Đồ gia dụng căn hộ, đồ bếp giữ nhiệt và văn phòng phẩm tối giản.", "/static/catalog/shops/to-am-xanh-home.jpg", "/static/catalog/banners/hero-side-2.jpg"),
    ("seller8", "Lý Minh Hà", "nang-mai", "Nắng Mai", "TP. Hồ Chí Minh", "approved", "Mỹ phẩm chăm sóc da dịu nhẹ và dụng cụ luyện tập mỗi ngày.", "/static/catalog/shops/suong-mai-beauty-sport.jpg", "/static/catalog/banners/hero-main.jpg"),
    ("seller9", "Võ Tuấn Kiệt", "pho-cong-nghe", "Phố Công Nghệ", "TP. Hồ Chí Minh", "approved", "Chuyên laptop ultrabook, smartphone 5G và thiết bị âm thanh chính hãng.", "/static/catalog/shops/bang-tech-official.jpg", "/static/catalog/banners/hero-side-1.jpg"),
    ("seller10", "Nguyễn Thị Thu Hằng", "sach-phuong-nam", "Sách Phương Nam", "TP. Hồ Chí Minh", "approved", "Sách kỹ năng, quản trị, công nghệ và văn phòng phẩm cao cấp.", "/static/catalog/products/sach-tu-duy-he-thong-va-ra-quyet-dinh-1.jpg", "/static/catalog/banners/hero-side-2.jpg"),
    ("seller11", "Đặng Văn Hùng", "giay-viet-active", "Giày Việt Active", "Hà Nội", "approved", "Giày thể thao, sneaker chạy bộ và giày đi học bền nhẹ.", "/static/catalog/products/giay-sneaker-trang-de-em-di-bo-1.jpg", "/static/catalog/banners/hero-main.jpg"),
    ("seller12", "Bùi Ngọc Ánh", "bep-nha-xanh", "Bếp Nhà Xanh", "Đà Nẵng", "approved", "Chảo đáy từ, ấm siêu tốc, hộp cơm và thiết bị bếp an toàn.", "/static/catalog/products/chao-chong-dinh-day-tu-van-da-26cm-1.jpg", "/static/catalog/banners/hero-side-1.jpg"),
    ("seller13", "Huỳnh Tấn Phát", "di-dong-bang-viet", "Di Động Băng Việt", "TP. Hồ Chí Minh", "approved", "Smartphone, máy tính bảng, điện thoại phổ thông và phụ kiện sạc nhanh.", "/static/catalog/products/pin-sac-du-phong-20000mah-pd-65w-1.jpg", "/static/catalog/banners/hero-side-2.jpg"),
    ("seller14", "Trương Thanh Phong", "the-thao-dinh-cao", "Thể Thao Đỉnh Cao", "Hải Phòng", "approved", "Lều cắm trại, balo dã ngoại, thảm yoga và kính thể thao UV400.", "/static/catalog/products/tham-tap-yoga-tpe-2-lop-chong-truot-6mm-1.jpg", "/static/catalog/banners/hero-main.jpg"),
    ("seller15", "Lâm Bảo Trâm", "tiem-gom-binh-an", "Tiệm Gốm Bình An", "Lâm Đồng", "pending", "Đồ gốm trang trí bàn làm việc và cốc sứ thủ công.", "/static/catalog/shops/to-am-xanh-home.jpg", "/static/catalog/banners/hero-side-1.jpg"),
    ("seller16", "Ngô Văn Tùng", "phu-kien-gia-re-99", "Phụ Kiện Giá Rẻ 99", "Bình Dương", "rejected", "Phụ kiện điện tử tổng hợp chưa bổ sung chứng từ nguồn gốc.", "/static/catalog/shops/bang-tech-official.jpg", "/static/catalog/banners/hero-side-2.jpg"),
    ("seller17", "Đào Minh Đức", "thoi-trang-mua-dong-hn", "Thời Trang Mùa Đông HN", "Hà Nội", "suspended", "Áo khoác và phụ kiện giữ ấm mùa đông miền Bắc.", "/static/catalog/shops/bac-cuc-fashion.jpg", "/static/catalog/banners/hero-main.jpg"),
]

CITIES = [
    ("TP. Hồ Chí Minh", "Quận 1", "Phường Bến Nghé", "Nguyễn Huệ"),
    ("TP. Hồ Chí Minh", "Quận 3", "Phường Võ Thị Sáu", "Võ Văn Tần"),
    ("Hà Nội", "Quận Cầu Giấy", "Phường Dịch Vọng", "Trần Thái Tông"),
    ("Hà Nội", "Quận Đống Đa", "Phường Láng Thượng", "Chùa Láng"),
    ("Đà Nẵng", "Quận Hải Châu", "Phường Thạch Thang", "Lê Duẩn"),
    ("Cần Thơ", "Quận Ninh Kiều", "Phường An Khánh", "Nguyễn Văn Cừ"),
    ("Hải Phòng", "Quận Ngô Quyền", "Phường Đằng Giang", "Lạch Tray"),
    ("Lâm Đồng", "TP. Đà Lạt", "Phường 3", "Ba Tháng Tư"),
    ("Thừa Thiên Huế", "TP. Huế", "Phường Phú Hội", "Hùng Vương"),
    ("Khánh Hòa", "TP. Nha Trang", "Phường Lộc Thọ", "Trần Phú"),
]

VI_FIRST = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Huỳnh", "Phan", "Vũ", "Võ", "Đặng", "Bùi", "Đỗ", "Hồ", "Ngô", "Dương"]
VI_MID = ["Minh", "Thảo", "Gia", "Quốc", "Thanh", "Khánh", "Ngọc", "Đức", "Anh", "Phương", "Hoài", "Bảo"]
VI_LAST = ["Anh", "Bảo", "Châu", "Dũng", "Giang", "Hà", "Hân", "Huy", "Khang", "Linh", "Long", "Mai", "Nam", "Nhi", "Phúc", "Quân", "Tâm", "Trang", "Tuấn", "Vy"]

REVIEW_PRAISES = [
    "Đóng gói cẩn thận, giao hàng đúng hẹn.",
    "Chất lượng vượt mong đợi trong tầm giá, sẽ ủng hộ thêm.",
    "Màu sắc và kích thước chuẩn như mô tả của gian hàng.",
    "Shop tư vấn nhiệt tình, sản phẩm dùng rất ổn định.",
    "Hàng nguyên seal không móp méo, rất hài lòng.",
    "Đã mua lần thứ hai cho người thân, hoàn toàn yên tâm.",
]
REVIEW_OK = [
    "Sản phẩm đúng mô tả, giao hơi chậm một ngày nhưng chấp nhận được.",
    "Dùng ổn trong tầm giá, mong shop bổ sung thêm màu mới.",
]

# Templates per product_type to reach >= 200 products and >= 500 SKUs across all 10 domain classes
PRODUCT_TEMPLATES = [
    # (ptype, subcategory, shop_slug, img_stem, brand, base_price, title_list, spec_fn, variant_pairs)
    (
        "book", "sach-ky-nang", "sach-phuong-nam", "sach-tu-duy-he-thong-va-ra-quyet-dinh", "NXB Tri Thức Trẻ", 145000,
        [
            "Sách Kiến trúc phần mềm sạch & Tư duy thiết kế hệ thống",
            "Sách Phân tích nghiệp vụ BA thực chiến từ A đến Z",
            "Sách Thiết kế cơ sở dữ liệu quan hệ & Tối ưu truy vấn",
            "Sách Nghệ thuật giao tiếp & Thuyết trình hiệu quả",
            "Sách Tư duy phản biện ứng dụng trong công việc",
            "Sách Quản trị dự án Agile & Scrum cho đội ngũ công nghệ",
            "Sách Kinh tế học hành vi & Quyết định tiêu dùng",
            "Sách Lập trình Python hiện đại cho người mới bắt đầu",
            "Sách Học sâu về Trí tuệ nhân tạo ứng dụng",
            "Sách Xây dựng thói quen đọc sách và ghi chép thông minh",
            "Sách Kỹ năng giải quyết vấn đề phức tạp tại doanh nghiệp",
            "Sách Thiết kế trải nghiệm người dùng UX Research căn bản",
            "Sách Cẩm nang viết tài liệu kỹ thuật rõ ràng súc tích",
            "Sách Tài chính gia đình và đầu tư bền vững dài hạn",
            "Sách Tâm lý học thiết kế sản phẩm số hiện đại",
        ],
        lambda idx: {"ISBN": f"978604365{1000 + idx:04d}", "Tác giả": f"{VI_FIRST[idx % len(VI_FIRST)]} {VI_MID[idx % len(VI_MID)]} {VI_LAST[idx % len(VI_LAST)]}", "Số trang": f"{260 + (idx % 6) * 32} trang"},
        [("Bìa mềm", {"Hình thức": "Bìa mềm"}, 0), ("Bìa cứng", {"Hình thức": "Bìa cứng"}, 45000)],
    ),
    (
        "laptop", "laptop-may-tinh", "pho-cong-nghe", "gia-do-laptop-nhom-nguyen-khoi-gap-gon", "Băng Tech", 14990000,
        [
            "Laptop Văn phòng BăngBook Air 14 Ryzen 5 màn hình IPS",
            "Laptop Lập trình BăngBook Dev 15.6 inch tản nhiệt kép",
            "Laptop Mỏng nhẹ BăngBook Lite 13.3 inch pin 12 giờ",
            "Laptop Đồ họa BăngStudio 16 màn hình 2.5K 120Hz",
            "Laptop Sinh viên BăngEdu 14 inch chống chói nhẹ 1.3kg",
            "Laptop Doanh nhân BăngPro 14 cảm biến vân tay vỏ nhôm",
            "Laptop Ultrabook Góc Làm Việc X14 sạc nhanh USB-C 65W",
            "Laptop Văn phòng Góc Làm Việc S15 bàn phím số fullsize",
            "Laptop Di động Phố Công Nghệ M14 Wi-Fi 6E chuẩn quân đội",
            "Laptop Sáng tạo Phố Công Nghệ Creator 15 OLED rực rỡ",
        ],
        lambda idx: {"RAM": "16GB" if idx % 2 == 0 else "32GB", "Dung lượng": "512GB SSD" if idx % 3 != 0 else "1TB SSD", "Bảo hành": "24 tháng", "Màn hình": "14 inch Full HD+" if idx % 2 == 0 else "15.6 inch 2.5K"},
        [("Bạc / 16GB - 512GB", {"Màu sắc": "Bạc", "RAM": "16GB", "Dung lượng": "512GB"}, 0), ("Xám / 32GB - 1TB", {"Màu sắc": "Xám", "RAM": "32GB", "Dung lượng": "1TB"}, 3500000)],
    ),
    (
        "smartphone", "dien-thoai-smartphone", "di-dong-bang-viet", "pin-sac-du-phong-20000mah-pd-65w", "Băng Tech", 6490000,
        [
            "Smartphone BăngPhone S24 5G màn hình AMOLED 120Hz",
            "Smartphone BăngPhone Nova chụp ảnh đêm chống rung OIS",
            "Smartphone BăngPhone Youth 128GB pin khỏe 5500mAh",
            "Smartphone BăngPhone Ultra camera 108MP sạc siêu nhanh 67W",
            "Smartphone Di Động Việt V5 5G 2 SIM khung kim loại",
            "Smartphone Di Động Việt Air màn hình tràn viền 6.7 inch",
            "Smartphone Phố Công Nghệ Z10 chip 8 nhân mát máy",
            "Smartphone Phố Công Nghệ Prime kháng nước IP67",
            "Smartphone BăngPhone Lite giá tốt cho sinh viên",
            "Smartphone BăngPhone Studio quay video 4K chống rung",
        ],
        lambda idx: {"Hệ điều hành": "Android 15" if idx % 3 != 0 else "Android 14", "Màn hình": "6.67 inch AMOLED", "Pin": "5000mAh", "Bảo hành": "12 tháng"},
        [("Xanh Băng / 128GB", {"Màu sắc": "Xanh dương", "Dung lượng": "128GB"}, 0), ("Đen Titan / 256GB", {"Màu sắc": "Đen", "Dung lượng": "256GB"}, 900000), ("Trắng Ngọc / 256GB", {"Màu sắc": "Trắng", "Dung lượng": "256GB"}, 900000)],
    ),
    (
        "feature_phone", "dien-thoai-pho-thong", "di-dong-bang-viet", "cu-sac-nhanh-gan-65w-3-cong-nho-gon", "VoltIce", 590000,
        [
            "Điện thoại phổ thông BăngCall F1 4G VoLTE loa to",
            "Điện thoại bàn phím bấm Pin Trâu 3000mAh nghe đài FM",
            "Điện thoại phổ thông Nắp Gập Retro 4G chữ lớn",
            "Điện thoại phổ thông BăngCall Mini 2 SIM gọn nhẹ",
            "Điện thoại cho người lớn tuổi nút SOS khẩn cấp 4G",
            "Điện thoại công trình chống va đập pin chờ 21 ngày",
            "Điện thoại phụ nghe gọi BăngCall C2 sạc USB-C",
            "Điện thoại phổ thông Di Động Việt Basic 4G bền bỉ",
        ],
        lambda idx: {"Thời gian chờ": f"{14 + (idx % 4) * 3} ngày", "Màn hình": "2.4 inch" if idx % 2 == 0 else "2.8 inch", "Pin": "2500mAh", "Bảo hành": "12 tháng"},
        [("Đen", {"Màu sắc": "Đen"}, 0), ("Xanh Navy", {"Màu sắc": "Xanh navy"}, 0), ("Đỏ Đô", {"Màu sắc": "Đỏ"}, 20000)],
    ),
    (
        "mobile", "thiet-bi-di-dong-khac", "di-dong-bang-viet", "bang-ghi-chu-de-ban-mica-trong-suot-den-led", "Băng Tech", 3890000,
        [
            "Máy tính bảng học tập BăngTab E10 màn hình bảo vệ mắt",
            "Máy tính bảng đọc sách E-Ink BăngRead 7.8 inch đèn nền dịu",
            "Máy tính bảng vẽ kỹ thuật số kèm bút cảm ứng 4096 lực",
            "Máy tính bảng gia đình BăngTab Plus loa kép Dolby",
            "Bộ phát Wi-Fi 4G di động màn hình LED pin 5000mAh",
            "Máy phiên dịch giọng nói di động màn hình cảm ứng 4 inch",
            "Máy tính bảng mini BăngTab 8.4 inch gọn nhẹ bỏ túi",
            "Thiết bị trình chiếu không dây màn hình cảm ứng di động",
        ],
        lambda idx: {"Màn hình": f"{7 + (idx % 4)}.8 inch" if idx % 2 else "10.4 inch Full HD", "Pin": "7000mAh", "Bảo hành": "12 tháng"},
        [("Xám / 64GB", {"Màu sắc": "Xám", "Dung lượng": "64GB"}, 0), ("Bạc / 128GB", {"Màu sắc": "Bạc", "Dung lượng": "128GB"}, 600000)],
    ),
    (
        "headphone", "tai-nghe-am-thanh", "bang-tech-official", "tai-nghe-bluetooth-chong-on-anc-icepod", "Băng Tech", 490000,
        [
            "Tai nghe True Wireless IcePod Lite pin 28 giờ",
            "Tai nghe thể thao móc tai chống nước IPX7 chạy bộ",
            "Tai nghe chụp tai văn phòng đệm da mềm mic lọc ồn",
            "Tai nghe kiểm âm có dây jack 3.5mm chi tiết cao",
            "Tai nghe gaming độ trễ thấp 45ms có mic tháo rời",
            "Tai nghe truyền âm qua xương nhẹ 26g đạp xe an toàn",
            "Tai nghe Bluetooth cổ vòng nam châm chống rối",
            "Tai nghe USB-C cho laptop học trực tuyến chống ồn",
            "Tai nghe chụp tai StudioAir Pro ANC 45dB",
            "Tai nghe in-ear Hi-Res dây bện chống nhiễu",
        ],
        lambda idx: {"Kiểu kết nối": "Bluetooth 5.4 / USB-C" if idx % 3 else "Jack 3.5mm + USB-C", "Bảo hành": "12 tháng", "Pin": "30 giờ" if idx % 3 else "Có dây"},
        [("Trắng", {"Màu sắc": "Trắng"}, 0), ("Đen", {"Màu sắc": "Đen"}, 0), ("Xanh Băng", {"Màu sắc": "Xanh dương"}, 30000)],
    ),
    (
        "clothes", "ao-khoac-ao-len", "may-studio", "ao-khoac-gio-2-lop-da-lat-arctic", "Mây Studio", 265000,
        [
            "Áo khoác kaki túi hộp phong cách tối giản",
            "Áo len cổ tròn dệt kim mịn giữ ấm mùa thu đông",
            "Áo khoác cardigan dệt gân phối cúc gỗ thanh lịch",
            "Áo khoác bomber gió 2 lớp bo gấu năng động",
            "Áo thun polo cotton cá sấu thoáng khí công sở",
            "Áo sơ mi linen tay ngắn mát mẻ đi biển dạo phố",
            "Quần tây âu co giãn nhẹ ống đứng lịch lãm",
            "Quần jogger nỉ chân cua bo gấu mặc nhà tập gym",
            "Áo blazer mỏng 1 lớp trẻ trung mặc đi làm",
            "Áo khoác chống nắng UPF50+ vải làm mát thoáng khí",
            "Áo len gile cổ V phối sơ mi phong cách Hàn Quốc",
            "Quần short kaki lưng thun co giãn thoải mái",
            "Áo khoác dù phối màu phản quang chạy bộ buổi tối",
            "Áo nỉ crewneck thêu chữ tối giản unisex",
            "Áo sơ mi flannel kẻ caro cotton dày dặn",
            "Quần ống rộng vải tuyết mưa tôn dáng công sở",
            "Áo khoác denim wash nhẹ phong cách cổ điển",
            "Áo thun dài tay giữ nhiệt co giãn 4 chiều",
            "Áo khoác fleece lông cừu mềm ấm đi Đà Lạt",
            "Set đồ mặc nhà cotton modal mềm mịn thoáng mát",
        ],
        lambda idx: {"Chất liệu": ["Cotton 100%", "Polyester trượt nước", "Vải Linen thoáng mát", "Len Cashmere pha"][idx % 4], "Kích cỡ": "M, L, XL"},
        [("Đen / Size M", {"Màu sắc": "Đen", "Kích cỡ": "M"}, 0), ("Trắng / Size L", {"Màu sắc": "Trắng", "Kích cỡ": "L"}, 0), ("Xanh navy / Size XL", {"Màu sắc": "Xanh navy", "Kích cỡ": "XL"}, 20000)],
    ),
    (
        "shoes", "giay-dep", "giay-viet-active", "giay-sneaker-trang-de-em-di-bo", "Giày Việt Active", 460000,
        [
            "Giày chạy bộ đệm khí giảm chấn siêu nhẹ",
            "Giày sneaker cổ thấp da lộn phối lưới thoáng",
            "Giày lười vải canvas đế cao su mềm đi học",
            "Giày sandal thể thao quai dán đi mưa chống trượt",
            "Giày cầu lông đế kếp bám sân chống lật cổ chân",
            "Giày leo núi trekking cổ lửng chống thấm nhẹ",
            "Giày slip-on thoáng khí dạo phố cuối tuần",
            "Giày sneaker retro phối sọc thanh lịch",
            "Dép đúc EVA nguyên khối đi trong nhà êm chân",
            "Giày tập gym đế phẳng bám sàn ổn định",
            "Giày boot chelsea da tổng hợp đi làm mùa đông",
            "Giày thể thao phản quang chạy bộ ban đêm",
        ],
        lambda idx: {"Cỡ giày": "39, 40, 41, 42", "Chất liệu đế": "EVA siêu nhẹ" if idx % 2 == 0 else "Cao su tổng hợp bám sàn"},
        [("Trắng / Size 39", {"Màu sắc": "Trắng", "Cỡ giày": "39"}, 0), ("Đen / Size 40", {"Màu sắc": "Đen", "Cỡ giày": "40"}, 0), ("Xám / Size 41", {"Màu sắc": "Xám", "Cỡ giày": "41"}, 0), ("Xanh / Size 42", {"Màu sắc": "Xanh dương", "Cỡ giày": "42"}, 30000)],
    ),
    (
        "electronics", "phu-kien-may-tinh", "goc-lam-viec", "ban-phim-co-khong-day-75-phan-tram-hotswap", "Góc Làm Việc", 360000,
        [
            "Bàn phím cơ TKL 87 phím LED trắng hotswap 3 chế độ",
            "Chuột không dây dọc công thái học bảo vệ cổ tay",
            "Webcam Full HD 1080p tự động lấy nét kèm micro",
            "Micro thu âm USB condenser lọc tạp âm họp online",
            "Đế tản nhiệt laptop 2 quạt êm ái chỉnh 5 góc",
            "Ổ cắm điện thông minh 4 ổ + 3 cổng USB-C 30W",
            "Cáp sạc bọc dù USB-C to C 100W dài 2m có màn hình W",
            "Đầu đọc thẻ nhớ SD/TF tốc độ cao USB 3.2 vỏ nhôm",
            "Đèn treo màn hình bảo vệ mắt chống chói bàn làm việc",
            "Bộ chia cổng USB 3.0 4 cổng tốc độ 5Gbps",
            "Máy hút bụi mini cầm tay vệ sinh bàn phím ô tô",
            "Nồi chiên không dầu mini 3.5L điều khiển cảm ứng",
            "Máy tạo ẩm phun sương siêu êm đặt bàn làm việc",
            "Cân sức khỏe điện tử mặt kính cường lực kết nối App",
            "Máy tăm nước cầm tay 4 đầu phun chống nước IPX7",
            "Bàn ủi hơi nước cầm tay gấp gọn du lịch 1200W",
            "Máy pha cà phê viên nén mini áp suất 19 bar",
            "Đèn ngủ cảm ứng silicon đổi màu hẹn giờ tắt",
            "Đồng hồ báo thức LED để bàn đo nhiệt độ độ ẩm",
            "Bộ phát Wi-Fi 6 băng tần kép tốc độ AX1800",
        ],
        lambda idx: {"Bảo hành": "12 tháng" if idx % 3 else "18 tháng", "Nguồn điện": "USB-C / 220V"},
        [("Trắng", {"Màu sắc": "Trắng"}, 0), ("Đen", {"Màu sắc": "Đen"}, 0), ("Xám Bạc", {"Màu sắc": "Xám"}, 25000)],
    ),
    (
        "general", "do-bep-giu-nhiet", "nha-moc", "binh-giu-nhiet-inox-304-600ml-giu-lanh-24h", "Nhà Mộc", 145000,
        [
            "Ly giữ nhiệt inox 304 900ml kèm ống hút thép",
            "Bộ 3 hộp thủy tinh chịu nhiệt đựng thực phẩm nắp khóa",
            "Thớt gỗ tre kháng khuẩn 2 mặt rãnh chống tràn",
            "Kệ gia vị nhà bếp 2 tầng thép sơn tĩnh điện",
            "Nồi nấu cháo gốm sứ tay cầm cách nhiệt 1.5L",
            "Bộ dao kéo làm bếp thép không gỉ 5 món kèm đế gỗ",
            "Bình lọc nước cầm tay tích hợp lõi than hoạt tính",
            "Tấm lót chuột cỡ lớn 80x30cm da PU chống nước",
            "Giá đỡ điện thoại hợp kim nhôm xoay 360 độ",
            "Kệ màn hình gỗ thông nâng tầm mắt có ngăn kéo",
            "Sổ kế hoạch Planner A4 giấy 120gsm không lem",
            "Bút máy ngòi kim êm kèm 6 ống mực xanh đen",
            "Balo học sinh chống gù phản quang siêu nhẹ",
            "Túi đựng mỹ phẩm du lịch chống thấm nhiều ngăn",
            "Vali khung nhôm khóa sập TSA size 24 ký gửi",
            "Gối chữ U kê cổ cao su non đi máy bay xe khách",
            "Băng kháng lực tập mông đùi vải dệt 3 mức độ",
            "Con lăn tập bụng 2 bánh kèm thảm lót đầu gối",
            "Bình xịt khoáng cấp ẩm dịu da chiết xuất hoa cúc",
            "Mặt nạ ngủ cấp ẩm phục hồi da qua đêm 70ml",
            "Toner cân bằng độ pH dịu nhẹ không cồn 200ml",
            "Kem dưỡng tay bơ hạt mỡ hương trà xanh 50ml",
            "Sáp thơm phòng tinh dầu thiên nhiên 180g",
            "Đèn pin dã ngoại sạc USB chiếu xa chống nước",
            "Ghế xếp gọn cắm trại khung hợp kim nhôm chịu tải 120kg",
            "Khăn tắm sợi tre siêu thấm kích thước 70x140cm",
            "Hộp đựng bút xoay 360 độ nhiều ngăn để bàn học",
            "Bộ 5 kẹp tài liệu kim loại tông pastel tối giản",
            "Túi chống sốc laptop 14 inch lót lông cừu mềm",
            "Bộ vệ sinh màn hình laptop bàn phím 7 trong 1",
        ],
        lambda idx: {"Xuất xứ": "Việt Nam / Nhập khẩu chính ngạch", "Quy cách": "Đóng gói hộp chuẩn sàn"},
        [("Tiêu chuẩn - Xanh", {"Màu sắc": "Xanh dương"}, 0), ("Tiêu chuẩn - Đen", {"Màu sắc": "Đen"}, 0), ("Phiên bản lớn - Trắng", {"Màu sắc": "Trắng"}, 35000)],
    ),
]

# Valid stems map per product category/topic so every generated product uses a fitting real local JPEG!
IMAGE_STEM_BY_INDEX = {
    "book": ["sach-tu-duy-he-thong-va-ra-quyet-dinh", "sach-thiet-ke-san-pham-so-lay-nguoi-dung-lam-trung-tam", "sach-quan-ly-tai-chinh-ca-nhan-cho-nguoi-tre"],
    "laptop": ["gia-do-laptop-nhom-nguyen-khoi-gap-gon", "hub-chuyen-doi-usb-c-7-trong-1-hdmi-4k", "balo-du-lich-laptop-15-6-inch-chong-tham"],
    "smartphone": ["pin-sac-du-phong-20000mah-pd-65w", "cu-sac-nhanh-gan-65w-3-cong-nho-gon", "hub-chuyen-doi-usb-c-7-trong-1-hdmi-4k"],
    "feature_phone": ["cu-sac-nhanh-gan-65w-3-cong-nho-gon", "pin-sac-du-phong-20000mah-pd-65w"],
    "mobile": ["bang-ghi-chu-de-ban-mica-trong-suot-den-led", "may-tinh-khoa-hoc-hoc-sinh-sinh-vien-580"],
    "headphone": ["tai-nghe-bluetooth-chong-on-anc-icepod", "tai-nghe-chup-tai-over-ear-bluetooth-studio", "loa-bluetooth-di-dong-chong-nuoc-ip67"],
    "clothes": ["ao-khoac-gio-2-lop-da-lat-arctic", "ao-khoac-phao-nhe-long-vu-nhan-tao", "ao-hoodie-ni-bong-form-rong-unisex", "ao-thun-cotton-compact-co-tron", "ao-so-mi-oxford-tay-dai-cong-so", "quan-jeans-ong-suong-co-gian-nhe"],
    "shoes": ["giay-sneaker-trang-de-em-di-bo"],
    "electronics": ["ban-phim-co-khong-day-75-phan-tram-hotswap", "chuot-khong-day-cong-thai-hoc-silent", "loa-bluetooth-di-dong-chong-nuoc-ip67", "den-ban-hoc-led-chong-can-cam-ung", "am-sieu-toc-inox-2-lop-chong-bong-1-7l", "may-xay-sinh-to-cam-tay-sac-usb-400ml", "quat-tich-dien-de-ban-mini-pin-8000mah", "ban-chai-danh-rang-dien-song-am-sonic", "may-say-toc-ion-am-giam-xo-roi-1800w"],
    "general": ["binh-giu-nhiet-inox-304-600ml-giu-lanh-24h", "hop-com-giu-nhiet-van-phong-3-ngan-inox", "chao-chong-dinh-day-tu-van-da-26cm", "goi-cong-thai-hoc-cao-su-non-memory-foam", "tui-deo-cheo-da-pu-toi-gian-hang-ngay", "tui-tote-vai-canvas-day-dung-laptop", "so-tay-bia-da-a5-giay-120gsm-cham-bi", "hop-12-but-gel-muc-nhanh-kho-0-5mm", "ke-sach-de-ban-go-thong-lap-ghep", "tham-tap-yoga-tpe-2-lop-chong-truot-6mm", "vali-keo-nhua-pc-abs-size-20-xach-tay", "kem-chong-nang-kiem-dau-spf50-pa-sunshield", "serum-cap-am-phuc-hoi-b5-hyaluronic-30ml"],
}


def _slugify(text: str) -> str:
    import re
    import unicodedata
    t = text.replace("đ", "d").replace("Đ", "D")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def _addr_snap(addr: Address) -> str:
    return json.dumps(
        {
            "recipient_name": addr.recipient_name,
            "phone": addr.phone,
            "province": addr.province,
            "district": addr.district,
            "ward": addr.ward,
            "street_address": addr.street_address,
        },
        ensure_ascii=False,
    )


def _create_shops(db: Session, admin: User, joined, seller_pw_hash: str) -> dict[str, Shop]:
    shops_by_slug = {s.slug: s for s in db.scalars(select(Shop)).all()}
    for idx, (uname, full_name, slug, shop_name, city, status, desc, logo, banner) in enumerate(EXTRA_SHOPS, start=5):
        if slug in shops_by_slug:
            continue
        email = f"{uname}@bangmarket.vn"
        owner = db.scalar(select(User).where(User.email == email))
        if not owner:
            owner = User(
                email=email,
                password_hash=seller_pw_hash,
                full_name=full_name,
                phone=f"090800{idx:04d}",
                role="seller",
                is_active=True,
                created_at=joined,
            )
            db.add(owner)
            db.flush()
        shop = Shop(
            owner_id=owner.id,
            slug=slug,
            name=shop_name,
            description=desc,
            logo_url=logo,
            banner_url=banner,
            city=city,
            status=status,
            rejection_reason="Hồ sơ chưa cung cấp địa chỉ kho vận hợp lệ và ảnh chứng thực nguồn gốc sản phẩm." if status == "rejected" else None,
            suspended_reason="Tạm ngưng 7 ngày do tỷ lệ hủy đơn vượt ngưỡng quy định tuần 48." if status == "suspended" else None,
            approved_by=admin.id if status in ("approved", "suspended") else None,
            approved_at=joined if status in ("approved", "suspended") else None,
            created_at=joined,
        )
        db.add(shop)
        db.flush()
        shops_by_slug[slug] = shop
    return shops_by_slug


def _create_customers(db: Session, joined, cust_pw_hash: str) -> tuple[list[User], list[User], list[User]]:
    """Create >= 100 additional customers, returning (new_tier_list, vip_pool, regular_pool)."""
    new_pool: list[User] = []
    vip_pool: list[User] = []
    regular_pool: list[User] = []

    for i in range(3, 108):
        email = f"khach{i:03d}@bangmarket.vn"
        u = db.scalar(select(User).where(User.email == email))
        if u:
            continue
        full_name = f"{VI_FIRST[i % len(VI_FIRST)]} {VI_MID[(i * 3) % len(VI_MID)]} {VI_LAST[(i * 7) % len(VI_LAST)]}"
        city, district, ward, street = CITIES[i % len(CITIES)]
        u = User(
            email=email,
            password_hash=cust_pw_hash,
            full_name=full_name,
            phone=f"093{i:07d}",
            role="customer",
            is_active=True,
            created_at=joined,
        )
        db.add(u)
        db.flush()
        db.add(
            Address(
                user_id=u.id,
                recipient_name=full_name,
                phone=u.phone,
                province=city,
                district=district,
                ward=ward,
                street_address=f"{12 + i} {street}",
                is_default=True,
                created_at=joined,
            )
        )
        if i <= 14:
            new_pool.append(u)
        elif i <= 29:
            vip_pool.append(u)
        else:
            regular_pool.append(u)
    db.flush()
    return new_pool, vip_pool, regular_pool


def _create_catalog(
    db: Session,
    shops_by_slug: dict[str, Shop],
    cats_by_slug: dict[str, Category],
    now,
    joined,
    rng: random.Random,
) -> list[Product]:
    """Create >= 165 additional products & >= 450 additional SKUs across all 10 types."""
    approved_shop_slugs = [s.slug for s in shops_by_slug.values() if s.status == "approved"]
    available_stems = {
        p.name[:-6]
        for p in CATALOG_PRODUCTS_DIR.glob("*-1.jpg")
    }
    created_products: list[Product] = []
    seq = 1
    for ptype, sub_slug, default_shop, default_img, brand, base_price, titles, spec_fn, variant_pairs in PRODUCT_TEMPLATES:
        stems = [s for s in IMAGE_STEM_BY_INDEX[ptype] if s in available_stems] or [default_img]
        for idx, title in enumerate(titles):
            slug = f"{_slugify(title)}-{seq:03d}"
            if db.scalar(select(Product).where(Product.slug == slug)):
                seq += 1
                continue
            shop_slug = default_shop if idx % 2 == 0 else approved_shop_slugs[(seq + idx) % len(approved_shop_slugs)]
            shop = shops_by_slug[shop_slug]
            cat = cats_by_slug[sub_slug]
            price_base = ((base_price + (idx % 5) * max(15000, base_price // 12)) // 1000) * 1000
            specs = spec_fn(idx)

            # A few pending and rejected items for moderation demo
            status = "approved"
            rejection_reason = None
            if seq in (19, 55, 92, 130):
                status = "pending"
            elif seq in (41, 110):
                status = "rejected"
                rejection_reason = "Mô tả thông số kỹ thuật chưa khớp với phân loại hàng hóa đăng ký."

            var_dicts = []
            for v_i, (v_name, v_attrs, delta) in enumerate(variant_pairs):
                stock = 0 if (seq % 11 == 0 and v_i == len(variant_pairs) - 1) else rng.randint(8, 42)
                var_dicts.append(
                    {
                        "sku": f"BM-{ptype[:3].upper()}-{seq:03d}-{v_i+1}",
                        "name": v_name,
                        "attributes": v_attrs,
                        "price": price_base + delta,
                        "orig": int((price_base + delta) * 1.18 // 1000) * 1000,
                        "stock": stock,
                        "is_active": True,
                        "is_default": v_i == 0,
                    }
                )
            dom = build_product_domain(
                product_type=ptype,
                slug=slug,
                name=title,
                brand=brand,
                status=status,
                specs=specs,
                variants=var_dicts,
            )
            norm_specs = dom.validate_and_normalize_specs()
            p = Product(
                shop_id=shop.id,
                category_id=cat.id,
                product_type=ptype,
                slug=slug,
                name=title,
                brand=brand,
                short_description=f"{title} chính hãng từ {shop.name}, bảo đảm chất lượng và giao nhanh toàn quốc.",
                description=f"{title} thuộc nhóm {dom.type_label()}, phân phối bởi {shop.name} ({shop.city}). Sản phẩm có đầy đủ thông số minh bạch, hỗ trợ đổi trả trong 7 ngày.",
                specs_json=json.dumps(norm_specs, ensure_ascii=False),
                status=status,
                rejection_reason=rejection_reason,
                approved_at=(now - timedelta(days=rng.randint(10, 60))) if status == "approved" else None,
                is_featured=(seq <= 18 and status == "approved"),
                is_archived=False,
                created_at=joined,
            )
            img_stem = stems[idx % len(stems)]
            p.images = [
                ProductImage(url=f"/static/catalog/products/{img_stem}-1.jpg", alt_text=f"{title} - ảnh 1", sort_order=0, is_primary=True),
                ProductImage(url=f"/static/catalog/products/{img_stem}-2.jpg", alt_text=f"{title} - ảnh 2", sort_order=1, is_primary=False),
            ]
            p.variants = [
                ProductVariant(
                    sku=vd["sku"],
                    name=vd["name"],
                    attributes_json=json.dumps(vd["attributes"], ensure_ascii=False),
                    price=vd["price"],
                    original_price=vd["orig"],
                    stock_available=vd["stock"],
                    stock_reserved=0,
                    is_active=True,
                    is_default=vd["is_default"],
                    created_at=joined,
                )
                for vd in var_dicts
            ]
            db.add(p)
            db.flush()
            # Price & Inventory histories on representative variants
            for v in p.variants:
                if seq % 2 == 0:
                    old_p = int(v.price * 1.08 // 1000) * 1000
                    db.add(
                        VariantPriceHistory(
                            variant_id=v.id,
                            actor_id=shop.owner_id,
                            old_price=old_p,
                            new_price=v.price,
                            old_original_price=v.original_price,
                            new_original_price=v.original_price,
                            created_at=now - timedelta(days=rng.randint(15, 50)),
                        )
                    )
                if v.stock_available > 0:
                    db.add(
                        InventoryAdjustment(
                            variant_id=v.id,
                            actor_id=shop.owner_id,
                            delta_available=v.stock_available,
                            delta_reserved=0,
                            reason="Nhập kho lô hàng đầu kỳ",
                            reference_type="manual",
                            reference_id=v.id,
                            created_at=joined,
                        )
                    )
            if status == "approved":
                created_products.append(p)
            seq += 1

    # Add 20 more combo products to comfortably exceed 200+ products & 550+ SKUs
    base_prods = list(created_products[:40])
    for j in range(20):
        left = base_prods[(j * 2) % len(base_prods)]
        right = base_prods[(j * 2 + 3) % len(base_prods)]
        slug = f"combo-tiet-kiem-bang-market-{j+1:02d}"
        if db.scalar(select(Product).where(Product.slug == slug)):
            continue
        p_sum = left.variants[0].price + right.variants[0].price
        combo_price = ((p_sum * 90) // 100000) * 1000
        combo_price2 = ((p_sum * 95) // 100000) * 1000
        p = Product(
            shop_id=left.shop_id,
            category_id=left.category_id,
            product_type="general",
            slug=slug,
            name=f"Combo Tiết Kiệm #{j+1}: {left.brand} + Phụ Kiện Đồng Bộ",
            brand=left.brand,
            short_description=f"Bộ đôi ưu đãi gồm {left.name} và {right.name}.",
            description=f"Combo kết hợp {left.name} cùng {right.name}, tiết kiệm 10% so với mua lẻ.",
            specs_json=json.dumps({"Thành phần 1": left.name, "Thành phần 2": right.name, "Ưu đãi": "Tiết kiệm 10%"}, ensure_ascii=False),
            status="approved",
            approved_at=now - timedelta(days=25),
            is_featured=(j < 3),
            created_at=joined,
        )
        p.images = [
            ProductImage(url=left.images[0].url, alt_text=left.name, sort_order=0, is_primary=True),
            ProductImage(url=right.images[0].url, alt_text=right.name, sort_order=1, is_primary=False),
        ]
        p.variants = [
            ProductVariant(sku=f"BM-CMB-{j+1:02d}-A", name="Bộ Tiêu Chuẩn", attributes_json='{"Phiên bản":"Tiêu chuẩn"}', price=combo_price, original_price=p_sum, stock_available=16, is_default=True, created_at=joined),
            ProductVariant(sku=f"BM-CMB-{j+1:02d}-B", name="Bộ Cao Cấp", attributes_json='{"Phiên bản":"Cao cấp"}', price=combo_price2, original_price=p_sum + 80000, stock_available=10, is_default=False, created_at=joined),
        ]
        db.add(p)
        db.flush()
        created_products.append(p)
    db.flush()
    return created_products


def _create_vouchers(db: Session, shops_by_slug: dict[str, Shop], regular_cust: User, now) -> list[Voucher]:
    """Create >= 30 shop vouchers covering active, expired, upcoming, 1-slot-left, and per-user-limit cases."""
    approved_shops = [s for s in shops_by_slug.values() if s.status == "approved"]
    bang_tech = shops_by_slug["bang-tech-official"]
    bac_cuc = shops_by_slug["bac-cuc-fashion"]

    special_vouchers = [
        (bang_tech, "LASTSLOT", "Ưu đãi giờ chót (chỉ còn 1 lượt cuối)", "fixed", 50000, 300000, None, 10, 9, 1, now - timedelta(days=7), now + timedelta(days=30), True),
        (bac_cuc, "USERLIMIT1", "Giảm 15% tối đa 75k (1 lượt/khách)", "percent", 15, 200000, 75000, 50, 2, 1, now - timedelta(days=7), now + timedelta(days=30), True),
        (bang_tech, "OLDEXPIRED", "Voucher đã hết hạn tuần trước", "percent", 20, 200000, 100000, 50, 14, 1, now - timedelta(days=30), now - timedelta(days=5), True),
        (bac_cuc, "WINTEREXPIRED", "Ưu đãi đầu mùa đã kết thúc", "fixed", 40000, 300000, None, 40, 12, 1, now - timedelta(days=25), now - timedelta(days=2), True),
        (bang_tech, "COMINGSOON", "Siêu sale sắp mở bán tuần sau", "percent", 12, 400000, 120000, 100, 0, 1, now + timedelta(days=3), now + timedelta(days=20), True),
        (bac_cuc, "PAUSED10", "Voucher tạm ngưng bởi gian hàng", "percent", 10, 150000, 50000, 30, 5, 1, now - timedelta(days=10), now + timedelta(days=15), False),
    ]
    created: list[Voucher] = []
    for sh, code, title, dtype, dval, min_ord, max_disc, lim_tot, used_cnt, lim_user, st, en, active in special_vouchers:
        ex = db.scalar(select(Voucher).where(Voucher.shop_id == sh.id, Voucher.code == code))
        if not ex:
            ex = Voucher(
                shop_id=sh.id, code=code, title=title, discount_type=dtype, discount_value=dval,
                min_order_amount=min_ord, max_discount_amount=max_disc, usage_limit_total=lim_tot,
                used_count=used_cnt, usage_limit_per_user=lim_user, starts_at=st, ends_at=en, is_active=active,
            )
            db.add(ex)
            db.flush()
        created.append(ex)

    for idx in range(28):
        sh = approved_shops[idx % len(approved_shops)]
        code = f"BMDEAL{idx+1:02d}"
        if db.scalar(select(Voucher).where(Voucher.shop_id == sh.id, Voucher.code == code)):
            continue
        is_percent = (idx % 2 == 0)
        expired = idx in (25, 26)
        v = Voucher(
            shop_id=sh.id,
            code=code,
            title=f"Ưu đãi {sh.name} đợt {idx+1}",
            discount_type="percent" if is_percent else "fixed",
            discount_value=(8 + (idx % 4) * 3) if is_percent else (20000 + (idx % 4) * 15000),
            min_order_amount=150000 + (idx % 3) * 100000,
            max_discount_amount=(80000 if is_percent else None),
            usage_limit_total=80,
            used_count=(idx % 8),
            usage_limit_per_user=1 if idx % 3 == 0 else 2,
            starts_at=now - timedelta(days=20),
            ends_at=(now - timedelta(days=3)) if expired else (now + timedelta(days=25 + idx)),
            is_active=True,
        )
        db.add(v)
        created.append(v)
    db.flush()

    # Bind regular_cust as already having used USERLIMIT1 on one historical order later if desired
    _ = regular_cust
    return created


def _create_order_bundle(
    db: Session,
    *,
    code: str,
    customer: User,
    shop: Shop,
    items_spec: list[tuple[Product, ProductVariant, int]],
    created_at,
    order_status: str,
    payment_method: str,
    payment_status: str,
    shipment_status: str,
    settlement_status: str,
    admin: User,
    rng: random.Random,
    group_id: str | None = None,
    voucher: Voucher | None = None,
    voucher_discount: int = 0,
    customer_tier: str = "regular",
    delivered_at=None,
    cancelled_at=None,
    cancel_reason: str | None = None,
    inventory_consumed_at=None,
    inventory_released_at=None,
    cod_collected_at=None,
    settled: bool = False,
    delivery_attempts: int = 0,
    tracking_code: str | None = None,
    create_reviews: bool = False,
) -> Order:
    addr = customer.addresses[0]
    line_totals = [v.price * q for _, v, q in items_spec]
    subtotal = sum(line_totals)
    allocs = DomainOrder.allocate_voucher_across_items(subtotal, voucher_discount, line_totals)
    same_prov = addr.province == shop.city
    base_ship = 20000 if same_prov else 35000
    vip_disc = min(20000, base_ship) if customer_tier == "vip" else 0
    ship_fee = max(0, base_ship - vip_disc)
    net_goods = max(0, subtotal - voucher_discount)
    fee = (net_goods * 5) // 100
    total_amt = net_goods + ship_fee
    gid = group_id or f"grp-{code}"

    if not db.scalar(select(CheckoutGroup).where(CheckoutGroup.id == gid)):
        db.add(
            CheckoutGroup(
                id=gid,
                customer_id=customer.id,
                customer_tier_snapshot=customer_tier,
                payment_method=payment_method,
                total_subtotal=subtotal,
                total_voucher_discount=voucher_discount,
                total_shipping_fee=ship_fee,
                total_vip_shipping_discount=vip_disc,
                total_payable=total_amt,
                created_at=created_at,
            )
        )

    order = Order(
        order_code=code,
        customer_id=customer.id,
        shop_id=shop.id,
        checkout_group_id=gid,
        order_status=order_status,
        payment_method=payment_method,
        payment_status=payment_status,
        shipment_status=shipment_status,
        settlement_status=settlement_status,
        subtotal=subtotal,
        voucher_id=voucher.id if voucher else None,
        voucher_code_snapshot=voucher.code if voucher else None,
        voucher_discount=voucher_discount,
        base_shipping_fee=base_ship,
        vip_shipping_discount=vip_disc,
        shipping_fee=ship_fee,
        platform_fee=fee,
        total_amount=total_amt,
        seller_payout_amount=max(0, net_goods - fee),
        customer_tier_snapshot=customer_tier,
        source_type="cart",
        shipping_address_snapshot_json=_addr_snap(addr),
        inventory_consumed_at=inventory_consumed_at,
        inventory_released_at=inventory_released_at,
        cod_collected_at=cod_collected_at,
        delivered_at=delivered_at,
        cancelled_at=cancelled_at,
        cancel_reason=cancel_reason,
        created_at=created_at,
        updated_at=delivered_at or cancelled_at or created_at,
    )
    db.add(order)
    db.flush()

    order_items: list[OrderItem] = []
    for idx, (prod, var, qty) in enumerate(items_spec):
        lt = line_totals[idx]
        alloc = allocs[idx]
        img_url = prod.images[0].url if prod.images else "/static/catalog/products/ao-khoac-gio-2-lop-da-lat-arctic-1.jpg"
        oi = OrderItem(
            order_id=order.id,
            product_id=prod.id,
            variant_id=var.id,
            product_name_snapshot=prod.name,
            variant_name_snapshot=var.name,
            sku_snapshot=var.sku,
            image_url_snapshot=img_url,
            unit_price_snapshot=var.price,
            quantity=qty,
            line_total=lt,
            allocated_voucher_discount=alloc,
            net_line_total=max(0, lt - alloc),
        )
        db.add(oi)
        order_items.append(oi)
    db.flush()

    paid_at = (cod_collected_at or created_at) if payment_status in ("paid", "partially_refunded", "refunded") else None
    pay_rec = PaymentRecord(
        order_id=order.id,
        method=payment_method,
        status=payment_status,
        amount=total_amt,
        paid_at=paid_at,
        cod_collected_at=cod_collected_at,
        created_at=created_at,
    )
    db.add(pay_rec)
    db.flush()

    if payment_method == "online":
        outcome = payment_status if payment_status in ("paid", "failed", "unknown") else "paid"
        db.add(
            PaymentAttemptRecord(
                payment_id=pay_rec.id,
                order_id=order.id,
                attempt_number=1,
                outcome=outcome,
                amount=total_amt,
                actor_id=customer.id,
                note=f"Giao dịch trực tuyến ({outcome})",
                created_at=created_at,
            )
        )

    tcode = tracking_code or (f"BMX-{code[-6:]}" if shipment_status not in ("not_created", "cancelled") else None)
    ship_rec = ShipmentRecord(
        order_id=order.id,
        tracking_code=tcode,
        carrier="Băng Express",
        status=shipment_status,
        delivery_attempts=delivery_attempts,
        handover_at=inventory_consumed_at,
        delivered_at=delivered_at,
        created_at=created_at,
    )
    db.add(ship_rec)
    db.flush()

    db.add(
        PaymentEvent(
            order_id=order.id,
            method=payment_method,
            event_type="cod_collected" if (payment_method == "cod" and payment_status == "paid") else f"{payment_method}_{payment_status}",
            amount=total_amt,
            status=payment_status,
            note="Ghi nhận trạng thái thanh toán",
            actor_id=admin.id if cod_collected_at else customer.id,
            created_at=paid_at or created_at,
        )
    )
    db.add(
        ShipmentEvent(
            order_id=order.id,
            shipment_id=ship_rec.id,
            status=shipment_status,
            description=f"Trạng thái vận chuyển: {shipment_status}",
            tracking_code=tcode,
            actor_id=admin.id,
            created_at=delivered_at or created_at,
        )
    )

    if settled:
        db.add(
            Settlement(
                order_id=order.id,
                shop_id=shop.id,
                gross_amount=net_goods,
                platform_fee=fee,
                net_payout_amount=max(0, net_goods - fee),
                status="settled",
                settled_by=admin.id,
                note="Quyết toán tự động theo chu kỳ",
                settled_at=(delivered_at or created_at) + timedelta(days=8),
            )
        )

    if create_reviews and order_status == "delivered" and delivered_at is not None:
        for oi in order_items:
            rating = rng.choice([4, 4, 5, 5, 5, 5, 3])
            comment = rng.choice(REVIEW_PRAISES) if rating >= 4 else rng.choice(REVIEW_OK)
            db.add(
                Review(
                    order_item_id=oi.id,
                    order_id=order.id,
                    product_id=oi.product_id,
                    customer_id=customer.id,
                    rating=rating,
                    comment=comment,
                    created_at=delivered_at + timedelta(hours=rng.randint(2, 36)),
                )
            )
    return order


def populate(db: Session):
    if settings.app_env != "test" or db.scalar(select(AuditLog.id).filter_by(action="demo_ready")):
        raise RuntimeError("Only use with a new demo database")

    now = utc_now()
    joined = now - timedelta(days=110)
    rng = random.Random(202612)

    admin = db.scalar(select(User).where(User.role == "admin"))
    khach1 = db.scalar(select(User).where(User.email == "khach1@bangmarket.vn"))
    khach2 = db.scalar(select(User).where(User.email == "khach2@bangmarket.vn"))
    cust_vip = db.scalar(select(User).where(User.email == "vip@bangmarket.vn"))
    cust_reg = db.scalar(select(User).where(User.email == "regular@bangmarket.vn"))

    cust_pw_hash = hash_password("Customer@123")
    seller_pw_hash = hash_password("Seller@123456")

    shops_by_slug = _create_shops(db, admin, joined, seller_pw_hash)
    cats_by_slug = {c.slug: c for c in db.scalars(select(Category)).all()}
    _new_pool, vip_pool, regular_pool = _create_customers(db, joined, cust_pw_hash)

    extra_prods = _create_catalog(db, shops_by_slug, cats_by_slug, now, joined, rng)
    all_approved_prods = db.scalars(select(Product).where(Product.status == "approved").order_by(Product.id)).all()
    prods_by_shop: dict[int, list[Product]] = {}
    for p in all_approved_prods:
        prods_by_shop.setdefault(p.shop_id, []).append(p)

    vouchers = _create_vouchers(db, shops_by_slug, cust_reg, now)
    userlimit_voucher = next((v for v in vouchers if v.code == "USERLIMIT1"), None)

    # 1. Bulk Historical Orders (~940) across vip_pool and regular_pool
    # Keep khach1, khach2, regular under 10M spend; ensure vip_pool reaches >= 10M!
    low_price_prods = [p for p in all_approved_prods if p.variants and p.variants[0].price <= 1_200_000]
    high_price_prods = [p for p in all_approved_prods if p.variants and p.variants[0].price >= 4_000_000]

    # Ensure every vip_pool customer gets >= 10M delivered paid order
    order_seq = 1
    for v_user in vip_pool:
        hp = high_price_prods[order_seq % len(high_price_prods)]
        qty = 1 if hp.variants[0].price >= 10_000_000 else 3
        c_ts = now - timedelta(days=rng.randint(15, 75))
        d_ts = c_ts + timedelta(days=2)
        _create_order_bundle(
            db,
            code=f"BM-{c_ts:%Y%m%d}-V{order_seq:04d}",
            customer=v_user,
            shop=hp.shop,
            items_spec=[(hp, hp.variants[0], qty)],
            created_at=c_ts,
            order_status="delivered",
            payment_method="online",
            payment_status="paid",
            shipment_status="delivered",
            settlement_status="settled",
            admin=admin,
            rng=rng,
            customer_tier="vip",
            delivered_at=d_ts,
            inventory_consumed_at=c_ts + timedelta(hours=12),
            settled=True,
            delivery_attempts=1,
            create_reviews=True,
        )
        order_seq += 1

    # Regular pool orders (cap spend comfortably under 8M each, ~900 orders across 78 customers -> ~11-12 orders each)
    # Use small affordable items so regular_pool stays strictly CustomerRegular (<10M) while generating >= 900 orders & >= 500 reviews
    cheap_prods = [p for p in all_approved_prods if p.variants and p.variants[0].price <= 480_000]
    created_orders_for_returns_tickets: list[Order] = []
    for idx in range(925):
        buyer = regular_pool[idx % len(regular_pool)]
        p1 = cheap_prods[idx % len(cheap_prods)]
        sh = p1.shop
        shop_pool = [p for p in prods_by_shop[sh.id] if p.variants and p.variants[0].price <= 500_000] or [p1]
        items_spec = [(p1, rng.choice(p1.variants), 1 if idx % 4 else 2)]
        if idx % 5 == 0 and len(shop_pool) > 1:
            p2 = shop_pool[(idx + 1) % len(shop_pool)]
            if p2.id != p1.id:
                items_spec.append((p2, rng.choice(p2.variants), 1))

        days_ago = rng.randint(10, 88)
        c_ts = now - timedelta(days=days_ago, minutes=rng.randrange(1440))
        d_ts = c_ts + timedelta(days=2)

        if idx % 22 == 0:
            # Cancelled historical order
            _create_order_bundle(
                db,
                code=f"BM-{c_ts:%Y%m%d}-H{order_seq:04d}",
                customer=buyer,
                shop=sh,
                items_spec=items_spec,
                created_at=c_ts,
                order_status="cancelled",
                payment_method="cod",
                payment_status="unpaid",
                shipment_status="cancelled",
                settlement_status="blocked",
                admin=admin,
                rng=rng,
                cancelled_at=c_ts + timedelta(hours=2),
                cancel_reason="Khách thay đổi địa chỉ nhận hàng.",
                inventory_released_at=c_ts + timedelta(hours=2),
            )
        else:
            is_cod = (idx % 3 != 0)
            settled = days_ago >= 12
            ord_obj = _create_order_bundle(
                db,
                code=f"BM-{c_ts:%Y%m%d}-H{order_seq:04d}",
                customer=buyer,
                shop=sh,
                items_spec=items_spec,
                created_at=c_ts,
                order_status="delivered",
                payment_method="cod" if is_cod else "online",
                payment_status="paid",
                shipment_status="delivered",
                settlement_status="settled" if settled else "eligible",
                admin=admin,
                rng=rng,
                delivered_at=d_ts,
                inventory_consumed_at=c_ts + timedelta(hours=10),
                cod_collected_at=d_ts if is_cod else None,
                settled=settled,
                delivery_attempts=1,
                create_reviews=(idx % 5 != 0),
            )
            created_orders_for_returns_tickets.append(ord_obj)
        order_seq += 1

    # Add 1 USERLIMIT1 voucher usage on cust_reg
    if userlimit_voucher:
        p_bc = next(p for p in prods_by_shop[shops_by_slug["bac-cuc-fashion"].id] if p.variants)
        c_ts = now - timedelta(days=14)
        d_ts = c_ts + timedelta(days=2)
        v_ord = _create_order_bundle(
            db,
            code=f"BM-{c_ts:%Y%m%d}-VLIM01",
            customer=cust_reg,
            shop=shops_by_slug["bac-cuc-fashion"],
            items_spec=[(p_bc, p_bc.variants[0], 1)],
            created_at=c_ts,
            order_status="delivered",
            payment_method="online",
            payment_status="paid",
            shipment_status="delivered",
            settlement_status="settled",
            admin=admin,
            rng=rng,
            voucher=userlimit_voucher,
            voucher_discount=min(75000, (p_bc.variants[0].price * 15) // 100),
            delivered_at=d_ts,
            inventory_consumed_at=c_ts + timedelta(hours=8),
            settled=True,
            delivery_attempts=1,
        )
        db.add(
            VoucherUsage(
                voucher_id=userlimit_voucher.id,
                user_id=cust_reg.id,
                order_id=v_ord.id,
                status="used",
                discount_amount=v_ord.voucher_discount,
                consumed_at=c_ts + timedelta(hours=8),
            )
        )

    # 2. Bulk Return Requests (>= 55) on recent delivered orders (2-5 days ago)
    # Covers single-item, partial return, sequential batch returns, and all statuses
    return_states = [
        "requested", "seller_responded", "authorized", "shipped", "received", "refunded", "rejected"
    ]
    support_orders: list[Order] = []
    for r_idx in range(56):
        buyer = regular_pool[(r_idx * 3) % len(regular_pool)]
        p1 = low_price_prods[(r_idx * 5) % len(low_price_prods)]
        p2 = low_price_prods[(r_idx * 5 + 7) % len(low_price_prods)]
        if p2.shop_id != p1.shop_id:
            shop_items = [(p1, p1.variants[0], 2)]
        else:
            shop_items = [(p1, p1.variants[0], 2), (p2, p2.variants[0], 1)]

        c_ts = now - timedelta(days=4 + (r_idx % 2), hours=r_idx % 12)
        d_ts = c_ts + timedelta(days=1, hours=18)
        state = return_states[r_idx % len(return_states)]
        is_sequential = (r_idx % 9 == 0)
        rf_failed = (state == "refunded" and not is_sequential and (r_idx % 12 == 5))
        ret_qty_first = 1 if (not is_sequential and r_idx % 2 == 0 and shop_items[0][2] >= 2) else shop_items[0][2]
        full_single_refunded = (
            state == "refunded"
            and not rf_failed
            and not is_sequential
            and len(shop_items) == 1
            and ret_qty_first == shop_items[0][2]
        )

        ord_status = (
            "returned" if full_single_refunded
            else ("delivered" if (state in ("refunded", "rejected")) else "return_requested")
        )
        pay_status = "paid"
        if is_sequential:
            pay_status = "partially_refunded"
        elif state == "refunded" and not rf_failed:
            pay_status = "refunded" if full_single_refunded else "partially_refunded"

        ro = _create_order_bundle(
            db,
            code=f"BM-{c_ts:%Y%m%d}-R{r_idx+1:04d}",
            customer=buyer,
            shop=p1.shop,
            items_spec=shop_items,
            created_at=c_ts,
            order_status=ord_status,
            payment_method="online",
            payment_status=pay_status,
            shipment_status="delivered",
            settlement_status="blocked" if state not in ("rejected",) else "pending_window",
            admin=admin,
            rng=rng,
            delivered_at=d_ts,
            inventory_consumed_at=c_ts + timedelta(hours=6),
            delivery_attempts=1,
        )
        support_orders.append(ro)

        if is_sequential:
            # Batch 1 already refunded for qty=1; Batch 2 currently open for remaining qty=1
            oi0 = ro.items[0]
            rr1 = ReturnRequest(
                order_id=ro.id,
                customer_id=buyer.id,
                reason="Lỗi nhỏ ở 1 sản phẩm trong kiện hàng, yêu cầu trả đợt 1.",
                status="refunded",
                seller_response="Đồng ý nhận lại 1 sản phẩm trước.",
                seller_responded_at=d_ts + timedelta(hours=4),
                instructions="Gửi về kho của gian hàng.",
                tracking=f"BM-SEQ1-{r_idx+1:03d}",
                item_condition="good",
                admin_inspection_note="Đạt chuẩn, hoàn tiền đợt 1.",
                restock_done_at=d_ts + timedelta(hours=18),
                refund_amount=oi0.unit_price_snapshot,
                refunded_at=d_ts + timedelta(hours=19),
                resolved_by=admin.id,
                created_at=d_ts + timedelta(hours=2),
            )
            db.add(rr1)
            db.flush()
            db.add(
                ReturnItem(
                    return_request_id=rr1.id,
                    order_item_id=oi0.id,
                    quantity=1,
                    good_quantity=1,
                    damaged_quantity=0,
                    item_condition="good",
                    refund_amount=oi0.unit_price_snapshot,
                )
            )
            db.add(
                Refund(
                    order_id=ro.id,
                    payment_id=ro.payment_record.id,
                    return_request_id=rr1.id,
                    amount=oi0.unit_price_snapshot,
                    merchandise_amount=oi0.unit_price_snapshot,
                    shipping_amount=0,
                    reason="Hoàn tiền trả hàng đợt 1",
                    trigger_type="customer_return",
                    status="succeeded",
                    processed_by=admin.id,
                    processed_at=d_ts + timedelta(hours=19),
                )
            )
            # Open Batch 2
            rr2 = ReturnRequest(
                order_id=ro.id,
                customer_id=buyer.id,
                reason="Sản phẩm còn lại cũng bị lỗi tương tự, trả đợt 2.",
                status="authorized",
                seller_response="Tiếp nhận trả đợt 2.",
                seller_responded_at=d_ts + timedelta(hours=22),
                instructions="Gửi về kho gian hàng kèm mã đơn.",
                refund_amount=oi0.unit_price_snapshot,
                created_at=d_ts + timedelta(hours=21),
            )
            db.add(rr2)
            db.flush()
            db.add(
                ReturnItem(
                    return_request_id=rr2.id,
                    order_item_id=oi0.id,
                    quantity=1,
                    refund_amount=oi0.unit_price_snapshot,
                )
            )
        else:
            # Partial or full single ReturnRequest
            oi0 = ro.items[0]
            ret_qty = ret_qty_first
            ref_amt = oi0.unit_price_snapshot * ret_qty
            effective_rr_status = "approved" if rf_failed else state
            rr = ReturnRequest(
                order_id=ro.id,
                customer_id=buyer.id,
                reason=[
                    "Sản phẩm có vết xước nhẹ ở mặt ngoài khi mở hộp.",
                    "Màu thực tế không khớp màu mình đã chọn.",
                    "Thiết bị không nhận sạc khi kiểm tra lần đầu.",
                    "Kích cỡ hơi chật, mình muốn trả để đặt lại size lớn hơn.",
                ][r_idx % 4],
                status=effective_rr_status,
                seller_response="Gian hàng đã tiếp nhận thông tin trả hàng." if state != "requested" else None,
                seller_responded_at=(d_ts + timedelta(hours=4)) if state != "requested" else None,
                instructions="Gửi kiện hàng về địa chỉ kho trên phiếu." if state in ("authorized", "shipped", "received", "refunded") else None,
                tracking=f"BM-RET-{r_idx+1:04d}" if state in ("shipped", "received", "refunded") else None,
                item_condition=("good" if r_idx % 3 else "damaged") if state in ("refunded", "rejected") else None,
                admin_inspection_note="Đã kiểm tra hàng trả và cập nhật xử lý." if state in ("refunded", "rejected") else None,
                restock_done_at=(d_ts + timedelta(hours=16)) if state == "refunded" else None,
                refund_amount=ref_amt,
                refunded_at=(d_ts + timedelta(hours=17)) if (state == "refunded" and not rf_failed) else None,
                resolved_by=admin.id if state in ("refunded", "rejected") else None,
                created_at=d_ts + timedelta(hours=2),
            )
            db.add(rr)
            db.flush()
            good_q = ret_qty if (state == "refunded" and r_idx % 3 != 0) else 0
            dmg_q = (ret_qty - good_q) if state == "refunded" else 0
            db.add(
                ReturnItem(
                    return_request_id=rr.id,
                    order_item_id=oi0.id,
                    quantity=ret_qty,
                    good_quantity=good_q,
                    damaged_quantity=dmg_q,
                    item_condition=rr.item_condition,
                    refund_amount=ref_amt if state == "refunded" else 0,
                )
            )
            if state == "refunded":
                rf_failed = (r_idx % 12 == 5)
                db.add(
                    Refund(
                        order_id=ro.id,
                        payment_id=ro.payment_record.id,
                        return_request_id=rr.id,
                        amount=ref_amt,
                        merchandise_amount=ref_amt,
                        shipping_amount=0,
                        reason=f"Hoàn tiền trả hàng #{rr.id}",
                        trigger_type="customer_return",
                        status="failed" if rf_failed else "succeeded",
                        last_error="Cổng thanh toán hoàn tiền mô phỏng gặp lỗi tạm thời" if rf_failed else None,
                        processed_by=admin.id,
                        processed_at=None if rf_failed else (d_ts + timedelta(hours=17)),
                    )
                )

    # 3. Stable Defense Case Aliases (relative timestamps -> never expire!)
    bang_tech = shops_by_slug["bang-tech-official"]
    bac_cuc = shops_by_slug["bac-cuc-fashion"]
    to_am_xanh = shops_by_slug["to-am-xanh-home"]
    suong_mai = shops_by_slug["suong-mai-beauty-sport"]

    p_headphone = db.scalar(select(Product).where(Product.slug == "tai-nghe-bluetooth-chong-on-anc-icepod"))
    p_mouse = db.scalar(select(Product).where(Product.slug == "chuot-khong-day-cong-thai-hoc-silent"))
    p_coat = db.scalar(select(Product).where(Product.slug == "ao-khoac-gio-2-lop-da-lat-arctic"))
    p_thermos = db.scalar(select(Product).where(Product.slug == "binh-giu-nhiet-inox-304-600ml-giu-lanh-24h"))
    p_sunscreen = db.scalar(select(Product).where(Product.slug == "kem-chong-nang-kiem-dau-spf50-pa-sunshield"))
    p_keyboard = db.scalar(select(Product).where(Product.slug == "ban-phim-co-khong-day-75-phan-tram-hotswap"))

    # UC14-RETRY: failed online payment within 15-min window (3m ago)
    _create_order_bundle(
        db, code="BM-UC14-RETRY", customer=khach1, shop=bang_tech,
        items_spec=[(p_mouse, p_mouse.variants[0], 1)],
        created_at=now - timedelta(minutes=3),
        order_status="pending_payment", payment_method="online", payment_status="failed",
        shipment_status="not_created", settlement_status="not_eligible",
        admin=admin, rng=rng, inventory_released_at=now - timedelta(minutes=3),
    )

    # UC14-UNKNOWN: unknown online payment awaiting admin reconcile
    _create_order_bundle(
        db, code="BM-UC14-UNKNOWN", customer=khach1, shop=bang_tech,
        items_spec=[(p_headphone, p_headphone.variants[0], 1)],
        created_at=now - timedelta(minutes=25),
        order_status="pending_payment", payment_method="online", payment_status="unknown",
        shipment_status="not_created", settlement_status="not_eligible",
        admin=admin, rng=rng,
    )

    # UC14-LATE: cancelled order with unknown online payment awaiting late-payment reconcile
    _create_order_bundle(
        db, code="BM-UC14-LATE", customer=khach2, shop=bac_cuc,
        items_spec=[(p_coat, p_coat.variants[0], 1)],
        created_at=now - timedelta(hours=2),
        order_status="cancelled", payment_method="online", payment_status="unknown",
        shipment_status="cancelled", settlement_status="blocked",
        admin=admin, rng=rng,
        cancelled_at=now - timedelta(minutes=30),
        cancel_reason="Hết thời hạn 15 phút thanh toán lại",
        inventory_released_at=now - timedelta(minutes=30),
    )

    # UC16-RETURN: delivered <2 days ago with 2 items + voucher allocation -> partial & sequential returns
    _create_order_bundle(
        db, code="BM-UC16-RETURN", customer=khach1, shop=bang_tech,
        items_spec=[(p_headphone, p_headphone.variants[0], 2), (p_mouse, p_mouse.variants[0], 1)],
        created_at=now - timedelta(days=3),
        order_status="delivered", payment_method="online", payment_status="paid",
        shipment_status="delivered", settlement_status="pending_window",
        admin=admin, rng=rng,
        voucher_discount=50000,
        delivered_at=now - timedelta(days=1, hours=12),
        inventory_consumed_at=now - timedelta(days=2, hours=12),
        delivery_attempts=1,
    )

    # UC24-FAILRET: returning_to_seller awaiting seller failed-delivery inspection & restock
    _create_order_bundle(
        db, code="BM-UC24-FAILRET", customer=khach2, shop=bang_tech,
        items_spec=[(p_mouse, p_mouse.variants[0], 2)],
        created_at=now - timedelta(days=5),
        order_status="delivery_failed", payment_method="online", payment_status="paid",
        shipment_status="returning_to_seller", settlement_status="blocked",
        admin=admin, rng=rng,
        inventory_consumed_at=now - timedelta(days=4),
        delivery_attempts=2,
        tracking_code="BMX-FAIL24",
    )

    # UC28-TRANSIT: in_transit COD order awaiting admin simulate_shipment
    _create_order_bundle(
        db, code="BM-UC28-TRANSIT", customer=khach1, shop=bang_tech,
        items_spec=[(p_keyboard, p_keyboard.variants[0], 1)],
        created_at=now - timedelta(days=1),
        order_status="handed_over", payment_method="cod", payment_status="unpaid",
        shipment_status="in_transit", settlement_status="not_eligible",
        admin=admin, rng=rng,
        inventory_consumed_at=now - timedelta(hours=12),
        tracking_code="BMX-UC28TR",
    )

    # UC29-COD: delivered COD awaiting admin collect_cod
    _create_order_bundle(
        db, code="BM-UC29-COD", customer=khach2, shop=bac_cuc,
        items_spec=[(p_coat, p_coat.variants[0], 1)],
        created_at=now - timedelta(days=2),
        order_status="delivered", payment_method="cod", payment_status="unpaid",
        shipment_status="delivered", settlement_status="pending_window",
        admin=admin, rng=rng,
        delivered_at=now - timedelta(hours=5),
        inventory_consumed_at=now - timedelta(days=1, hours=12),
        delivery_attempts=1,
    )

    # UC30-INSPECT: return_requested in status 'received' awaiting admin inspection
    ins_order = _create_order_bundle(
        db, code="BM-UC30-INSPECT", customer=khach1, shop=to_am_xanh,
        items_spec=[(p_thermos, p_thermos.variants[0], 2)],
        created_at=now - timedelta(days=5),
        order_status="return_requested", payment_method="online", payment_status="paid",
        shipment_status="delivered", settlement_status="blocked",
        admin=admin, rng=rng,
        delivered_at=now - timedelta(days=3),
        inventory_consumed_at=now - timedelta(days=4),
        delivery_attempts=1,
    )
    ins_rr = ReturnRequest(
        order_id=ins_order.id,
        customer_id=khach1.id,
        reason="1 bình bị móp nắp khi giao, 1 bình bình thường muốn trả cả 2.",
        status="received",
        seller_response="Shop đã nhận hàng trả từ đơn vị vận chuyển, chuyển Admin kiểm hàng.",
        seller_responded_at=now - timedelta(days=1),
        instructions="Gửi về kho Tổ Ấm Xanh Đà Nẵng.",
        tracking="BM-RET-INS30",
        refund_amount=ins_order.items[0].net_line_total,
        created_at=now - timedelta(days=2),
    )
    db.add(ins_rr)
    db.flush()
    db.add(ReturnItem(return_request_id=ins_rr.id, order_item_id=ins_order.items[0].id, quantity=2))

    # UC30-REFERR: approved return with failed refund awaiting admin retry
    err_order = _create_order_bundle(
        db, code="BM-UC30-REFERR", customer=khach2, shop=suong_mai,
        items_spec=[(p_sunscreen, p_sunscreen.variants[0], 1)],
        created_at=now - timedelta(days=6),
        order_status="delivered", payment_method="online", payment_status="paid",
        shipment_status="delivered", settlement_status="blocked",
        admin=admin, rng=rng,
        delivered_at=now - timedelta(days=4),
        inventory_consumed_at=now - timedelta(days=5),
        delivery_attempts=1,
    )
    err_rr = ReturnRequest(
        order_id=err_order.id,
        customer_id=khach2.id,
        reason="Tuýp kem chống nắng bị rò nắp.",
        status="approved",
        seller_response="Đồng ý hoàn trả.",
        seller_responded_at=now - timedelta(days=2),
        instructions="Gửi về kho Sương Mai TP.HCM.",
        tracking="BM-RET-ERR30",
        item_condition="damaged",
        admin_inspection_note="Xác nhận lỗi rò nắp, không nhập lại tồn kho.",
        restock_done_at=now - timedelta(hours=3),
        refund_amount=err_order.items[0].net_line_total,
        refunded_at=None,
        resolved_by=admin.id,
        created_at=now - timedelta(days=3),
    )
    db.add(err_rr)
    db.flush()
    db.add(
        ReturnItem(
            return_request_id=err_rr.id,
            order_item_id=err_order.items[0].id,
            quantity=1,
            good_quantity=0,
            damaged_quantity=1,
            item_condition="damaged",
            refund_amount=err_order.items[0].net_line_total,
        )
    )
    db.add(
        Refund(
            order_id=err_order.id,
            payment_id=err_order.payment_record.id,
            return_request_id=err_rr.id,
            amount=err_order.items[0].net_line_total,
            merchandise_amount=err_order.items[0].net_line_total,
            shipping_amount=0,
            reason="Hoàn tiền đơn BM-UC30-REFERR",
            trigger_type="customer_return",
            status="failed",
            attempt_count=1,
            last_error="Cổng thanh toán hoàn tiền mô phỏng gặp lỗi tạm thời",
            processed_by=admin.id,
        )
    )

    # UC31-PAYOUT: >8d delivered + paid awaiting admin payout
    _create_order_bundle(
        db, code="BM-UC31-PAYOUT", customer=cust_vip, shop=bang_tech,
        items_spec=[(p_headphone, p_headphone.variants[0], 1)],
        created_at=now - timedelta(days=11),
        order_status="delivered", payment_method="online", payment_status="paid",
        shipment_status="delivered", settlement_status="eligible",
        admin=admin, rng=rng,
        customer_tier="vip",
        delivered_at=now - timedelta(days=9),
        inventory_consumed_at=now - timedelta(days=10),
        delivery_attempts=1,
    )

    # 4. Support Tickets >= 55 with two-way SupportMessage threads
    ticket_subjects = [
        ("payment", "Kiểm tra đối soát giao dịch trực tuyến", "Mình thanh toán đơn nhưng hệ thống báo đang đối soát."),
        ("order", "Thay đổi ghi chú giao hàng cho đơn đang xử lý", "Nhờ shop báo shipper gọi trước 15 phút giúp mình."),
        ("shipping", "Theo dõi hành trình kiện hàng giao chậm", "Đơn đã bàn giao 2 ngày chưa thấy cập nhật mới."),
        ("return", "Hỏi tiến độ hoàn tiền yêu cầu trả hàng", "Mình đã gửi hàng trả về kho, khi nào nhận được tiền hoàn?"),
        ("account", "Cập nhật thông tin hạng thành viên VIP", "Cho mình hỏi điều kiện miễn giảm phí vận chuyển VIP."),
    ]
    ticket_statuses = ["open", "waiting_customer", "resolved"]
    all_orders_pool = support_orders + created_orders_for_returns_tickets[:40]
    for t_idx in range(56):
        ord_ref = all_orders_pool[t_idx % len(all_orders_pool)]
        u_ref = khach1 if t_idx == 0 else ord_ref.customer
        cat, subj, msg = ticket_subjects[t_idx % len(ticket_subjects)]
        st = ticket_statuses[t_idx % len(ticket_statuses)]
        if t_idx == 0:
            st = "waiting_customer"
            subj = "Theo dõi trả hàng và hoàn tiền đơn BM-UC16-RETURN"
            msg = "Mình muốn hỏi quy trình trả một phần sản phẩm trên đơn hàng vừa nhận."
        t_rec = SupportTicket(
            user_id=u_ref.id,
            order_id=ord_ref.id,
            subject=f"{subj} (#{t_idx+1:02d})",
            category=cat,
            message=msg,
            status=st,
            admin_reply="Băng Market đã tiếp nhận và kiểm tra trạng thái đơn hàng của bạn." if st != "open" else None,
            resolved_by=admin.id if st != "open" else None,
            created_at=now - timedelta(days=(t_idx % 10) + 1),
        )
        db.add(t_rec)
        db.flush()
        db.add(SupportMessage(ticket_id=t_rec.id, sender_id=u_ref.id, sender_role="customer", body=msg, created_at=t_rec.created_at))
        if st in ("waiting_customer", "resolved"):
            db.add(
                SupportMessage(
                    ticket_id=t_rec.id,
                    sender_id=admin.id,
                    sender_role="admin",
                    body="Chào bạn, bộ phận CSKH đã kiểm tra giao dịch và cập nhật trạng thái xử lý trên hệ thống.",
                    created_at=t_rec.created_at + timedelta(hours=2),
                )
            )
        if st == "resolved":
            db.add(
                SupportMessage(
                    ticket_id=t_rec.id,
                    sender_id=u_ref.id,
                    sender_role="customer",
                    body="Mình đã nhận được thông tin, cảm ơn Băng Market đã hỗ trợ nhanh chóng.",
                    created_at=t_rec.created_at + timedelta(hours=5),
                )
            )
            db.add(
                SupportMessage(
                    ticket_id=t_rec.id,
                    sender_id=admin.id,
                    sender_role="admin",
                    body="Cảm ơn bạn, phiếu hỗ trợ xin phép được đóng tại đây.",
                    created_at=t_rec.created_at + timedelta(hours=6),
                )
            )

    # 5. Cart items for khach1 & khach2 (including price-changed warning sample)
    for buyer, slugs in [
        (khach1, ["tai-nghe-bluetooth-chong-on-anc-icepod", "ao-khoac-gio-2-lop-da-lat-arctic", "binh-giu-nhiet-inox-304-600ml-giu-lanh-24h"]),
        (khach2, ["chuot-khong-day-cong-thai-hoc-silent", "sach-tu-duy-he-thong-va-ra-quyet-dinh"]),
    ]:
        for s_idx, pslug in enumerate(slugs):
            prod = db.scalar(select(Product).where(Product.slug == pslug))
            if not prod or not prod.variants:
                continue
            v = max(prod.variants, key=lambda x: x.stock_available)
            if v.stock_available < 1:
                continue
            if db.scalar(select(CartItem).where(CartItem.user_id == buyer.id, CartItem.variant_id == v.id)):
                continue
            db.add(
                CartItem(
                    user_id=buyer.id,
                    variant_id=v.id,
                    quantity=1,
                    selected=True,
                    added_price=(v.price - 15000) if s_idx == 1 else v.price,
                )
            )

    db.add(
        AuditLog(
            actor_id=admin.id,
            actor_role="admin",
            action="demo_ready",
            entity_type="system",
            entity_id="demo",
            detail_json=json.dumps({"version": DEMO_DATA_VERSION, "extra_products": len(extra_prods)}),
        )
    )
    db.commit()
