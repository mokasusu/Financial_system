"""Lưu ảnh lên kho tương thích S3 (AWS S3, Cloudflare R2, MinIO, Supabase Storage, DigitalOcean Spaces...)."""
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from src.application.interfaces.storage import IImageStorage, StorageError, StoredObject

logger = logging.getLogger(__name__)

# SigV4 cho phép presigned URL tối đa 7 ngày
MAX_PRESIGN_SECONDS = 7 * 24 * 3600


class S3ImageStorage(IImageStorage):
    """Hiện thực IImageStorage trên giao thức S3.

    Args:
        bucket: Tên bucket.
        region: Region (R2 dùng 'auto').
        endpoint_url: Endpoint tùy chỉnh cho dịch vụ S3-compatible (để trống nếu dùng AWS S3).
        access_key_id / secret_access_key: Khóa truy cập (để trống để dùng IAM role/credential mặc định).
        public_base_url: Nếu bucket/CDN công khai, URL trả về = public_base_url + '/' + key (không hết hạn).
        presign_expires: Thời hạn (giây) của presigned URL khi không có public_base_url.
        client: Truyền sẵn boto3 client (phục vụ kiểm thử).
    """

    backend_name = "s3"

    def __init__(
        self,
        bucket: str,
        region: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        access_key_id: Optional[str] = None,
        secret_access_key: Optional[str] = None,
        public_base_url: Optional[str] = None,
        presign_expires: int = MAX_PRESIGN_SECONDS,
        client: Any = None,
    ) -> None:
        if not bucket:
            raise ValueError("S3 bucket is required")
        self.bucket = bucket
        self.public_base_url = public_base_url.rstrip("/") if public_base_url else None
        self.presign_expires = max(60, min(int(presign_expires), MAX_PRESIGN_SECONDS))
        if client is not None:
            self._client = client
        else:
            import boto3
            from botocore.config import Config

            self._client = boto3.client(
                "s3",
                region_name=region or None,
                endpoint_url=endpoint_url or None,
                aws_access_key_id=access_key_id or None,
                aws_secret_access_key=secret_access_key or None,
                config=Config(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
            )

    def upload(self, key: str, data: bytes, content_type: str) -> StoredObject:
        try:
            self._client.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
                CacheControl="private, max-age=31536000, immutable",
            )
            if self.public_base_url:
                return StoredObject(key=key, url=f"{self.public_base_url}/{key}", backend=self.backend_name)
            url = self._client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.bucket, "Key": key},
                ExpiresIn=self.presign_expires,
            )
            expires = datetime.now(timezone.utc) + timedelta(seconds=self.presign_expires)
            return StoredObject(key=key, url=url, backend=self.backend_name, expires_at=expires)
        except Exception as exc:  # boto3 ném nhiều loại ngoại lệ khác nhau
            logger.error("S3 upload failed for key=%s: %s", key, exc)
            raise StorageError(f"S3 upload failed: {type(exc).__name__}: {exc}") from exc
