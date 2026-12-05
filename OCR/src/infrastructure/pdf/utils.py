"""Tiện ích xử lý đầu vào tài liệu: chuẩn hóa ảnh scan thành PDF một trang/nhiều trang."""
from pathlib import Path

import pymupdf

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}


def is_image_name(file_name: str) -> bool:
    return Path(file_name or "").suffix.lower() in IMAGE_EXTENSIONS


def is_pdf_bytes(data: bytes) -> bool:
    return data[:1024].lstrip().startswith(b"%PDF")


def ensure_pdf_bytes(file_bytes: bytes, file_name: str) -> bytes:
    """Trả về nội dung PDF: giữ nguyên nếu là PDF, chuyển đổi nếu là ảnh (png/jpg/tiff...).

    Raises:
        ValueError: Khi ảnh không giải mã được.
    """
    if not is_image_name(file_name):
        return file_bytes
    ext = Path(file_name).suffix.lower().lstrip(".")
    try:
        img_doc = pymupdf.open(stream=file_bytes, filetype=ext)
        try:
            return img_doc.convert_to_pdf()
        finally:
            img_doc.close()
    except Exception as exc:
        raise ValueError(f"Không đọc được tệp ảnh '{file_name}': {exc}") from exc
