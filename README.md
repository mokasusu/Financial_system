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
- Python 3.10–3.13 cho dịch vụ OCR

OCR dùng PaddleOCR; trên Windows, cấu hình trong `requirements.txt` cài PaddlePaddle GPU CUDA 12.9. Xem [hướng dẫn OCR](OCR/README.md) để biết yêu cầu GPU và cách chạy phù hợp với môi trường.

### 1. Chuẩn bị cấu hình

Tạo file cấu hình từ các file mẫu:

```powershell
Copy-Item financial-be\.env.example financial-be\.env
Copy-Item financial-fe\.env.example financial-fe\.env.local
Copy-Item OCR\.env.example OCR\.env
```

Cập nhật các giá trị phù hợp trong từng file, đặc biệt là thông tin MySQL và `JWT_SECRET` ở backend. Cấu hình thêm Google OAuth, OpenRouter, OCR API key hoặc Supabase nếu sử dụng các tích hợp đó. Không đưa file `.env` chứa thông tin bí mật lên Git.

### 2. Khởi động OCR

Mở terminal riêng:

```powershell
cd OCR
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000
```

API OCR mặc định chạy tại `http://localhost:8000`; tài liệu tương tác tại `http://localhost:8000/docs`.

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

### 5. Khởi động OCR
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --host 127.0.0.1 --port 8000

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
pytest tests/unit/
```

## Tài liệu tham khảo

- [Hướng dẫn Backend](financial-be/README.md)
- [Hướng dẫn Frontend](financial-fe/README.md)
- [Hướng dẫn OCR](OCR/README.md)
