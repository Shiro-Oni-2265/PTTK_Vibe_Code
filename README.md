# Băng Market — Sàn thương mại điện tử tìm kiếm AI cục bộ

[Kiến trúc ba tầng và sơ đồ UML](ARCHITECTURE.md) · [Danh mục lớp theo mã nguồn](CLASS_INDEX.md)

Sàn thương mại điện tử đa gian hàng (React + TypeScript + FastAPI + SQLAlchemy 2 + SQLite) tích hợp tìm kiếm AI tiếng Việt bằng văn bản, giọng nói và hình ảnh chạy hoàn toàn cục bộ trên RTX 4050 Laptop 6GB VRAM.

**Triển khai thực tế** · Xem [hướng dẫn production](deploy/README.md). Các bước tạo tài khoản mẫu bên dưới chỉ dành cho phát triển.

## 1. Yêu cầu hệ thống

- Python 3.11+
- Node.js 20+
- NVIDIA GPU CUDA 12.x (đã kiểm thử trên RTX 4050 Laptop 6GB VRAM, RAM 16GB)
- `llama.cpp` Windows CUDA build (`b13146`) tại `runtime/llama.cpp/llama-server.exe`

## 2. Cài đặt và khởi tạo dữ liệu

```powershell
# 1. Cài backend dependencies (đặt cache trên ổ D nếu ổ C ít dung lượng)
cd D:\PTTK_Vibe_Code\backend
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# 2. Chạy Alembic migration & seed dữ liệu (54 sản phẩm, 4 shop + 1 chờ duyệt, 6 danh mục)
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\python scripts\generate_assets.py
.\.venv\Scripts\python scripts\seed.py

# 3. Cài frontend dependencies
cd D:\PTTK_Vibe_Code\frontend
npm install
```

## 3. Chạy ứng dụng bằng terminal

Mở 3 cửa sổ PowerShell riêng biệt:

**Terminal 1 — Local AI Server (Qwen3-VL-4B-Instruct Q4_K_M + mmproj Q8_0):**
```powershell
D:\PTTK_Vibe_Code\runtime\llama.cpp\llama-server.exe `
  -m D:\PTTK_Vibe_Code\ai_models\qwen3-vl-4b\Qwen3VL-4B-Instruct-Q4_K_M.gguf `
  --mmproj D:\PTTK_Vibe_Code\ai_models\qwen3-vl-4b\mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf `
  --host 127.0.0.1 --port 8081 -c 4096 -ngl 99 --parallel 1 --flash-attn on
```

**Terminal 2 — Backend API (FastAPI, 1 worker local):**
```powershell
cd D:\PTTK_Vibe_Code\backend
$env:HF_HOME = "D:\PTTK_Vibe_Code\.cache\huggingface"
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8008 --workers 1
```

**Terminal 3 — Frontend (Vite dev server proxy cùng origin):**
```powershell
cd D:\PTTK_Vibe_Code\frontend
npm run dev
```

Mở trình duyệt tại `http://127.0.0.1:5173`.

> **Tìm kiếm giọng nói Hybrid (tùy chọn):** Mặc định hệ thống chạy hoàn toàn offline bằng `faster-whisper small`. Để ưu tiên độ chính xác tiếng Việt cao hơn qua **Gemini API** (vẫn tự động fallback về Whisper cục bộ khi mất mạng), tạo file `.env` từ `.env.example` và điền `GEMINI_API_KEY=...`.

## 4. Tài khoản Demo

