# Báo cáo khắc phục 18 lỗi nghiệp vụ & giao diện — Băng Market

Tài liệu này tổng hợp chi tiết **18 lỗi (`BUG-01` đến `BUG-18`)** đã được xử lý triệt để trước buổi bảo vệ đồ án, kèm **7 thuộc tính thống kê vai trò (`Seller`, `Administrator`)** được bổ sung luồng dữ liệu thật và bằng chứng kiểm thử hồi quy tự động.

---

## 1. Bảng tổng hợp 18 lỗi và trạng thái nghiệm thu

| Mã lỗi | Nhóm nghiệp vụ | Mô tả vấn đề trước khi sửa | Trạng thái | Kiểm thử chứng minh |
|---|---|---|---|---|
| `BUG-01` | Trả hàng & Hoàn tiền | Khoản hoàn tiền thất bại vẫn khóa đợt trả hàng tiếp theo hoặc gộp chung trạng thái yêu cầu trả với giao dịch hoàn tiền | **ĐÃ SỬA** | `TEST-01`, `test_migrations.py` |
| `BUG-02` | Trả hàng & Hoàn tiền | Đơn hàng chuyển sang `refunded` / `returned` ngay khi duyệt kiểm hàng dù giao dịch `Refund` bị lỗi (`failed`) | **ĐÃ SỬA** | `TEST-01`, `TEST-02` |
| `BUG-03` | Thanh toán lại | Giao diện dùng "Mua lại" tạo đơn mới thay vì gọi API thanh toán lại trên đơn hiện có | **ĐÃ SỬA** | `TEST-05`, Playwright `customer-flows.spec.ts` |
| `BUG-04` | Sổ cái tồn kho | Thao tác giữ lại tồn kho khi `retry_payment` chưa ghi bản ghi `InventoryAdjustment` khiến tổng nhật ký kho lệch tồn thực tế | **ĐÃ SỬA** | `TEST-03` |
| `BUG-05` | Đặt hàng đa gian hàng | `shop_online_outcomes` cho phép thiếu shop, truyền shop lạ hoặc tự mặc định kết quả `"paid"` khi thiếu dữ liệu | **ĐÃ SỬA** | `TEST-04` |
| `BUG-06` | Vòng đời đơn chờ thanh toán | Đơn `pending_payment` thanh toán lỗi quá 15 phút chỉ bị chặn khi bấm thử lại, chưa tự động chuyển sang hủy theo chu kỳ | **ĐÃ SỬA** | `TEST-06` |
| `BUG-07` | Hạng khách hàng | Chi tiêu xét hạng VIP chưa tính đơn đang yêu cầu trả hoặc trừ nhầm khoản hoàn lỗi; lệch số đơn hợp lệ khi đơn bị hoàn 100% | **ĐÃ SỬA** | `TEST-07` |
| `BUG-08` | Báo cáo tài chính | Công thức GMV, doanh thu đã thu, tiền hoàn, doanh thu ròng và phí nền tảng chưa đồng nhất giữa Seller, Admin và Quyết toán | **ĐÃ SỬA** | `TEST-08` |
| `BUG-09` | Quyết toán gian hàng | Quyết toán chưa khóa chặt khi đơn còn khoản hoàn tiền lỗi (`failed`/`pending`) hoặc chưa phân biệt phí dự kiến với phí đã quyết toán | **ĐÃ SỬA** | `TEST-02`, `TEST-08` |
| `BUG-10` | Bất biến SKU mặc định | Cho phép tạo/sửa SKU vừa ngừng hoạt động vừa là mặc định, hoặc tắt SKU mặc định mà không chuyển sang SKU hoạt động kế tiếp | **ĐÃ SỬA** | `TEST-09`, `test_migrations.py` |
| `BUG-11` | Kiểm duyệt sản phẩm | Sản phẩm đang `hidden` khi sửa nội dung rồi `reopen` vẫn khôi phục thẳng `approved`, bỏ qua bước kiểm duyệt lại | **ĐÃ SỬA** | `TEST-09` |
| `BUG-12` | Chính sách Voucher | Cập nhật voucher (`PATCH`) thiếu kiểm tra `ends_at > starts_at` và giới hạn tổng so với số lượt đã dùng; kiểm tra lại hiệu lực khi thanh toán lại | **ĐÃ SỬA** | `TEST-10` |
| `BUG-13` | Tìm kiếm thông số SKU | Tìm kiếm chuỗi con làm `6GB` khớp nhầm `16GB`, `8GB` khớp nhầm `128GB`, `L` khớp nhầm `XL` hoặc khớp chéo giữa nhiều SKU khác nhau | **ĐÃ SỬA** | `TEST-11` |
| `BUG-14` | Kiểm hàng trả | API kiểm hàng trả chưa từ chối `order_item_id` trùng lặp hoặc không thuộc yêu cầu trả hàng đang xử lý | **ĐÃ SỬA** | `TEST-02` |
| `BUG-15` | Chống tạo đơn trùng | `request_hash` của `idempotency_key` chưa bao gồm trường `note` đã chuẩn hóa | **ĐÃ SỬA** | `TEST-12` |
| `BUG-16` | Hiển thị trạng thái đơn | Trang xác nhận nhóm đơn nhiều shop và chi tiết đơn chưa phân tách ưu tiên hủy/đối soát/thanh toán lỗi/hoàn một phần | **ĐÃ SỬA** | `TEST-01`, `TEST-04`, `TEST-05` |
| `BUG-17` | Múi giờ & Lọc ngày | Chuỗi thời gian SQLite thiếu hậu tố UTC và bộ lọc `date_to` dễ bỏ sót giao dịch ở mili-giây cuối ngày theo giờ Việt Nam | **ĐÃ SỬA** | `TEST-12` |
| `BUG-18` | Đồng bộ cache giao diện | React Query chưa vô hiệu hóa đầy đủ các khóa truy vấn liên quan (nhóm checkout, hạng khách, báo cáo, sổ kho) sau thao tác | **ĐÃ SỬA** | Playwright E2E (`4/4`) |

