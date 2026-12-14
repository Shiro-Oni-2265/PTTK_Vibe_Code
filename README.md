# Băng Market

Sàn thương mại điện tử đa gian hàng với React, TypeScript, FastAPI, SQLAlchemy và SQLite. Khách có thể tìm sản phẩm bằng tiếng Việt, chọn phân loại và đặt hàng từ nhiều gian hàng. Người bán xử lý đơn, theo dõi tồn kho và xem biểu đồ giao hàng. Quản trị viên duyệt sản phẩm, đối soát, xử lý trả hàng và ghi nhận quyết toán.

## 1. Chạy thử trên Windows

Cài Python 3.12 và Node.js 22. Từ thư mục gốc của dự án, mở PowerShell và chạy các lệnh sau. Ảnh danh mục đã có trong kho mã. Bản demo dùng tìm kiếm từ khóa tiếng Việt và chạy được trên máy không có GPU.

```powershell
python -m venv backend/.venv
./backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-test.txt
npm ci --prefix frontend
./Demo.cmd
```

Mở [Băng Market tại cổng 5190](http://127.0.0.1:5190). Dùng các nút chọn nhanh trên trang đăng nhập để thử ba vai trò. Nhấn Ctrl+C để dừng. Những lần chạy tiếp theo chỉ cần mở `Demo.cmd`.

Trên Linux hoặc macOS, chạy từ thư mục gốc dự án.

```bash
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-test.txt
npm ci --prefix frontend
cd backend
.venv/bin/python -m scripts.demo
```

Demo dùng cổng API 8019 và giữ dữ liệu riêng trong `backend/data/demo`. Lần tạo mới có 82 sản phẩm và 488 đơn. Chạy `./Demo.cmd --fresh` hoặc thêm `--fresh` vào lệnh Python để chuyển sang bộ dữ liệu mới, giữ nguyên bản cũ. Thêm `--prepare` để chỉ khởi tạo dữ liệu. Khi chuyển từ bản demo cũ có sai lệch tồn giữ chỗ, dùng `--fresh` để tạo lại dữ liệu mẫu.

## 2. Phát triển và nâng cấp

Để chạy API và Vite riêng, sau khi cài phụ thuộc ở mục 1, dùng cơ sở dữ liệu phát triển. Chỉ chạy seed khi tạo dữ liệu mẫu. Luôn sao lưu trước khi nâng cấp và chạy `alembic upgrade head` trước khi khởi động mã mới.

```powershell
cd backend
./.venv/Scripts/python.exe -m alembic upgrade head
./.venv/Scripts/python.exe -m scripts.seed
```

Bản seed cơ bản có 54 sản phẩm. Muốn dùng Whisper và E5 cục bộ, cài thêm `./.venv/Scripts/python.exe -m pip install -r requirements-ai.txt` từ thư mục backend và chuẩn bị bộ nhớ đệm mô hình. Qwen3-VL dùng llama.cpp chạy riêng ở cổng 8081, cần tải mô hình và bộ chiếu ảnh tương ứng. Phần tìm kiếm theo từ khóa và khoảng giá vẫn chạy khi thiếu các dịch vụ này.

Để chạy thật, xem [hướng dẫn Windows](deploy/README.md) hoặc [Docker Compose](deploy/DOCKER.md). Bản production chỉ nhận COD. Thanh toán online trong demo là mô phỏng. Xác nhận giao hàng, hoàn tiền và chuyển tiền cho người bán cần đối chiếu giao dịch bên ngoài.

## 3. Chạy ứng dụng bằng terminal

Ví dụ dưới đây dùng thư mục D:\PTTK_Vibe_Code. Có thể bỏ qua terminal 1 nếu chỉ dùng tìm kiếm từ khóa.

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

Nếu cấu hình `GEMINI_API_KEY` trong tệp `.env` ở thư mục gốc và chọn chế độ tự động, dịch vụ có thể gửi nội dung tìm kiếm, ảnh hoặc âm thanh tới Gemini. Kiểm tra tên mô hình theo tài khoản trước khi dùng. Đặt `INTERPRET_PROVIDER=local` và `STT_PROVIDER=whisper` để chỉ dùng mô hình cục bộ. Không đưa tệp `.env` vào Git.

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

```powershell
# Backend pytest (RBAC, concurrency, rollback, idempotency, payout gating, upload)
cd D:\PTTK_Vibe_Code\backend
.\.venv\Scripts\python.exe -m pytest tests -v

# Frontend typecheck, build & Playwright E2E
cd D:\PTTK_Vibe_Code\frontend
npm run typecheck
npm run build
$env:PLAYWRIGHT_BROWSERS_PATH = "D:\PTTK_Vibe_Code\.cache\ms-playwright"
npx playwright install chromium
npx playwright test

# Benchmark & Đánh giá AI thực tế
cd D:\PTTK_Vibe_Code\backend
.\.venv\Scripts\python scripts\benchmark_ai.py
.\.venv\Scripts\python scripts\eval_ai.py
```

Playwright tự khởi động API và Vite trên cổng 18037 và 15197 với SQLite tạm. Các bài kiểm thử dùng Chromium, không gọi Gemini. Đặt `E2E_PYTHON` nếu dùng đường dẫn Python khác, hoặc `CHROMIUM_PATH` để chỉ định trình duyệt. GitHub Actions kiểm tra migration, pytest, TypeScript, build, Playwright và cấu hình container khi mở PR hoặc cập nhật main.
