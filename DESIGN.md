# Băng Market

Băng Market dùng hình khối của tinh thể băng làm dấu hiệu nhận diện. Nền trắng, chữ xanh mực và ảnh chủ đạo có ánh sáng tự nhiên giúp người mua tập trung vào sản phẩm. Biểu tượng sáu nhánh nằm tại `frontend/public/ice.svg`.

## Mua sắm

- Dùng một hàng danh mục ngay dưới đầu trang. Trên điện thoại, dành một hàng riêng cho tìm kiếm và giữ giỏ hàng trong tầm nhìn. Duy trì thao tác cảm ứng và bàn phím cho micro, máy ảnh và các nút chuyển ảnh.
- Mỗi banner gồm một ảnh ngang 3:1, tiêu đề hai dòng và một hành động. Giữ chủ thể bên phải và khoảng trống bên trái. Để người xem tự chuyển bằng nút hoặc vuốt. Kiểm tra lại liên kết với danh mục đang bán trước mỗi chiến dịch.
- Đặt năm sản phẩm trên một hàng ở desktop, bốn trên tablet và hai trên điện thoại. Giữ ảnh vuông, tên tối đa hai dòng, giá bán đậm hơn giá gốc. Không đặt thêm khung bao ngoài ảnh và nội dung.
- Trang sản phẩm ưu tiên ảnh, tên, giá, phân loại và nút mua. Bộ lọc tìm kiếm có thể thu gọn trên điện thoại.

## Vận hành

Dùng tab gạch chân và số tiền căn theo chữ số có chiều rộng cố định. Trang quản trị dành một vùng riêng cho các việc cần xử lý, mỗi hàng mở đúng khu vực thao tác. Trạng thái cần kèm văn bản, không chỉ dùng màu.

## Hệ thống giao diện

- `frontend/src/index.css` khai báo Be Vietnam Pro với bộ ký tự Latin và tiếng Việt, độ đậm 400–700, cùng các biến màu dùng chung của Tailwind.
- `frontend/src/storefront.css` chứa bố cục và quy tắc responsive. Khung chính rộng tối đa 1280 px, lề trong 16 px. Dùng các khoảng cách theo bội số 4 px.
- Xanh mực #131f32 cho chữ, xanh cobalt #2154d9 cho tương tác, đỏ #c5293b cho giảm giá và lỗi. Tôn trọng thiết lập giảm chuyển động của hệ điều hành.
- Ba ảnh chiến dịch sound, step, skin và ba ảnh minh họa demo brush, pan, cleanser trong `frontend/public` được tạo bằng ImageGen. Chúng không xác nhận màu hoặc mẫu hàng thực tế. `catalogImage.ts` chỉ thay ba đường dẫn ảnh mẫu cũ.
- Tham khảo phương pháp [Unslop của Damir Sokolovsky](https://heydamir.design/unslop), CC BY 4.0, cùng các skill impeccable và frontend-design.

## Kiểm tra

Chạy `npm run build` và `npm run test:e2e` trong frontend. Dùng Demo.cmd để xem dữ liệu nhiều gian hàng. Kiểm tra các kích thước 320, 390, 768, 1280 và 1440 px, gồm trường hợp đăng nhập có tên tài khoản dài và giỏ nhiều sản phẩm.
