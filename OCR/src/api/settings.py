"""Cấu hình API đọc từ biến môi trường."""
import os
from dataclasses import dataclass, field
from typing import List, Optional


def _csv(name: str) -> List[str]:
    return [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]


@dataclass
class ApiSettings:
    """Cấu hình vận hành API.

    Biến môi trường:
        API_KEYS: danh sách khóa hợp lệ, phân tách bằng dấu phẩy. Bỏ trống = KHÔNG xác thực (chỉ dùng khi dev).
        MAX_UPLOAD_MB: dung lượng tệp tối đa (mặc định 25).
        MAX_CONCURRENT_JOBS: số tác vụ OCR chạy đồng thời (mặc định 1 vì OCR dùng nhiều RAM/GPU).
        QUEUE_TIMEOUT_SECONDS: thời gian tối đa chờ tới lượt trước khi trả 503 (mặc định 120).
        CORS_ORIGINS: danh sách origin được phép gọi trực tiếp từ trình duyệt ('*' cho phép tất cả).
        PRELOAD_OCR: 'true' để nạp mô hình OCR ngay khi khởi động (giảm độ trễ request đầu).
    """
    api_keys: List[str] = field(default_factory=list)
    max_upload_bytes: int = 25 * 1024 * 1024
    max_concurrent_jobs: int = 1
    queue_timeout_seconds: float = 120.0
    cors_origins: List[str] = field(default_factory=list)
    preload_ocr: bool = False
    allowed_extensions: tuple = (".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".txt")

    @classmethod
    def from_env(cls) -> "ApiSettings":
        return cls(
            api_keys=_csv("API_KEYS"),
            max_upload_bytes=int(float(os.getenv("MAX_UPLOAD_MB", "25")) * 1024 * 1024),
            max_concurrent_jobs=max(1, int(os.getenv("MAX_CONCURRENT_JOBS", "1"))),
            queue_timeout_seconds=float(os.getenv("QUEUE_TIMEOUT_SECONDS", "120")),
            cors_origins=_csv("CORS_ORIGINS"),
            preload_ocr=os.getenv("PRELOAD_OCR", "false").lower() == "true",
        )
