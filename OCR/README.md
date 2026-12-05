# Financial Health API

API trích xuất và chuẩn hóa số liệu từ báo cáo tài chính PDF/ảnh, trả JSON cho backend. Hỗ trợ nhận diện biểu mẫu theo TT99/2025, TT200/2014 và TT133/2016.

API chỉ thực hiện bóc tách dữ liệu; không kiểm định cân đối, tính tỷ số, đánh giá sức khỏe hay gọi AI. Backend phụ trách các bước phân tích. `validation` luôn là `null`; lưu ảnh minh chứng mặc định tắt.

## Chạy local

Yêu cầu Python 3.10–3.13.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Trên Windows, requirements cài PaddlePaddle GPU CUDA 12.9. Xác nhận wheel và
GPU đã được nhận diện trước khi chạy OCR:

```powershell
python -c "import paddle; print('Paddle:', paddle.__version__); print('CUDA:', paddle.device.is_compiled_with_cuda()); print('GPU count:', paddle.device.cuda.device_count() if paddle.device.is_compiled_with_cuda() else 0)"
```

Kết quả cần có `CUDA: True` và `GPU count` lớn hơn `0`. Engine OCR yêu cầu
`gpu:0` khi CUDA khả dụng; nếu chỉ thấy CPU, kiểm tra log cảnh báo fallback.

```powershell
uvicorn app:app --host 127.0.0.1 --port 8000
```

Mở Swagger tại [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) hoặc kiểm tra API tại `http://127.0.0.1:8000/health`.

## Gọi API

`POST /api/v1/extract` nhận multipart form với trường `file` (PDF, ảnh hoặc `.txt` mẫu):

```powershell
curl.exe -F "file=@bctc.pdf" -F "store_images=false" http://127.0.0.1:8000/api/v1/extract
```

Nếu cấu hình `API_KEYS`, gửi thêm header `X-API-Key`. Xem [API docs](docs/API.md) để biết schema JSON, giới hạn tệp và mã lỗi.

## Kiểm thử

```powershell
pytest tests/unit/