---

## 2. Chi tiết nguyên nhân, giải pháp và file thay đổi theo từng lỗi

### Giai đoạn 1 — Trả hàng và Hoàn tiền (`BUG-01`, `BUG-02`, `BUG-14`)

#### `BUG-01` — Tách trạng thái chấp thuận hàng trả (`approved`) và hoàn tiền thành công (`refunded`)
- **Nguyên nhân:** `ReturnRequest` chuyển thẳng từ `received` sang `refunded` khi Admin bấm duyệt và partial unique index `uq_return_requests_one_open_per_order` chỉ loại trừ `('refunded', 'rejected')`, dẫn tới khó tách bạch tiến trình nhận hàng trả với tiến trình tài chính của từng giao dịch `Refund`.
- **Cách sửa:**
  - Bổ sung trạng thái `approved` cho `ReturnRequest` khi đã kiểm hàng và chấp thuận hoàn tiền nhưng giao dịch `Refund` chưa thành công; chỉ chuyển sang `refunded` khi `Refund.status == 'succeeded'`.
  - Mở rộng migration Alembic [e7a91b3c4d5f_separate_return_approval_and_refund_lifecycle.py](backend/alembic/versions/e7a91b3c4d5f_separate_return_approval_and_refund_lifecycle.py) để cập nhật `uq_return_requests_one_open_per_order` (`WHERE status NOT IN ('approved', 'refunded', 'rejected')`) và phân loại lại dữ liệu cũ có hoàn tiền lỗi về `approved`.
  - Cho phép khách tạo đợt trả tiếp theo cho số lượng còn lại trong hạn 7 ngày ngay sau khi đợt trước đạt `approved`, đồng thời trừ số lượng `approved + refunded` khỏi `returnable_qty`.
