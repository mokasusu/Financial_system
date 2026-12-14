"""Tầng 2: Bộ phân loại ngữ nghĩa giá trị ô & Hồ sơ thống kê toàn bảng cho BCTC Việt Nam.

Module này cung cấp:
- TableValueProfile: Hồ sơ thống kê toàn bảng (đơn vị tính, tỷ lệ dấu phân cách hàng nghìn,
  độ lớn trung vị số tiền, phong cách đánh số thuyết minh).
- CellValueClassifier: Phân loại vai trò ô/token (`LABEL`, `CODE`, `NOTE`, `AMOUNT`, `IGNORED`),
  đối chiếu tập mã số chuẩn theo loại BCTC (B01/B02/B03) và chuẩn mực (TT200/TT99/TT133),
  kiểm tra chéo độ khớp mã số - nhãn chỉ tiêu, gỡ dính ô vắt ngang nhiều cột (`spans_cols`)
  và hòa giải mâu thuẫn giữa vị trí cột X với ngữ nghĩa giá trị.
"""
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from src.domain.accounting.canonical import CASH_FLOW_CANONICAL
from src.domain.accounting.metadata_extractor import TableColumnSchema
from src.domain.accounting.normalizer import AccountingNumberNormalizer, NumberStatus
from src.domain.accounting.standards import get_canonical_for_standard
from src.domain.accounting.table_grid import GridCell, GridRow
from src.domain.accounting.vas_registry import (
    AgreementStatus,
    verify_code_label_agreement,
)
from src.domain.models.line_item import AccountingStandard


class CellRole(str, Enum):
    """Vai trò ngữ nghĩa của một ô hoặc token trong dòng BCTC."""

    LABEL = "label"
    CODE = "code"
    NOTE = "note"
    AMOUNT = "amount"
    IGNORED = "ignored"
    EMPTY = "empty"


# --- Các mẫu nhận diện Thuyết minh (Note Reference) ---
# 1. La Mã chấm mục: V.1, VI.3(a), IV.02b, V.1.2, V.1, V.2
_ROMAN_NOTE_RE = re.compile(
    r"^[IVXLCDM]+\.\d+[a-z0-9().\-]*(?:\s*[,&;/\-]\s*[IVXLCDM]*\.?\d+[a-z0-9().\-]*)*\.?$",
    re.IGNORECASE,
)
# 2. Tiền tố thuyết minh: TM 5, TM5.1, Note 4, Notes 5, 6
_PREFIX_NOTE_RE = re.compile(
    r"^(?:TM|T\.M|NOTE|NOTES|THUY[EẾ]T\s*MINH)\s*\.?\s*[IVXLCDM0-9][a-z0-9().,&\-\s]*$",
    re.IGNORECASE,
)
# 3. Nhiều mục thuyết minh ghép trong 1 ô: "5, 6", "5 & 6", "4.1, 4.2", "5(a), 5(b)", "4.1 - 4.3"
_MULTI_NOTE_RE = re.compile(
    r"^\d{1,2}(?:\.\d{1,2})?[a-z]?(?:\([a-z0-9]+\))?(?:\s*[,&;/]\s*\d{1,2}(?:\.\d{1,2})?[a-z]?(?:\([a-z0-9]+\))?)+$",
    re.IGNORECASE,
)
# 4. Chỉ mục đa cấp (3+ cấp, VD: 4.1.2, 5.2.1a) - không thể là số tiền nghìn vì sau dấu chấm không đủ 3 chữ số
_DEEP_DOTTED_NOTE_RE = re.compile(
    r"^\d{1,2}\.\d{1,2}\.\d{1,2}[a-z]?(?:\([a-z0-9]+\))?$",
    re.IGNORECASE,
)
# 5. Chỉ mục số kèm chữ cái hoặc ngoặc đơn con: 4a, 5b, 21(a), 5.2a, 6.1(b), 12(i)
_ALNUM_NOTE_RE = re.compile(
    r"^\d{1,2}(?:\.\d{1,2})?(?:[a-z]|\([a-z0-9]{1,3}\))+$",
    re.IGNORECASE,
)
# 6. Chỉ mục 2 cấp dạng số chấm: 4.1, 5.2, 18.1, 12.10 (1-2 chữ số . 1-2 chữ số)
_TWO_LEVEL_DOTTED_NOTE_RE = re.compile(r"^\d{1,2}\.\d{1,2}$")
# 7. Số nguyên nhỏ có thể là thuyết minh: 1..60 (VD: 4, 5, 12, 21)
_SMALL_INT_NOTE_RE = re.compile(r"^[1-9]\d?$")
# 8. Số tiền có phân cách hàng nghìn chuẩn (ít nhất 1 nhóm 3 chữ số sau dấu chấm/phẩy)
_THOUSANDS_SEP_AMOUNT_RE = re.compile(r"^\(?-?\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?\)?$")

# Tập mã số hợp lệ chuẩn theo loại báo cáo (bao gồm cả chỉ tiêu chi tiết ngoài canonical cốt lõi)
_VALID_BS_CODE_RANGES = (
    range(100, 170),  # Tài sản ngắn hạn (TT200 + TT99)
    range(200, 285),  # Tài sản dài hạn + Tổng tài sản (270/280)
    range(300, 345),  # Nợ phải trả
    range(400, 445),  # Vốn chủ sở hữu + Tổng nguồn vốn (440)
)
_VALID_BS_CODES: Set[str] = {str(c) for r in _VALID_BS_CODE_RANGES for c in r}
_VALID_BS_SUFFIX_CODES: Set[str] = {"411a", "411b", "421a", "421b", "419a", "419b"}