| Vai trò | Email | Mật khẩu | Ghi chú |
|---|---|---|---|
| **Admin** | `admin@bangmarket.vn` | `Admin@123456` | Quản trị duyệt shop/SP, đối soát, hoàn tiền, quyết toán |
| **Customer 1** | `khach1@bangmarket.vn` | `Customer@123` | Có 2 địa chỉ, đơn lịch sử, đơn chờ đối soát |
| **Customer 2** | `khach2@bangmarket.vn` | `Customer@123` | Có 1 địa chỉ, đơn COD đã đặt |
| **Seller 1** | `seller1@bangmarket.vn` | `Seller@123456` | Gian hàng *Băng Tech Official* (Đã duyệt) |
| **Seller 2** | `seller2@bangmarket.vn` | `Seller@123456` | Gian hàng *Bắc Cực Fashion* (Đã duyệt) |
| **Seller 3** | `seller3@bangmarket.vn` | `Seller@123456` | Gian hàng *Tổ Ấm Xanh Home* (Đã duyệt) |
| **Seller 4** | `seller4@bangmarket.vn` | `Seller@123456` | Gian hàng *Sương Mai Beauty & Sport* (Đã duyệt) |
| **Seller chờ duyệt** | `seller.pending@bangmarket.vn` | `Seller@123456` | Gian hàng *Góc Nhỏ Handmade* (Chờ Admin duyệt) |

## 5. Kiểm thử

### Thử các luồng trên dữ liệu demo

Mở `Demo.cmd` ở thư mục gốc, sau đó vào [Băng Market](http://127.0.0.1:5190). Nếu phiên cũ còn chạy, đóng phiên đó trước khi mở lại. Khi khởi động, chương trình tự áp dụng migration lên dữ liệu demo hiện có. Có thể dùng các hồ sơ trình duyệt riêng cho khách, shop và quản trị viên.

| Kịch bản | Thao tác và kết quả mong đợi |
|---|---|
| Mua ngay | Dùng khách 1, giữ sẵn vài món trong giỏ. Mở tai nghe của Băng Tech Official, chọn phân loại và bấm Mua ngay. Chỉ món vừa chọn xuất hiện ở bước xác nhận. Kiểm tra lại giỏ sau khi đặt. |
| Giao hàng COD | Ghi lại mã đơn vừa tạo. Người bán 1 tìm theo mã và kiểm tra SKU, số lượng, địa chỉ, tiền thu hộ. Xác nhận, đóng gói rồi bàn giao. Admin tìm đúng mã để xác nhận giao thành công và thu COD. |
| Trả hàng | Trong 7 ngày sau khi giao, khách yêu cầu trả toàn bộ đơn. Shop gửi địa chỉ nhận, khách nhập mã vận đơn, shop xác nhận nhận kiện. Admin nhập kết quả kiểm hàng và hoàn tiền. Chỉ hàng còn tốt được cộng lại vào kho. |
| Tiền đến muộn | Trong thanh toán mô phỏng, chọn Unknown. Khách hủy đơn rồi Admin xác nhận tiền đến muộn. Đơn vẫn hủy, thanh toán chuyển sang đã hoàn, kho chỉ được giải phóng một lần. |
| Duyệt lại | Admin từ chối hồ sơ shop chờ duyệt kèm lý do. Shop sửa và gửi lại. Sau khi được duyệt, tạo sản phẩm có hai phân loại, kiểm tra quy trình từ chối, sửa và duyệt lại. |
| Hỗ trợ | Từ chi tiết đơn, tạo phiếu. Admin phản hồi đang xử lý, sau đó nhập kết quả cuối và đóng phiếu. Khách xem kết quả và mở lại đơn liên quan. |

Thanh toán trực tuyến và giao hàng trong demo là mô phỏng. Bản chạy production chỉ nhận COD. Nếu chạy backend trực tiếp, dùng `python -m alembic upgrade head` trong thư mục `backend` với môi trường và cơ sở dữ liệu tương ứng trước khi khởi động.

### Kiểm thử tự động

```powershell
# Backend pytest (RBAC, concurrency, rollback, idempotency, payout gating, upload)
cd D:\PTTK_Vibe_Code\backend
.\.venv\Scripts\pytest -v

# Frontend typecheck, build & Playwright E2E
cd D:\PTTK_Vibe_Code\frontend
npm run typecheck
npm run build
$env:PLAYWRIGHT_BROWSERS_PATH = "D:\PTTK_Vibe_Code\.cache\ms-playwright"
# Nếu chưa có Chromium, chạy npx playwright install chromium
npx playwright test

# Benchmark & Đánh giá AI thực tế
cd D:\PTTK_Vibe_Code\backend
.\.venv\Scripts\python scripts\benchmark_ai.py
.\.venv\Scripts\python scripts\eval_ai.py
```
