"""Định nghĩa danh mục và quy tắc trích xuất 19 chỉ tiêu tài chính cốt lõi (Standard Indicator Keys).

Phục vụ hệ thống Enterprise Health Assessment System:
- Hỗ trợ TT99/2025, TT200/2014, và TT133/2016.
- Đảm bảo 13 trường metadata bắt buộc cho mỗi chỉ tiêu.
- Cấm tự suy diễn hoặc điền số 0 khi thiếu dữ liệu (trả null).
- Không tự ý gộp RECEIVABLES / PAYABLES khi tài liệu không có dòng tổng hợp.
"""
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from src.domain.accounting.canonical import CASH_FLOW_CANONICAL
from src.domain.accounting.standards import get_canonical_for_standard
from src.domain.models.bctc import FinancialReport
from src.domain.models.line_item import AccountingStandard, LineItem


class StandardIndicatorKey(str, Enum):
    """19 Khóa định danh chỉ tiêu tài chính chuẩn hóa duy nhất."""
    # 1. Bảng cân đối kế toán (10 chỉ tiêu)
    CASH_AND_EQUIVALENTS = "CASH_AND_EQUIVALENTS"
    CURRENT_ASSETS = "CURRENT_ASSETS"
    INVENTORY = "INVENTORY"
    RECEIVABLES = "RECEIVABLES"
    NON_CURRENT_ASSETS = "NON_CURRENT_ASSETS"
    TOTAL_ASSETS = "TOTAL_ASSETS"
    CURRENT_LIABILITIES = "CURRENT_LIABILITIES"
    PAYABLES = "PAYABLES"
    TOTAL_LIABILITIES = "TOTAL_LIABILITIES"
    EQUITY = "EQUITY"

    # 2. Báo cáo kết quả hoạt động kinh doanh (5 chỉ tiêu)
    NET_REVENUE = "NET_REVENUE"
    COST_OF_GOODS_SOLD = "COST_OF_GOODS_SOLD"
    GROSS_PROFIT = "GROSS_PROFIT"
    OPERATING_PROFIT = "OPERATING_PROFIT"
    NET_PROFIT = "NET_PROFIT"

    # 3. Báo cáo lưu chuyển tiền tệ (4 chỉ tiêu)
    NET_CASH_FROM_OPERATING_ACTIVITIES = "NET_CASH_FROM_OPERATING_ACTIVITIES"
    NET_CASH_FROM_INVESTING_ACTIVITIES = "NET_CASH_FROM_INVESTING_ACTIVITIES"
    NET_CASH_FROM_FINANCING_ACTIVITIES = "NET_CASH_FROM_FINANCING_ACTIVITIES"
    NET_CASH_FLOW = "NET_CASH_FLOW"


