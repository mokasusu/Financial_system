"""Dịch vụ lưu ảnh bằng chứng (Evidence Images) của các trang chứa chỉ số tài chính lên cloud.

Với mỗi báo cáo (Bảng cân đối kế toán / Báo cáo tình hình tài chính, Báo cáo kết quả kinh doanh)
đã nhận diện được, dịch vụ kết xuất trang PDF tương ứng thành ảnh, cắt bỏ phần lề trắng, tải lên kho
lưu trữ cloud và trả về URL để Front-end hiển thị đối soát số liệu với tài liệu gốc.

Lỗi lưu trữ KHÔNG làm hỏng kết quả phân tích: mọi sự cố được ghi vào danh sách cảnh báo.
"""
import io
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import List, Optional, Tuple

import pymupdf
from PIL import Image, ImageChops

from src.application.interfaces.storage import IImageStorage, StorageError
from src.domain.models.bctc import FinancialReport

logger = logging.getLogger(__name__)

# Báo cáo nào được lưu ảnh -> nhãn trong JSON
EVIDENCE_STATEMENTS = ("balance_sheet", "income_statement", "cash_flow")


@dataclass
class EvidenceImage:
    """Một ảnh bằng chứng đã lưu lên cloud."""
    statement: str
    page: int
    key: str
    url: str
    backend: str
    width: int
    height: int
    size_bytes: int
    content_type: str
    expires_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "statement": self.statement,
            "page": self.page,
            "url": self.url,
            "key": self.key,
            "storage": self.backend,
            "width": self.width,
            "height": self.height,
            "size_bytes": self.size_bytes,
            "content_type": self.content_type,
            "expires_at": self.expires_at,
        }


def trim_whitespace(img: Image.Image, padding: int = 16, threshold: int = 245) -> Image.Image:
    """Cắt bỏ lề trắng quanh nội dung, chừa lại `padding` điểm ảnh."""
    gray = img.convert("L")
    mask = gray.point(lambda p: 255 if p < threshold else 0)
    bbox = mask.getbbox()
    if not bbox:
        return img
    left, top, right, bottom = bbox
    return img.crop((
        max(0, left - padding),
        max(0, top - padding),
        min(img.width, right + padding),
        min(img.height, bottom + padding),
    ))


class EvidenceImageService:
    """Kết xuất và lưu ảnh các trang BCTC chứa chỉ số tài chính.

    Args:
        storage: Backend lưu trữ cloud.
        dpi: Độ phân giải kết xuất (150 đủ rõ để đọc số liệu, dung lượng vừa phải).
        max_pages_per_statement: Số trang tối đa lưu cho mỗi báo cáo (chặn tài liệu bất thường).
        image_format: 'jpeg' (nhẹ) hoặc 'png' (nét hơn).
        jpeg_quality: Chất lượng JPEG 1-95.
        key_prefix: Tiền tố đường dẫn trong bucket.
    """

    def __init__(
        self,
        storage: IImageStorage,
        dpi: int = 150,
        max_pages_per_statement: int = 3,
        image_format: str = "jpeg",
        jpeg_quality: int = 85,
        key_prefix: str = "bctc-evidence",
    ) -> None:
        fmt = image_format.lower()
        if fmt not in ("jpeg", "png"):
            raise ValueError("image_format phải là 'jpeg' hoặc 'png'")
        self.storage = storage
        self.dpi = dpi
        self.max_pages = max(1, max_pages_per_statement)
        self.image_format = fmt
        self.jpeg_quality = jpeg_quality
        self.key_prefix = key_prefix.strip("/")

    def capture(
        self,
        pdf_bytes: bytes,
        report: FinancialReport,
        request_id: Optional[str] = None,
    ) -> Tuple[List[EvidenceImage], List[str]]:
        """Lưu ảnh các trang báo cáo đã nhận diện.

        Returns:
            Tuple[List[EvidenceImage], List[str]]: (danh sách ảnh đã lưu, danh sách cảnh báo).
        """
        images: List[EvidenceImage] = []
        warnings: List[str] = []
        request_id = request_id or uuid.uuid4().hex

        targets = [
            (stmt, report.statement_pages.get(stmt, [])[: self.max_pages])
            for stmt in EVIDENCE_STATEMENTS
        ]
        if not any(pages for _, pages in targets):
            return images, ["Không xác định được trang chứa báo cáo tài chính nên không lưu ảnh bằng chứng."]

        try:
            doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
        except Exception as exc:
            return images, [f"Không mở được tài liệu để cắt ảnh bằng chứng: {exc}"]

        today = datetime.now(timezone.utc)
        ext, ctype = ("jpg", "image/jpeg") if self.image_format == "jpeg" else ("png", "image/png")
        try:
            for stmt, pages in targets:
                for page_num in pages:
                    if not 1 <= page_num <= len(doc):
                        continue
                    try:
                        data, w, h = self._render(doc[page_num - 1])
                        key = f"{self.key_prefix}/{today:%Y/%m/%d}/{request_id}/{stmt}_p{page_num:03d}.{ext}"
                        stored = self.storage.upload(key, data, ctype)
                        images.append(EvidenceImage(
                            statement=stmt,
                            page=page_num,
                            key=stored.key,
                            url=stored.url,
                            backend=stored.backend,
                            width=w,
                            height=h,
                            size_bytes=len(data),
                            content_type=ctype,
                            expires_at=stored.expires_at.isoformat() if stored.expires_at else None,
                        ))
                    except StorageError as exc:
                        warnings.append(f"Lưu ảnh trang {page_num} ({stmt}) thất bại: {exc}")
                    except Exception as exc:
                        logger.exception("Evidence render failed on page %s", page_num)
                        warnings.append(f"Không kết xuất được ảnh trang {page_num} ({stmt}): {exc}")
        finally:
            doc.close()
        return images, warnings

    def _render(self, page: "pymupdf.Page") -> Tuple[bytes, int, int]:
        pix = page.get_pixmap(dpi=self.dpi, alpha=False)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        img = trim_whitespace(img)
        buf = io.BytesIO()
        if self.image_format == "jpeg":
            img.save(buf, format="JPEG", quality=self.jpeg_quality, optimize=True)
        else:
            img.save(buf, format="PNG", optimize=True)
        return buf.getvalue(), img.width, img.height
