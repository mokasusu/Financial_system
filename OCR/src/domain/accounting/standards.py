"""Nhận diện chế độ kế toán (TT200/2014, TT99/2025 hoặc TT133/2016) và cung cấp bảng mã số theo từng chuẩn.

- TT200/2014/TT-BTC: Chế độ kế toán doanh nghiệp lớn/vừa phổ biến.
- TT99/2025/TT-BTC: Hiệu lực từ 01/01/2026, thay thế TT200/2014/TT-BTC (dịch chuyển Tổng tài sản 270 -> 280, etc.).
- TT133/2016/TT-BTC: Chế độ kế toán doanh nghiệp nhỏ và vừa (Hàng tồn kho mã 130 thay vì 140, Phải thu KH 120, etc.).
"""
import copy
import re
from typing import Any, Dict, List, Optional, Tuple

from src.domain.accounting.canonical import BALANCE_SHEET_CANONICAL, INCOME_STATEMENT_CANONICAL
from src.domain.accounting.normalizer import AccountingNumberNormalizer
from src.domain.models.line_item import AccountingStandard

# Ghi đè mã số theo TT99: canonical_key -> {"code": ..., "alt_codes": [...]}
TT99_BALANCE_SHEET_CODES: Dict[str, Dict[str, Any]] = {
    "other_current_assets": {"code": "160", "alt_codes": []},
    "long_term_investments": {"code": "260", "alt_codes": []},
    "total_assets": {"code": "280", "alt_codes": []},
    "short_term_borrowings": {"code": "321", "alt_codes": []},
    "long_term_borrowings": {"code": "-", "alt_codes": []},
    "retained_earnings": {"code": "420", "alt_codes": ["421"]},
}

TT99_INCOME_STATEMENT_CODES: Dict[str, Dict[str, Any]] = {
    "financial_income": {"code": "22", "alt_codes": []},
    "financial_expenses": {"code": "23", "alt_codes": []},
    "interest_expenses": {"code": "24", "alt_codes": []},
}

# Ghi đè mã số theo TT133/2016/TT-BTC (Mẫu B01a-DNN / B01b-DNN cho DNNVV)
TT133_BALANCE_SHEET_CODES: Dict[str, Dict[str, Any]] = {
    "inventory": {"code": "130", "alt_codes": []},
    "trade_receivables": {"code": "120", "alt_codes": []},
}

# Các mã số có ý nghĩa KHÁC nhau giữa TT200 và TT99 (hoặc chưa chắc chắn).
TT99_UNSTABLE_CODES = frozenset({
    # Báo cáo tình hình tài chính
    "123", "124", "125", "126", "136", "137", "139", "142", "149",
    "150", "151", "152", "153", "154", "155", "160", "161", "162", "163", "164", "165",
    "215", "216", "219", "230", "231", "232", "240", "241", "242", "250", "251", "252",
    "260", "261", "262", "263", "266", "268", "270", "271", "280",
    "318", "319", "336", "337",
    # Báo cáo kết quả hoạt động kinh doanh
    "21", "22", "23", "24",
})


def code_for_label_correction(standard: AccountingStandard, item_code: Optional[str]) -> Optional[str]:
    """Mã số được phép dùng khi hiệu đính nhãn: None nếu mã đã dịch chuyển trong TT99."""
    if standard == AccountingStandard.TT99_2025 and item_code and item_code.strip().lstrip("0") in {
        c.lstrip("0") for c in TT99_UNSTABLE_CODES
    }:
        return None
    return item_code


# Từ khóa nhận diện chuẩn mực (không dấu, in hoa)
_TT99_MARKERS = [
    r"99\s*/\s*2025\s*/\s*TT\s*-?\s*BTC",
    r"THONG TU\s*(SO\s*)?99\b",
    r"BAO CAO TINH HINH TAI CHINH",
    r"CHI PHI CHO PHAN BO",
    r"DOANH THU CHO PHAN BO",
    r"CO PHIEU MUA LAI CUA CHINH MINH",
    r"CHI PHI DI VAY",
    r"TAI SAN SINH HOC",
]
_TT200_MARKERS = [
    r"200\s*/\s*2014\s*/\s*TT\s*-?\s*BTC",
    r"THONG TU\s*(SO\s*)?200\b",
    r"BANG CAN DOI KE TOAN",
    r"CHI PHI TRA TRUOC",
    r"DOANH THU CHUA THUC HIEN",
    r"CO PHIEU QUY",
    r"CHI PHI LAI VAY",
    r"THANG DU VON CO PHAN",
]
_TT133_MARKERS = [
    r"133\s*/\s*2016\s*/\s*TT\s*-?\s*BTC",
    r"THONG TU\s*(SO\s*)?133\b",
    r"B\s*01[ab]\s*-\s*DNN",
    r"B\s*02\s*-\s*DNN",
    r"B\s*03\s*-\s*DNN",
    r"DOANH NGHIEP NHO VA VUA",
]


