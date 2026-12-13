"""Hạ tầng lưu trữ ảnh bằng chứng: S3-compatible và local."""
import logging
import os
from typing import Optional

from src.application.interfaces.storage import IImageStorage

from src.infrastructure.storage.local import LocalImageStorage
from src.infrastructure.storage.s3 import S3ImageStorage

logger = logging.getLogger(__name__)

__all__ = ["S3ImageStorage", "LocalImageStorage", "create_image_storage_from_env"]


def create_image_storage_from_env() -> Optional[IImageStorage]:
    """Tạo backend lưu trữ từ biến môi trường.

    STORAGE_BACKEND = s3 | local | none. Nếu bỏ trống: dùng 's3' khi có S3_BUCKET, ngược lại 'none'.
    Trả về None khi tắt lưu ảnh (API vẫn chạy bình thường, chỉ không có evidence_images).
    """
    backend = (os.getenv("STORAGE_BACKEND") or "").strip().lower()
    if not backend:
        backend = "s3" if os.getenv("S3_BUCKET") else "none"

    if backend == "none":
        return None
    if backend == "s3":
        return S3ImageStorage(
            bucket=os.getenv("S3_BUCKET", ""),
            region=os.getenv("S3_REGION") or None,
            endpoint_url=os.getenv("S3_ENDPOINT_URL") or None,
            access_key_id=os.getenv("S3_ACCESS_KEY_ID") or None,
            secret_access_key=os.getenv("S3_SECRET_ACCESS_KEY") or None,
            public_base_url=os.getenv("S3_PUBLIC_BASE_URL") or None,
            presign_expires=int(os.getenv("S3_PRESIGN_EXPIRES", str(7 * 24 * 3600))),
        )
    if backend == "local":
        return LocalImageStorage(os.getenv("LOCAL_STORAGE_DIR", "./.storage"), os.getenv("LOCAL_STORAGE_BASE_URL"))
    raise ValueError(f"STORAGE_BACKEND không hợp lệ: {backend!r} (chấp nhận: s3, local, none)")
