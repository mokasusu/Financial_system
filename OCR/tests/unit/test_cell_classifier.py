"""Unit tests for Layer 2: CellValueClassifier & TableValueProfile (Note vs Code vs Amount)."""
from decimal import Decimal
import pytest

from src.application.services.parsing_service import FinancialStatementParser
from src.domain.accounting.cell_classifier import CellValueClassifier, TableValueProfile
from src.domain.models.line_item import AccountingStandard, MappingStatus
from src.infrastructure.ocr.paddle_engine import PaddleOCREngine


@pytest.fixture
def parser() -> FinancialStatementParser:
    return FinancialStatementParser()


class TestNoteVsCodeVsAmountClassification:
    """Kiểm thử phân biệt Thuyết minh dạng số với Mã số chỉ tiêu và Số tiền."""

    def test_numeric_notes_not_misclassified_as_amount_in_vnd_balance_sheet(self, parser: FinancialStatementParser):
        """Thuyết minh dạng số (5, 12, 4.1, 5.2a, 21(a), 5, 6) không bao giờ bị nhận thành số tiền."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tThuyết minh\tSố cuối năm\tSố đầu năm\n"
            "Tiền và các khoản tương đương tiền\t110\t5\t250.000.000\t180.000.000\n"
            "Đầu tư tài chính ngắn hạn\t120\t4.1\t120.000.000\t90.000.000\n"
            "Các khoản phải thu ngắn hạn\t130\t5.2a\t310.000.000\t290.000.000\n"
            "Hàng tồn kho\t140\t12\t500.000.000\t420.000.000\n"
            "Tài sản cố định\t220\t21(a)\t950.000.000\t880.000.000\n"
            "Phải trả người bán ngắn hạn\t311\t5, 6\t210.000.000\t195.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet

        assert bs.cash_and_equivalents == Decimal("250000000")
        assert bs.items["cash_and_equivalents"].previous_period_value == Decimal("180000000")
        assert bs.items["short_term_investments"].current_period_value == Decimal("120000000")
        assert bs.items["short_term_investments"].previous_period_value == Decimal("90000000")
        assert bs.items["short_term_receivables"].current_period_value == Decimal("310000000")
        assert bs.inventory == Decimal("500000000")
        assert bs.items["inventory"].previous_period_value == Decimal("420000000")
        assert bs.items["fixed_assets"].current_period_value == Decimal("950000000")
        assert bs.items["trade_payables"].current_period_value == Decimal("210000000")

    def test_missing_code_does_not_steal_numeric_note_on_balance_sheet(self, parser: FinancialStatementParser):
        """Khi OCR bỏ sót mã số (140) nhưng còn thuyết minh '12' trên B01 -> KHÔNG nhận '12' làm mã số hay tiền."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tThuyết minh\tSố cuối năm\tSố đầu năm\n"
            "Hàng tồn kho\t12\t500.000.000\t420.000.000\n"
            "Tiền và các khoản tương đương tiền\t4.1\t250.000.000\t180.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet

        inv = bs.items["inventory"]
        assert inv.item_code != "12"
        assert inv.current_period_value == Decimal("500000000")
        assert inv.previous_period_value == Decimal("420000000")

        cash = bs.items["cash_and_equivalents"]
        assert cash.item_code != "4.1"
        assert cash.current_period_value == Decimal("250000000")
        assert cash.previous_period_value == Decimal("180000000")

    def test_income_statement_note_matching_valid_code_caught_by_label_crosscheck(self, parser: FinancialStatementParser):
        """Trên B02: OCR bỏ sót mã 26 (Chi phí QLDN) nhưng còn thuyết minh '20' (trùng mã Lợi nhuận gộp).

        Kiểm tra chéo nhãn phát hiện xung đột, không lấy '20' làm mã số và ánh xạ đúng sang admin_expenses!
        """
        text = (
            "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tThuyết minh\tNăm nay\tNăm trước\n"
            "Doanh thu thuần về bán hàng và cung cấp dịch vụ\t10\t25\t1.500.000.000\t1.200.000.000\n"
            "Chi phí quản lý doanh nghiệp\t20\t85.000.000\t72.000.000\n"
        )
        report = parser.parse(text)
        is_ = report.income_statement

        # Doanh thu thuần không bị lấy thuyết minh 25 thành tiền
        assert is_.net_revenue == Decimal("1500000000")
        assert is_.items["net_revenue"].previous_period_value == Decimal("1200000000")

        # Chi phí QLDN không bị nhận nhầm thành Lợi nhuận gộp (mã 20)
        assert "gross_profit" not in is_.items
        admin = is_.items["administrative_expenses"]
        assert admin.current_period_value == Decimal("85000000")
        assert admin.previous_period_value == Decimal("72000000")

    def test_small_unit_ty_vnd_without_note_col_preserves_small_amounts(self, parser: FinancialStatementParser):
        """Bảng đơn vị 'tỷ VND' không có cột thuyết minh vẫn giữ nguyên các số nhỏ như 5, 4, 12.5 là số tiền."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: tỷ VND\n"
            "Chỉ tiêu\tSố cuối năm\tSố đầu năm\n"
            "Tiền và các khoản tương đương tiền\t5\t4\n"
            "Hàng tồn kho\t12.5\t10.2\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet

        assert bs.cash_and_equivalents == Decimal("5")
        assert bs.items["cash_and_equivalents"].previous_period_value == Decimal("4")
        assert bs.inventory == Decimal("12.5")
        assert bs.items["inventory"].previous_period_value == Decimal("10.2")

    def test_small_unit_ambiguous_fallback_flags_needs_review_with_warning(self, parser: FinancialStatementParser):
        """Bảng đơn vị 'tỷ VND' có cột Thuyết minh ở chế độ text (thiếu tọa độ X) gặp dòng mơ hồ -> NEEDS_REVIEW + warning."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: tỷ VND\n"
            "Chỉ tiêu\tMã số\tThuyết minh\tSố cuối năm\tSố đầu năm\n"
            "Tiền và các khoản tương đương tiền\t110\t5\t1200\n"
        )
        report = parser.parse(text)
        cash = report.balance_sheet.items["cash_and_equivalents"]
        assert cash.current_period_value == Decimal("1200")
        assert cash.mapping_status == MappingStatus.NEEDS_REVIEW
        assert cash.confidence_score < 0.85
        assert len(cash.warnings) >= 1

    def test_valid_item_code_boundaries_and_explicit_notes(self):
        """Kiểm tra trực tiếp các hàm phân loại cốt lõi trên CellValueClassifier."""
        assert CellValueClassifier.is_explicit_note_reference("V.1") is True
        assert CellValueClassifier.is_explicit_note_reference("VI.3(a)") is True
        assert CellValueClassifier.is_explicit_note_reference("TM 5") is True
        assert CellValueClassifier.is_explicit_note_reference("5.2a") is True
        assert CellValueClassifier.is_explicit_note_reference("21(a)") is True
        assert CellValueClassifier.is_explicit_note_reference("5, 6") is True
        assert CellValueClassifier.is_explicit_note_reference("4.1.2") is True
        # Mã 421a là mã B01 hợp lệ, không phải thuyết minh
        assert CellValueClassifier.is_explicit_note_reference("421a") is False

        assert CellValueClassifier.is_valid_item_code("110", "balance_sheet", AccountingStandard.TT200_2014) is True
        assert CellValueClassifier.is_valid_item_code("421a", "balance_sheet", AccountingStandard.TT200_2014) is True
        assert CellValueClassifier.is_valid_item_code("12", "balance_sheet", AccountingStandard.TT200_2014) is False
        assert CellValueClassifier.is_valid_item_code("5", "balance_sheet", AccountingStandard.TT200_2014) is False
        assert CellValueClassifier.is_valid_item_code("10", "income_statement", AccountingStandard.TT200_2014) is True
        assert CellValueClassifier.is_valid_item_code("12", "income_statement", AccountingStandard.TT200_2014) is False

    def test_paddle_engine_ocr_with_layout_and_tokens_filters_excluded_regions(self):
        """PaddleOCREngine.ocr_with_layout_and_tokens chỉ xuất PositionedToken cho vùng included=True."""
        import numpy as np
        from src.domain.models.ocr import LayoutRegion

        engine = PaddleOCREngine(use_gpu=False, enable_layout=True)
        # Mock kết quả OCR 2 hộp: 1 hộp thuộc bảng (y=100), 1 hộp thuộc con dấu/footer bị lọc (y=900)
        mock_items = [
            ((100.0, 50.0, 120.0, 200.0), "Hàng tồn kho", 0.98),
            ((900.0, 50.0, 920.0, 100.0), "Trang 1", 0.99),
        ]
        engine.ocr_image_detailed = lambda img: ("Hàng tồn kho\nTrang 1", 0.985, mock_items, [])
        engine.analyze_layout = lambda img: [
            LayoutRegion(region_type="table", bbox=(0, 80, 500, 300), confidence=0.95, included=True),
            LayoutRegion(region_type="footer", bbox=(0, 880, 500, 950), confidence=0.95, text="Trang 1", included=False),
        ]

        img = np.zeros((1000, 600, 3), dtype=np.uint8)
        _, _, _, tokens, (w, h) = engine.ocr_with_layout_and_tokens(img)
        assert (w, h) == (600, 1000)
        assert len(tokens) == 1
        assert tokens[0].text == "Hàng tồn kho"
        assert tokens[0].x0 == 50.0
