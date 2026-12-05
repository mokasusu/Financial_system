"""Unit tests cho module 19 chỉ tiêu tài chính cốt lõi (Standard Indicator Keys).

Kiểm tra:
- Đúng 19 khóa chuẩn hóa theo tài liệu yêu cầu.
- Đầy đủ 13 trường metadata bắt buộc cho từng chỉ tiêu.
- Cấm tự điền số 0 khi thiếu dữ liệu (phải là None/null).
- Quy tắc RECEIVABLES và PAYABLES (không tự ý gộp ngắn/dài hạn).
- Nhận diện và ánh xạ theo TT99, TT200 và TT133.
- Tích hợp mảng 'indicators' trong payload JSON của serialization.
"""
from decimal import Decimal
from typing import Dict

from src.application.services.pipeline_service import AnalysisResult
from src.application.services.serialization import build_extraction_payload, to_jsonable
from src.domain.accounting.indicators import (
    STANDARD_INDICATOR_SPECS,
    StandardIndicatorKey,
    extract_standard_indicators,
)
from src.domain.accounting.standards import (
    detect_accounting_standard,
    get_canonical_for_standard,
)
from src.domain.models.bctc import BalanceSheet, CashFlowStatement, FinancialReport, IncomeStatement
from src.domain.models.line_item import AccountingStandard, LineItem, MappingMethod, MappingStatus

EXPECTED_19_KEYS = [
    "CASH_AND_EQUIVALENTS",
    "CURRENT_ASSETS",
    "INVENTORY",
    "RECEIVABLES",
    "NON_CURRENT_ASSETS",
    "TOTAL_ASSETS",
    "CURRENT_LIABILITIES",
    "PAYABLES",
    "TOTAL_LIABILITIES",
    "EQUITY",
    "NET_REVENUE",
    "COST_OF_GOODS_SOLD",
    "GROSS_PROFIT",
    "OPERATING_PROFIT",
    "NET_PROFIT",
    "NET_CASH_FROM_OPERATING_ACTIVITIES",
    "NET_CASH_FROM_INVESTING_ACTIVITIES",
    "NET_CASH_FROM_FINANCING_ACTIVITIES",
    "NET_CASH_FLOW",
]

REQUIRED_13_FIELDS = [
    "code",
    "key",
    "label",
    "raw_label",
    "current",
    "previous",
    "unit",
    "source_page",
    "mapping_method",
    "mapping_status",
    "confidence",
    "ocr_confidence",
    "warnings",
]


def test_standard_indicator_keys_count_and_order():
    """Đảm bảo đúng 19 keys theo thứ tự và tên chuẩn."""
    assert len(STANDARD_INDICATOR_SPECS) == 19
    actual_keys = [spec["key"].value for spec in STANDARD_INDICATOR_SPECS]
    assert actual_keys == EXPECTED_19_KEYS


def test_extract_indicators_from_none_report():
    """Khi report là None, luôn trả về đúng 19 chỉ tiêu với giá trị None và NOT_FOUND."""
    indicators = extract_standard_indicators(None)
    assert len(indicators) == 19
    for ind in indicators:
        assert ind["current"] is None
        assert ind["previous"] is None
        assert ind["mapping_status"] == "NOT_FOUND"
        assert ind["mapping_method"] == "UNMAPPED"
        for field in REQUIRED_13_FIELDS:
            assert field in ind


def test_no_zero_guessing():
    """Tuyệt đối không điền 0 khi không có dữ liệu (phải giữ None)."""
    bs = BalanceSheet()
    # Chỉ tiêu có trong items nhưng giá trị là None
    bs.items["current_assets"] = LineItem(
        raw_label="Tài sản ngắn hạn",
        normalized_label="tai san ngan han",
        canonical_key="current_assets",
        item_code="100",
        current_period_value=None,
        previous_period_value=None,
        mapping_status=MappingStatus.MAPPED,
        confidence_score=0.95,
    )
    report = FinancialReport(balance_sheet=bs)
    indicators = extract_standard_indicators(report)
    curr_assets = next(i for i in indicators if i["key"] == "CURRENT_ASSETS")
    assert curr_assets["current"] is None
    assert curr_assets["previous"] is None
    assert curr_assets["current"] != 0