# Đặc tả cấu hình của 19 chỉ tiêu: Thứ tự, tên chuẩn hóa, báo cáo nguồn, khóa canonical nội bộ
STANDARD_INDICATOR_SPECS: List[Dict[str, Any]] = [
    {
        "key": StandardIndicatorKey.CASH_AND_EQUIVALENTS,
        "label": "Tiền và các khoản tương đương tiền",
        "statement": "balance_sheet",
        "canonical_key": "cash_and_equivalents",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.CURRENT_ASSETS,
        "label": "Tài sản ngắn hạn",
        "statement": "balance_sheet",
        "canonical_key": "current_assets",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.INVENTORY,
        "label": "Hàng tồn kho",
        "statement": "balance_sheet",
        "canonical_key": "inventory",
        "requires_two_periods": True,
    },
    {
        "key": StandardIndicatorKey.RECEIVABLES,
        "label": "Các khoản phải thu",
        "statement": "balance_sheet",
        "canonical_key": None,  # Quy tắc kiểm tra riêng, không tự gộp
        "requires_two_periods": True,
    },
    {
        "key": StandardIndicatorKey.NON_CURRENT_ASSETS,
        "label": "Tài sản dài hạn",
        "statement": "balance_sheet",
        "canonical_key": "non_current_assets",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.TOTAL_ASSETS,
        "label": "Tổng cộng tài sản",
        "statement": "balance_sheet",
        "canonical_key": "total_assets",
        "requires_two_periods": True,
    },
    {
        "key": StandardIndicatorKey.CURRENT_LIABILITIES,
        "label": "Nợ ngắn hạn",
        "statement": "balance_sheet",
        "canonical_key": "current_liabilities",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.PAYABLES,
        "label": "Các khoản phải trả",
        "statement": "balance_sheet",
        "canonical_key": None,  # Quy tắc kiểm tra riêng, không tự gộp
        "requires_two_periods": True,
    },
    {
        "key": StandardIndicatorKey.TOTAL_LIABILITIES,
        "label": "Nợ phải trả",
        "statement": "balance_sheet",
        "canonical_key": "liabilities",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.EQUITY,
        "label": "Vốn chủ sở hữu",
        "statement": "balance_sheet",
        "canonical_key": "equity",
        "requires_two_periods": True,
    },
    {
        "key": StandardIndicatorKey.NET_REVENUE,
        "label": "Doanh thu thuần về bán hàng và cung cấp dịch vụ",
        "statement": "income_statement",
        "canonical_key": "net_revenue",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.COST_OF_GOODS_SOLD,
        "label": "Giá vốn hàng bán",
        "statement": "income_statement",
        "canonical_key": "cost_of_goods_sold",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.GROSS_PROFIT,
        "label": "Lợi nhuận gộp",
        "statement": "income_statement",
        "canonical_key": "gross_profit",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.OPERATING_PROFIT,
        "label": "Lợi nhuận thuần từ hoạt động kinh doanh",
        "statement": "income_statement",
        "canonical_key": "operating_profit",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.NET_PROFIT,
        "label": "Lợi nhuận sau thuế thu nhập doanh nghiệp",
        "statement": "income_statement",
        "canonical_key": "net_profit_after_tax",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.NET_CASH_FROM_OPERATING_ACTIVITIES,
        "label": "Lưu chuyển tiền thuần từ hoạt động kinh doanh",
        "statement": "cash_flow",
        "canonical_key": "net_cash_from_operating",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.NET_CASH_FROM_INVESTING_ACTIVITIES,
        "label": "Lưu chuyển tiền thuần từ hoạt động đầu tư",
        "statement": "cash_flow",
        "canonical_key": "net_cash_from_investing",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.NET_CASH_FROM_FINANCING_ACTIVITIES,
        "label": "Lưu chuyển tiền thuần từ hoạt động tài chính",
        "statement": "cash_flow",
        "canonical_key": "net_cash_from_financing",
        "requires_two_periods": False,
    },
    {
        "key": StandardIndicatorKey.NET_CASH_FLOW,
        "label": "Lưu chuyển tiền thuần trong kỳ",
        "statement": "cash_flow",
        "canonical_key": "net_change_in_cash",
        "requires_two_periods": False,
    },
]

MAPPING_STATUS_MAP = {
    "mapped": "MATCHED",
    "needs_review": "NEEDS_REVIEW",
    "unmapped": "UNMAPPED",
}

MAPPING_METHOD_MAP = {
    "code_exact": "CODE_EXACT",
    "label_exact": "LABEL_EXACT",
    "label_synonym": "LABEL_SYNONYM",
    "regex_rule": "REGEX_RULE",
    "unmapped": "UNMAPPED",
}


def _find_combined_receivables(balance_sheet: Any) -> Tuple[Optional[LineItem], List[str]]:
    """Tìm dòng tổng hợp 'Các khoản phải thu' nếu có trên BCTC; không tự gộp ngắn/dài hạn."""
    if not balance_sheet:
        return None, []

    candidates: List[LineItem] = list(balance_sheet.items.values()) + list(balance_sheet.unmapped_items)
    for item in candidates:
        norm = (item.normalized_label or "").lower()
        # Tìm chính xác cụm tổng hợp không kèm ngắn hạn / dài hạn / khách hàng
        if norm in ("cac khoan phai thu", "cac khoan phai thu tong cong", "phai thu") and not any(
            sub in norm for sub in ("ngan han", "dai han", "khach hang", "khac", "noi bo")
        ):
            return item, []

    # Nếu không có dòng gộp chung mà có các dòng ngắn/dài hạn:
    has_sub = any(k in balance_sheet.items for k in ("short_term_receivables", "trade_receivables", "long_term_receivables"))
    warnings = (
        ["Không tự ý gộp các khoản phải thu ngắn hạn và dài hạn khi báo cáo không cung cấp dòng tổng hợp."]
        if has_sub
        else []
    )
    return None, warnings