_VALID_IS_CODES: Set[str] = {
    "01", "02", "10", "11", "20", "21", "22", "23", "24", "25", "26",
    "30", "31", "32", "40", "50", "51", "52", "60", "61", "62", "70", "71",
}
_VALID_CF_CODES: Set[str] = {
    f"{i:02d}" for i in range(1, 41)
} | {"50", "60", "61", "70"}

_SMALL_UNIT_KEYWORDS = ("tỷ", "ty", "triệu", "trieu", "usd", "eur")


@dataclass
class TableValueProfile:
    """Hồ sơ thống kê đặc trưng giá trị trên toàn bảng để phân biệt Thuyết minh / Mã số / Tiền."""

    unit: str = "VND"
    is_small_unit: bool = False
    thousands_sep_ratio: float = 0.0
    formatted_amount_count: int = 0
    median_amount_digits: int = 0
    detected_note_style: str = "unknown"  # "roman", "numeric_dotted", "numeric_plain", "mixed", "unknown"

    @classmethod
    def from_rows(
        cls,
        rows: Sequence[Sequence[str]],
        unit: str = "VND",
        schema: Optional[TableColumnSchema] = None,
    ) -> "TableValueProfile":
        """Quét nhanh 1 lượt toàn bộ các dòng trong bảng để dựng hồ sơ phân bố số liệu."""
        u_low = (unit or "VND").lower()
        is_small_unit = any(k in u_low for k in _SMALL_UNIT_KEYWORDS)

        formatted_count = 0
        total_numeric_tokens = 0
        amount_digit_counts: List[int] = []
        roman_notes = 0
        dotted_notes = 0
        plain_notes = 0

        for row in rows:
            for idx, raw_cell in enumerate(row):
                cell = (raw_cell or "").strip()
                if not cell:
                    continue
                # Bỏ qua cột nhãn nếu biết
                if schema is not None and schema.label_col == idx:
                    continue

                if _ROMAN_NOTE_RE.fullmatch(cell) or _PREFIX_NOTE_RE.fullmatch(cell):
                    roman_notes += 1
                    continue
                if _DEEP_DOTTED_NOTE_RE.fullmatch(cell) or _ALNUM_NOTE_RE.fullmatch(cell) or _MULTI_NOTE_RE.fullmatch(cell):
                    dotted_notes += 1
                    continue
                if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(cell):
                    if schema is not None and schema.note_col == idx:
                        dotted_notes += 1
                        continue
                    elif not is_small_unit:
                        dotted_notes += 1
                        continue
                if schema is not None and schema.note_col == idx and _SMALL_INT_NOTE_RE.fullmatch(cell):
                    plain_notes += 1
                    continue

                if _THOUSANDS_SEP_AMOUNT_RE.fullmatch(cell):
                    formatted_count += 1
                    total_numeric_tokens += 1
                    digits = re.sub(r"\D", "", cell)
                    amount_digit_counts.append(len(digits))
                elif re.fullmatch(r"\(?-?\d{4,}\)?", cell):
                    total_numeric_tokens += 1
                    digits = re.sub(r"\D", "", cell)
                    amount_digit_counts.append(len(digits))

        ratio = (formatted_count / total_numeric_tokens) if total_numeric_tokens > 0 else 0.0
        median_digits = 0
        if amount_digit_counts:
            sorted_d = sorted(amount_digit_counts)
            median_digits = sorted_d[len(sorted_d) // 2]

        styles_present = []
        if roman_notes > 0:
            styles_present.append("roman")
        if dotted_notes > 0:
            styles_present.append("numeric_dotted")
        if plain_notes > 0:
            styles_present.append("numeric_plain")

        if len(styles_present) == 1:
            note_style = styles_present[0]
        elif len(styles_present) > 1:
            note_style = "mixed"
        else:
            note_style = "unknown"

        return cls(
            unit=unit,
            is_small_unit=is_small_unit,
            thousands_sep_ratio=round(ratio, 3),
            formatted_amount_count=formatted_count,
            median_amount_digits=median_digits,
            detected_note_style=note_style,
        )

    @property
    def amounts_are_large_integers(self) -> bool:
        """True nếu bảng dùng đơn vị lớn (VND / nghìn VND) với số tiền nhiều chữ số phân cách nghìn."""
        if self.is_small_unit:
            return False
        return self.formatted_amount_count >= 2 or self.median_amount_digits >= 5 or "vnd" in self.unit.lower()


@dataclass
class ResolvedRow:
    """Kết quả phân tích và hòa giải vai trò cột cho một dòng dữ liệu BCTC."""

    raw_label: str = ""
    item_code: Optional[str] = None
    note_ref: Optional[str] = None
    current_value: Optional[Decimal] = None
    previous_value: Optional[Decimal] = None
    ocr_confidence: Optional[float] = None
    is_ambiguous: bool = False
    confidence_penalty: float = 0.0
    warnings: List[str] = field(default_factory=list)


class CellValueClassifier:
    """Bộ phân loại ngữ nghĩa giá trị ô và hòa giải mâu thuẫn giữa vị trí X với ngữ nghĩa."""

    @staticmethod
    def is_explicit_note_reference(text: str) -> bool:
        """Trả về True nếu chuỗi chắc chắn là tham chiếu thuyết minh (không phụ thuộc đơn vị tiền)."""
        t = text.strip()
        if not t:
            return False
        if _ROMAN_NOTE_RE.fullmatch(t):
            return True
        if _PREFIX_NOTE_RE.fullmatch(t):
            return True
        if _MULTI_NOTE_RE.fullmatch(t):
            return True
        if _DEEP_DOTTED_NOTE_RE.fullmatch(t):
            return True
        if _ALNUM_NOTE_RE.fullmatch(t):
            # Loại trừ mã số BCTC hợp lệ có hậu tố chữ cái (411a, 411b, 421a, 421b...)
            if t.lower() in _VALID_BS_SUFFIX_CODES:
                return False
            return True
        return False

    @classmethod
    def is_note_reference(
        cls,
        text: str,
        profile: Optional[TableValueProfile] = None,
        in_note_col: bool = False,
    ) -> bool:
        """Kiểm tra chuỗi có phải tham chiếu thuyết minh dựa trên mẫu chuỗi + hồ sơ bảng + vị trí cột."""
        t = text.strip()
        if not t:
            return False
        if cls.is_explicit_note_reference(t):
            return True
        # Dạng 2 cấp chấm (VD: 4.1, 5.2, 18.1)
        if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(t):
            if in_note_col:
                return True
            if profile is None or not profile.is_small_unit:
                return True
            if profile.detected_note_style in ("numeric_dotted", "mixed"):
                return True
            return False
        # Dạng số nguyên nhỏ (VD: 4, 5, 12, 21) khi nằm đúng cột thuyết minh
        if in_note_col and _SMALL_INT_NOTE_RE.fullmatch(t):
            return True
        return False

    @staticmethod
    def is_valid_item_code(
        text: str,
        context: str,
        standard: AccountingStandard = AccountingStandard.UNKNOWN,
    ) -> bool:
        """Kiểm tra chuỗi có phải mã số chỉ tiêu hợp lệ của loại báo cáo (B01/B02/B03) không."""
        t = text.strip()
        if not t:
            return False
        t_low = t.lower()

        if context == "balance_sheet":
            return t in _VALID_BS_CODES or t_low in _VALID_BS_SUFFIX_CODES
        if context == "income_statement":
            if t in _VALID_IS_CODES:
                return True
            # Chấp nhận dạng mất số 0 đầu ('1' -> '01', '2' -> '02') chỉ khi có 2 chữ số hoặc 1/2
            if re.fullmatch(r"\d{2}", t) and t in _VALID_IS_CODES:
                return True
            return False
        if context == "cash_flow":
            return t in _VALID_CF_CODES

        # Ngữ cảnh unknown: hợp của cả BS, IS, CF (vẫn yêu cầu 2-3 chữ số chuẩn, không nhận số 1 chữ số)
        return (
            t in _VALID_BS_CODES
            or t_low in _VALID_BS_SUFFIX_CODES
            or t in _VALID_IS_CODES
            or t in _VALID_CF_CODES
        )

    @staticmethod
    def code_conflicts_with_label(
        item_code: str,
        raw_label: str,
        context: str,
        standard: AccountingStandard = AccountingStandard.UNKNOWN,
    ) -> bool:
        """Kiểm tra mã số ứng viên có mâu thuẫn ngữ nghĩa rõ ràng với tên chỉ tiêu hay không.

        Ủy quyền cho `verify_code_label_agreement` trên Full VAS Registry (bao phủ đầy đủ
        cả ~70 dòng chi tiết lẫn dòng tổng hợp của TT200/TT99/TT133) để bắt chính xác lỗi
        thuyết minh trùng mã B02 hoặc dòng chi tiết bị đọc sai mã cướp mã dòng tổng.
        """
        if not item_code or not raw_label:
            return False

        cleaned_lbl = AccountingNumberNormalizer.clean_label(raw_label)
        unaccented_lbl = AccountingNumberNormalizer.strip_accents(cleaned_lbl)
        if len(unaccented_lbl) < 3:
            return False

        verdict = verify_code_label_agreement(
            raw_label=raw_label,
            item_code=item_code,
            statement=context,
            standard=standard,
        )
        return verdict.status in (
            AgreementStatus.CONFLICT_RECOVERED,
            AgreementStatus.CONFLICT_REJECTED,
        )

    @classmethod
    def score_token_for_role(
        cls,
        token: str,
        target_role: str,
        context: str,
        standard: AccountingStandard,
        profile: TableValueProfile,
        decimal_convention: str = "auto",
        raw_label: str = "",
    ) -> float:
        """Chấm điểm mức độ phù hợp của một token đơn cho vai trò cột mục tiêu."""
        t = token.strip()
        if not t:
            return -10.0

        if target_role == "code":
            if cls.is_explicit_note_reference(t):
                return -10.0
            if cls.is_valid_item_code(t, context, standard):
                if raw_label and cls.code_conflicts_with_label(t, raw_label, context, standard):
                    return -4.0
                return 10.0
            if re.fullmatch(r"\d{2,3}[a-z]?", t, re.I) and not _THOUSANDS_SEP_AMOUNT_RE.fullmatch(t):
                return 2.0
            return -8.0

        if target_role == "note":
            if cls.is_explicit_note_reference(t):
                return 10.0
            if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(t):
                return 9.0 if not profile.is_small_unit else 5.0
            if _SMALL_INT_NOTE_RE.fullmatch(t):
                # Nếu số này không phải mã số hợp lệ của bảng -> ứng viên thuyết minh rất mạnh
                if not cls.is_valid_item_code(t, context, standard):
                    return 8.0
                return 4.5
            if _THOUSANDS_SEP_AMOUNT_RE.fullmatch(t):
                return -10.0
            return -5.0

        if target_role in ("current", "previous", "ignored"):
            if cls.is_explicit_note_reference(t):
                return -10.0
            if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(t) and not profile.is_small_unit:
                return -8.0
            parsed = AccountingNumberNormalizer.parse(
                t, decimal_convention=decimal_convention, unit=profile.unit
            )
            if not parsed.is_valid or parsed.value is None:
                return -10.0
            if parsed.status == NumberStatus.DASH_NOT_APPLICABLE:
                return 7.0
            if _THOUSANDS_SEP_AMOUNT_RE.fullmatch(t):
                return 10.0
            digits = len(re.sub(r"\D", "", t))
            if digits >= 4:
                return 8.5
            if profile.is_small_unit:
                return 7.0
            # Bảng VND nhưng số chỉ 1-2 chữ số không dấu phân cách -> khả năng cao là thuyết minh hoặc mã
            if digits <= 2 and profile.amounts_are_large_integers:
                return 1.0
            return 5.0

        if target_role == "stt":
            return 8.0 if re.fullmatch(r"\d{1,3}\.?", t) else -6.0

        if target_role == "label":
            if re.search(r"[A-Za-zÀ-ỹ]{2,}", t) and not cls.is_explicit_note_reference(t):
                return 8.0
            return -5.0

        return 0.0

    @classmethod
    def _split_atomic_parts(cls, cell_text: str) -> List[str]:
        """Tách một ô bị OCR gộp dính nhiều cột thành các phần tử nguyên tử (bảo toàn 'TM 5', '5, 6')."""
        t = cell_text.strip()
        if not t:
            return []
        # Thay '=' nhiễu giữa các số tiền
        if "=" in t and "+" not in t and re.search(r"\d{1,3}(?:[.,]\d{3}){2,}", t):
            t = t.replace("=", " ")
        # Gộp tạm cụm 'TM 5' hoặc 'Note 4' trước khi split theo khoảng trắng
        t = re.sub(r"\b(TM|Note|Notes)\s+(\d)", r"\1_\2", t, flags=re.IGNORECASE)
        t = re.sub(r",\s+(?=\d)", ",", t)
        raw_parts = [p.replace("_", " ").strip() for p in t.split() if p.strip()]
        parts: List[str] = []
        for p in raw_parts:
            parts.extend(AccountingNumberNormalizer.split_glued_amounts(p))
        return parts

    @classmethod
    def unmerge_spanning_cells(
        cls,
        row: GridRow,
        schema: TableColumnSchema,
        profile: TableValueProfile,
        context: str,
        standard: AccountingStandard,
        decimal_convention: str = "auto",
    ) -> List[GridCell]:
        """Tách các ô có cờ `spans_cols` (OCR dính 2+ cột) và phân bổ lại vào đúng các cột giao cắt."""
        cells = [
            GridCell(
                text=c.text,
                col_idx=c.col_idx,
                x0=c.x0,
                x1=c.x1,
                confidence=c.confidence,
                spans_cols=c.spans_cols,
            )
            for c in row.cells
        ]
        raw_label = cells[schema.label_col].text if (schema.label_col is not None and schema.label_col < len(cells)) else ""

        for cell in list(cells):
            if len(cell.spans_cols) < 2 or not cell.text.strip():
                continue

            target_cols = [c_idx for c_idx in cell.spans_cols if 0 <= c_idx < len(cells)]
            # Chỉ tách vào các cột đang trống (cộng chính cột hiện tại)
            available_cols = [c_idx for c_idx in target_cols if c_idx == cell.col_idx or not cells[c_idx].text.strip()]
            if len(available_cols) < 2:
                continue

            parts = cls._split_atomic_parts(cell.text)
            if len(parts) < 2:
                continue

            # Nếu cột nhãn nằm trong available_cols, gom phần chữ bên trái làm nhãn, giữ các token số bên phải
            if schema.label_col in available_cols and available_cols[0] == schema.label_col:
                non_label_cols = available_cols[1:]
                # Tìm từ phải sang trái tối đa len(non_label_cols) token mang tính mã/thuyết minh/số
                tail_parts: List[str] = []
                split_idx = len(parts)
                for p_idx in range(len(parts) - 1, 0, -1):
                    if len(tail_parts) >= len(non_label_cols):
                        break
                    p = parts[p_idx]
                    best_non_lbl_score = max(
                        cls.score_token_for_role(
                            p, schema.role_of_col(c_idx), context, standard, profile, decimal_convention, raw_label
                        )
                        for c_idx in non_label_cols
                    )
                    if best_non_lbl_score > 0:
                        tail_parts.insert(0, p)
                        split_idx = p_idx
                    else:
                        break
                if tail_parts:
                    lbl_text = " ".join(parts[:split_idx]).strip()
                    parts = [lbl_text] + tail_parts if lbl_text else tail_parts

            # Gán tối ưu đơn điệu (bảo toàn thứ tự trái -> phải) giữa parts và available_cols
            assignment = cls._assign_parts_monotonically(
                parts=parts,
                col_indices=available_cols,
                schema=schema,
                profile=profile,
                context=context,
                standard=standard,
                decimal_convention=decimal_convention,
                raw_label=raw_label,
            )
            if assignment:
                # Xóa nội dung cũ của ô gốc rồi điền theo phân bổ mới
                cells[cell.col_idx].text = ""
                cells[cell.col_idx].spans_cols = ()
                for c_idx, part_txt in assignment.items():
                    cells[c_idx].text = part_txt
                    cells[c_idx].confidence = cell.confidence
                    cells[c_idx].spans_cols = ()

        return cells

    @classmethod
    def _assign_parts_monotonically(
        cls,
        parts: List[str],
        col_indices: List[int],
        schema: TableColumnSchema,
        profile: TableValueProfile,
        context: str,
        standard: AccountingStandard,
        decimal_convention: str,
        raw_label: str,
    ) -> Optional[Dict[int, str]]:
        """Tìm phép gán đơn điệu (trái -> phải) đạt tổng điểm cao nhất giữa các token con và cột giao cắt."""
        n_parts = len(parts)
        n_cols = len(col_indices)
        if n_parts == 0 or n_cols == 0 or n_parts > n_cols:
            return None

        best_score = float("-inf")
        best_map: Optional[Dict[int, str]] = None

        def _backtrack(p_i: int, c_start: int, cur_score: float, cur_map: Dict[int, str]) -> None:
            nonlocal best_score, best_map
            if p_i == n_parts:
                if cur_score > best_score:
                    best_score = cur_score
                    best_map = dict(cur_map)
                return
            remaining_parts = n_parts - p_i
            for c_pos in range(c_start, n_cols - remaining_parts + 1):
                c_idx = col_indices[c_pos]
                role = schema.role_of_col(c_idx)
                sc = cls.score_token_for_role(
                    parts[p_i], role, context, standard, profile, decimal_convention, raw_label
                )
                cur_map[c_idx] = parts[p_i]
                _backtrack(p_i + 1, c_pos + 1, cur_score + sc, cur_map)
                del cur_map[c_idx]

        _backtrack(0, 0, 0.0, {})
        if best_map is None or best_score <= 0:
            return None
        return best_map

    @classmethod
    def resolve_grid_row(
        cls,
        row: GridRow,
        schema: TableColumnSchema,
        profile: TableValueProfile,
        context: str,
        standard: AccountingStandard,
        decimal_convention: str = "auto",
        pending_label: str = "",
    ) -> Optional[ResolvedRow]:
        """Phân tích một GridRow (đã giữ nguyên ô trống theo tọa độ X) kết hợp xác thực ngữ nghĩa."""
        cells = cls.unmerge_spanning_cells(
            row=row,
            schema=schema,
            profile=profile,
            context=context,
            standard=standard,
            decimal_convention=decimal_convention,
        )
        texts = [c.text.strip() for c in cells]
        if not any(texts):
            return None

        warnings: List[str] = []
        is_ambiguous = False
        penalty = 0.0

        # 1. Lấy nhãn chỉ tiêu (kết hợp pending_label từ dòng trên nếu có để đối chiếu mã chính xác)
        raw_label = ""
        if schema.label_col is not None and schema.label_col < len(texts):
            raw_label = texts[schema.label_col]
        effective_check_label = f"{pending_label} {raw_label}".strip() if pending_label else raw_label
        # Loại biểu thức công thức '(100 = 110 + ...)' khỏi nhãn kiểm tra chéo mã
        effective_check_label_clean = re.sub(r"\{[^{}]*\}|\([^()]*\)", "", effective_check_label).strip() or effective_check_label

        # 2. Lấy và xác thực Mã số chỉ tiêu (Code)
        item_code: Optional[str] = None
        note_ref: Optional[str] = None
        if schema.note_col is not None and schema.note_col < len(texts) and texts[schema.note_col]:
            note_ref = texts[schema.note_col]

        if schema.code_col is not None and schema.code_col < len(texts) and texts[schema.code_col]:
            raw_code_cell = texts[schema.code_col]
            if cls.is_explicit_note_reference(raw_code_cell) or (
                _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(raw_code_cell) and not profile.is_small_unit
            ):
                # Ô ở cột Mã số lại chứa tham chiếu Thuyết minh (bị lệch nhẹ)
                if note_ref is None:
                    note_ref = raw_code_cell
                warnings.append(
                    f"Phát hiện tham chiếu thuyết minh '{raw_code_cell}' rơi vào cột Mã số; đã loại bỏ khỏi mã chỉ tiêu"
                )
            else:
                cand_code = cls._extract_code_token(raw_code_cell)
                if cand_code:
                    if not cls.is_valid_item_code(cand_code, context, standard) and _SMALL_INT_NOTE_RE.fullmatch(cand_code):
                        if note_ref is None:
                            note_ref = cand_code
                        warnings.append(
                            f"Giá trị '{cand_code}' tại cột Mã số không thuộc tập mã hợp lệ ({context}); xử lý như thuyết minh"
                        )
                    elif effective_check_label_clean and cls.code_conflicts_with_label(
                        cand_code, effective_check_label_clean, context, standard
                    ):
                        warnings.append(
                            f"Mã số '{cand_code}' tại cột Mã số mâu thuẫn ngữ nghĩa với chỉ tiêu '{effective_check_label}'; cần kiểm tra lại"
                        )
                        is_ambiguous = True
                        penalty = max(penalty, 0.25)
                        # Không ép mã sai làm hỏng ánh xạ nhãn
                    else:
                        item_code = cand_code

        # 3. Lấy và xác thực Giá trị kỳ hiện tại / kỳ trước (bảo toàn ô trống!)
        cur_val: Optional[Decimal] = None
        prev_val: Optional[Decimal] = None

        # Xử lý trường hợp 2 số tiền lớn bị gộp (dính liền hoặc cách khoảng trắng) trong 1 cột kỳ
        # trong khi cột kỳ kia trống hoặc chỉ chứa nhiễu dấu/ký tự lề ngắn
        if (
            schema.current_col is not None
            and schema.previous_col is not None
            and schema.current_col < len(texts)
            and schema.previous_col < len(texts)
        ):
            c_txt = texts[schema.current_col]
            p_txt = texts[schema.previous_col]
            c_parts = cls._split_atomic_parts(c_txt) if c_txt else []
            p_parts = cls._split_atomic_parts(p_txt) if p_txt else []
            c_is_dual_fmt = len(c_parts) == 2 and all(_THOUSANDS_SEP_AMOUNT_RE.fullmatch(sp) for sp in c_parts)
            p_is_dual_fmt = len(p_parts) == 2 and all(_THOUSANDS_SEP_AMOUNT_RE.fullmatch(sp) for sp in p_parts)

            if c_is_dual_fmt and (
                not p_txt
                or (profile.amounts_are_large_integers and not _THOUSANDS_SEP_AMOUNT_RE.search(p_txt) and len(p_txt) <= 5)
            ):
                if schema.current_col < schema.previous_col:
                    texts[schema.current_col], texts[schema.previous_col] = c_parts[0], c_parts[1]
                else:
                    texts[schema.previous_col], texts[schema.current_col] = c_parts[0], c_parts[1]
            elif p_is_dual_fmt and (
                not c_txt
                or (profile.amounts_are_large_integers and not _THOUSANDS_SEP_AMOUNT_RE.search(c_txt) and len(c_txt) <= 5)
            ):
                if schema.current_col < schema.previous_col:
                    texts[schema.current_col], texts[schema.previous_col] = p_parts[0], p_parts[1]
                else:
                    texts[schema.previous_col], texts[schema.current_col] = p_parts[0], p_parts[1]

        if schema.current_col is not None and schema.current_col < len(texts):
            cur_val, cur_warn, cur_amb = cls._parse_amount_cell(
                cell_text=texts[schema.current_col],
                col_name="kỳ hiện tại",
                profile=profile,
                decimal_convention=decimal_convention,
            )
            if cur_warn:
                warnings.extend(cur_warn)
            if cur_amb:
                is_ambiguous = True
                penalty = max(penalty, 0.20)

        if schema.previous_col is not None and schema.previous_col < len(texts):
            prev_val, prev_warn, prev_amb = cls._parse_amount_cell(
                cell_text=texts[schema.previous_col],
                col_name="kỳ trước",
                profile=profile,
                decimal_convention=decimal_convention,
            )
            if prev_warn:
                warnings.extend(prev_warn)
            if prev_amb:
                is_ambiguous = True
                penalty = max(penalty, 0.20)

        # Kiểm tra nếu cả 2 cột kỳ đều trống -> không phải dòng số liệu
        if cur_val is None and prev_val is None:
            return None

        # Tính độ tin cậy OCR trung bình của các ô không trống trên dòng
        non_empty_confs = [c.confidence for c in cells if c.text.strip()]
        avg_conf = round(sum(non_empty_confs) / len(non_empty_confs), 4) if non_empty_confs else None

        return ResolvedRow(
            raw_label=raw_label,
            item_code=item_code,
            note_ref=note_ref,
            current_value=cur_val,
            previous_value=prev_val,
            ocr_confidence=avg_conf,
            is_ambiguous=is_ambiguous,
            confidence_penalty=penalty,
            warnings=warnings,
        )

    @classmethod
    def _parse_amount_cell(
        cls,
        cell_text: str,
        col_name: str,
        profile: TableValueProfile,
        decimal_convention: str,
    ) -> Tuple[Optional[Decimal], List[str], bool]:
        """Parse một ô tiền trong lưới X, chặn trường hợp thuyết minh/nhiễu lọt vào cột tiền."""
        t = cell_text.strip()
        if not t:
            return None, [], False

        if cls.is_explicit_note_reference(t):
            return (
                None,
                [f"Phát hiện tham chiếu thuyết minh '{t}' nằm trong cột {col_name}; đã bỏ qua không tính là tiền"],
                True,
            )
        if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(t) and not profile.is_small_unit:
            return (
                None,
                [f"Giá trị '{t}' trong cột {col_name} có dạng mục thuyết minh trên bảng đơn vị {profile.unit}; đã bỏ qua"],
                True,
            )

        res = AccountingNumberNormalizer.parse(
            t,
            decimal_convention=decimal_convention,
            unit=profile.unit,
            strict_amount_context=True,
        )
        if res.is_valid and res.value is not None:
            repaired_warns = [w for w in res.warnings if "nhiễu OCR" in w]
            if repaired_warns:
                return res.value, repaired_warns, True
            return res.value, [], False

        # Dự phòng: ô chứa đúng 1 số phân cách hàng nghìn hợp lệ kèm 1 mảnh ký tự nhiễu lề/gạch chân ở cuối
        m_trailing_noise = re.fullmatch(
            r"(\(?-?\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?\)?)(?:[_|]+|\s+[^\d\s.,()\-]{1,6})",
            t,
        )
        if m_trailing_noise:
            cleaned_res = AccountingNumberNormalizer.parse(
                m_trailing_noise.group(1),
                decimal_convention=decimal_convention,
                unit=profile.unit,
                strict_amount_context=True,
            )
            if cleaned_res.is_valid and cleaned_res.value is not None:
                return cleaned_res.value, [], False
        return None, [], False

    @staticmethod
    def _extract_code_token(cell_text: str) -> Optional[str]:
        c = cell_text.strip()
        if not c:
            return None
        if re.fullmatch(r"\d{2,3}[a-z]?", c, re.I):
            return c
        m = re.fullmatch(r"(\d{2,3}[a-z]?)\s+([A-Za-z0-9_(). \-]+)", c, re.I)
        if m:
            return m.group(1)
        return None

    @classmethod
    def classify_non_label_tokens(
        cls,
        expanded_cells: List[str],
        label_idx: int,
        raw_label: str,
        schema: Optional[TableColumnSchema],
        profile: TableValueProfile,
        context: str,
        standard: AccountingStandard,
        decimal_convention: str = "auto",
        allow_code_detection: bool = True,
    ) -> Tuple[Optional[str], Optional[str], List[Decimal], bool, List[str]]:
        """Phân loại các token ngoài nhãn trong chế độ Fallback (không có tọa độ X).

        Phân biệt chặt chẽ giữa:
        - `item_code` (đối chiếu tập mã hợp lệ + kiểm tra chéo nhãn)
        - `note_ref` (La Mã, `4.1`, `5.2a`, `5, 6`, số nguyên nhỏ không phải tiền)
        - `number_values` (các số tiền thực sự để ánh xạ vào kỳ hiện tại / kỳ trước)

        Returns:
            (item_code, note_ref, number_values, is_ambiguous, warnings)
        """
        item_code: Optional[str] = None
        note_ref: Optional[str] = None
        warnings: List[str] = []
        is_ambiguous = False

        # Bước 1: Thu thập trước danh sách ứng viên ở mọi vị trí khác label_idx
        non_label_entries: List[Tuple[int, str]] = []
        for idx, cell in enumerate(expanded_cells):
            if idx == label_idx:
                continue
            if (
                schema is not None
                and schema.stt_col is not None
                and idx == schema.stt_col
                and len(expanded_cells) == schema.num_cols
            ):
                continue
            c = cell.strip()
            if not c:
                continue
            non_label_entries.append((idx, c))

        # Đếm trước số lượng ô tiền "chắc chắn" (có dấu phân cách hàng nghìn hoặc >= 4 chữ số hoặc dấu '-')
        strong_amount_indices: Set[int] = set()
        for idx, c in non_label_entries:
            if cls.is_explicit_note_reference(c):
                continue
            if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(c) and not profile.is_small_unit:
                continue
            if _THOUSANDS_SEP_AMOUNT_RE.fullmatch(c) or c in AccountingNumberNormalizer.DASH_CHARS or c == "(-)":
                strong_amount_indices.add(idx)
            elif re.fullmatch(r"\(?-?\d{4,}\)?", c):
                strong_amount_indices.add(idx)

        expected_num_cols = schema.total_numeric_cols if (schema is not None and schema.has_period_columns()) else 2
        has_note_col_in_schema = schema is not None and schema.note_col is not None
        schema_cols_aligned = (
            schema is not None
            and schema.label_col is not None
            and label_idx == schema.label_col
            and len(expanded_cells) == schema.num_cols
        )

        # Bước 2: Duyệt từng token và quyết định vai trò
        number_values: List[Decimal] = []
        for idx, c in non_label_entries:
            # Bỏ qua ký hiệu đầu mục ngắn ở cột 0 (VD: 'A', 'I', '1.') khi nhãn ở cột 1
            if (
                label_idx == 1
                and idx == 0
                and not re.fullmatch(r"\d{2,3}[a-z]?", c, re.I)
            ):
                norm_first = AccountingNumberNormalizer.parse(
                    c, decimal_convention=decimal_convention, unit=profile.unit
                )
                if not norm_first.is_valid:
                    continue

            # (a) Chắc chắn là tham chiếu Thuyết minh tường minh (V.1, TM 5, 5.2a, 5, 6, 4.1.2...)
            if cls.is_explicit_note_reference(c):
                if note_ref is None:
                    note_ref = c
                continue

            # (b) Dạng 2 cấp chấm (4.1, 5.2, 18.1)
            if _TWO_LEVEL_DOTTED_NOTE_RE.fullmatch(c):
                in_exact_note_col = schema_cols_aligned and schema is not None and schema.note_col == idx
                if in_exact_note_col or not profile.is_small_unit or profile.detected_note_style in ("numeric_dotted", "mixed"):
                    if note_ref is None:
                        note_ref = c
                    continue
                # Đơn vị nhỏ (tỷ VND) mà còn đủ số tiền phía sau -> nhiều khả năng là thuyết minh, gắn cảnh báo mơ hồ
                if len(strong_amount_indices) >= expected_num_cols:
                    if note_ref is None:
                        note_ref = c
                    is_ambiguous = True
                    warnings.append(
                        f"Giá trị '{c}' trên bảng đơn vị {profile.unit} có thể là thuyết minh hoặc số tiền; đã xếp là thuyết minh"
                    )
                    continue

            # (c) Ô gộp mã số + thuyết minh (VD: "121 V.4(a)", "110 5.1")
            code_prefix_match = re.fullmatch(r"(\d{2,3}[a-z]?)\s+([A-Za-z0-9_(). \-]+)", c, re.I)
            if allow_code_detection and code_prefix_match and item_code is None:
                cand_c = code_prefix_match.group(1)
                if cls.is_valid_item_code(cand_c, context, standard) and not cls.code_conflicts_with_label(
                    cand_c, raw_label, context, standard
                ):
                    item_code = cand_c
                    if note_ref is None:
                        note_ref = code_prefix_match.group(2).strip()
                    continue

            # (d) Ứng viên Mã số chỉ tiêu độc lập (2-3 chữ số, VD: "100", "01", "421a")
            if allow_code_detection and item_code is None and re.fullmatch(r"\d{2,3}[a-z]?", c, re.I):
                in_exact_note_col = (
                    schema_cols_aligned
                    and schema is not None
                    and schema.note_col == idx
                    and not (context == "balance_sheet" and len(c) >= 3)
                )
                if not in_exact_note_col:
                    is_valid_code = cls.is_valid_item_code(c, context, standard)
                    has_conflict = is_valid_code and cls.code_conflicts_with_label(c, raw_label, context, standard)
                    if is_valid_code and not has_conflict:
                        item_code = c
                        continue
                    elif not is_valid_code and _SMALL_INT_NOTE_RE.fullmatch(c):
                        # Số nguyên 2 chữ số (VD '12', '21' trên B01) KHÔNG thuộc tập mã hợp lệ -> là Thuyết minh nếu bảng dùng VND hoặc có số tiền phía sau
                        if (
                            profile.amounts_are_large_integers
                            or has_note_col_in_schema
                            or len(strong_amount_indices) >= expected_num_cols
                        ):
                            if note_ref is None:
                                note_ref = c
                            continue
                    elif has_conflict:
                        # Số 2 chữ số nhỏ trùng mã chuẩn (VD '10', '20' trên B02) nhưng xung đột với tên chỉ tiêu -> là Thuyết minh!
                        if _SMALL_INT_NOTE_RE.fullmatch(c) and (
                            profile.amounts_are_large_integers
                            or has_note_col_in_schema
                            or len(strong_amount_indices) >= expected_num_cols
                        ):
                            if note_ref is None:
                                note_ref = c
                            warnings.append(
                                f"Số '{c}' xung đột ngữ nghĩa với chỉ tiêu '{raw_label}'; đã xử lý là tham chiếu thuyết minh thay vì mã số"
                            )
                            continue
                        # Mã 3 chữ số xung đột (VD '120' trên dòng Dự phòng) giữ nguyên để map_line_item báo mâu thuẫn kiểm toán
                        item_code = c
                        continue

            # (e) Số nguyên nhỏ (1..60, VD '5', '12', '21') đứng sau item_code hoặc nằm đúng vị trí thuyết minh
            if _SMALL_INT_NOTE_RE.fullmatch(c) and idx not in strong_amount_indices:
                in_exact_note_col = schema_cols_aligned and schema is not None and schema.note_col == idx
                has_later_strong_amounts = any(s_idx > idx for s_idx in strong_amount_indices)
                # Đếm tổng số token parse được thành số phía sau
                remaining_num_candidates = sum(
                    1 for o_idx, o_c in non_label_entries
                    if o_idx > idx and o_idx in strong_amount_indices
                )

                if in_exact_note_col:
                    if note_ref is None:
                        note_ref = c
                    continue

                if note_ref is None and has_later_strong_amounts:
                    # Nếu là bảng VND/nghìn VND (số tiền lớn có dấu nghìn) hoặc đã có đủ cột số tiền phía sau -> chắc chắn là Thuyết minh!
                    if profile.amounts_are_large_integers or remaining_num_candidates >= expected_num_cols:
                        note_ref = c
                        continue
                    # Nếu đơn vị nhỏ (tỷ VND) có cột thuyết minh trong header nhưng số lượng số còn lại thiếu -> mơ hồ
                    if has_note_col_in_schema and profile.is_small_unit:
                        note_ref = c
                        is_ambiguous = True
                        warnings.append(
                            f"Số nhỏ '{c}' trên bảng đơn vị {profile.unit} (thiếu tọa độ X) được phân loại là thuyết minh; cần rà soát"
                        )
                        continue

            # (f) Còn lại: thử chuẩn hóa thành số tiền
            norm_res = AccountingNumberNormalizer.parse(
                c, decimal_convention=decimal_convention, unit=profile.unit
            )
            if norm_res.is_valid and norm_res.value is not None:
                number_values.append(norm_res.value)

        return item_code, note_ref, number_values, is_ambiguous, warnings