- **File thay đổi:** [cart_order.py](backend/app/business/domain/cart_order.py), [commerce.py](backend/app/data/entities/commerce.py), [return_service.py](backend/app/business/services/return_service.py), [payment_service.py](backend/app/business/services/payment_service.py), [order_service.py](backend/app/business/services/order_service.py), [OrdersPages.tsx](frontend/src/pages/OrdersPages.tsx), [AdminOrder.tsx](frontend/src/components/AdminOrder.tsx).
- **Bằng chứng kiểm thử:** `test_01_sequential_return_after_failed_refund_and_status_separation` ([test_pre_defense_12_scenarios.py](backend/tests/test_pre_defense_12_scenarios.py)) và `test_alembic_e7a91b3c4d5f_reclassifies_failed_refund_returns_and_default_sku` ([test_migrations.py](backend/tests/test_migrations.py)).

#### `BUG-02` — Chuẩn hóa `Order.payment_status` và công thức hoàn tiền từ giao dịch `Refund` thực tế
- **Nguyên nhân:** `Order.payment_status` từng được gán thành `partially_refunded` / `refunded` ngay lúc duyệt yêu cầu trả hàng, kể cả khi `simulate_refund_failure=True` làm giao dịch `Refund` mang trạng thái `failed`.
- **Cách sửa:** Tập trung hàm `recompute_order_financial_and_return_state()` trong [order_service.py](backend/app/business/services/order_service.py) tính tổng tiền hoàn từ **chỉ các `Refund` có `status == 'succeeded'`**: `0đ -> paid`, `0 < hoàn < tiền hàng ròng -> partially_refunded`, `hoàn >= tiền hàng ròng -> refunded` (và chuyển `order_status = 'returned'` khi toàn bộ hàng đã hoàn tiền xong). Giữ phân bổ phần dư voucher chính xác đến từng đồng qua `OrderItem.unit_refund_amount_range()`.
- **File thay đổi:** [order_service.py](backend/app/business/services/order_service.py), [return_service.py](backend/app/business/services/return_service.py), [payment_service.py](backend/app/business/services/payment_service.py), [commerce.py](backend/app/business/dto/commerce.py).
- **Bằng chứng kiểm thử:** `test_01_sequential_return_after_failed_refund_and_status_separation`, `test_02_multiple_failed_refunds_out_of_order_concurrent_retry_and_inspection_validation`.

#### `BUG-14` — Ràng buộc chặt dữ liệu kiểm hàng trả và chống nhập kho trùng
- **Nguyên nhân:** Danh sách `items` gửi lên `POST /api/v1/admin/returns/{id}/resolve` chưa chặn `order_item_id` lặp lại hoặc `order_item_id` không nằm trong `ReturnRequest` hiện tại.
- **Cách sửa:** Kiểm tra tập `order_item_id` không trùng lặp, khớp chính xác các dòng thuộc `ReturnRequest`, kiểm tra `0 <= good_quantity <= return_item.quantity`, khóa ghi giao dịch (`begin_write`) và đánh dấu `restock_done_at` để đảm bảo nhập kho đúng một lần và thử lại hoàn tiền (`retry_refund`) chỉ cập nhật tài chính (chặn đua đồng thời bằng kiểm tra trạng thái trong transaction).
- **File thay đổi:** [return_service.py](backend/app/business/services/return_service.py), [payment_service.py](backend/app/business/services/payment_service.py).
- **Bằng chứng kiểm thử:** `test_02_multiple_failed_refunds_out_of_order_concurrent_retry_and_inspection_validation`.

---

### Giai đoạn 2 — Thanh toán, Đặt hàng và Tồn kho (`BUG-03`, `BUG-04`, `BUG-05`, `BUG-06`, `BUG-15`)