def _find_combined_payables(balance_sheet: Any) -> Tuple[Optional[LineItem], List[str]]:
    """Tìm dòng tổng hợp 'Các khoản phải trả' nếu có trên BCTC; không tự gộp ngắn/dài hạn."""
    if not balance_sheet:
        return None, []

    candidates: List[LineItem] = list(balance_sheet.items.values()) + list(balance_sheet.unmapped_items)
    for item in candidates:
        norm = (item.normalized_label or "").lower()
        if norm in ("cac khoan phai tra", "cac khoan phai tra tong cong") and not any(
            sub in norm for sub in ("ngan han", "dai han", "nguoi ban", "khac", "noi bo", "no phai tra")
        ):
            return item, []

    has_sub = any(k in balance_sheet.items for k in ("trade_payables", "current_liabilities", "non_current_liabilities"))
    warnings = (
        ["Không tự ý gộp các khoản phải trả ngắn hạn và dài hạn khi báo cáo không cung cấp dòng tổng hợp."]
        if has_sub
        else []
    )
    return None, warnings


def _build_indicator_entry(
    spec: Dict[str, Any],
    line_item: Optional[LineItem],
    default_unit: str = "VND",
    extra_warnings: Optional[List[str]] = None,
    force_status: Optional[str] = None,
) -> Dict[str, Any]:
    """Tạo dict phản ánh đầy đủ 13 trường metadata bắt buộc theo quy định."""
    key = spec["key"].value
    label = spec["label"]
    warnings = list(extra_warnings or [])

    if line_item is None:
        status = force_status or "NOT_FOUND"
        return {
            "code": None,
            "key": key,
            "label": label,
            "raw_label": None,
            "current": None,
            "previous": None,
            "unit": default_unit,
            "source_page": None,
            "mapping_method": "UNMAPPED",
            "mapping_status": status,
            "confidence": 0.0,
            "ocr_confidence": None,
            "warnings": warnings,
        }

    # Ánh xạ từ line_item thực tế
    raw_status = line_item.mapping_status.value if hasattr(line_item.mapping_status, "value") else str(line_item.mapping_status)
    status = force_status or MAPPING_STATUS_MAP.get(raw_status, raw_status.upper())

    raw_method = line_item.mapping_method.value if hasattr(line_item.mapping_method, "value") else str(line_item.mapping_method)
    method = MAPPING_METHOD_MAP.get(raw_method, raw_method.upper())

    item_warnings = list(line_item.warnings or []) + warnings

    # Cảnh báo độ tin cậy thấp
    conf = float(line_item.confidence_score or 0.0)
    ocr_conf = float(line_item.ocr_confidence) if line_item.ocr_confidence is not None else None
    if conf < 0.85 or (ocr_conf is not None and ocr_conf < 0.85):
        if status == "MATCHED":
            status = "NEEDS_REVIEW"
        if "Độ tin cậy nhận diện thấp, cần đối soát lại" not in item_warnings:
            item_warnings.append("Độ tin cậy nhận diện thấp, cần đối soát lại")

    return {
        "code": line_item.item_code,
        "key": key,
        "label": label,
        "raw_label": line_item.raw_label,
        "current": line_item.current_period_value,
        "previous": line_item.previous_period_value,
        "unit": line_item.unit or default_unit,
        "source_page": line_item.source_page,
        "mapping_method": method,
        "mapping_status": status,
        "confidence": round(conf, 4),
        "ocr_confidence": round(ocr_conf, 4) if ocr_conf is not None else None,
        "warnings": item_warnings,
    }


