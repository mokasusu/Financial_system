"""Chuyển kết quả phân tích thành JSON thuần (dict) để API trả về.

Quy ước:
- Decimal -> số nguyên (int) nếu không có phần thập phân, ngược lại -> float.
- Enum -> giá trị chuỗi; Pydantic model -> dict.
- Số tiền nằm trong `indicators[*].current / previous` và `statements.*.items[*].current / previous` theo đơn vị `unit` của báo cáo.
"""
import re
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel

from src.application.services.pipeline_service import AnalysisResult
from src.domain.accounting.indicators import extract_standard_indicators
from src.domain.accounting.standards import STANDARD_LABELS
from src.domain.models.bctc import FinancialReport
from src.domain.models.line_item import AccountingStandard, LineItem

API_SCHEMA_VERSION = "2.0"
LOW_CONFIDENCE = 0.85


def get_statement_column_names(report: Optional[FinancialReport]) -> Tuple[Tuple[str, str], Tuple[str, str]]:
    """Xác định nhãn 2 cột kỳ báo cáo của Bảng CĐKT/Báo cáo tình hình tài chính và Báo cáo KQKD.

    Returns:
        ((nhãn kỳ này CĐKT, nhãn kỳ trước CĐKT), (nhãn kỳ này KQKD, nhãn kỳ trước KQKD)).
    """
    if not report:
        return ("Kỳ này (VND)", "Kỳ trước (VND)"), ("Kỳ này (VND)", "Kỳ trước (VND)")

    bs_cur = None
    bs_prev = None

    if report.balance_sheet:
        cur_raw = getattr(report.balance_sheet, "current_period_name", None)
        prev_raw = getattr(report.balance_sheet, "previous_period_name", None)
        if cur_raw and prev_raw:
            as_of = report.balance_sheet.as_of_date or getattr(report, "as_of_date", None)
            if "cuối" in cur_raw.lower() and as_of:
                bs_cur = f"{as_of} ({cur_raw})"
                year = report.fiscal_year
                bs_prev = f"01/01/{year} ({prev_raw})" if year else prev_raw
            else:
                bs_cur = cur_raw
                bs_prev = prev_raw

    if not bs_cur:
        as_of = (report.balance_sheet.as_of_date if report.balance_sheet else None) or getattr(report, "as_of_date", None)
        year = report.fiscal_year
        if as_of:
            bs_cur = as_of
            bs_prev = f"01/01/{year}" if year else "Kỳ trước (VND)"
        elif year:
            bs_cur = f"31/12/{year}"
            bs_prev = f"01/01/{year}"
        else:
            bs_cur = "Kỳ này (VND)"
            bs_prev = "Kỳ trước (VND)"

    is_cur = None
    is_prev = None

    if report.income_statement:
        cur_raw = getattr(report.income_statement, "current_period_name", None)
        prev_raw = getattr(report.income_statement, "previous_period_name", None)
        if cur_raw and prev_raw:
            is_cur = cur_raw
            is_prev = prev_raw

    if not is_cur:
        period = (report.income_statement.period if report.income_statement else None) or getattr(report, "period", None)
        year = report.fiscal_year
        if period and "năm" in period.lower() and year:
            is_cur = f"Năm {year}"
            is_prev = f"Năm {year - 1}"
        elif period:
            is_cur = period
            is_prev = f"{period} (Kỳ trước)"
        elif year:
            is_cur = f"Năm {year}"
            is_prev = f"Năm {year - 1}"
        else:
            is_cur = "Kỳ này (VND)"
            is_prev = "Kỳ trước (VND)"

    return (bs_cur, bs_prev), (is_cur, is_prev)


def to_jsonable(obj: Any) -> Any:
    """Đệ quy chuyển đối tượng Python/Pydantic sang kiểu JSON thuần."""
    if isinstance(obj, BaseModel):
        return to_jsonable(obj.model_dump(mode="python"))
    if isinstance(obj, Decimal):
        if obj == obj.to_integral_value():
            return int(obj)
        return float(obj)
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, datetime):
        return obj.isoformat()
    return obj