#### `BUG-03` — Thống nhất luồng thanh toán lại giữ nguyên mã đơn và snapshot giá
- **Nguyên nhân:** Màn hình xác nhận đơn và chi tiết đơn trước đây điều hướng người mua sang luồng mua lại (tạo đơn mới) thay vì gọi endpoint thanh toán lại trên đơn thất bại.
- **Cách sửa:** Tích hợp trực tiếp thao tác `POST /api/v1/orders/{id}/payments/retry` ngay trên [CartCheckoutPages.tsx](frontend/src/pages/CartCheckoutPages.tsx) và [OrdersPages.tsx](frontend/src/pages/OrdersPages.tsx) dựa trên cờ `can_retry_payment`, giữ nguyên `order_id`, `order_code`, `checkout_group_id` và snapshot giá, đồng thời tách riêng nút "Mua lại đơn mới". Cập nhật bài E2E [customer-flows.spec.ts](frontend/e2e/customer-flows.spec.ts).
- **File thay đổi:** [CartCheckoutPages.tsx](frontend/src/pages/CartCheckoutPages.tsx), [OrdersPages.tsx](frontend/src/pages/OrdersPages.tsx), [checkout_service.py](backend/app/business/services/checkout_service.py), [customer-flows.spec.ts](frontend/e2e/customer-flows.spec.ts).
- **Bằng chứng kiểm thử:** `test_04_multishop_checkout_payment_outcome_validation_and_rollback`, `test_05_payment_retry_keeps_order_identity_snapshot_and_group_summary` và Playwright `customer-flows.spec.ts`.

#### `BUG-04` — Ghi đầy đủ sổ cái `InventoryAdjustment` cho mọi biến động tồn kho
- **Nguyên nhân:** Khi thanh toán lại (`retry_payment`), hệ thống trừ `stock_available` và cộng `stock_reserved` bằng câu lệnh nguyên tử nhưng bỏ sót bản ghi `InventoryAdjustment`, làm tổng biến động sổ kho không khớp tồn thực tế sau nhiều lần thử.
- **Cách sửa:** Tập trung toàn bộ thao tác giữ tồn đặt hàng, giữ tồn thanh toán lại (`reserve_order_items_for_retry`), giải phóng tồn (`release_reserved_once`), tiêu thụ khi bàn giao (`consume_for_handover_once`) và nhập kho hàng trả (`restock_good_items`) vào [inventory_service.py](backend/app/business/services/inventory_service.py), luôn ghi `InventoryAdjustment` trong cùng transaction.
- **File thay đổi:** [inventory_service.py](backend/app/business/services/inventory_service.py), [checkout_service.py](backend/app/business/services/checkout_service.py).
- **Bằng chứng kiểm thử:** `test_03_failed_payments_then_retry_success_inventory_ledger_reconciliation`.

#### `BUG-05` — Kiểm tra chặt kết quả thanh toán trực tuyến nhiều gian hàng trước khi giữ tài nguyên
- **Nguyên nhân:** `CheckoutRequest.online_outcome` từng có giá trị mặc định `"paid"` và chưa kiểm tra đầy đủ các khóa trong `shop_online_outcomes`.
- **Cách sửa:** Bỏ mặc định tự động `"paid"` trên `CheckoutRequest.online_outcome`; kiểm tra toàn bộ `shop_online_outcomes` trước khi giữ tồn/voucher hoặc tạo đơn: từ chối shop không thuộc phiên checkout (`422`), yêu cầu đủ tất cả shop nếu không truyền `online_outcome` chung (`422`), và dùng `online_outcome` chung làm mặc định khi có truyền.
- **File thay đổi:** [commerce.py](backend/app/business/dto/commerce.py), [checkout_service.py](backend/app/business/services/checkout_service.py), [CartCheckoutPages.tsx](frontend/src/pages/CartCheckoutPages.tsx).
- **Bằng chứng kiểm thử:** `test_04_multishop_checkout_payment_outcome_validation_and_rollback`, `test_05_payment_retry_keeps_order_identity_snapshot_and_group_summary`.

