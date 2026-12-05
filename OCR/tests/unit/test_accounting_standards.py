"""Kiểm thử nhận diện TT99/2025 và TT200/2014 và ánh xạ mã số theo từng chuẩn."""
from pathlib import Path

import pytest

from src.application.services.parsing_service import FinancialStatementParser
from src.domain.accounting.standards import (
    detect_accounting_standard,
    get_canonical_for_standard,
    infer_standard_from_codes,
)
from src.domain.models.line_item import AccountingStandard

SAMPLES = Path("data/samples")


def _parse(name: str):
    return FinancialStatementParser().parse((SAMPLES / name).read_text(encoding="utf-8"), source_name=name)


class TestDetection:
    def test_tt99_title_and_terms(self):
        std, ev = detect_accounting_standard("BÁO CÁO TÌNH HÌNH TÀI CHÍNH\nChi phí chờ phân bổ ngắn hạn")
        assert std == AccountingStandard.TT99_2025
        assert ev["score_tt99"] > ev["score_tt200"]

    def test_tt99_circular_reference(self):
        std, _ = detect_accounting_standard("Ban hành kèm theo Thông tư số 99/2025/TT-BTC")
        assert std == AccountingStandard.TT99_2025

    def test_tt200_title_and_terms(self):
        std, _ = detect_accounting_standard("BẢNG CÂN ĐỐI KẾ TOÁN\nChi phí trả trước ngắn hạn\nChi phí lãi vay")
        assert std == AccountingStandard.TT200_2014

    def test_no_signal_is_unknown(self):
        std, _ = detect_accounting_standard("hello world")
        assert std == AccountingStandard.UNKNOWN

    def test_infer_from_total_assets_code(self):
        assert infer_standard_from_codes(["270"], []) == AccountingStandard.TT200_2014
        assert infer_standard_from_codes(["280"], []) == AccountingStandard.TT99_2025
        assert infer_standard_from_codes(["270", "280"], []) == AccountingStandard.UNKNOWN


class TestCodeMapping:
    def test_tt99_codes_override_without_mutating_tt200(self):
        bs99, is99 = get_canonical_for_standard(AccountingStandard.TT99_2025)
        bs200, is200 = get_canonical_for_standard(AccountingStandard.TT200_2014)
        assert bs99["total_assets"]["code"] == "280" and bs200["total_assets"]["code"] == "270"
        assert is99["financial_income"]["code"] == "22" and is200["financial_income"]["code"] == "21"
        assert is99["interest_expenses"]["code"] == "24" and is200["interest_expenses"]["code"] == "23"

    def test_tt99_sample_maps_shifted_codes(self):
        r = _parse("tt99_synthetic_sample.txt")
        assert r.accounting_standard == AccountingStandard.TT99_2025
        bs, is_ = r.balance_sheet.items, r.income_statement.items
        assert (bs["total_assets"].item_code, int(bs["total_assets"].current_period_value)) == ("280", 1_000_000)
        assert bs["other_current_assets"].item_code == "160"
        assert bs["long_term_investments"].item_code == "260"
        assert (is_["financial_income"].item_code, int(is_["financial_income"].current_period_value)) == ("22", 30_000)
        assert is_["financial_expenses"].item_code == "23"
        assert is_["interest_expenses"].item_code == "24"
        assert int(is_["net_profit_after_tax"].current_period_value) == 118_400

    def test_tt99_sample_balances(self):
        r = _parse("tt99_synthetic_sample.txt")
        assert r.validation_results is None or r.validation_results.failed_checks == 0

    def test_tt200_samples_stay_tt200(self):
        for name in ("vduydong_A32_2017_sample.txt", "conghuy_A32_2020_sample.txt"):
            assert _parse(name).accounting_standard == AccountingStandard.TT200_2014

    def test_statement_pages_come_from_pages_with_extracted_items(self):
        r = _parse("tt99_synthetic_sample.txt")
        assert r.statement_pages == {"balance_sheet": [2], "income_statement": [3]}
        for name in ("vduydong_A32_2017_sample.txt", "conghuy_A32_2020_sample.txt"):
            pages = _parse(name).statement_pages
            for stmt in ("balance_sheet", "income_statement"):
                assert 0 < len(pages[stmt]) <= 6

    def test_parser_state_is_reset_after_parse(self):
        from src.application.services import parsing_service as ps
        _parse("tt99_synthetic_sample.txt")
        assert ps._CURRENT_STANDARD.get() == AccountingStandard.UNKNOWN

    def test_tt99_validation_description_uses_code_280(self):
        r = _parse("tt99_synthetic_sample.txt")
        from src.application.services.financial_service import FinancialAnalysisService
        res = FinancialAnalysisService().validate_statements(r)
        descs = " ".join(c.description for c in res.checks)
        assert "(280)" in descs and "Tổng Tài sản (270)" not in descs


class TestRawLabelPreserved:
    def test_tt99_raw_label_is_verbatim_even_for_shifted_codes(self):
        r = _parse("tt99_synthetic_sample.txt")
        assert r.balance_sheet.items["long_term_investments"].raw_label == "V. Đầu tư tài chính dài hạn"
        interest = r.income_statement.items["interest_expenses"]
        assert interest.raw_label == "Trong đó: Chi phí đi vay"
        assert interest.normalized_label == "Chi phí đi vay"
        assert all(i.mapping_status.value == "mapped" for i in r.income_statement.items.values())
