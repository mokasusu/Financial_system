"""Trích xuất siêu dữ liệu (Metadata) Báo cáo tài chính Việt Nam (Thông tư 200).

Module này cung cấp bộ trích xuất thông minh (StatementMetadataExtractor):
- Phân loại trang tài liệu thuộc loại báo cáo nào (Bảng cân đối kế toán B01-DN, KQKD B02-DN...).
- Bóc tách niên độ tài chính, ngày khóa sổ lập BCTC (DD/MM/YYYY), nhãn kỳ kế toán.
- Xác định đơn vị tiền tệ hạch toán (VND, nghìn VND, triệu VND, tỷ VND, USD).
- Nhận diện tiêu đề cột kỳ này / kỳ trước từ dòng tiêu đề bảng.
- Bóc tách tên doanh nghiệp lập báo cáo kết hợp bộ lọc loại trừ hãng kiểm toán độc lập (Auditor Blacklist).
"""
from dataclasses import dataclass
import re
from typing import List, Optional, Tuple

from src.domain.accounting.normalizer import AccountingNumberNormalizer
from src.domain.accounting.vietnamese_ocr_dict import VietnameseOCRDictionary


@dataclass
class TableColumnSchema:
    """Sơ đồ ánh xạ vị trí cột động cho một bảng Báo cáo Tài chính.

    Hỗ trợ nhận diện chính xác cột chỉ tiêu, mã số, thuyết minh, kỳ hiện tại và kỳ trước
    ngay cả khi thứ tự cột thay đổi (VD: Số đầu năm đứng trước Số cuối năm, Mã số đứng đầu,
    hoặc bảng có thêm cột Chênh lệch / Tỷ lệ / nhiều năm).
    """

    label_col: Optional[int] = None
    code_col: Optional[int] = None
    note_col: Optional[int] = None
    stt_col: Optional[int] = None
    current_col: Optional[int] = None
    previous_col: Optional[int] = None
    ignored_numeric_cols: Tuple[int, ...] = ()
    current_num_pos: int = 0
    previous_num_pos: Optional[int] = 1
    total_numeric_cols: int = 2
    current_header: Optional[str] = None
    previous_header: Optional[str] = None
    num_cols: int = 0
    col_bounds: Optional[Tuple[Tuple[float, float], ...]] = None
    col_anchors: Optional[Tuple[float, ...]] = None

    def has_period_columns(self) -> bool:
        """Trả về True nếu sơ đồ đã xác định được ít nhất một cột kỳ báo cáo."""
        return self.current_header is not None or self.current_col is not None

    def role_of_col(self, col_idx: int) -> str:
        """Trả về vai trò chuẩn của chỉ số cột ('label', 'code', 'note', 'stt', 'current', 'previous', 'ignored', 'unknown')."""
        if col_idx == self.label_col:
            return "label"
        if col_idx == self.code_col:
            return "code"
        if col_idx == self.note_col:
            return "note"
        if col_idx == self.stt_col:
            return "stt"
        if col_idx == self.current_col:
            return "current"
        if col_idx == self.previous_col:
            return "previous"
        if col_idx in self.ignored_numeric_cols:
            return "ignored"
        return "unknown"

    def merge_with(self, other: "TableColumnSchema") -> "TableColumnSchema":
        """Hợp nhất sơ đồ từ hai dòng tiêu đề liên tiếp (header 2 tầng)."""
        return TableColumnSchema(
            label_col=other.label_col if other.label_col is not None else self.label_col,
            code_col=other.code_col if other.code_col is not None else self.code_col,
            note_col=other.note_col if other.note_col is not None else self.note_col,
            stt_col=other.stt_col if other.stt_col is not None else self.stt_col,
            current_col=other.current_col if other.current_col is not None else self.current_col,
            previous_col=other.previous_col if other.previous_col is not None else self.previous_col,
            ignored_numeric_cols=other.ignored_numeric_cols or self.ignored_numeric_cols,
            current_num_pos=other.current_num_pos if other.has_period_columns() else self.current_num_pos,
            previous_num_pos=other.previous_num_pos if other.has_period_columns() else self.previous_num_pos,
            total_numeric_cols=other.total_numeric_cols if other.has_period_columns() else self.total_numeric_cols,
            current_header=other.current_header or self.current_header,
            previous_header=other.previous_header or self.previous_header,
            num_cols=max(self.num_cols, other.num_cols),
            col_bounds=other.col_bounds if other.col_bounds is not None else self.col_bounds,
            col_anchors=other.col_anchors if other.col_anchors is not None else self.col_anchors,
        )

# Danh sách đen các đơn vị và từ khóa kiểm toán độc lập để tránh nhận diện nhầm là doanh nghiệp lập BCTC
AUDITOR_BLACKLIST = [
    "KIỂM TOÁN", "KIEM TOAN", "AUDIT", "TNHH KIỂM TOÁN",
    "KPMG", "PWC", "DELOITTE", "ERNST & YOUNG", "PRICEWATERHOUSECOOPERS",
    "GRANT THORNTON", "BDO", "A&C",
]


