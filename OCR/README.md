# Financial Health API (OCR)

API trích xuất và chuẩn hóa số liệu từ báo cáo tài chính PDF/ảnh, trả JSON cho backend. Hỗ trợ nhận diện biểu mẫu theo TT99/2025, TT200/2014 và TT133/2016.

API chỉ thực hiện bóc tách dữ liệu; không kiểm định cân đối, tính tỷ số, đánh giá sức khỏe hay gọi AI. Backend phụ trách các bước phân tích. `validation` luôn là `null`; lưu ảnh minh chứng mặc định tắt.

## Yêu cầu môi trường

- Python 3.10–3.13
- GPU NVIDIA hỗ trợ CUDA (trên Windows, `requirements.txt` cài sẵn `paddlepaddle-gpu==3.3.0` bản CUDA 12.9; nếu máy không có CUDA, engine sẽ tự fallback về CPU)

## Cài đặt lần đầu

Chỉ cần thực hiện **một lần duy nhất** khi thiết lập máy mới (hoặc khi `requirements.txt` thay đổi):

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Xác nhận môi trường ảo nhận đúng GPU CUDA trước khi chạy:

```powershell
.\.venv\Scripts\python.exe -c "import paddle; print('Paddle:', paddle.__version__); print('CUDA:', paddle.device.is_compiled_with_cuda()); print('GPU count:', paddle.device.cuda.device_count() if paddle.device.is_compiled_with_cuda() else 0)"
```

Kết quả cần có `CUDA: True` và `GPU count` lớn hơn `0`.

## Khởi động hằng ngày (chạy GPU)

Luôn chạy bằng `run_ocr.ps1` hoặc `.\.venv\Scripts\python.exe` để tránh chạy nhầm `uvicorn` ở Python toàn cục (thường là bản CPU):

```powershell
.\run_ocr.ps1
```

Hoặc chạy trực tiếp:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

- Swagger UI: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
- Kiểm tra trạng thái GPU: [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) — khi chạy GPU thành công sẽ trả về `"cuda_available": true`, `"ocr_device": "gpu:0"`, `"ocr_loaded": true` (nếu bật `PRELOAD_OCR=true`).

## Cấu hình và lưu ý khi chạy GPU

- **`PRELOAD_OCR=true` trong `.env`:** nạp sẵn trọng số OCR lên GPU ngay lúc khởi động để request đầu tiên không bị trễ.
- **`MAX_CONCURRENT_JOBS=1`:** giữ xử lý tuần tự 1 tài liệu/lần để an toàn VRAM trên GPU 4 GB (như RTX 3050).
- **Cache model local:** hai model `PP-OCRv5_mobile_det` và `latin_PP-OCRv5_mobile_rec` được lưu tại `%USERPROFILE%\.paddlex\official_models` sau lần tải đầu, không tải lại khi khởi động lại server.
- **Phân luồng PDF:** file PDF có sẵn chữ số hóa (copy text được) đi qua PyMuPDF trên CPU (chỉ vài mili-giây); GPU chỉ chạy với **PDF scan**, **PDF hỗn hợp có bảng ảnh** hoặc **file ảnh**.
- **Theo dõi GPU trên Windows:** trong Task Manager → chọn đúng card NVIDIA (thường là **GPU 1** trên laptop có card onboard) → đổi 1 biểu đồ nhỏ từ `3D` sang **`Cuda`** (hoặc chạy `nvidia-smi -l 1` trong PowerShell).

## Gọi API

`POST /api/v1/extract` nhận multipart form với trường `file` (PDF, ảnh hoặc `.txt` mẫu):

```powershell
curl.exe -F "file=@bctc.pdf" -F "store_images=false" http://127.0.0.1:8000/api/v1/extract
```

Nếu cấu hình `API_KEYS`, gửi thêm header `X-API-Key`. Xem [API docs](docs/API.md) để biết schema JSON, giới hạn tệp và mã lỗi.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/
```

