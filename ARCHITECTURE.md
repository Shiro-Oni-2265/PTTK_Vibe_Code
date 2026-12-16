# Kiến trúc Băng Market

- [Danh mục lớp và liên kết đến từng khai báo](CLASS_INDEX.md) được sinh từ source code (`python -m scripts.design_index` trong `backend`).
- [Bảng đối chiếu 475 thuộc tính UML](UML_ATTRIBUTE_MAPPING.md) và [Bảng đối chiếu 17 Generalization & 44 Association](UML_RELATIONSHIP_MAPPING.md) được sinh tự động ở chế độ chỉ đọc từ mô hình gốc (`python -m scripts.uml_audit` trong `backend`).
- [Báo cáo khắc phục 18 lỗi nghiệp vụ & giao diện](BUG_FIX_REPORT.md) tổng hợp nguyên nhân, cách sửa và bằng chứng kiểm thử hồi quy.

## Ba package logic

```mermaid
flowchart TB
  subgraph P["presentation"]
    V["views · frontend/src/pages"]
    C["controllers · backend/app/presentation/controllers"]
    V -->|Route, hook và HTTP| C
  end
  subgraph B["business"]
    S["services"]
    A["ai"]
    D["dto"]
    M["mappers"]
    BDomain["domain"]
    S --> M
    S --> BDomain
    M --> BDomain
    S --> A
    S --> D
  end
  subgraph L["data"]
    R["repositories"]
    E["entities"]
    DB["database"]
    R --> E
    R --> DB
  end
  C --> S
  C --> D
  S --> R
  M --> E
  S --> E
  A --> R
```

- **Presentation** gồm client React và HTTP controller FastAPI. Mỗi lớp trang hiển thị dữ liệu trong `render()`. Hàm Route gọi hook để quản lý trạng thái, lấy dữ liệu và chuyển props cho lớp. Các component dùng chung có thể là hàm.
- **Business** quản lý quy tắc nghiệp vụ, điều phối giao dịch, tìm kiếm và các DTO dùng chung với controller. Ví dụ `OrderOut` là DTO trả về, còn `Order` là thực thể được lưu trữ.
- **Data** quản lý truy vấn, ghi dữ liệu, ánh xạ ORM và kết nối. Các repository dùng chung phiên SQLAlchemy của một yêu cầu. Service quyết định thời điểm flush, commit hoặc rollback để giữ tính nguyên tử.
- `core` chứa tiện ích dùng chung. `main.py` khởi tạo ứng dụng. `presentation/dependencies.py` nối phiên dữ liệu với các service và xác thực người dùng. Đây là phần lắp ghép kỹ thuật ngoài luồng gọi nghiệp vụ của Controller.
- Tầng là cách nhóm trách nhiệm. Client và máy chủ vẫn có hai thư mục vật lý riêng. Các tập tin kiểm thử, migration, script tạo dữ liệu và tài nguyên tĩnh nằm ngoài ba package nghiệp vụ.

## Đối chiếu 55 lớp phân tích

Mô hình gốc nằm trong [BangMarket-Analysis-55.vpp](docs/uml/BangMarket-Analysis-55.vpp). Có 35 lớp miền trong `business.domain`, một DTO `SearchIntent` trong `business.dto` và 19 thực thể trong `data.entities`. Khi cùng tên, bảng ưu tiên lớp miền. Chẳng hạn `business.domain.users.User` định nghĩa vai trò, còn `data.entities.user.User` ánh xạ tài khoản trong cơ sở dữ liệu. Mapper chuyển dữ liệu giữa hai lớp.