def detect_accounting_standard(text: str) -> Tuple[AccountingStandard, Dict[str, Any]]:
    """Nhận diện chế độ kế toán của tài liệu (TT99, TT200 hoặc TT133).

    Chấm điểm theo số tín hiệu: viện dẫn thông tư (trọng số 3), tên báo cáo/chỉ tiêu đặc trưng (trọng số 1).

    Returns:
        Tuple[AccountingStandard, Dict]: (chuẩn mực, bằng chứng gồm điểm và các tín hiệu khớp).
    """
    unaccented = AccountingNumberNormalizer.strip_accents(text or "").upper()
    unaccented = re.sub(r"\s+", " ", unaccented)

    def _score(markers: List[str]) -> Tuple[int, List[str]]:
        score, hits = 0, []
        for i, pat in enumerate(markers):
            if re.search(pat, unaccented):
                hits.append(pat)
                score += 3 if i < 2 else 1
        return score, hits

    s99, hits99 = _score(_TT99_MARKERS)
    s200, hits200 = _score(_TT200_MARKERS)
    s133, hits133 = _score(_TT133_MARKERS)
    evidence = {
        "score_tt99": s99,
        "score_tt200": s200,
        "score_tt133": s133,
        "tt99_signals": hits99,
        "tt200_signals": hits200,
        "tt133_signals": hits133,
    }

    if s99 == 0 and s200 == 0 and s133 == 0:
        return AccountingStandard.UNKNOWN, evidence
    if s133 > s99 and s133 > s200:
        return AccountingStandard.TT133_2016, evidence
    if s99 > s200 and s99 >= s133:
        return AccountingStandard.TT99_2025, evidence
    if s200 > s99 and s200 >= s133:
        return AccountingStandard.TT200_2014, evidence
    return AccountingStandard.UNKNOWN, evidence


def infer_standard_from_codes(bs_codes: List[str], is_codes: List[str]) -> AccountingStandard:
    """Suy luận chuẩn mực từ mã số tổng cộng tài sản khi văn bản không nêu rõ.

    TT200 / TT133: Tổng tài sản = 270; TT99: Tổng tài sản = 280 (do chèn thêm nhóm tài sản sinh học).
    """
    if "270" in bs_codes and "280" not in bs_codes:
        return AccountingStandard.TT200_2014
    if "280" in bs_codes and "270" not in bs_codes:
        return AccountingStandard.TT99_2025
    return AccountingStandard.UNKNOWN


def get_canonical_for_standard(
    standard: AccountingStandard,
) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    """Trả về (từ điển BS, từ điển IS) với mã số đúng theo chuẩn mực. UNKNOWN dùng bảng TT200 gốc."""
    if standard == AccountingStandard.TT99_2025:
        bs = copy.deepcopy(BALANCE_SHEET_CANONICAL)
        is_ = copy.deepcopy(INCOME_STATEMENT_CANONICAL)
        for key, override in TT99_BALANCE_SHEET_CODES.items():
            if key in bs:
                bs[key].update(override)
        for key, override in TT99_INCOME_STATEMENT_CODES.items():
            if key in is_:
                is_[key].update(override)

        bs["total_assets"]["synonyms"] += ["tong cong tai san 280", "tong tai san 280"]
        is_["interest_expenses"]["synonyms"] += ["chi phi di vay", "trong do chi phi di vay"]
        is_["interest_expenses"]["standard_label"] = "Chi phí đi vay"
        return bs, is_

    if standard == AccountingStandard.TT133_2016:
        bs = copy.deepcopy(BALANCE_SHEET_CANONICAL)
        is_ = copy.deepcopy(INCOME_STATEMENT_CANONICAL)
        for key, override in TT133_BALANCE_SHEET_CODES.items():
            if key in bs:
                bs[key].update(override)
        return bs, is_

    return BALANCE_SHEET_CANONICAL, INCOME_STATEMENT_CANONICAL


STANDARD_LABELS = {
    AccountingStandard.TT99_2025: "Thông tư 99/2025/TT-BTC",
    AccountingStandard.TT200_2014: "Thông tư 200/2014/TT-BTC",
    AccountingStandard.TT133_2016: "Thông tư 133/2016/TT-BTC",
    AccountingStandard.UNKNOWN: "Không xác định",
}
