# Chạy Băng Market với Docker Compose

Cấu hình dành cho một máy Linux, Docker Compose v2 có hỗ trợ `depends_on.restart`, một tiến trình API và SQLite trên đĩa cục bộ. Caddy phục vụ React và chuyển tiếp API trên cùng tên miền. Chỉ mở cổng TCP 80 và 443. Cần trỏ DNS về máy chủ trước khi cấp chứng chỉ. Dùng một thư mục dự án riêng và chỉ cấp quyền Docker cho người vận hành.

## Lần đầu

Chạy từ thư mục gốc của kho mã. Thay tên miền ví dụ bằng tên miền của bạn, bỏ giao thức và dấu gạch chéo cuối. Đặt lại biến môi trường trong mỗi terminal hoặc lưu riêng `MARKET_DOMAIN` vào tệp `.env` trên máy triển khai. Dừng nếu bất kỳ lệnh nào báo lỗi.

```sh
export MARKET_DOMAIN=shop.example.org
docker compose config --quiet
docker compose build
docker compose run --rm api python -m alembic upgrade head
docker compose run --rm api python -m scripts.bootstrap_admin
docker compose up -d --wait
docker compose ps
curl -fsS "https://$MARKET_DOMAIN/api/v1/ready"
```

Lệnh khởi tạo yêu cầu email và mật khẩu quản trị từ 16 ký tự. Chỉ thực hiện trên cơ sở dữ liệu mới. Đăng nhập, kiểm tra sáu danh mục, đăng ký và duyệt gian hàng, tải ảnh sản phẩm rồi thử một đơn COD trên môi trường thử nghiệm. Kiểm tra riêng HTTPS và tải lại đường dẫn `/dang-nhap`.

API chạy với tài khoản `market` và chỉ nghe trên loopback. Caddy dùng chung mạng với API. Volume `market` chứa SQLite, ảnh tải lên và chỉ mục. Hai volume Caddy lưu chứng chỉ và cấu hình. Giữ lại các volume khi dừng dịch vụ. Ảnh Docker mặc định có tìm kiếm từ khóa tiếng Việt. Whisper, E5, Qwen và khóa Gemini đều chưa được cấu hình trong ảnh này. Xem [phạm vi xử lý COD và các bước vận hành](README.md).

## Theo dõi và sao lưu

```sh
docker compose logs --tail=100 api web
stamp=$(date -u +%Y%m%dT%H%M%SZ)
docker compose exec -T api python -m scripts.backup "/data/snapshot-$stamp"
docker compose cp "api:/data/snapshot-$stamp" "/srv/backups/snapshot-$stamp"
test -f "/srv/backups/snapshot-$stamp/COMPLETE"
```

Tạo trước thư mục `/srv/backups` trên máy chủ với quyền truy cập hạn chế. Mỗi lần sao lưu dùng thư mục mới. Kiểm tra mốc COMPLETE rồi chuyển bản sao sang nơi lưu trữ được mã hóa ngoài máy chủ. Bản sao có thông tin khách hàng và dữ liệu phiên. Lưu phiên bản mã, biến cấu hình và tên dự án tương ứng. Thiết lập lịch sao lưu, chính sách giữ bản sao và cảnh báo dung lượng cho cả volume và ổ đĩa ngoài.

## Nâng cấp

Sao lưu trước khi đổi phiên bản. Build phiên bản mới và dừng cả hai dịch vụ trong lúc chạy migration để tránh ghi đồng thời.

```sh
docker compose build
docker compose down
docker compose run --rm api python -m alembic upgrade head
docker compose up -d --wait
curl -fsS "https://$MARKET_DOMAIN/api/v1/ready"
```

Nếu nâng cấp lỗi, giữ nguyên dữ liệu và khôi phục từ bản sao cùng phiên bản mã đã lưu. Không khởi động phiên bản cũ với lược đồ chưa kiểm tra.

## Kiểm tra khôi phục trên volume mới

Chỉ dùng bản sao tin cậy, đủ `market.db`, `market.uploads` và `COMPLETE`. Chọn tên dự án Docker mới cho mỗi lần khôi phục. Dùng máy thử nghiệm riêng nếu dịch vụ gốc vẫn đang hoạt động. Tài khoản trong container có UID 10001 và cần quyền đọc thư mục đã gắn. Không cấp quyền đọc công khai cho bản sao.

```sh
export MARKET_DOMAIN=staging.example.org
export SNAPSHOT=/srv/backups/snapshot-YYYYMMDDTHHMMSSZ
export COMPOSE_PROJECT_NAME=bang-recovery-01
docker compose build
docker compose run --rm -v "$SNAPSHOT:/snapshot:ro" api python -m scripts.restore /snapshot
docker compose run --rm api python -m alembic upgrade head
docker compose up -d --wait
```

Quy trình từ chối ghi đè cơ sở dữ liệu, ảnh, chỉ mục và tệp WAL hoặc SHM có sẵn. Sau phục hồi, mọi người dùng phải đăng nhập lại. Đối chiếu đơn, số tiền, tồn giữ chỗ, ảnh và các giao dịch xảy ra từ sau mốc sao lưu. Chỉ cho phép truy cập thực tế sau khi đã đối chiếu xong. Nếu cần quay lại dự án gốc, dùng lại tên dự án và tên miền ban đầu.
