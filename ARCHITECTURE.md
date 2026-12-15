# Kiến trúc Băng Market

[Danh mục lớp và liên kết đến từng khai báo](CLASS_INDEX.md) được sinh từ source code. Chạy `python -m scripts.design_index` trong `backend` sau khi đổi tên, thêm hoặc di chuyển lớp.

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
  S --> E
  A --> R
```

- **Presentation** gồm client React và HTTP controller FastAPI. Mỗi lớp trang hiển thị dữ liệu trong `render()`. Hàm Route gọi hook để quản lý trạng thái, lấy dữ liệu và chuyển props cho lớp. Các component dùng chung có thể là hàm.
- **Business** quản lý quy tắc nghiệp vụ, điều phối giao dịch, tìm kiếm và các DTO dùng chung với controller. Ví dụ `OrderOut` là DTO trả về, còn `Order` là thực thể được lưu trữ.
- **Data** quản lý truy vấn, ghi dữ liệu, ánh xạ ORM và kết nối. Các repository dùng chung phiên SQLAlchemy của một yêu cầu. Service quyết định thời điểm flush, commit hoặc rollback để giữ tính nguyên tử.
- `core` chứa tiện ích dùng chung. `main.py` khởi tạo ứng dụng. `presentation/dependencies.py` nối phiên dữ liệu với các service và xác thực người dùng. Đây là phần lắp ghép kỹ thuật ngoài luồng gọi nghiệp vụ của Controller.
- Tầng là cách nhóm trách nhiệm. Client và máy chủ vẫn có hai thư mục vật lý riêng. Các tập tin kiểm thử, migration, script tạo dữ liệu và tài nguyên tĩnh nằm ngoài ba package nghiệp vụ.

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
| Đặt hàng | OrderController.checkout | CheckoutService.checkout |
| Xem trước mua ngay, mua lại | OrderController.preview_checkout | CartService.get_cart, CartService.direct_items |
| Shop từ chối đơn | SellerController.reject_order | OrderService.reject_order |
| Đối soát thanh toán muộn | PaymentController.admin_reconcile_payment | PaymentService.reconcile_payment |
| Hướng dẫn, gửi trả và nhận kiện | ReturnController.progress_return | ReturnService.progress_return |
| Kiểm hàng và quyết định hoàn tiền | AdminController.admin_resolve_return | ReturnService.resolve_return |
| Hủy đơn | OrderController.cancel_order | OrderService.cancel_order, InventoryService.release_reserved_once |
| Xử lý đơn | SellerController.advance_seller_order | OrderService.seller_advance_order |
| Thu hộ | PaymentController.admin_collect_cod | PaymentService.collect_cod |
| Quyết toán | PaymentController.admin_payout | SettlementService.create_payout |
| Trả hàng | ReturnController.request_return | ReturnService.create_return_request |
| Đánh giá | ReviewController.create_review | ReviewService.create_review |
| Hỗ trợ | SupportController.create_ticket | SupportService.create_ticket |

## Kiểm tra khi thay đổi

Trong thư mục backend chạy `python -m pytest -q`. Các bài trong `tests/test_architecture.py` kiểm tra chiều import, phát hiện lệnh truy vấn trực tiếp trong tầng nghiệp vụ và đối chiếu endpoint với phương thức controller. Trong thư mục frontend chạy `npm run build` và `npm run test:e2e` để kiểm tra giao diện.
