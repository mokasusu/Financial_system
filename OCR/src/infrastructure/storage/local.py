"""Lưu ảnh vào thư mục cục bộ - chỉ dùng cho phát triển/kiểm thử, không dùng cho production."""
from pathlib import Path
from typing import Optional

from src.application.interfaces.storage import IImageStorage, StorageError, StoredObject


class LocalImageStorage(IImageStorage):
    """Ghi ảnh ra ổ đĩa; URL = base_url + '/' + key (API có thể mount thư mục này tại /files)."""

    backend_name = "local"

    def __init__(self, root_dir: str, base_url: Optional[str] = None) -> None:
        self.root = Path(root_dir).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.base_url = (base_url or "/files").rstrip("/")

    def upload(self, key: str, data: bytes, content_type: str) -> StoredObject:
        target = (self.root / key).resolve()
        if self.root not in target.parents:
            raise StorageError("Invalid storage key (path traversal)")
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        except OSError as exc:
            raise StorageError(f"Local write failed: {exc}") from exc
        return StoredObject(key=key, url=f"{self.base_url}/{key}", backend=self.backend_name)
