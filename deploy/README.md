# Triển khai Băng Market trên một máy Windows

Bản này dùng một tiến trình API, SQLite trên đĩa cục bộ và Caddy phục vụ React cùng tên miền HTTPS. Máy chủ AI chỉ lắng nghe trên loopback. Chỉ bật COD, phí giao hàng 0 đồng và phí sàn 5%. Người quản trị xác nhận giao hàng và thu COD dựa trên chứng từ. Khoản hoàn và quyết toán phải được chuyển bên ngoài hệ thống trước khi ghi nhận. Hệ thống chưa kết nối ngân hàng, hãng vận chuyển hoặc cổng thanh toán trực tuyến.

Xem thêm [cách chạy bằng Docker Compose](DOCKER.md).

## Chuẩn bị

1. Cài các phụ thuộc theo README gốc và Caddy 2. Chuẩn bị tên miền, DNS và cổng 80/443. Không công khai cổng 8008 hoặc 8081. Chỉnh đường dẫn trong Caddyfile nếu đổi thư mục dự án.
2. Trên máy triển khai mới, dùng [production.env.example](production.env.example) làm mẫu cho tệp `.env` ở gốc dự án. Đặt tên miền thật, không thêm dấu / cuối origin. Dùng cơ sở dữ liệu mới, ngoài thư mục web. Bảo đảm biến môi trường hệ thống không ghi đè cấu hình này. Chỉ tài khoản dịch vụ và người vận hành được truy cập dữ liệu.
3. Giữ nguyên các đường dẫn mặc định để tách `market.uploads` và `market.index` cùng thư mục với `market.db`. Không sao chép dữ liệu demo hoặc chạy seed. Bản cài mới chỉ có sáu danh mục và một quản trị viên. Duyệt gian hàng và sản phẩm thật trước khi mở bán. Ảnh sản phẩm cần nằm trên cùng tên miền.

## Cài đặt lần đầu

Chạy từng bước trong PowerShell và dừng nếu lệnh báo lỗi. Đặt mật khẩu quản trị riêng từ 16 ký tự. Công cụ khởi tạo từ chối ghi đè người dùng hiện có.

```powershell
Set-Location D:\PTTK_Vibe_Code\frontend
npm ci
npm run build
Set-Location ..\backend
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.bootstrap_admin
```

## Khởi động và xác minh

Cấu hình trình quản lý dịch vụ của máy chủ để tự khởi động lại các tiến trình dưới đây, với đúng thư mục làm việc. Khởi động llama-server theo README gốc nếu dùng Qwen. Kiểm tra model, bộ nhớ GPU và bộ nhớ đệm Whisper/E5 trước khi nhận lưu lượng.

```powershell
Set-Location D:\PTTK_Vibe_Code\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8008 --workers 1 --no-access-log --proxy-headers --forwarded-allow-ips 127.0.0.1
```

Trong terminal khác, thay tên miền ví dụ bằng tên trùng với FRONTEND_ORIGIN.

```powershell
Set-Location D:\PTTK_Vibe_Code
$env:MARKET_DOMAIN = "shop.example.org"
caddy validate --config deploy/Caddyfile --adapter caddyfile
caddy run --config deploy/Caddyfile --adapter caddyfile
```

- Kiểm tra HTTPS, mở trực tiếp /dang-nhap và tải lại trang. Trang không được hiện nút điền tài khoản mẫu. /api/docs phải trả 404.
- Theo dõi /api/v1/health cho tiến trình và /api/v1/ready cho kết nối tới bảng người dùng. Kiểm tra riêng /api/v1/search/capabilities và thử ảnh, giọng nói trên máy đích. Theo dõi lỗi 5xx, dung lượng ổ đĩa, độ trễ và số phản hồi 429. Giới hạn 12 yêu cầu ghi mỗi phút theo IP và đường dẫn cho nhóm xác thực, phân tích AI và tải tệp được lưu trong bộ nhớ một worker. POST /api/v1/search có hạn mức riêng 60 lần mỗi phút. Nhật ký HTTP ghi phương thức, mẫu đường dẫn, mã phản hồi và thời gian xử lý.
- Trước khi mở bán, thử một đơn COD có kiểm soát trên môi trường staging, xác minh giao nhận, đối soát và hoàn tiền. Kiểm thử tải trên máy đích. Playwright tự tạo cơ sở dữ liệu tạm và chỉ mục BM25, không đo tốc độ GPU.
- Ảnh trả hàng mới được bảo vệ bằng phiên đăng nhập. Liên kết cũ dạng /static/uploads/returns/ không còn công khai. Không nhập dữ liệu hoàn hàng cũ nếu chưa chuyển liên kết sang định dạng mới theo chủ sở hữu.

## Sao lưu và khôi phục

Từ thư mục backend, chạy trước mỗi lần nâng cấp và định kỳ vào một thư mục mới trên ổ lưu trữ được bảo vệ. Thay E: theo máy đích.

```powershell
$stamp = Get-Date -Format yyyyMMdd-HHmmss
.\.venv\Scripts\python.exe -m scripts.backup "E:\MarketBackups\$stamp"
```

Chỉ dùng bản có tệp COMPLETE. Công cụ tạo snapshot SQLite, kiểm tra tính toàn vẹn và khóa ngoại, rồi sao chép ảnh. Bảo vệ cả bản sao ngoài máy, tệp cấu hình và phiên bản mã tương ứng. Kiểm tra phục hồi định kỳ.

Khi khôi phục, dừng API và giữ nguyên thư mục cũ. Chọn bản sao tin cậy, đổi DATABASE_URL tới đường dẫn mới trống và kiểm tra lại UPLOAD_DIR, AI_INDEX_DIR nếu có cấu hình riêng. Dùng phiên bản mã phù hợp với bản sao. Từ thư mục backend, thay đường dẫn ví dụ bằng bản có tệp COMPLETE.

```powershell
.\.venv\Scripts\python.exe -m scripts.restore "E:\MarketBackups\20261214-100000"
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Công cụ kiểm tra tính toàn vẹn, sao chép ảnh và xóa các phiên đăng nhập trong bản phục hồi. Công cụ từ chối ghi đè dữ liệu đã tồn tại. Khởi động lại API trên môi trường cách ly và kiểm tra đơn, ảnh, số dư cùng các giao dịch phát sinh sau mốc sao lưu trước khi cho phép ghi tiếp. Chỉ mục tìm kiếm được dựng lại khi cần.