class StatementMetadataExtractor:
    """Bộ trích xuất siêu dữ liệu báo cáo tài chính từ nội dung văn bản bóc tách."""

    @staticmethod
    def detect_statement_type(text: str) -> str:
        """Nhận diện loại báo cáo tài chính của trang tài liệu dựa trên tiêu đề và mã hiệu mẫu số.

        Args:
            text (str): Toàn bộ nội dung văn bản của trang tài liệu.

        Returns:
            str: Loại báo cáo ('balance_sheet', 'income_statement', 'cash_flow', 'notes', hoặc 'unknown').
        """
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        header_lines = lines[:20]
        header_text = "\n".join(header_lines)
        restored_header = VietnameseOCRDictionary.restore(header_text)
        header_unaccented = AccountingNumberNormalizer.strip_accents(restored_header).upper()

        # Loại trừ trang mục lục tài liệu
        if "MUC LUC" in header_unaccented or "TABLE OF CONTENTS" in header_unaccented:
            return "unknown"

        # Loại trừ các trang báo cáo kiểm toán hoặc báo cáo của ban giám đốc
        if any(k in header_unaccented for k in [
            "BAO CAO KIEM TOAN", "BAO CAO CUA BAN DIEU HANH", "BAN DIEU HANH", "BAN KIEM SOAT", "Y KIEN KIEM TOAN"
        ]):
            return "unknown"

        filtered_unaccented = "\n".join([
            l for l in header_unaccented.splitlines()
            if not any(k in l for k in ["DINH KEM", "HOP THANH", "BO PHAN"])
        ])

        # Ưu tiên 1: Mã hiệu mẫu số chính thức (B 01 / B 02 / B 03 / B 09) với chữ 'B' IN HOA
        # và chỉ dùng khoảng trắng ngang (không khớp chữ thường 'phân b\t02' trên trang B03!)
        if re.search(r"\bB[ ]*01[a-z]?\b", header_text):
            return "balance_sheet"
        if re.search(r"\bB[ ]*02[a-z]?\b", header_text):
            return "income_statement"
        if re.search(r"\bB[ ]*03[a-z]?\b", header_text):
            return "cash_flow"
        if re.search(r"\bB[ ]*09[a-z]?\b", header_text):
            return "notes"

        # Ưu tiên 2: Tên tiêu đề báo cáo (kiểm tra Lưu chuyển tiền tệ TRƯỚC Kết quả kinh doanh
        # vì đầu B03 luôn có tiêu đề phần "LƯU CHUYỂN TIỀN TỪ HOẠT ĐỘNG KINH DOANH")
        # Báo Cáo Lưu Chuyển Tiền Tệ (Mẫu B 03 - DN)
        if (
            "LUU CHUYEN TIEN TE" in filtered_unaccented
            or "LUU CHUYN TIN T" in filtered_unaccented
            or "LUU CHUYEN TIEN" in filtered_unaccented
            or ("CHUYN TIN T" in filtered_unaccented and "BAO CAO" in filtered_unaccented)
            or "PHUONG PHAP GIAN TIEP" in filtered_unaccented
            or "PHUONG PHAP GIAN TIP" in filtered_unaccented
            or "PHUONG PHAP TRUC TIEP" in filtered_unaccented
            or "PHUONG PHAP TRUC TIP" in filtered_unaccented
        ):
            return "cash_flow"

        # Bảng Cân Đối Kế Toán / Báo Cáo Tình Hình Tài Chính (Mẫu B 01 - DN)
        if (
            "CAN DOI KE TOAN" in filtered_unaccented
            or "BAO CAO TINH HINH TAI CHINH" in filtered_unaccented
            or ("TINH HINH TAI CHINH" in filtered_unaccented and ("TAI NGAY" in filtered_unaccented or "MA SO" in filtered_unaccented))
        ):
            return "balance_sheet"

        # Báo Cáo Kết Quả Hoạt Động Kinh Doanh (Mẫu B 02 - DN)
        if (
            "KET QUA HOAT DONG KINH DOANH" in filtered_unaccented
            or "KET QUA KINH DOANH" in filtered_unaccented
            or ("KT QU" in filtered_unaccented and "KINH DOANH" in filtered_unaccented)
            or (
                "HOT DNG KINH DOANH" in filtered_unaccented
                and "BAO CAO" in filtered_unaccented
                and "LUU CHUY" not in filtered_unaccented
                and "CHUYN TIN" not in filtered_unaccented
            )
        ):
            return "income_statement"

        # Bản Thuyết Minh Báo Cáo Tài Chính (Mẫu B 09 - DN)
        if (
            "BAN THUYET MINH" in filtered_unaccented
            or "THUYET MINH BAO CAO TAI CHINH" in filtered_unaccented
            or StatementMetadataExtractor.detect_implicit_notes_page(text)
        ):
            return "notes"

        return "unknown"

    @staticmethod
    def detect_implicit_notes_page(text: str) -> bool:
        """Nhận diện trang Thuyết minh BCTC (B09) ngay cả khi không lặp tiêu đề 'Mẫu B 09'.

        Phát hiện qua các tiêu đề mục chuẩn của B09-DN (Đặc điểm hoạt động, Kỳ kế toán,
        Chuẩn mực và Chế độ kế toán, Chính sách kế toán chủ yếu, Thông tin bổ sung...)
        khi trang không phải trang tiêu đề bảng B01/B02/B03.
        """
        if not text or not text.strip():
            return False
        unaccented = AccountingNumberNormalizer.strip_accents(text).upper()
        # Nếu có cấu trúc tiêu đề bảng BCTC chính (Chỉ tiêu + Mã số) ở đầu trang -> không phải trang thuyết minh thuần
        head_u = "\n".join(unaccented.splitlines()[:15])
        if ("CHI TIEU" in head_u or "TAI SAN" in head_u) and "MA SO" in head_u:
            return False

        notes_section_markers = (
            "DAC DIEM HOAT DONG CUA DOANH NGHIEP",
            "KY KE TOAN, DON VI TIEN TE",
            "CHUAN MUC VA CHE DO KE TOAN AP DUNG",
            "CAC CHINH SACH KE TOAN CHU YEU",
            "CHINH SACH KE TOAN AP DUNG",
            "THONG TIN BO SUNG CHO CAC KHOAN MUC TRINH BAY TRONG",
            "NOTES TO THE FINANCIAL STATEMENTS",
            "SIGNIFICANT ACCOUNTING POLICIES",
        )
        if any(marker in unaccented for marker in notes_section_markers):
            return True

        return False

    @staticmethod
    def is_statement_footer_line(line: str) -> bool:
        """Nhận diện dòng bắt đầu khối chữ ký / kết thúc bảng BCTC để ngừng bóc tách phần chân trang."""
        if not line or not line.strip():
            return False
        restored_line = VietnameseOCRDictionary.restore(line)
        u_line = AccountingNumberNormalizer.strip_accents(restored_line).lower()
        # Không chặn nếu dòng vẫn chứa số tiền lớn có phân cách nghìn
        if re.search(r"\d{1,3}(?:[.,]\d{3}){2,}", line):
            return False
        footer_markers = (
            "nguoi lap bieu",
            "nguoi lap bao cao",
            "nguoi lap:",
            "ngui lp:",
            "nguoi soat xet",
            "ngui soat xet",
            "ke toan truong",
            "k ton trưng",
            "tong giam doc",
            "tng giam đc",
            "chu tich hoi dong quan tri",
            "cac thuyet minh dinh kem",
            "cac thuyt minh dinh kem",
            "prepared by",
            "chief accountant",
            "general director",
        )
        # Chỉ kích hoạt khi dòng ngắn (không phải mô tả dài) và chứa rõ dấu hiệu chữ ký
        if len(u_line) <= 140 and any(m in u_line for m in footer_markers):
            return True
        if len(u_line) <= 80 and re.search(r"(?:^|\b)(?:lap,?\s*)?ngay\s+\d{1,2}\s+thang\s+\d{1,2}\s+nam\s+(?:19|20)\d{2}\b", u_line):
            return True
        return False

    @staticmethod
    def detect_unit(text: str) -> str:
        """Bóc tách đơn vị tiền tệ hạch toán từ dòng 'Đơn vị tính' trên phần đầu báo cáo.

        Args:
            text (str): Nội dung văn bản tài liệu.

        Returns:
            str: Đơn vị tiền tệ chuẩn ('triệu VND', 'tỷ VND', 'nghìn VND', 'USD', hoặc 'VND').
        """
        match = re.search(r"(?:Đơn vị tính|ĐVT|Don vi tinh)\s*[:\-]?\s*([^\n\r,;]+)", text, re.IGNORECASE)
        if match:
            raw_unit = match.group(1).split("\n")[0].strip()
            if "triệu" in raw_unit.lower() or "trieu" in raw_unit.lower():
                return "triệu VND"
            elif "tỷ" in raw_unit.lower() or "ty" in raw_unit.lower():
                return "tỷ VND"
            elif "nghìn" in raw_unit.lower() or "nghin" in raw_unit.lower():
                return "nghìn VND"
            elif "usd" in raw_unit.lower():
                return "USD"
            elif "vnd" in raw_unit.lower() or "đồng" in raw_unit.lower():
                return "VND"
        return "VND"

    @staticmethod
    def detect_as_of_date(text: str) -> Tuple[Optional[str], Optional[int]]:
        """Bóc tách ngày khóa sổ lập BCTC (định dạng DD/MM/YYYY) và năm tài chính.

        Áp dụng các mẫu biểu thức chính quy (Regex) nhận diện cấu trúc ngày tháng tiếng Việt và tiếng Anh.

        Args:
            text (str): Nội dung văn bản tài liệu.

        Returns:
            Tuple[Optional[str], Optional[int]]: (Chuỗi ngày 'DD/MM/YYYY', Năm tài chính nguyên).
        """
        text_clean = VietnameseOCRDictionary.restore(text.replace("\r", " ").replace("\n", " "))

        # 1. Mẫu: 'tại ngày DD tháng MM năm YYYY' (ưu tiên cụm tường minh 'tại ngày' trước 'ngày' chung)
        m = re.search(r"tại\s+ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+((?:19|20)\d{2})", text_clean, re.I)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 2. Mẫu: 'kết thúc vào ngày DD tháng MM năm YYYY'
        m = re.search(r"kết\s+thúc\s+(?:vào\s+)?ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+((?:19|20)\d{2})", text_clean, re.I)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 2b. Mẫu: 'ngày DD tháng MM năm YYYY'
        m = re.search(r"ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+((?:19|20)\d{2})", text_clean, re.I)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 3. Mẫu: 'tại ngày DD/MM/YYYY' hoặc 'tại ngày DD.MM.YYYY'
        m = re.search(r"(?:tại\s+ngày|kết\s+thúc\s+ngày|ngày|tại)\s*[:\-]?\s*(\d{1,2})[/.-](\d{1,2})[/.-]((?:19|20)\d{2})", text_clean, re.I)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 3b. Văn bản mất dấu (OCR): 'tai ngay 31 thang 3 nam 2026'
        text_u = AccountingNumberNormalizer.strip_accents(text_clean).lower()
        m = re.search(r"(?:tai\s+ngay|ket\s+thuc\s+(?:vao\s+)?ngay|ngay)\s+(\d{1,2})\s+thang\s+(\d{1,2})\s+nam\s+((?:19|20)\d{2})", text_u)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 4. Mẫu tiếng Anh: 'as at DD Month YYYY'
        month_map = {
            "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
            "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        m = re.search(r"as\s+(?:at|of)\s+(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+((?:19|20)\d{2})", text_clean, re.I)
        if m:
            d, mo_str, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            mo = month_map.get(mo_str)
            if mo and 1 <= d <= 31:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 5. Mẫu tiếng Anh dạng số: 'as at DD/MM/YYYY'
        m_asof = re.search(r"as\s+(?:at|of)\s*[:\-]?\s*(\d{1,2})[/-](\d{1,2})[/-]((?:19|20)\d{2})", text_clean, re.I)
        if m_asof:
            d, mo, y = int(m_asof.group(1)), int(m_asof.group(2)), int(m_asof.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 6. Mẫu: 'cho năm tài chính kết thúc ngày DD/MM/YYYY'
        m = re.search(r"(?:cho\s+năm\s+tài\s+chính|năm\s+tài\s+chính).*?(\d{1,2})[/-](\d{1,2})[/-]((?:19|20)\d{2})", text_clean, re.I)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return f"{d:02d}/{mo:02d}/{y}", y

        # 7. Mẫu tổng quát: bất kỳ chuỗi DD/MM/YYYY hoặc DD.MM.YYYY nào (loại trừ ngày ban hành TT200: 22/12/2014)
        m = re.search(r"\b(3[01]|0[1-9]|[12]\d)[/.-](0[1-9]|1[0-2])[/.-]((?:19|20)\d{2})\b", text_clean)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            if f"{d:02d}/{mo:02d}/{y}" != "22/12/2014":
                return f"{d:02d}/{mo:02d}/{y}", y

        return None, None

    @staticmethod
    def detect_period_label(text: str) -> Tuple[Optional[str], Optional[int]]:
        """Nhận diện nhãn kỳ kế toán tổng quát (VD: 'Năm 2020', 'Quý 1/2026', '6 tháng 2024').

        Args:
            text (str): Nội dung văn bản tài liệu.

        Returns:
            Tuple[Optional[str], Optional[int]]: (Nhãn kỳ báo cáo, Năm tài chính).
        """
        text_clean = VietnameseOCRDictionary.restore(text.replace("\r", " ").replace("\n", " "))

        # Báo cáo giai đoạn 3/6/9 tháng: 'giai đoạn ba tháng kết thúc ngày 31 tháng 3 năm 2026' -> Quý 1/2026
        text_u = AccountingNumberNormalizer.strip_accents(text_clean).lower()
        m_n = re.search(
            r"\b(ba|3|sau|6|chin|9)\s*thang\b.{0,30}?ngay\s*(\d{1,2})\s*(?:thang|[/-])\s*(\d{1,2})\s*(?:nam|[/-])\s*((?:19|20)\d{2})",
            text_u,
        )
        if m_n:
            n = {"ba": 3, "3": 3, "sau": 6, "6": 6, "chin": 9, "9": 9}[m_n.group(1)]
            end_month, y = int(m_n.group(3)), int(m_n.group(4))
            if 1 <= end_month <= 12:
                if n == 3 and end_month % 3 == 0:
                    return f"Quý {end_month // 3}/{y}", y
                if n == 6 and end_month == 6:
                    return f"6 tháng {y}", y
                if n == 9 and end_month == 9:
                    return f"9 tháng {y}", y

        # Nhận diện báo cáo quý: 'Quý X năm YYYY'
        m_q = re.search(r"quý\s*(\d|\b[IVXLCDM]+\b)[/-]?\s*(?:năm\s*)?((?:19|20)\d{2})", text_clean, re.I)
        if m_q:
            q_num = m_q.group(1)
            y = int(m_q.group(2))
            return f"Quý {q_num}/{y}", y

        # Nhận diện báo cáo bán niên / 6 tháng đầu năm
        m_semi = re.search(r"(?:6\s+tháng\s+(?:đầu\s+năm\s+)?|bán\s+niên\s*)((?:19|20)\d{2})", text_clean, re.I)
        if m_semi:
            y = int(m_semi.group(1))
            return f"6 tháng {y}", y

        # Nhận diện ngày kết thúc kỳ: 31/12 thì ghi nhận là cả Năm tài chính
        m_end = re.search(r"kết\s+thúc\s+(?:vào\s+)?ngày\s+(\d{1,2})[/-](\d{1,2})[/-]((?:19|20)\d{2})", text_clean, re.I)
        if not m_end:
            m_end = re.search(r"kết\s+thúc\s+(?:vào\s+)?ngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+((?:19|20)\d{2})", text_clean, re.I)
        if m_end:
            d, mo, y = int(m_end.group(1)), int(m_end.group(2)), int(m_end.group(3))
            if 1 <= d <= 31 and 1 <= mo <= 12:
                if d == 31 and mo == 12:
                    return f"Năm {y}", y
                return f"Kỳ kết thúc {d:02d}/{mo:02d}/{y}", y

        # Nhận diện từ khóa 'Năm YYYY' (bỏ qua năm 2014 của Thông tư 200)
        m_yr = re.search(r"\bnăm\s+((?:19|20)\d{2})\b", text_clean, re.I)
        if m_yr:
            y = int(m_yr.group(1))
            if y != 2014:
                return f"Năm {y}", y

        return None, None

    @staticmethod
    def _quarter_to_int(q_str: str) -> int:
        """Chuyển ký hiệu quý ('1'-'4' hoặc 'I'-'IV') sang số nguyên 1..4."""
        q_up = q_str.strip().upper()
        mapping = {"1": 1, "2": 2, "3": 3, "4": 4, "I": 1, "II": 2, "III": 3, "IV": 4}
        return mapping.get(q_up, 0)

    @classmethod
    def detect_column_schema(cls, row_cells: List[str], context: str) -> Optional[TableColumnSchema]:
        """Phân tích dòng tiêu đề bảng BCTC để xây dựng sơ đồ vị trí cột động.

        Hỗ trợ nhận diện chính xác cột Chỉ tiêu, Mã số, Thuyết minh, Kỳ hiện tại và Kỳ trước
        bất kể thứ tự cột trong bảng (VD: Số đầu năm đứng trước Số cuối năm, Mã số ở cột 0,
        hoặc có thêm cột Chênh lệch / Tăng giảm / nhiều kỳ).

        Args:
            row_cells (List[str]): Danh sách các ô văn bản (giữ nguyên vị trí cột).
            context (str): Ngữ cảnh báo cáo ('balance_sheet', 'income_statement', 'cash_flow').

        Returns:
            Optional[TableColumnSchema]: Sơ đồ cột nếu dòng là tiêu đề bảng, ngược lại None.
        """
        if not row_cells:
            return None

        cleaned_cells = [
            VietnameseOCRDictionary.restore(str(c).strip()) if c is not None else ""
            for c in row_cells
        ]
        row_text = " ".join(c for c in cleaned_cells if c)
        if not row_text:
            return None

        l_row = row_text.lower()
        u_row = AccountingNumberNormalizer.strip_accents(l_row)

        # Bỏ qua dòng dữ liệu đã chứa số tiền phân cách hàng nghìn (VD: 1.234.567)
        if any(re.search(r"\b\d{1,3}(?:[.,]\d{3}){2,}\b", c) for c in cleaned_cells):
            return None

        # Bỏ qua các dòng tiêu đề chung văn bản hành chính
        if any(t in l_row for t in ["báo cáo", "báo cáo tài chính", "bộ tài chính", "thông tư", "ban hành", "mẫu số", "mẫu b"]):
            has_col_signal = ("mã số" in l_row or "ma so" in u_row or "chỉ tiêu" in l_row or "chi tieu" in u_row)
            has_date_or_period = bool(
                re.search(r"\d{1,2}[/-]\d{1,2}[/-]\d{4}", row_text)
                or any(k in u_row for k in ["cuoi nam", "dau nam", "cuoi ky", "dau ky", "nam nay", "nam truoc", "ky nay", "ky truoc"])
            )
            if not (has_col_signal and has_date_or_period):
                return None

        label_col: Optional[int] = None
        code_col: Optional[int] = None
        note_col: Optional[int] = None
        stt_col: Optional[int] = None

        # Danh sách các cột mang giá trị số/kỳ theo đúng thứ tự trái -> phải:
        # Mỗi phần tử: (kind, col_idx, label, sort_key)
        # kind in {"date", "quarter", "year", "kw_current", "kw_previous", "ignored"}
        numeric_entries: List[Tuple[str, Optional[int], str, Optional[Tuple[int, ...]]]] = []
        structural_hits = 0

        for idx, cell in enumerate(cleaned_cells):
            if not cell:
                continue
            c_low = cell.lower()
            c_un = AccountingNumberNormalizer.strip_accents(c_low)

            # 1. Nhận diện các cột cấu trúc (STT, Mã số, Thuyết minh, Chỉ tiêu)
            if stt_col is None and c_un in {"stt", "tt", "no", "no."}:
                stt_col = idx
                structural_hits += 1
                continue
            if code_col is None and (
                c_un in {"ma so", "ma s", "ms", "code", "ma chi tieu", "ma"}
                or re.search(r"\bma\s*so?\b", c_un)
            ):
                # Nếu ô bị gộp nhiều tiêu đề (VD: "Mã số Thuyết minh 31/12/2025"), không continue
                if len(c_un) <= 15 and "minh" not in c_un:
                    code_col = idx
                    structural_hits += 1
                    continue
            if note_col is None and (
                c_un in {"thuyet minh", "thuyt minh", "tm", "note", "notes", "ghi chu", "t.minh"}
                or re.search(r"\bthuye?t\s*minh\b", c_un)
            ):
                if len(c_un) <= 20:
                    note_col = idx
                    structural_hits += 1
                    continue
            if label_col is None and any(
                k in c_un
                for k in [
                    "chi tieu", "tai san", "nguon von", "khoan muc",
                    "noi dung", "items", "description", "assets", "liabilities",
                ]
            ):
                # Đảm bảo không phải ô tiêu đề kỳ (VD: không chứa ngày hoặc 'cuối năm')
                if not re.search(r"\d{1,2}[/.-]\d{1,2}[/.-](?:19|20)\d{2}", cell) and not any(
                    k in c_un for k in ["cuoi nam", "dau nam", "cuoi ky", "dau ky", "nam nay", "nam truoc"]
                ):
                    label_col = idx
                    structural_hits += 1
                    continue

            # 2. Nhận diện cột số phụ/nhiễu (Chênh lệch, Tăng/Giảm, Tỷ trọng, %, Kế hoạch)
            if any(
                k in c_un
                for k in [
                    "chenh lech", "tang giam", "tang/giam", "bien dong",
                    "ty trong", "ty le", "ke hoach", "so sanh", "so voi", "%",
                ]
            ):
                numeric_entries.append(("ignored", idx, cell, None))
                continue

            # 3. Nhận diện ngày DD/MM/YYYY trong ô
            cell_dates = list(re.finditer(r"\b(\d{1,2})[/.-](\d{1,2})[/.-]((?:19|20)\d{2})\b", cell))
            if cell_dates:
                for m in cell_dates:
                    d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
                    if 1 <= d <= 31 and 1 <= mo <= 12:
                        numeric_entries.append(
                            ("date", idx if len(cell_dates) == 1 else None, f"{d:02d}/{mo:02d}/{y}", (y, mo, d))
                        )
                continue

            # 4. Nhận diện quý 'Quý X/YYYY'
            cell_quarters = list(
                re.finditer(r"quý\s*(\d|\b[IVXLCDM]+\b)[/-]?\s*(?:năm\s*)?((?:19|20)\d{2})", cell, re.I)
            )
            if not cell_quarters:
                cell_quarters = list(
                    re.finditer(r"quy\s*(\d|\b[IVXLCDM]+\b)[/-]?\s*(?:nam\s*)?((?:19|20)\d{2})", c_un, re.I)
                )
            if cell_quarters:
                for m in cell_quarters:
                    q_raw, y = m.group(1), int(m.group(2))
                    q_num = cls._quarter_to_int(q_raw)
                    numeric_entries.append(
                        ("quarter", idx if len(cell_quarters) == 1 else None, f"Quý {q_raw}/{y}", (y, q_num))
                    )
                continue

            # 5. Nhận diện năm 'Năm YYYY' hoặc ô chỉ chứa năm độc lập '2025'
            cell_years = list(re.finditer(r"\bnăm\s+((?:19|20)\d{2})\b", cell, re.I))
            if not cell_years:
                cell_years = list(re.finditer(r"\bnam\s+((?:19|20)\d{2})\b", c_un, re.I))
            if cell_years:
                for m in cell_years:
                    y = int(m.group(1))
                    if y != 2014:
                        numeric_entries.append(
                            ("year", idx if len(cell_years) == 1 else None, f"Năm {y}", (y,))
                        )
                continue

            standalone_year = re.fullmatch(
                r"((?:19|20)\d{2})(?:\s*(?:vnd|usd|eur|dong|trieu|ty|nghin))?",
                c_un,
            )
            if standalone_year:
                y = int(standalone_year.group(1))
                if 1990 <= y <= 2100 and y != 2014:
                    numeric_entries.append(("year", idx, f"Năm {y}", (y,)))
                continue

            # 6. Nhận diện từ khóa kỳ hiện tại / kỳ trước trong ô
            has_cur_kw = any(
                k in c_un
                for k in ["cuoi nam", "cuoi ky", "nam nay", "ky nay", "quy nay", "closing", "ending", "current"]
            )
            has_prev_kw = any(
                k in c_un
                for k in ["dau nam", "dau ky", "nam truoc", "ky truoc", "quy truoc", "opening", "beginning", "previous", "prior"]
            )
            if has_cur_kw and not has_prev_kw:
                if "cuoi nam" in c_un:
                    lbl = "Số cuối năm"
                elif "cuoi ky" in c_un:
                    lbl = "Số cuối kỳ"
                elif "nam nay" in c_un:
                    lbl = "Năm nay"
                elif "ky nay" in c_un:
                    lbl = "Kỳ này"
                elif "quy nay" in c_un:
                    lbl = "Quý này"
                else:
                    lbl = cell
                numeric_entries.append(("kw_current", idx, lbl, None))
                continue
            if has_prev_kw and not has_cur_kw:
                if "dau nam" in c_un:
                    lbl = "Số đầu năm"
                elif "dau ky" in c_un:
                    lbl = "Số đầu kỳ"
                elif "nam truoc" in c_un:
                    lbl = "Năm trước"
                elif "ky truoc" in c_un:
                    lbl = "Kỳ trước"
                elif "quy truoc" in c_un:
                    lbl = "Quý trước"
                else:
                    lbl = cell
                numeric_entries.append(("kw_previous", idx, lbl, None))
                continue

        # Chọn cột kỳ hiện tại và kỳ trước từ danh sách numeric_entries
        current_entry: Optional[Tuple[int, str, Optional[int], str, Optional[Tuple[int, ...]]]] = None
        previous_entry: Optional[Tuple[int, str, Optional[int], str, Optional[Tuple[int, ...]]]] = None

        indexed_entries = [(pos, *entry) for pos, entry in enumerate(numeric_entries)]
        ignored_cols = tuple(
            col_idx for _, kind, col_idx, _, _ in indexed_entries if kind == "ignored" and col_idx is not None
        )

        # Ưu tiên A: Cặp từ khóa tường minh (Số cuối năm / Số đầu năm, Năm nay / Năm trước...)
        kw_cur = [e for e in indexed_entries if e[1] == "kw_current"]
        kw_prev = [e for e in indexed_entries if e[1] == "kw_previous"]
        if kw_cur or kw_prev:
            if kw_cur:
                current_entry = kw_cur[0]
            if kw_prev:
                previous_entry = kw_prev[0]

        # Ưu tiên B: Các mốc thời gian so sánh được (date, quarter, year)
        if current_entry is None and previous_entry is None:
            for kind in ("date", "quarter", "year"):
                typed = [e for e in indexed_entries if e[1] == kind]
                if not typed:
                    continue
                if len(typed) >= 2:
                    # Báo cáo quý 4 cột (VD: Quý 1/2026, Quý 1/2025, Lũy kế 2026, Lũy kế 2025):
                    # nếu có >= 4 mốc và 2 mốc đầu đã khác nhau, ưu tiên cặp kỳ đầu tiên.
                    pair_pool = typed[:2] if (len(typed) >= 4 and typed[0][4] != typed[1][4]) else typed
                    sorted_by_time = sorted(pair_pool, key=lambda e: e[4] or (), reverse=True)
                    current_entry = sorted_by_time[0]
                    # Chọn mốc trước khác mốc hiện tại nếu có
                    for cand in sorted_by_time[1:]:
                        if cand[0] != current_entry[0]:
                            previous_entry = cand
                            break
                    break
                elif len(typed) == 1:
                    has_header_context = structural_hits > 0 or "don vi tinh" in u_row
                    if has_header_context:
                        current_entry = typed[0]
                        break

        # Nếu có năm độc lập (VD: 2024) nhưng chỉ có 1 cột và không có từ khóa tiêu đề -> không phải header
        if (
            current_entry is not None
            and previous_entry is None
            and structural_hits == 0
            and "don vi tinh" not in u_row
        ):
            return None

        # Trường hợp không nhận diện được cột kỳ theo từng ô nhưng có cặp từ khóa nằm trong cùng 1 chuỗi
        if current_entry is None and previous_entry is None:
            kw_pairs = [
                ("cuoi nam", "dau nam", "Số cuối năm", "Số đầu năm"),
                ("cuoi ky", "dau nam", "Số cuối kỳ", "Số đầu năm"),
                ("cuoi ky", "dau ky", "Số cuối kỳ", "Số đầu kỳ"),
                ("nam nay", "nam truoc", "Năm nay", "Năm trước"),
                ("ky nay", "ky truoc", "Kỳ này", "Kỳ trước"),
            ]
            for cur_k, prev_k, cur_lbl, prev_lbl in kw_pairs:
                if cur_k in u_row and prev_k in u_row:
                    cur_pos_str = u_row.find(cur_k)
                    prev_pos_str = u_row.find(prev_k)
                    is_reversed = prev_pos_str < cur_pos_str
                    return TableColumnSchema(
                        label_col=label_col,
                        code_col=code_col,
                        note_col=note_col,
                        stt_col=stt_col,
                        current_num_pos=1 if is_reversed else 0,
                        previous_num_pos=0 if is_reversed else 1,
                        total_numeric_cols=2,
                        current_header=cur_lbl,
                        previous_header=prev_lbl,
                        num_cols=len(cleaned_cells),
                    )

        # Trường hợp chỉ có cột cấu trúc (header tầng 1: Chỉ tiêu | Mã số | Thuyết minh)
        if current_entry is None and previous_entry is None:
            if structural_hits >= 2:
                return TableColumnSchema(
                    label_col=label_col,
                    code_col=code_col,
                    note_col=note_col,
                    stt_col=stt_col,
                    num_cols=len(cleaned_cells),
                )
            return None

        cur_header = current_entry[3] if current_entry else None
        prev_header = previous_entry[3] if previous_entry else None
        cur_col = current_entry[2] if current_entry else None
        prev_col = previous_entry[2] if previous_entry else None
        cur_num_pos = current_entry[0] if current_entry else 0
        prev_num_pos = previous_entry[0] if previous_entry else (1 if cur_num_pos == 0 else 0)

        # Bảo lưu hành vi: B02-DN chỉ ghi 1 cột 'Năm YYYY' thì suy diễn cột so sánh là 'Năm YYYY-1'
        if (
            cur_header
            and prev_header is None
            and context == "income_statement"
            and current_entry is not None
            and current_entry[1] == "year"
            and current_entry[4]
        ):
            prev_header = f"Năm {current_entry[4][0] - 1}"

        return TableColumnSchema(
            label_col=label_col,
            code_col=code_col,
            note_col=note_col,
            stt_col=stt_col,
            current_col=cur_col,
            previous_col=prev_col,
            ignored_numeric_cols=ignored_cols,
            current_num_pos=cur_num_pos,
            previous_num_pos=prev_num_pos if previous_entry is not None or prev_header is not None else None,
            total_numeric_cols=max(len(numeric_entries), 1),
            current_header=cur_header,
            previous_header=prev_header,
            num_cols=len(cleaned_cells),
        )

    @classmethod
    def detect_column_headers(cls, row_cells: List[str], context: str) -> Tuple[Optional[str], Optional[str]]:
        """Nhận diện tên nhãn tiêu đề cột kỳ này và kỳ trước từ một dòng bảng BCTC.

        Tự động chuẩn hóa thứ tự (kỳ hiện tại trước, kỳ trước sau) ngay cả khi bảng đặt
        cột Số đầu năm / Năm trước ở bên trái cột Số cuối năm / Năm nay.

        Args:
            row_cells (List[str]): Danh sách các ô văn bản trong một dòng.
            context (str): Bối cảnh bảng ('balance_sheet' hoặc 'income_statement').

        Returns:
            Tuple[Optional[str], Optional[str]]: (Tên cột kỳ hiện tại, Tên cột kỳ so sánh trước).
        """
        schema = cls.detect_column_schema(row_cells, context)
        if schema and (schema.current_header or schema.previous_header):
            return schema.current_header, schema.previous_header
        return None, None

    @classmethod
    def detect_fiscal_year(cls, text: str) -> Optional[int]:
        """Phát hiện niên độ năm tài chính áp dụng từ nội dung văn bản.

        Args:
            text (str): Nội dung văn bản tài liệu.

        Returns:
            Optional[int]: Năm tài chính (VD: 2020) hoặc None.
        """
        _, y = cls.detect_as_of_date(text)
        if y:
            return y
        _, y = cls.detect_period_label(text)
        if y:
            return y
        matches = re.finditer(r"(?:cho\s+năm\s+tài\s+chính|năm\s+tài\s+chính|năm|nam|31/12/|31-12-)\s*(\d{4})", text, re.IGNORECASE)
        for m in matches:
            yr = int(m.group(1))
            span_start = max(0, m.start() - 30)
            prefix = text[span_start:m.start()].upper()
            if "200/2014" in prefix or "THÔNG TƯ" in prefix:
                continue
            if 1990 <= yr <= 2100:
                return yr
        return None

    @staticmethod
    def detect_company_name(text: str) -> Optional[str]:
        """Trích xuất tên doanh nghiệp lập báo cáo tài chính, tự động loại trừ hãng kiểm toán.

        Args:
            text (str): Nội dung văn bản tài liệu (thường là trang bìa hoặc đầu BCTC).

        Returns:
            Optional[str]: Tên doanh nghiệp chuẩn hoặc None nếu không nhận diện được.
        """
        matches = re.findall(r"(?:CÔNG TY|CONG TY)[ \t]+[A-Z0-9À-Ỹ \t\.\-]+(?:\n|$)", text, re.IGNORECASE)
        for m in matches:
            clean = VietnameseOCRDictionary.restore(m.strip())
            # Bỏ qua nếu dòng chứa tên hãng kiểm toán độc lập
            if not any(k in clean.upper() for k in AUDITOR_BLACKLIST):
                return clean
        return VietnameseOCRDictionary.restore(matches[0].strip()) if matches else None