#### `BUG-06` — Tự động hủy đơn `pending_payment` quá hạn 15 phút
- **Nguyên nhân:** Đơn thanh toán trực tuyến thất bại quá 15 phút chưa có tiến trình quét tự động chuyển trạng thái hủy.
- **Cách sửa:** Xây dựng `OrderService.expire_overdue_orders()` và `effective_payment_deadline()` trong [order_service.py](backend/app/business/services/order_service.py), kích hoạt khi khởi động ứng dụng, định kỳ mỗi 60 giây trong `lifespan` của [main.py](backend/app/main.py) và ngay tại ranh giới đọc/thanh toán lại đơn. Chỉ tự hủy đơn `pending_payment` có thanh toán `failed`, bảo toàn đơn `unknown` chờ Admin đối soát và đảm bảo idempotent đúng một lần.
- **File thay đổi:** [order_service.py](backend/app/business/services/order_service.py), [commerce_repo.py](backend/app/data/repositories/commerce_repo.py), [main.py](backend/app/main.py).
- **Bằng chứng kiểm thử:** `test_06_auto_expire_overdue_failed_orders_once_and_preserve_unknown`.

#### `BUG-15` — Đưa ghi chú đơn hàng (`note`) đã chuẩn hóa vào `request_hash` chống tạo đơn trùng
- **Nguyên nhân:** Hàm băm payload của `CheckoutIdempotency` chưa đưa `note` vào dữ liệu băm, nên hai yêu cầu cùng `idempotency_key` nhưng khác `note` không bị phát hiện xung đột `409`.
- **Cách sửa:** Phiên bản hóa `request_hash` dạng `"v2:" + sha256(...)` có chứa `note` đã chuẩn hóa khoảng trắng, vẫn tương thích ngược với bản ghi hash cũ không có tiền tố `"v2:"`.
- **File thay đổi:** [checkout_service.py](backend/app/business/services/checkout_service.py).
- **Bằng chứng kiểm thử:** `test_12_near_midnight_vn_date_bounds_utc_serialization_and_note_idempotency`.

---

### Giai đoạn 3 — Hạng khách hàng, Doanh thu và Quyết toán (`BUG-07`, `BUG-08`, `BUG-09`)

#### `BUG-07` — Chuẩn hóa công thức xếp hạng `CustomerNew` / `CustomerRegular` / `CustomerVIP`
- **Nguyên nhân:** Truy vấn chi tiêu 365 ngày từng loại nhầm đơn đang mở yêu cầu trả hàng (`return_requested`) hoặc chưa đồng bộ giữa số đơn hợp lệ toàn thời gian với đơn đã hoàn tiền 100%.
- **Cách sửa:** Cập nhật `UserRepository.customer_spend_stats_365d()` trong [user_repo.py](backend/app/data/repositories/user_repo.py): tính tiền hàng sau voucher (loại trừ phí vận chuyển) trên các đơn đã giao và đã thu tiền (`delivered`, `return_requested`, `returned`; đơn COD phải có `cod_collected_at`), chỉ trừ phần tiền hàng của các `Refund` đã `succeeded`, và loại bỏ đơn có chi tiêu ròng bằng `0` khỏi số đơn hợp lệ. Giữ nguyên `customer_tier_snapshot` trên các đơn lịch sử.
- **File thay đổi:** [user_repo.py](backend/app/data/repositories/user_repo.py), [customer.py](backend/app/business/domain/customer.py).
- **Bằng chứng kiểm thử:** `test_07_customer_vip_promotion_and_demotion_across_return_states`.

#### `BUG-08` & `BUG-09` — Thống nhất công thức tài chính đa cổng và khóa quyết toán khi còn hoàn tiền lỗi
- **Nguyên nhân:** Báo cáo tổng quan Seller, báo cáo Admin và chi tiết quyết toán từng tự cộng các cột khác nhau, chưa tách rõ phí nền tảng dự kiến với phí đã quyết toán thực tế từ bảng `Settlement`.
- **Cách sửa:**
  - Tập trung công thức tại `SettlementService.summarize_financial_rows()` ([settlement_service.py](backend/app/business/services/settlement_service.py)) và `ReportRepository` ([report_repo.py](backend/app/data/repositories/report_repo.py)): `gross_gmv`, `collected_revenue`, `refund_total`, `merchandise_refund_total`, `shipping_refund_total`, `net_revenue`, `estimated_platform_fee` (`floor(5% * net_order)`), `settled_platform_fee`, `expected_seller_net`, `settled_payout`.
  - Khóa quyết toán (`payout_eligible = False`) bất cứ khi nào đơn còn yêu cầu trả đang mở hoặc còn bản ghi `Refund` ở trạng thái `pending`/`failed`.
