"""Giao diện lưu trữ ảnh bằng chứng (Image Storage) lên cloud.

Tầng Application chỉ phụ thuộc vào giao diện này; tầng Infrastructure cung cấp các hiện thực
(S3-compatible, local...). Nhờ vậy có thể đổi nhà cung cấp cloud mà không sửa logic nghiệp vụ.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass(frozen=True)
class StoredObject:
    """Thông tin một đối tượng đã lưu.

    Attributes:
        key: Khóa/đường dẫn đối tượng trong bucket.
        url: URL để truy cập ảnh (public URL hoặc presigned URL có hạn).
        backend: Tên backend lưu trữ ('s3', 'local').
        expires_at: Thời điểm URL hết hạn (None nếu URL không hết hạn).
    """
    key: str
    url: str
    backend: str
    expires_at: Optional[datetime] = None


class StorageError(RuntimeError):
    """Lỗi khi lưu trữ đối tượng lên cloud."""


class IImageStorage(ABC):
    """Giao diện lưu trữ ảnh."""

    backend_name: str = "unknown"

    @abstractmethod
    def upload(self, key: str, data: bytes, content_type: str) -> StoredObject:
        """Tải một đối tượng lên kho lưu trữ.

        Raises:
            StorageError: Khi tải lên thất bại.
        """