def _find_rejected_conflict_warnings(
    stmt: Any,
    statement_name: str,
    canonical_key: Optional[str],
    standard: AccountingStandard,
) -> List[str]:
    """Kiểm tra xem có dòng nào mang đúng mã của chỉ tiêu này bị từ chối do mâu thuẫn Mã–Nhãn không."""
    if not stmt or not canonical_key or not getattr(stmt, "unmapped_items", None):
        return []

    bs_canon, is_canon = get_canonical_for_standard(standard)
    if statement_name == "balance_sheet":
        meta = bs_canon.get(canonical_key)
    elif statement_name == "income_statement":
        meta = is_canon.get(canonical_key)
    elif statement_name == "cash_flow":
        meta = CASH_FLOW_CANONICAL.get(canonical_key)
    else:
        meta = None

    if not meta:
        return []

    expected_codes = {meta["code"], meta["code"].zfill(2)}
    for ac in meta.get("alt_codes", []):
        expected_codes.add(ac)
        expected_codes.add(ac.zfill(2))

    conflict_warns: List[str] = []
    for u_item in stmt.unmapped_items:
        u_code = (u_item.item_code or "").strip()
        if not u_code or (u_code not in expected_codes and u_code.zfill(2) not in expected_codes):
            continue
        if any("xung đột" in w.lower() or "mâu thuẫn" in w.lower() for w in (u_item.warnings or [])):
            conflict_warns.append(
                f"Đã từ chối dòng mang mã {u_code} ('{u_item.raw_label}') do mâu thuẫn mã số và tên chỉ tiêu; cần đối soát thủ công."
            )
    return conflict_warns


def extract_standard_indicators(
    report: Optional[FinancialReport],
    page_urls: Optional[Dict[int, str]] = None,
) -> List[Dict[str, Any]]:
    """Trích xuất danh sách 19 chỉ tiêu tài chính chuẩn hóa từ FinancialReport.

    Luôn trả về đúng 19 phần tử theo thứ tự xác định từ STANDARD_INDICATOR_SPECS.
    """
    default_unit = (report.unit if report and report.unit else "VND")
    results: List[Dict[str, Any]] = []

    if report is None:
        for spec in STANDARD_INDICATOR_SPECS:
            results.append(_build_indicator_entry(spec, None, default_unit=default_unit))
        return results

    bs = report.balance_sheet
    is_ = report.income_statement
    cf = report.cash_flow_statement
    standard = getattr(report, "accounting_standard", AccountingStandard.UNKNOWN) or AccountingStandard.UNKNOWN

    statement_map = {
        "balance_sheet": bs,
        "income_statement": is_,
        "cash_flow": cf,
    }

    for spec in STANDARD_INDICATOR_SPECS:
        stmt = statement_map.get(spec["statement"])
        ckey = spec["canonical_key"]

        if spec["key"] == StandardIndicatorKey.RECEIVABLES:
            item, warn = _find_combined_receivables(bs)
            force_status = "NEEDS_REVIEW" if (item is None and warn) else None
            entry = _build_indicator_entry(spec, item, default_unit=default_unit, extra_warnings=warn, force_status=force_status)
        elif spec["key"] == StandardIndicatorKey.PAYABLES:
            item, warn = _find_combined_payables(bs)
            force_status = "NEEDS_REVIEW" if (item is None and warn) else None
            entry = _build_indicator_entry(spec, item, default_unit=default_unit, extra_warnings=warn, force_status=force_status)
        else:
            item = stmt.items.get(ckey) if (stmt and ckey) else None
            if item is None:
                conflict_warns = _find_rejected_conflict_warnings(stmt, spec["statement"], ckey, standard)
                force_status = "NEEDS_REVIEW" if conflict_warns else None
                entry = _build_indicator_entry(
                    spec,
                    None,
                    default_unit=default_unit,
                    extra_warnings=conflict_warns,
                    force_status=force_status,
                )
            else:
                entry = _build_indicator_entry(spec, item, default_unit=default_unit)

        # Gắn thêm evidence_image_url nếu có
        page = entry.get("source_page")
        if page_urls and page and page in page_urls:
            entry["evidence_image_url"] = page_urls[page]
        else:
            entry["evidence_image_url"] = None

        results.append(entry)

    return results