- **File thay đổi:** [settlement_service.py](backend/app/business/services/settlement_service.py), [report_repo.py](backend/app/data/repositories/report_repo.py), [seller_portal_service.py](backend/app/business/services/seller_portal_service.py), [admin_service.py](backend/app/business/services/admin_service.py).
- **Bằng chứng kiểm thử:** `test_08_financial_reconciliation_settlement_and_7_role_attributes`, `test_02_multiple_failed_refunds_out_of_order_concurrent_retry_and_inspection_validation`.

---

### Giai đoạn 4 — Quản lý sản phẩm, SKU, Voucher và Tìm kiếm (`BUG-10`, `BUG-11`, `BUG-12`, `BUG-13`)

#### `BUG-10` — Bất biến SKU mặc định đang hoạt động trên `Product`
- **Nguyên nhân:** Thiếu kiểm tra trường hợp SKU vừa `is_active=False` vừa `is_default=True`, hoặc khi tắt SKU mặc định chưa tự động đôn SKU hoạt động kế tiếp theo thứ tự ID tăng dần.
- **Cách sửa:** Đưa quy tắc vào `Product.validate_publication_variants()` ([products.py](backend/app/business/domain/products.py)) và `CatalogService._sync_product_default_sku()` ([catalog_service.py](backend/app/business/services/catalog_service.py)), tái sử dụng xuyên suốt khi tạo, thêm/sửa SKU, mở bán lại và duyệt sản phẩm, kèm chuẩn hóa dữ liệu cũ trong migration `e7a91b3c4d5f`.
- **File thay đổi:** [products.py](backend/app/business/domain/products.py), [catalog_service.py](backend/app/business/services/catalog_service.py), [admin_service.py](backend/app/business/services/admin_service.py).
- **Bằng chứng kiểm thử:** `test_09_default_sku_invariants_and_moderation_on_hidden_edit`, `test_migrations.py`.

#### `BUG-11` — Vô hiệu hóa phê duyệt cũ khi sửa nội dung sản phẩm hoặc đặc tính SKU đang ẩn
- **Nguyên nhân:** Khi sản phẩm đang ở trạng thái `hidden`, thao tác sửa nội dung giữ `status='hidden'` nhưng không xóa `approved_at`, khiến lệnh `reopen` sau đó khôi phục thẳng `approved` mà không qua kiểm duyệt.
- **Cách sửa:** Bổ sung `CatalogService._invalidate_product_approval()`: nếu sản phẩm đang `approved` thì chuyển về `pending`; nếu đang `hidden` thì giữ `hidden` đồng thời xóa `approved_at = None` để khi `reopen` bắt buộc chuyển sang `pending`. Sản phẩm chỉ `hide` rồi `reopen` không sửa nội dung vẫn khôi phục `approved` bình thường. Đồng bộ `hybrid_index` sau mọi thao tác đổi khả năng hiển thị.
- **File thay đổi:** [catalog_service.py](backend/app/business/services/catalog_service.py), [seller_portal_service.py](backend/app/business/services/seller_portal_service.py).
- **Bằng chứng kiểm thử:** `test_09_default_sku_invariants_and_moderation_on_hidden_edit`.

