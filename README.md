# Financial System

Hệ thống hỗ trợ quản lý và đánh giá sức khỏe tài chính doanh nghiệp. Người dùng có thể tải báo cáo tài chính lên, rà soát số liệu OCR trích xuất, xem kết quả phân tích và theo dõi hồ sơ trên dashboard.

## Chức năng chính

- Đăng ký, đăng nhập bằng tài khoản hoặc Google OAuth.
- Quản lý hồ sơ doanh nghiệp và các hồ sơ vay.
- Tải báo cáo tài chính PDF/ảnh lên và xử lý theo quy trình: OCR, rà soát số liệu, tính toán, phân tích, hiệu chỉnh và lưu trữ.
- Tính các tỷ số tài chính, kiểm tra cân đối kế toán, đánh giá rủi ro và hiển thị kết quả trên dashboard.
- Tạo nhận định tài chính bằng AI qua OpenRouter.
- OCR hỗ trợ biểu mẫu theo TT99/2025, TT200/2014 và TT133/2016. OCR chỉ trích xuất dữ liệu; việc tính toán và đánh giá do backend đảm nhiệm.

## Kiến trúc

```text
Trình duyệt
    │
    ▼
Frontend (Next.js) ── REST API ── Backend (Spring Boot) ── MySQL
                                       ├── OCR API (FastAPI)
                                       ├── OpenRouter (AI)
                                       └── Supabase Storage (tệp)
```

## Công nghệ

| Phân hệ | Công nghệ |
| --- | --- |
| Frontend (`financial-fe`) | Next.js 16, React 19, TypeScript, Tailwind CSS 4 |
| Backend (`financial-be`) | Java 17, Spring Boot 4.1.2, Maven, Spring Data JPA |
| OCR (`OCR`) | Python 3.10–3.13, FastAPI, PaddleOCR |
| Cơ sở dữ liệu | MySQL |
| Tích hợp ngoài | Google OAuth, OpenRouter, Supabase Storage |

## Cấu trúc dự án

```text
Financial_system/
├── financial-fe/    # Giao diện web
├── financial-be/    # REST API và xử lý nghiệp vụ
├── OCR/             # Dịch vụ trích xuất dữ liệu báo cáo tài chính
├── docs/            # Tài liệu thiết kế và đặc tả
└── README.md
```

## Chạy dự án local

### Yêu cầu

- JDK 17
- Node.js 20.9 trở lên và npm
- MySQL 8 trở lên
- Python 3.10–3.13 cho dịch vụ OCR (khuyến nghị GPU NVIDIA hỗ trợ CUDA trên Windows; tự fallback CPU nếu không có GPU)

OCR dùng PaddleOCR; trên Windows, cấu hình trong `OCR/requirements.txt` cài PaddlePaddle GPU CUDA 12.9. Xem [hướng dẫn OCR](OCR/README.md) để biết chi tiết cài đặt GPU, preload model và cách theo dõi hiệu năng.

### 1. Chuẩn bị cấu hình

Tạo file cấu hình từ các file mẫu:

```powershell
Copy-Item financial-be\.env.example financial-be\.env
Copy-Item financial-fe\.env.example financial-fe\.env.local
Copy-Item OCR\.env.example OCR\.env
```

Cập nhật các giá trị phù hợp trong từng file, đặc biệt là thông tin MySQL và `JWT_SECRET` ở backend. Cấu hình thêm Google OAuth, OpenRouter, OCR API key hoặc Supabase nếu sử dụng các tích hợp đó. Không đưa file `.env` chứa thông tin bí mật lên Git.

### 2. Khởi động OCR

**Cài đặt lần đầu** (chỉ cần chạy 1 lần khi tạo môi trường mới hoặc khi đổi `OCR/requirements.txt`):