| Luồng | Lớp phân tích | Điểm kiểm tra trong source |
|---|---|---|
| Đăng nhập, kiểm tra quyền, hồ sơ và thống kê vai trò | User, FullName, Seller, Administrator, Address | [AuthService](backend/app/business/services/auth_service.py), [account_from_record](backend/app/business/mappers/users.py), [ReportRepository](backend/app/data/repositories/report_repo.py) |
| Xếp hạng theo chi tiêu ròng 365 ngày và giảm phí giao hàng | Customer, CustomerNew, CustomerRegular, CustomerVIP | [classify_customer](backend/app/business/domain/customer.py), [UserRepository.customer_spend_stats_365d](backend/app/data/repositories/user_repo.py) |
| Đăng bán, bất biến SKU mặc định, hậu kiểm duyệt và thông số | Product, Book, Electronics, Clothes, Shoes, Laptop, Mobile, Headphone, Smartphone, FeaturePhone | [build_product_domain](backend/app/business/domain/products.py), [CatalogService](backend/app/business/services/catalog_service.py), [spec_matcher](backend/app/core/spec_matcher.py) |
| Danh mục, gian hàng, ảnh, sổ cái tồn kho và lịch sử giá | Category, Shop, ProductImage, ProductVariant, InventoryAdjustment, VariantPriceHistory | [CatalogRepository](backend/app/data/repositories/catalog_repo.py), [InventoryService](backend/app/business/services/inventory_service.py) |
| Tìm kiếm chính xác trên cùng một SKU và nhận dạng giọng nói | SearchFilter, SearchIntent, SearchResult, VoiceTranscript | [SearchService](backend/app/business/services/search_service.py), [spec_matcher](backend/app/core/spec_matcher.py) |
| Giỏ hàng, báo giá từng shop, chính sách voucher và tách đơn | Cart, CartItem, CheckoutQuote, ShopQuote, QuoteLine, Voucher, VoucherUsage, CheckoutGroup | [CheckoutService](backend/app/business/services/checkout_service.py), [VoucherPolicy](backend/app/business/domain/voucher.py), [quy tắc báo giá](backend/app/business/domain/quote.py) |
| Đặt hàng, tự hủy đơn quá hạn 15 phút, bàn giao và vận chuyển | Order, OrderItem, Shipping, ShipmentEvent | [OrderService](backend/app/business/services/order_service.py), [mapper](backend/app/business/mappers/mappers.py) |
| Thu tiền, thanh toán lại giữ mã đơn và đối soát tiền muộn | Payment, PayCash, PayCredit, PaymentAttempt, PaymentEvent | [PaymentService](backend/app/business/services/payment_service.py), [CheckoutService.retry_payment](backend/app/business/services/checkout_service.py) |
| Trả hàng nhiều đợt độc lập (`approved` vs `refunded`) và thử lại hoàn tiền | ReturnRequest, ReturnItem, ReturnEvidence, Refund | [ReturnService](backend/app/business/services/return_service.py), [PaymentService.retry_refund](backend/app/business/services/payment_service.py), [UploadService](backend/app/business/services/upload_service.py) |
| Báo cáo tài chính thống nhất, quyết toán 5% và nhật ký | Settlement, AuditLog | [SettlementService](backend/app/business/services/settlement_service.py), [ReportRepository](backend/app/data/repositories/report_repo.py) |
| Đánh giá và hỗ trợ hai chiều | Review, SupportTicket, SupportMessage | [ReviewService](backend/app/business/services/review_service.py), [SupportService](backend/app/business/services/support_service.py) |

Trong thư mục `backend`, chạy `python -m pytest -q -p scripts.analysis_coverage tests/test_regression_mandatory.py tests/test_business_rules.py` bằng môi trường ảo của dự án. Plugin đọc file Visual Paradigm ở chế độ chỉ đọc và đối chiếu 17 quan hệ kế thừa trực tiếp. Trong thời gian xử lý HTTP, plugin ghi nhận đối tượng được khởi tạo hoặc nạp bởi ORM cùng các lớp cha của nó. Dữ liệu khởi tạo trước yêu cầu được loại khỏi phép đo. Kiểm tra này đo mức sử dụng lớp, không đo độ phủ từng thuộc tính hoặc từng nhánh xử lý. Các dịch vụ nhận dạng giọng nói được mô phỏng trong kiểm thử.

## Sơ đồ lớp rút gọn cho danh sách đơn mua