#### `BUG-12` — Tái sử dụng `VoucherPolicy.validate_definition()` cho cả tạo mới, cập nhật và thanh toán lại
- **Nguyên nhân:** `PATCH /api/v1/seller/vouchers/{id}` trước đây chưa kiểm tra đầy đủ `ends_at > starts_at` và `usage_limit_total >= used_count`.
- **Cách sửa:** Đưa toàn bộ ràng buộc cấu hình voucher vào `VoucherPolicy.validate_definition()` ([voucher.py](backend/app/business/domain/voucher.py)), gọi thống nhất khi tạo và cập nhật voucher. Khi `retry_payment`, kiểm tra lại hiệu lực/lượt dùng của voucher tại thời điểm thử lại nhưng giữ nguyên mức `voucher_discount` đã chốt trên snapshot đơn.
- **File thay đổi:** [voucher.py](backend/app/business/domain/voucher.py), [catalog_service.py](backend/app/business/services/catalog_service.py), [checkout_service.py](backend/app/business/services/checkout_service.py).
- **Bằng chứng kiểm thử:** `test_10_voucher_create_update_policy_and_retry_slot_handling`.

#### `BUG-13` — So khớp chính xác thông số kỹ thuật và bộ lọc kết hợp trên cùng một SKU
- **Nguyên nhân:** So khớp chuỗi con `LIKE '%6GB%'` hoặc `LIKE '%L%'` khiến `6GB` khớp nhầm `16GB`, `8GB` khớp nhầm `128GB`, `L` khớp nhầm `XL`.
- **Cách sửa:** Xây dựng bộ so khớp thuần Python [spec_matcher.py](backend/app/core/spec_matcher.py) (`bm_spec_match` đăng ký vào SQLite connection trong [database.py](backend/app/data/database.py)): chuẩn hóa đơn vị dung lượng về MiB cho RAM/SSD, tách danh sách kích cỡ rời rạc cho quần áo/giày, chuẩn hóa dấu gạch ISBN, so khớp rời rạc phiên bản hệ điều hành/kết nối, ưu tiên thuộc tính khai báo ở mức SKU và kiểm tra giá + tồn + kích cỡ + thông số **đồng thời trên cùng một `ProductVariant` đang hoạt động** cho cả tìm kiếm thường và tìm kiếm AI.
- **File thay đổi:** [spec_matcher.py](backend/app/core/spec_matcher.py), [database.py](backend/app/data/database.py), [catalog_repo.py](backend/app/data/repositories/catalog_repo.py), [search_service.py](backend/app/business/services/search_service.py).
- **Bằng chứng kiểm thử:** `test_11_exact_same_sku_specification_search_regular_and_ai`.

---

### Giai đoạn 5 — Giao diện, Thời gian và Đồng bộ dữ liệu (`BUG-16`, `BUG-17`, `BUG-18`)

#### `BUG-16` — Thống nhất thứ tự ưu tiên hiển thị trạng thái đơn và tóm tắt nhóm đa gian hàng
- **Nguyên nhân:** Banner trạng thái đơn và trang xác nhận nhiều shop chưa phân biệt rõ đơn hủy/hết hạn, giao dịch `unknown` chờ đối soát, thanh toán thất bại, hoàn tiền lỗi, hoàn một phần và hoàn toàn bộ.
- **Cách sửa:** Bổ sung tổng hợp trạng thái nhóm đơn (`summary_status`, `summary_message`, `status_counts`, `can_retry_any`) trên `CheckoutGroupOut` và đồng bộ nhãn/huy hiệu ưu tiên trên [CartCheckoutPages.tsx](frontend/src/pages/CartCheckoutPages.tsx), [OrdersPages.tsx](frontend/src/pages/OrdersPages.tsx), [SellerOrders.tsx](frontend/src/pages/SellerOrders.tsx), [AdminOrder.tsx](frontend/src/components/AdminOrder.tsx). Chỉ hiển thị các nút thao tác khi cờ quyền từ backend cho phép.
- **Bằng chứng kiểm thử:** `test_04_multishop_checkout_payment_outcome_validation_and_rollback`, `test_05_payment_retry_keeps_order_identity_snapshot_and_group_summary`, Playwright `customer-flows.spec.ts`.

