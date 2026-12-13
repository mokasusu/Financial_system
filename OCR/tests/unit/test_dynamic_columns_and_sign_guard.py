"""Unit tests for position-independent BCTC column detection and strict negative number handling."""
from decimal import Decimal
import pytest

from src.application.services.parsing_service import FinancialStatementParser
from src.domain.accounting.metadata_extractor import StatementMetadataExtractor
from src.domain.accounting.normalizer import AccountingNumberNormalizer, NumberStatus
from src.domain.models.ocr import DocumentExtractionResult, PageExtractionResult


@pytest.fixture
def parser() -> FinancialStatementParser:
    return FinancialStatementParser()


class TestDynamicColumnDetection:
    """Verify BCTC parsing when table columns are reordered, shifted, or include extra columns."""

    def test_reversed_balance_sheet_headers_keywords(self, parser: FinancialStatementParser):
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tThuyết minh\tSố đầu năm\tSố cuối năm\n"
            "A. TÀI SẢN NGẮN HẠN\t100\t\t298.767.972.671\t356.691.280.424\n"
            "TỔNG CỘNG TÀI SẢN\t270\t\t434.930.314.417\t488.295.453.917\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.current_period_name == "Số cuối năm"
        assert bs.previous_period_name == "Số đầu năm"
        assert bs.current_assets == Decimal("356691280424")
        assert bs.items["current_assets"].previous_period_value == Decimal("298767972671")
        assert bs.total_assets == Decimal("488295453917")
        assert bs.items["total_assets"].previous_period_value == Decimal("434930314417")

    def test_reversed_balance_sheet_headers_dates(self, parser: FinancialStatementParser):
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tThuyết minh\t01/01/2025\t31/12/2025\n"
            "Tiền và các khoản tương đương tiền\t110\tV.1\t100.000.000\t250.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.current_period_name == "31/12/2025"
        assert bs.previous_period_name == "01/01/2025"
        assert bs.cash_and_equivalents == Decimal("250000000")
        assert bs.items["cash_and_equivalents"].previous_period_value == Decimal("100000000")

    def test_reversed_income_statement_years_and_quarters(self, parser: FinancialStatementParser):
        text_year = (
            "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tNăm 2024\tNăm 2025\n"
            "Doanh thu thuần về bán hàng và cung cấp dịch vụ\t10\t500.000.000\t650.000.000\n"
            "Giá vốn hàng bán\t11\t300.000.000\t400.000.000\n"
        )
        report = parser.parse(text_year)
        is_ = report.income_statement
        assert is_.current_period_name == "Năm 2025"
        assert is_.previous_period_name == "Năm 2024"
        assert is_.net_revenue == Decimal("650000000")
        assert is_.items["net_revenue"].previous_period_value == Decimal("500000000")
        assert is_.cost_of_goods_sold == Decimal("400000000")

        text_quarter = (
            "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tQuý 1/2025\tQuý 1/2026\n"
            "Lợi nhuận sau thuế thu nhập doanh nghiệp\t60\t120.000.000\t180.000.000\n"
        )
        report_q = parser.parse(text_quarter)
        assert report_q.income_statement.current_period_name == "Quý 1/2026"
        assert report_q.income_statement.previous_period_name == "Quý 1/2025"
        assert report_q.income_statement.net_profit_after_tax == Decimal("180000000")
        assert report_q.income_statement.items["net_profit_after_tax"].previous_period_value == Decimal("120000000")

    def test_code_column_first_and_reordered_metadata_columns(self, parser: FinancialStatementParser):
        # Mã số ở cột 0, Chỉ tiêu ở cột 1, Thuyết minh ở cột 2, Số đầu năm trước Số cuối năm
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Mã số\tChỉ tiêu\tThuyết minh\tSố đầu năm\tSố cuối năm\n"
            "100\tTài sản ngắn hạn\tV.1\t200.000.000\t300.000.000\n"
            "140\tHàng tồn kho\tV.5\t50.000.000\t80.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.items["current_assets"].item_code == "100"
        assert bs.current_assets == Decimal("300000000")
        assert bs.items["current_assets"].previous_period_value == Decimal("200000000")
        assert bs.items["inventory"].item_code == "140"
        assert bs.inventory == Decimal("80000000")
        assert bs.items["inventory"].previous_period_value == Decimal("50000000")

    def test_stt_column_and_note_before_code(self, parser: FinancialStatementParser):
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: VND\n"
            "STT\tChỉ tiêu\tThuyết minh\tMã số\tSố cuối năm\tSố đầu năm\n"
            "1\tTiền và các khoản tương đương tiền\tV.1\t110\t450.000.000\t320.000.000\n"
            "2\tHàng tồn kho\tV.5\t140\t150.000.000\t120.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.items["cash_and_equivalents"].item_code == "110"
        assert bs.cash_and_equivalents == Decimal("450000000")
        assert bs.items["cash_and_equivalents"].previous_period_value == Decimal("320000000")
        assert bs.items["inventory"].item_code == "140"
        assert bs.inventory == Decimal("150000000")

    def test_extra_variance_and_percentage_columns_ignored(self, parser: FinancialStatementParser):
        # Số đầu năm | Tăng/Giảm | Số cuối năm | Tỷ lệ (%)
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố đầu năm\tTăng/Giảm\tSố cuối năm\tTỷ lệ (%)\n"
            "Tổng cộng tài sản\t270\t1.000.000.000\t200.000.000\t1.200.000.000\t20\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.total_assets == Decimal("1200000000")
        assert bs.items["total_assets"].previous_period_value == Decimal("1000000000")

    def test_three_year_comparative_table_picks_latest_two_years(self, parser: FinancialStatementParser):
        text = (
            "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\t2023\t2024\t2025\n"
            "Doanh thu thuần về bán hàng và cung cấp dịch vụ\t10\t800.000.000\t950.000.000\t1.100.000.000\n"
        )
        report = parser.parse(text)
        is_ = report.income_statement
        assert is_.current_period_name == "Năm 2025"
        assert is_.previous_period_name == "Năm 2024"
        assert is_.net_revenue == Decimal("1100000000")
        assert is_.items["net_revenue"].previous_period_value == Decimal("950000000")

    def test_structured_table_preserves_blank_current_cell(self, parser: FinancialStatementParser):
        # Structured table (e.g. pdfplumber) where current period is empty and previous has a value
        table = [
            ["Chỉ tiêu", "Mã số", "Thuyết minh", "Số cuối năm", "Số đầu năm"],
            ["Dự phòng giảm giá chứng khoán kinh doanh", "122", "V.4", "", "(920.681.738)"],
            ["Hàng tồn kho", "140", "V.5", "500.000.000", ""],
        ]
        page = PageExtractionResult(
            source_name="structured.pdf",
            page_number=1,
            text="BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\nĐơn vị tính: VND\n",
            tables=[table],
        )
        doc = DocumentExtractionResult(source_name="structured.pdf", total_pages=1, pages=[page])
        report = parser.parse(doc)
        bs = report.balance_sheet

        item_122 = bs.items["provision_trading_securities"]
        assert item_122.current_period_value is None
        assert item_122.previous_period_value == Decimal("-920681738")

        item_140 = bs.items["inventory"]
        assert item_140.current_period_value == Decimal("500000000")
        assert item_140.previous_period_value is None

    def test_two_row_header_in_structured_table(self, parser: FinancialStatementParser):
        table = [
            ["Mã số", "Chỉ tiêu", "Thuyết minh", "", ""],
            ["", "", "", "01/01/2025", "31/12/2025"],
            ["270", "Tổng cộng tài sản", "", "4.000.000.000", "5.200.000.000"],
        ]
        page = PageExtractionResult(
            source_name="two_row_header.pdf",
            page_number=1,
            text="BẢNG CÂN ĐỐI KẾ TOÁN\nĐơn vị tính: VND\n",
            tables=[table],
        )
        doc = DocumentExtractionResult(source_name="two_row_header.pdf", total_pages=1, pages=[page])
        report = parser.parse(doc)
        bs = report.balance_sheet
        assert bs.total_assets == Decimal("5200000000")
        assert bs.items["total_assets"].previous_period_value == Decimal("4000000000")

    def test_html_table_reordered_columns_and_colspan(self, parser: FinancialStatementParser):
        html = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "<table>"
            "<tr><th>Mã số</th><th>Chỉ tiêu</th><th>01/01/2025</th><th>31/12/2025</th></tr>"
            "<tr><td>100</td><td>Tài sản ngắn hạn</td><td>100.000.000</td><td>150.000.000</td></tr>"
            "<tr><td>270</td><td>Tổng cộng tài sản</td><td></td><td>250.000.000</td></tr>"
            "</table>"
        )
        report = parser.parse(html)
        bs = report.balance_sheet
        assert bs.current_assets == Decimal("150000000")
        assert bs.items["current_assets"].previous_period_value == Decimal("100000000")
        assert bs.total_assets == Decimal("250000000")
        assert bs.items["total_assets"].previous_period_value is None

    def test_table_without_code_column_does_not_steal_small_numbers(self, parser: FinancialStatementParser):
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: tỷ VND\n"
            "Chỉ tiêu\tSố cuối năm\tSố đầu năm\n"
            "Tài sản ngắn hạn\t100\t80\n"
            "Tổng cộng tài sản\t270\t220\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.current_assets == Decimal("100")
        assert bs.items["current_assets"].previous_period_value == Decimal("80")
        assert bs.total_assets == Decimal("270")
        assert bs.items["total_assets"].previous_period_value == Decimal("220")

    def test_multipage_inherits_reversed_column_schema(self, parser: FinancialStatementParser):
        text = (
            "===== PAGE 1 =====\n"
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\t01/01/2025\t31/12/2025\n"
            "Tài sản ngắn hạn\t100\t100.000.000\t200.000.000\n"
            "===== PAGE 2 =====\n"
            "BẢNG CÂN ĐỐI KẾ TOÁN (tiếp theo)\n"
            "Tổng cộng tài sản\t270\t500.000.000\t650.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.current_assets == Decimal("200000000")
        assert bs.total_assets == Decimal("650000000")
        assert bs.items["total_assets"].previous_period_value == Decimal("500000000")

    def test_detect_column_schema_label_after_numbers(self, parser: FinancialStatementParser):
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN\n"
            "Đơn vị tính: VND\n"
            "Mã số\tSố đầu năm\tSố cuối năm\tChỉ tiêu\n"
            "140\t50.000.000\t75.000.000\tHàng tồn kho\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.inventory == Decimal("75000000")
        assert bs.items["inventory"].previous_period_value == Decimal("50000000")
        assert bs.items["inventory"].item_code == "140"


class TestStrictNegativeParenthesesAndSignGuard:
    """Verify strict negative parenthesis parsing and non-negative accounting sign guard."""

    def test_normalizer_only_negates_balanced_parentheses_or_minus(self):
        # Balanced round parentheses -> negative
        r_bal = AccountingNumberNormalizer.parse("(5212313312)")
        assert r_bal.is_valid is True
        assert r_bal.is_negative is True
        assert r_bal.value == Decimal("-5212313312")

        # Leading minus -> negative
        r_minus = AccountingNumberNormalizer.parse("-5.212.313.312")
        assert r_minus.is_valid is True
        assert r_minus.is_negative is True
        assert r_minus.value == Decimal("-5212313312")

        # Unmatched single parens or square brackets -> positive with warning
        for noisy in ("(5212313312", "5212313312)", "[5212313312]", "[5212313312", "5212313312]"):
            res = AccountingNumberNormalizer.parse(noisy)
            assert res.is_valid is True, f"Failed for {noisy}"
            assert res.is_negative is False, f"Should be positive for {noisy}"
            assert res.value == Decimal("5212313312"), f"Wrong value for {noisy}"
            assert len(res.warnings) >= 1

        # Dash in parentheses (-) -> zero (not negative)
        r_dash = AccountingNumberNormalizer.parse("(-)")
        assert r_dash.is_valid is True
        assert r_dash.status == NumberStatus.DASH_NOT_APPLICABLE
        assert r_dash.value == Decimal("0")
        assert r_dash.is_negative is False

    def test_non_negative_accounts_normalized_to_positive_with_warning(self, parser: FinancialStatementParser):
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            "Hàng tồn kho\t140\t(5.212.313.312)\t4.000.000.000\n"
            "Tổng cộng tài sản\t270\t(50.000.000.000)\t(45.000.000.000)\n"
            "Dự phòng giảm giá chứng khoán kinh doanh\t122\t(849.021.293)\t(920.681.738)\n"
            "Vốn chủ sở hữu\t400\t(200.000.000)\t100.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet

        # Strictly non-negative items -> normalized to positive + warning
        assert bs.inventory == Decimal("5212313312")
        assert any("không thể âm" in w for w in bs.items["inventory"].warnings)
        assert bs.total_assets == Decimal("50000000000")
        assert bs.items["total_assets"].previous_period_value == Decimal("45000000000")
        assert len(bs.items["total_assets"].warnings) == 2

        # Legitimately negative-capable items -> preserve negative sign
        assert bs.items["provision_trading_securities"].current_period_value == Decimal("-849021293")
        assert bs.items["provision_trading_securities"].previous_period_value == Decimal("-920681738")
        assert bs.equity == Decimal("-200000000")

    def test_income_statement_and_cash_flow_sign_guard(self, parser: FinancialStatementParser):
        text = (
            "===== PAGE 1 =====\n"
            "BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tNăm nay\tNăm trước\n"
            "Doanh thu thuần về bán hàng và cung cấp dịch vụ\t10\t(10.000.000.000)\t9.000.000.000\n"
            "Giá vốn hàng bán\t11\t(6.000.000.000)\t(5.500.000.000)\n"
            "Lợi nhuận sau thuế thu nhập doanh nghiệp\t60\t(1.500.000.000)\t2.000.000.000\n"
            "===== PAGE 2 =====\n"
            "BÁO CÁO LƯU CHUYỂN TIỀN TỆ\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tNăm nay\tNăm trước\n"
            "Lưu chuyển tiền thuần từ hoạt động đầu tư\t30\t(5.212.313.312)\t(1.000.000.000)\n"
            "Tiền và tương đương tiền cuối kỳ\t70\t(3.000.000.000)\t2.500.000.000\n"
        )
        report = parser.parse(text)
        is_ = report.income_statement
        cf = report.cash_flow_statement

        # Net revenue and COGS -> normalized to positive
        assert is_.net_revenue == Decimal("10000000000")
        assert is_.cost_of_goods_sold == Decimal("6000000000")
        assert is_.items["cost_of_goods_sold"].previous_period_value == Decimal("5500000000")
        # Net loss -> stays negative!
        assert is_.net_profit_after_tax == Decimal("-1500000000")

        # Cash flow investing outflow -> stays negative!
        assert cf is not None
        assert cf.items["net_cash_from_investing"].current_period_value == Decimal("-5212313312")
        # Ending cash -> normalized to positive!
        assert cf.items["ending_cash"].current_period_value == Decimal("3000000000")