```mermaid
classDiagram
  namespace presentation {
    class OrdersListPage {
      +render()
    }
    class OrderController {
      +list_orders(status, user, service)$
    }
  }
  namespace business {
    class OrderService {
      +list_customer_orders(user, status)
    }
    class OrderOut
  }
  namespace data {
    class CommerceRepository {
      +list_customer_orders(customer_id, status)
    }
    class Order
    class OrderItem
  }
  OrderController ..> OrderService : service
  OrderService ..> OrderOut : builds
  OrderService --> CommerceRepository : repo
  CommerceRepository ..> Order : queries
  Order "1" --> "*" OrderItem : items
```

`OrdersListPage` nhận dữ liệu qua props. Đường đi qua hook được thể hiện trong sơ đồ trình tự bên dưới. Ký hiệu $ là phương thức tĩnh. Các hàm Route và hook là thành phần điều phối giao diện.

## Trình tự xem đơn hàng

```mermaid
sequenceDiagram
    actor Buyer as Khách hàng
    participant Route as OrdersListRoute
    participant Hook as useOrdersListPage
    participant C as OrderController
    participant S as OrderService
    participant R as CommerceRepository
    participant View as OrdersListPage
    Buyer->>Route: Mở /don-hang
    Route->>Hook: useOrdersListPage()
    Hook->>C: GET /api/v1/orders
    C->>S: list_customer_orders(user, status)
    S->>R: list_customer_orders(user.id, status)
    R-->>S: list[Order]
    S-->>C: list[OrderOut]
    C-->>Hook: JSON
    Hook-->>Route: viewProps
    Route->>View: render()
    View-->>Buyer: Danh sách đơn
```

## Các luồng để tra cứu khi vẽ

| Nghiệp vụ | Điểm vào | Lớp xử lý chính |
|---|---|---|
| Địa chỉ | AuthController.create_address | AddressService.create_address |
| Thêm hàng | CartController.add_cart_item | CartService.add_item |
| Báo giá đặt hàng | OrderController.checkout_quote | CheckoutService.quote |
| Đặt hàng đa shop | OrderController.checkout | CheckoutService.checkout, InventoryService |
| Thanh toán lại giữ mã đơn | OrderController.retry_order_payment | CheckoutService.retry_payment, InventoryService.reserve_order_items_for_retry |
| Tự hủy đơn quá hạn 15 phút | FastAPI lifespan / OrderService | OrderService.expire_overdue_orders, InventoryService.release_reserved_once |
| Xem trước mua ngay, mua lại | OrderController.preview_checkout | CartService.get_cart, CartService.direct_items |
| Shop từ chối đơn | SellerController.reject_order | OrderService.reject_order |
| Đối soát thanh toán muộn | PaymentController.admin_reconcile_payment | PaymentService.reconcile_payment |
| Hướng dẫn, gửi trả và nhận kiện | ReturnController.progress_return | ReturnService.progress_return |
| Kiểm hàng trả và tạo giao dịch hoàn | AdminController.admin_resolve_return | ReturnService.resolve_return, OrderService.recompute_order_financial_and_return_state |
| Thử lại giao dịch hoàn lỗi | PaymentController.admin_retry_refund | PaymentService.retry_refund, OrderService.recompute_order_financial_and_return_state |
| Hủy đơn | OrderController.cancel_order | OrderService.cancel_order, InventoryService.release_reserved_once |
| Xử lý đơn | SellerController.advance_seller_order | OrderService.seller_advance_order, InventoryService.consume_for_handover_once |
| Thu hộ | PaymentController.admin_collect_cod | PaymentService.collect_cod |
| Quyết toán & báo cáo tài chính | PaymentController.admin_payout | SettlementService.create_payout, SettlementService.summarize_financial_rows |
| Trả hàng nhiều đợt | ReturnController.request_return | ReturnService.create_return_request |
| Đánh giá | ReviewController.create_review | ReviewService.create_review |
| Hỗ trợ | SupportController.create_ticket | SupportService.create_ticket |

## Kiểm tra khi thay đổi

Trong thư mục backend chạy `python -m pytest -q`. Các bài trong `tests/test_architecture.py` kiểm tra chiều import, phát hiện lệnh truy vấn trực tiếp trong tầng nghiệp vụ và đối chiếu endpoint với phương thức controller. Trong thư mục frontend chạy `npm run build` và `npm run test:e2e` để kiểm tra giao diện.