KEY_ALIASES = {
    "inventory": "INVENTORIES",
    "liabilities": "TOTAL_LIABILITIES",
    "net_profit_before_tax": "PROFIT_BEFORE_TAX",
    "net_profit_after_tax": "NET_PROFIT",
}
_EXTRACTION_STATUS = {"complete": "COMPLETED", "partial": "PARTIAL", "empty": "EMPTY", "failed": "FAILED"}
STATUS_MAP = {"mapped": "MATCHED", "needs_review": "NEEDS_REVIEW", "unmapped": "UNMAPPED"}
_TAX_RE = re.compile(r"m[ãa]\s*s[ốo]\s*thu[ếe]\s*[:\-]?\s*(\d{10}(?:-\d{3})?)", re.I)


def _api_key(canonical: Optional[str]) -> Optional[str]:
    if not canonical:
        return None
    return KEY_ALIASES.get(canonical, canonical.upper())


def _needs_review(item: LineItem) -> bool:
    conf = item.confidence_score
    return (
        item.mapping_status.value != "mapped"
        or bool(item.warnings)
        or (conf is not None and conf < LOW_CONFIDENCE)
        or (item.ocr_confidence is not None and item.ocr_confidence < LOW_CONFIDENCE)
    )


def _period_code(period: Optional[str]) -> Optional[str]:
    """'Quý 1/2026' -> 'Q1'; '6 tháng 2026' -> 'H1'; 'Năm 2026' -> 'FY'."""
    if not period:
        return None
    m = re.search(r"quý\s*(\d|[IVX]+)", period, re.I)
    if m:
        q = m.group(1).upper()
        return "Q" + str({"I": 1, "II": 2, "III": 3, "IV": 4}.get(q, q))
    if re.search(r"6\s*tháng|bán\s*niên", period, re.I):
        return "H1"
    if re.search(r"năm", period, re.I):
        return "FY"
    return period


def _iso_date(d: Optional[str]) -> Optional[str]:
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", d or "")
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else d


def _item_to_dict(item: LineItem, page_urls: Dict[int, str]) -> Dict[str, Any]:
    return {
        "code": item.item_code,
        "key": _api_key(item.canonical_key),
        "label": item.normalized_label,
        "raw_label": item.raw_label,
        "current": to_jsonable(item.current_period_value),
        "previous": to_jsonable(item.previous_period_value),
        "unit": item.unit,
        "source_page": item.source_page,
        "evidence_image_url": page_urls.get(item.source_page),
        "mapping_status": STATUS_MAP.get(item.mapping_status.value, item.mapping_status.value.upper()),
        "confidence": item.confidence_score,
        "needs_review": _needs_review(item),
        "warnings": list(item.warnings),
    }


def _standard_code(std: AccountingStandard) -> str:
    return {
        AccountingStandard.TT99_2025: "TT99",
        AccountingStandard.TT200_2014: "TT200",
        AccountingStandard.TT133_2016: "TT133",
    }.get(std, "UNKNOWN")


_CODE_PARTS_RE = re.compile(r"^\s*0*(\d+)([a-zA-Z]*)\s*$")


def _item_code_sort_key(item: LineItem) -> Tuple[int, str, str, str]:
    """Khóa sắp xếp tự nhiên theo mã chỉ tiêu VAS (01, 02, 10, ..., 100, 110, 111, ..., 411, 411a, 411b, ..., 440)."""
    code = (item.item_code or "").strip()
    m = _CODE_PARTS_RE.match(code)
    if m:
        return (int(m.group(1)), m.group(2).lower(), code.lower(), item.canonical_key or "")
    return (10**6, "", code.lower(), item.canonical_key or "")


def _statement_block(stmt: Any, stype: str, columns: Tuple[str, str], pages: List[int],
                     images: List[Any], page_urls: Dict[int, str]) -> Optional[Dict[str, Any]]:
    if stmt is None:
        return None
    ordered = sorted(stmt.items.values(), key=_item_code_sort_key)
    ordered_unmapped = sorted(stmt.unmapped_items, key=_item_code_sort_key)
    return {
        "statement_type": stype,
        "name": stmt.statement_name,
        "pages": pages,
        "columns": {"current": columns[0], "previous": columns[1]},
        "evidence_images": [
            {"page": i.page, "url": i.url, "expires_at": i.expires_at} for i in images if i.statement == stype.lower()
        ],
        "items": [_item_to_dict(i, page_urls) for i in ordered],
        "unmapped_items": [_item_to_dict(i, page_urls) for i in ordered_unmapped],
    }