def test_receivables_and_payables_no_auto_group():
    """Không tự ý gộp ngắn hạn và dài hạn cho RECEIVABLES & PAYABLES khi không có dòng tổng."""
    bs = BalanceSheet()
    bs.items["short_term_receivables"] = LineItem(
        raw_label="Các khoản phải thu ngắn hạn",
        normalized_label="cac khoan phai thu ngan han",
        canonical_key="short_term_receivables",
        item_code="130",
        current_period_value=Decimal("500000000"),
        mapping_status=MappingStatus.MAPPED,
        confidence_score=0.95,
    )
    bs.items["trade_payables"] = LineItem(
        raw_label="Phải trả người bán ngắn hạn",
        normalized_label="phai tra nguoi ban ngan han",
        canonical_key="trade_payables",
        item_code="311",
        current_period_value=Decimal("300000000"),
        mapping_status=MappingStatus.MAPPED,
        confidence_score=0.95,
    )
    report = FinancialReport(balance_sheet=bs)
    indicators = extract_standard_indicators(report)

    rec = next(i for i in indicators if i["key"] == "RECEIVABLES")
    assert rec["current"] is None
    assert rec["previous"] is None
    assert rec["mapping_status"] == "NEEDS_REVIEW"
    assert any("Không tự ý gộp" in w for w in rec["warnings"])

    pay = next(i for i in indicators if i["key"] == "PAYABLES")
    assert pay["current"] is None
    assert pay["previous"] is None
    assert pay["mapping_status"] == "NEEDS_REVIEW"
    assert any("Không tự ý gộp" in w for w in pay["warnings"])


def test_receivables_exact_combined_match():
    """Khớp chính xác khi BCTC có dòng tổng hợp 'Các khoản phải thu'."""
    bs = BalanceSheet()
    bs.unmapped_items.append(
        LineItem(
            raw_label="Các khoản phải thu",
            normalized_label="cac khoan phai thu",
            item_code="120",
            current_period_value=Decimal("850000000"),
            previous_period_value=Decimal("700000000"),
            mapping_status=MappingStatus.MAPPED,
            confidence_score=0.98,
        )
    )
    report = FinancialReport(balance_sheet=bs)
    indicators = extract_standard_indicators(report)

    rec = next(i for i in indicators if i["key"] == "RECEIVABLES")
    assert rec["current"] == Decimal("850000000")
    assert rec["previous"] == Decimal("700000000")
    assert rec["mapping_status"] == "MATCHED"


def test_tt133_detection_and_code_mapping():
    """Kiểm tra nhận diện TT133 và bảng mã riêng (Hàng tồn kho MS 130)."""
    text = "BÁO CÁO TÀI CHÍNH NĂM 2024 THEO THÔNG TƯ 133/2016/TT-BTC MẪU B01a-DNN"
    std, evidence = detect_accounting_standard(text)
    assert std == AccountingStandard.TT133_2016
    assert evidence["score_tt133"] > 0

    bs_dict, is_dict = get_canonical_for_standard(AccountingStandard.TT133_2016)
    # TT133: inventory có code là 130
    assert bs_dict["inventory"]["code"] == "130"
    # TT200: inventory có code là 140
    bs_200, _ = get_canonical_for_standard(AccountingStandard.TT200_2014)
    assert bs_200["inventory"]["code"] == "140"


def test_full_serialization_payload_contains_indicators():
    """Kiểm tra build_extraction_payload chứa mảng 'indicators' 19 phần tử và giữ lại 'statements'."""
    bs = BalanceSheet()
    bs.items["total_assets"] = LineItem(
        raw_label="TỔNG CỘNG TÀI SẢN",
        normalized_label="tong cong tai san",
        canonical_key="total_assets",
        item_code="270",
        current_period_value=Decimal("1000000000"),
        previous_period_value=Decimal("800000000"),
        mapping_status=MappingStatus.MAPPED,
        confidence_score=0.99,
    )
    report = FinancialReport(
        company_name="CONG TY TEST",
        fiscal_year=2025,
        accounting_standard=AccountingStandard.TT200_2014,
        balance_sheet=bs,
    )
    result = AnalysisResult(
        request_id="req-test-1",
        file_name="test.pdf",
        report=report,
    )

    payload = build_extraction_payload(result)
    assert payload["success"] is True
    assert "indicators" in payload
    assert len(payload["indicators"]) == 19

    # Kiểm tra chỉ tiêu TOTAL_ASSETS trong payload đã được to_jsonable
    ta = next(i for i in payload["indicators"] if i["key"] == "TOTAL_ASSETS")
    assert ta["current"] == 1000000000
    assert ta["previous"] == 800000000
    assert ta["mapping_status"] == "MATCHED"

    # Kiểm tra Quy tắc 7: statements vẫn được giữ nguyên
    assert "statements" in payload
    assert payload["statements"]["balance_sheet"] is not None

