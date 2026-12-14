"""Unit & Adversarial Mis-Mapping Tests cho Lớp 3 (Full VAS Registry + Code-Label Guard)."""
from decimal import Decimal
import pytest

from src.application.services.parsing_service import FinancialStatementParser
from src.domain.accounting.indicators import extract_standard_indicators
from src.domain.accounting.lexicon import FinancialLexiconCorrector
from src.domain.accounting.vas_registry import (
    AgreementStatus,
    verify_code_label_agreement,
)
from src.domain.models.line_item import AccountingStandard, MappingStatus


@pytest.fixture
def parser() -> FinancialStatementParser:
    return FinancialStatementParser()


class TestVASRegistryAndAdversarialMisMapping:
    """Bộ kiểm thử đối kháng chặn tuyệt đối lỗi gắn sai mã chỉ tiêu tài chính."""

    @pytest.mark.parametrize(
        "detail_label,wrong_summary_code,forbidden_key",
        [
            ("1. Tiền", "110", "cash_and_equivalents"),
            ("2. Các khoản tương đương tiền", "110", "cash_and_equivalents"),
            ("2. Trả trước cho người bán ngắn hạn", "130", "short_term_receivables"),
            ("6. Phải thu ngắn hạn khác", "130", "short_term_receivables"),
            ("2. Dự phòng giảm giá hàng tồn kho", "140", "inventory"),
            ("1. Chi phí trả trước ngắn hạn", "150", "other_current_assets"),
            ("1. Tài sản cố định hữu hình", "220", "fixed_assets"),
            ("3. Thuế và các khoản phải nộp Nhà nước", "310", "current_liabilities"),
            ("4. Phải trả người lao động", "310", "current_liabilities"),
            ("2. Thặng dư vốn cổ phần", "400", "equity"),
            ("12. Lợi ích cổ đông không kiểm soát", "400", "equity"),
        ],
    )
    def test_detail_line_with_corrupted_summary_code_never_hijacks_summary(
        self,
        parser: FinancialStatementParser,
        detail_label: str,
        wrong_summary_code: str,
        forbidden_key: str,
    ):
        """Dòng chi tiết bị OCR đọc sai mã thành mã tổng -> TUYỆT ĐỐI không cướp mã chỉ tiêu tổng."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            f"{detail_label}\t{wrong_summary_code}\t123.456.000\t100.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert forbidden_key not in bs.items
        assert len(bs.unmapped_items) >= 1
        assert any("xung đột" in w.lower() for item in bs.unmapped_items for w in item.warnings)

    @pytest.mark.parametrize(
        "label,wrong_code,expected_recovered_key,forbidden_key",
        [
            ("1. Phải thu ngắn hạn của khách hàng", "130", "trade_receivables", "short_term_receivables"),
            ("1. Phải trả người bán ngắn hạn", "310", "trade_payables", "current_liabilities"),
            ("1. Vốn góp của chủ sở hữu", "400", "owners_capital", "equity"),
            ("2. Dự phòng giảm giá chứng khoán kinh doanh", "120", "provision_trading_securities", "short_term_investments"),
        ],
    )
    def test_misread_code_recovers_to_true_canonical_key_with_needs_review(
        self,
        parser: FinancialStatementParser,
        label: str,
        wrong_code: str,
        expected_recovered_key: str,
        forbidden_key: str,
    ):
        """Mã sai nhưng nhãn khớp chắc chắn 1 chỉ tiêu canonical khác -> hủy mã sai, khôi phục theo nhãn + NEEDS_REVIEW."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            f"{label}\t{wrong_code}\t500.000.000\t450.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet

        assert forbidden_key not in bs.items
        assert expected_recovered_key in bs.items
        recovered = bs.items[expected_recovered_key]
        assert recovered.item_code is None  # Mã OCR sai đã bị hủy
        assert recovered.mapping_status == MappingStatus.NEEDS_REVIEW
        assert any("xung đột" in w.lower() for w in recovered.warnings)

    def test_unrelated_or_garbled_label_with_valid_code_rejected_and_surfaces_indicator_review(
        self,
        parser: FinancialStatementParser,
    ):
        """Nhãn không liên quan kèm mã 110 -> từ chối gắn vào cash_and_equivalents; indicator báo null + NEEDS_REVIEW."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            "Chi phí sửa chữa kho bãi khác\t110\t99.000.000\t88.000.000\n"
        )
        report = parser.parse(text)
        assert "cash_and_equivalents" not in report.balance_sheet.items

        indicators = extract_standard_indicators(report)
        cash_ind = next(i for i in indicators if i["key"] == "CASH_AND_EQUIVALENTS")
        assert cash_ind["current"] is None
        assert cash_ind["previous"] is None
        assert cash_ind["mapping_status"] == "NEEDS_REVIEW"
        assert any("từ chối" in w.lower() or "mâu thuẫn" in w.lower() for w in cash_ind["warnings"])

    def test_lexicon_does_not_launder_wrong_code_into_summary_label(self):
        """LexiconCorrector không được phép sửa nhãn dòng con thành nhãn dòng tổng khi nhận mã sai."""
        corrected, _ = FinancialLexiconCorrector.correct_label(
            raw_label="Phải thu ngắn hạn của khách hàng",
            item_code="130",
            context="balance_sheet",
        )
        assert corrected != "Các khoản phải thu ngắn hạn"

        agnostic, _ = FinancialLexiconCorrector.correct_label_agnostic(
            raw_label="Phải thu ngắn hạn của khách hàng",
            context="balance_sheet",
            standard=AccountingStandard.TT200_2014,
        )
        assert agnostic == "Phải thu ngắn hạn của khách hàng"

    def test_detail_lines_without_code_do_not_map_to_summary_indicators(self, parser: FinancialStatementParser):
        """Khi không có cột mã số, các dòng chi tiết như 'Tiền' (111) hay 'Trả trước cho người bán ngắn hạn' (132) không cướp dòng tổng."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tSố cuối năm\tSố đầu năm\n"
            "1. Tiền\t50.000.000\t40.000.000\n"
            "2. Trả trước cho người bán ngắn hạn\t30.000.000\t20.000.000\n"
            "1. Chi phí trả trước ngắn hạn\t15.000.000\t10.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert "cash_and_equivalents" not in bs.items
        assert "short_term_receivables" not in bs.items
        assert "other_current_assets" not in bs.items

    def test_tt99_and_tt133_code_verification(self):
        """Kiểm tra đối chiếu mã–nhãn theo chuẩn TT99 (270 != Tổng TS, 280 == Tổng TS) và TT133 (130 == HTK)."""
        v_tt99_270 = verify_code_label_agreement(
            raw_label="Tài sản dài hạn khác",
            item_code="270",
            statement="balance_sheet",
            standard=AccountingStandard.TT99_2025,
        )
        assert v_tt99_270.status == AgreementStatus.AGREED
        assert v_tt99_270.matched_spec is not None
        assert v_tt99_270.matched_spec.canonical_key is None

        v_tt99_280 = verify_code_label_agreement(
            raw_label="Tổng cộng tài sản",
            item_code="280",
            statement="balance_sheet",
            standard=AccountingStandard.TT99_2025,
        )
        assert v_tt99_280.status == AgreementStatus.AGREED
        assert v_tt99_280.matched_spec is not None
        assert v_tt99_280.matched_spec.canonical_key == "total_assets"

        v_tt133_130 = verify_code_label_agreement(
            raw_label="Hàng tồn kho",
            item_code="130",
            statement="balance_sheet",
            standard=AccountingStandard.TT133_2016,
        )
        assert v_tt133_130.status == AgreementStatus.AGREED
        assert v_tt133_130.matched_spec is not None
        assert v_tt133_130.matched_spec.canonical_key == "inventory"