def build_extraction_payload(result: AnalysisResult) -> Dict[str, Any]:
    """Dựng JSON phản hồi (19 chỉ tiêu chuẩn hóa + số liệu chi tiết + ảnh minh chứng) từ AnalysisResult."""
    report = result.report
    ext = result.extraction
    std = report.accounting_standard if report else AccountingStandard.UNKNOWN
    images = list(result.evidence_images)
    urls = {
        st: {i.page: i.url for i in images if i.statement == st}
        for st in ("balance_sheet", "income_statement", "cash_flow")
    }
    all_page_urls = {i.page: i.url for i in images}

    # Bóc tách 19 chỉ tiêu chuẩn hóa
    raw_indicators = extract_standard_indicators(report, all_page_urls)
    indicators_payload = [to_jsonable(ind) for ind in raw_indicators]

    payload: Dict[str, Any] = {
        "success": result.error is None and report is not None,
        "schema_version": API_SCHEMA_VERSION,
        "request_id": result.request_id,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "error": {"code": "ANALYSIS_FAILED", "message": result.error} if result.error else None,
        "accounting_standard": {
            "code": _standard_code(std),
            "name": STANDARD_LABELS.get(std, STANDARD_LABELS[AccountingStandard.UNKNOWN]),
        },
        "company": None,
        "document": {
            "file_name": result.file_name,
            "total_pages": ext.total_pages if ext else None,
            "extraction_status": _EXTRACTION_STATUS.get(ext.status.value, ext.status.value.upper()) if ext else None,
            "needs_review": ext.needs_review if ext else None,
            "extraction_method": result.extraction_method,
            "processing_time_seconds": ext.processing_time_seconds if ext else None,
            "pages": [
                {
                    "page": p.page_number,
                    "method": p.extraction_method,
                    "status": p.status.value,
                    "ocr_confidence": p.ocr_confidence,
                    "needs_review": p.needs_review,
                    "warnings": p.warnings,
                }
                for p in (ext.pages if ext else [])
            ],
        },
        "indicators": indicators_payload,
        "statements": None,
        "validation": None,
        "review": None,
        "evidence_images": [img.to_dict() for img in images],
        "warnings": list(result.warnings),
    }

    if report is not None:
        (bs_cur, bs_prev), (is_cur, is_prev) = get_statement_column_names(report)
        tax = _TAX_RE.search(ext.full_text) if ext and ext.full_text else None
        payload["company"] = {
            "name": report.company_name,
            "tax_code": tax.group(1) if tax else None,
            "fiscal_year": report.fiscal_year,
            "period": _period_code(report.period),
            "period_label": report.period,
            "as_of_date": _iso_date(report.as_of_date),
            "unit": report.unit,
        }
        pages = report.statement_pages
        payload["statements"] = {
            "balance_sheet": _statement_block(
                report.balance_sheet, "BALANCE_SHEET", (bs_cur, bs_prev), pages.get("balance_sheet", []),
                images, urls["balance_sheet"]),
            "income_statement": _statement_block(
                report.income_statement, "INCOME_STATEMENT", (is_cur, is_prev), pages.get("income_statement", []),
                images, urls["income_statement"]),
            "cash_flow_statement": _statement_block(
                report.cash_flow_statement, "CASH_FLOW", (is_cur, is_prev), pages.get("cash_flow", []),
                images, urls["cash_flow"]),
        }
        payload["validation"] = {k: to_jsonable(v) for k, v in result.validation.items()} or None
        flagged = total = 0
        for stmt in (report.balance_sheet, report.income_statement, report.cash_flow_statement):
            if stmt is None:
                continue
            for it in list(stmt.items.values()) + list(stmt.unmapped_items):
                total += 1
                flagged += _needs_review(it)
        payload["review"] = {"total_items": total, "items_needing_review": flagged}
    return payload