```powershell
cd OCR
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Khuyến nghị đặt `PRELOAD_OCR=true` trong `OCR\.env` để nạp sẵn model lên GPU ngay khi khởi động.

**Chạy hằng ngày** (mở terminal riêng tại thư mục gốc; dùng script để luôn chạy đúng `OCR\.venv` có GPU, tránh nhầm Python toàn cục):

```powershell
.\OCR\run_ocr.ps1
```

Hoặc chạy trực tiếp trong thư mục `OCR`:

```powershell
cd OCR
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

API OCR mặc định chạy tại `http://127.0.0.1:8000`; kiểm tra trạng thái GPU tại `http://127.0.0.1:8000/health` (`ocr_device: "gpu:0"`, `cuda_available: true`) và tài liệu tương tác tại `http://127.0.0.1:8000/docs`.

### 3. Khởi động backend

Đảm bảo MySQL đang chạy, sau đó mở terminal riêng:

```powershell
cd financial-be
.\mvnw.cmd spring-boot:run
```

Backend mặc định chạy tại `http://localhost:8080`. Swagger UI: `http://localhost:8080/swagger-ui.html`.

### 4. Khởi động frontend

Mở terminal riêng:

```powershell
cd financial-fe
npm ci
npm run dev
```

Mở `http://localhost:3000` để sử dụng ứng dụng. Frontend mặc định gọi backend tại `http://localhost:8080`; có thể thay đổi trong `financial-fe/.env.local`.

## Kiểm thử

Chạy từng lệnh trong terminal riêng, từ thư mục gốc của repo:

```powershell
# Backend
cd financial-be
.\mvnw.cmd test
```

```powershell
# Frontend
cd financial-fe
npm run lint
```

```powershell
# OCR
cd OCR
.\.venv\Scripts\python.exe -m pytest tests/unit/
```

## Tài liệu tham khảo

- [Hướng dẫn Backend](financial-be/README.md)
- [Hướng dẫn Frontend](financial-fe/README.md)
- [Hướng dẫn OCR](OCR/README.md)

## Thương mại hóa, Gói cước & Quản trị (Billing & Admin)

- **Miễn phí:** Nhập thủ công chỉ số tài chính (`POST /api/financial-statements/manual`) và nhập nhận xét thủ công.
- **Trả phí theo lượt:** OCR báo cáo tài chính (theo file), AI phân tích và Xuất tờ trình tín dụng.
  - Người dùng mới được tặng **3 lượt OCR + 3 lượt AI** dùng thử một lần.
  - Thứ tự trừ lượt: Quota gói cước đang hoạt động (không cộng dồn sang kỳ sau) → Lượt dùng thử → Lượt lẻ đã mua (không hết hạn) → Lượt admin cấp. Tự động hoàn lượt khi OCR/AI lỗi.
- **Thanh toán VNPay QR giả lập:** Trang `/billing` và `/billing/checkout/[orderId]` hiển thị mã VietQR (mặc định MBBank `0376209131` - `NGUYEN VIET SU`). Khi `PAYMENT_MOCK=true`, người dùng có thể bấm nút **Thanh toán** để mô phỏng IPN thành công.
- **Khu vực Admin** (chỉ vai trò `ADMIN`): `/admin/revenue` (doanh thu, biểu đồ, xuất CSV), `/admin/plans` (CRUD gói cước & gói lượt lẻ), `/admin/users` (phân quyền, khóa/mở, gán gói, cộng/trừ lượt có audit log).
- **Biến môi trường bổ sung (`financial-be/.env`):**
  - `ADMIN_EMAIL`, `ADMIN_PASSWORD` — tự tạo/nâng quyền tài khoản admin khi khởi động.
  - `PAYMENT_MOCK=true`, `PAYMENT_BANK_CODE=MB`, `PAYMENT_BANK_ACCOUNT_NO=0376209131`, `PAYMENT_BANK_ACCOUNT_NAME=NGUYEN VIET SU`.
  - `PAID_RATE_LIMIT_PER_MIN=12` — giới hạn số request/phút trên endpoint OCR/AI theo từng user.
- **Migration SQL (MySQL 8+):** xem `financial-be/src/main/resources/db/migration/V20261208_01__monetization_billing_admin.sql`.