#### `BUG-17` — Chuẩn hóa thời gian UTC ISO-8601 và khoảng lọc ngày nửa mở theo `Asia/Ho_Chi_Minh`
- **Nguyên nhân:** Dữ liệu `datetime` đọc từ SQLite có thể thiếu `tzinfo`, và lọc `<= 23:59:59` có nguy cơ bỏ sót bản ghi ở `.950` mili-giây cuối ngày.
- **Cách sửa:** Bổ sung `UtcDateTime` / `UtcDateTimeOpt` và `parse_vn_date_bounds()` trong [time_utils.py](backend/app/core/time_utils.py) chuyển ngày lọc `Asia/Ho_Chi_Minh` sang khoảng nửa mở UTC `[start_of_day, start_of_next_day)` dùng chung cho cả Admin và Seller; đồng bộ `parseUtcMillis()` và `matchesVnDateRange()` trong [format.ts](frontend/src/lib/format.ts).
- **File thay đổi:** [time_utils.py](backend/app/core/time_utils.py), [order_service.py](backend/app/business/services/order_service.py), [admin_portal_service.py](backend/app/business/services/admin_portal_service.py), [format.ts](frontend/src/lib/format.ts).
- **Bằng chứng kiểm thử:** `test_12_near_midnight_vn_date_bounds_utc_serialization_and_note_idempotency`.

#### `BUG-18` — Đồng bộ React Query cache và chống nhấn lặp trên toàn bộ thao tác ghi
- **Nguyên nhân:** Một số mutation sau khi thanh toán lại, hủy đơn, duyệt hoàn tiền, giao hàng hoặc quyết toán chưa làm mới đồng thời cache nhóm checkout, danh sách đơn, báo cáo, sổ kho và hạng khách hàng.
- **Cách sửa:** Rà soát và bổ sung `invalidateQueries` đầy đủ cho `cart`, `orders`, `order`, `checkout-group`, `auth-me`, `seller-overview`, `seller-orders`, `seller-products`, `admin-orders`, `admin-returns`, `admin-refunds`, `admin-reports`, kèm khóa nút `isPending` chống nhấn đúp trên toàn bộ màn hình khách, shop và admin.
- **File thay đổi:** [CartCheckoutPages.tsx](frontend/src/pages/CartCheckoutPages.tsx), [OrdersPages.tsx](frontend/src/pages/OrdersPages.tsx), [SellerPortalPage.tsx](frontend/src/pages/SellerPortalPage.tsx), [SellerOrders.tsx](frontend/src/pages/SellerOrders.tsx), [AdminPortalPage.tsx](frontend/src/pages/AdminPortalPage.tsx), [SupportCases.tsx](frontend/src/components/SupportCases.tsx).
- **Bằng chứng kiểm thử:** Toàn bộ 4 kịch bản Playwright E2E đạt 100%.

---

## 3. Hoàn thiện 7 thuộc tính thống kê của `Seller` và `Administrator`

Toàn bộ 7 thuộc tính thuộc mô hình phân tích UML từng bỏ trống đã được tính toán từ dữ liệu thực qua `ReportRepository.seller_activity_stats()` & `ReportRepository.admin_activity_stats()` ([report_repo.py](backend/app/data/repositories/report_repo.py)), ánh xạ vào đối tượng miền `Seller` và `Administrator` qua `account_from_record()` ([users.py](backend/app/business/mappers/users.py)), trả qua DTO `UserOut` ở `/api/v1/auth/me` (giữ `/api/v1/auth/session` gọn nhẹ không chạy truy vấn thống kê) và hiển thị trên trang Hồ sơ ([AccountPages.tsx](frontend/src/pages/AccountPages.tsx)), Tổng quan Seller ([SellerPortalPage.tsx](frontend/src/pages/SellerPortalPage.tsx)) và Báo cáo Admin ([AdminPortalPage.tsx](frontend/src/pages/AdminPortalPage.tsx)):

1. `Seller.active_listing_count`
2. `Seller.pending_order_count`
3. `Administrator.approved_shop_count` (đếm gian hàng duy nhất theo tài khoản duyệt)
4. `Administrator.approved_product_count` (đếm sản phẩm duy nhất theo nhật ký duyệt của admin)
5. `Administrator.resolved_ticket_count`
6. `Administrator.processed_refund_count`
7. `Administrator.settlement_count`
