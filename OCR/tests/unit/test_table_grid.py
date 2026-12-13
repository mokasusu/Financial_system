"""Unit tests for Layer 1: SpatialTableGridBuilder (X-coordinate table grid & multi-row headers)."""
from decimal import Decimal
import pytest

from src.application.services.parsing_service import FinancialStatementParser
from src.domain.accounting.table_grid import SpatialTableGridBuilder
from src.domain.models.ocr import (
    DocumentExtractionResult,
    PageExtractionResult,
    PositionedToken,
)


def _tok(text: str, x0: float, y0: float, x1: float, y1: float, conf: float = 0.99) -> PositionedToken:
    return PositionedToken(text=text, x0=x0, y0=y0, x1=x1, y1=y1, confidence=conf)


class TestSpatialTableGridBuilder:
    """Kiểm thử dựng lưới cột theo tọa độ X bảo toàn ô trống và xử lý header phức tạp."""

    def test_preserves_blank_current_and_previous_cells_in_native_pt(self):
        """Ô trống ở kỳ hiện tại hoặc kỳ trước phải giữ nguyên None, tuyệt đối không trôi số."""
        tokens = [
            # Header (y=50..62)
            _tok("Chỉ", 20, 50, 40, 62),
            _tok("tiêu", 43, 50, 68, 62),
            _tok("Mã", 285, 50, 300, 62),
            _tok("số", 303, 50, 315, 62),
            _tok("Thuyết", 345, 50, 378, 62),
            _tok("minh", 381, 50, 405, 62),
            _tok("Số", 430, 50, 445, 62),
            _tok("cuối", 448, 50, 468, 62),
            _tok("năm", 471, 50, 495, 62),
            _tok("Số", 515, 50, 530, 62),
            _tok("đầu", 533, 50, 553, 62),
            _tok("năm", 556, 50, 580, 62),
            # Row 1: Cả 2 kỳ đều có số + thuyết minh dạng số "4.1"
            _tok("Tiền và các khoản tương đương tiền", 20, 80, 220, 92),
            _tok("110", 292, 80, 312, 92),
            _tok("4.1", 365, 80, 385, 92),
            _tok("250.000.000", 425, 80, 495, 92),
            _tok("180.000.000", 510, 80, 580, 92),
            # Row 2: Kỳ hiện tại TRỐNG, chỉ có kỳ trước
            _tok("Dự phòng giảm giá chứng khoán kinh doanh", 20, 105, 250, 117),
            _tok("122", 292, 105, 312, 117),
            _tok("5", 370, 105, 380, 117),
            _tok("(920.681.738)", 505, 105, 580, 117),
            # Row 3: Kỳ hiện tại có số, kỳ trước có dấu '-' (= 0)
            _tok("Hàng tồn kho", 20, 130, 120, 142),
            _tok("140", 292, 130, 312, 142),
            _tok("7", 370, 130, 380, 142),
            _tok("500.000.000", 425, 130, 495, 142),
            _tok("-", 568, 130, 578, 142),
            # Row 4: Kỳ hiện tại có số, kỳ trước TRỐNG (None)
            _tok("Tài sản ngắn hạn khác", 20, 155, 160, 167),
            _tok("150", 292, 155, 312, 167),
            _tok("12", 368, 155, 382, 167),
            _tok("95.000.000", 430, 155, 495, 167),
        ]
        page = PageExtractionResult(
            source_name="native_blank.pdf",
            page_number=1,
            text="BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\nĐơn vị tính: VND\n",
            tokens=tokens,
            page_width=600.0,
            page_height=842.0,
        )
        doc = DocumentExtractionResult(source_name="native_blank.pdf", total_pages=1, pages=[page])
        report = FinancialStatementParser().parse(doc)
        bs = report.balance_sheet

        assert bs.cash_and_equivalents == Decimal("250000000")
        assert bs.items["cash_and_equivalents"].previous_period_value == Decimal("180000000")

        # Kỳ hiện tại trống -> None, kỳ trước giữ nguyên -920.681.738 (không bị trôi sang kỳ hiện tại!)
        prov = bs.items["provision_trading_securities"]
        assert prov.current_period_value is None
        assert prov.previous_period_value == Decimal("-920681738")

        # Dấu '-' -> 0, ô trống -> None
        inv = bs.items["inventory"]
        assert inv.current_period_value == Decimal("500000000")
        assert inv.previous_period_value == Decimal("0")

        other = bs.items["other_current_assets"]
        assert other.current_period_value == Decimal("95000000")
        assert other.previous_period_value is None

    def test_multirow_header_with_group_span_and_col_index_row(self):
        """Header 2 tầng ('Tại ngày' phủ lên '31/12/2025' và '01/01/2025') + dòng đánh số cột (1)..(5)."""
        tokens = [
            # Row 1 of header (group header "Tại ngày" spans both date columns)
            _tok("Chỉ tiêu", 20, 40, 100, 52),
            _tok("Mã số", 280, 40, 320, 52),
            _tok("Thuyết minh", 340, 40, 405, 52),
            _tok("Tại ngày", 440, 40, 570, 52),
            # Row 2 of header (leaf date columns, reversed: 01/01/2025 left, 31/12/2025 right)
            _tok("01/01/2025", 430, 58, 495, 70),
            _tok("31/12/2025", 515, 58, 580, 70),
            # Column numbering row (1) (2) (3) (4) (5) -> must be skipped
            _tok("(1)", 50, 76, 68, 88),
            _tok("(2)", 292, 76, 308, 88),
            _tok("(3)", 365, 76, 381, 88),
            _tok("(4)", 455, 76, 471, 88),
            _tok("(5)", 540, 76, 556, 88),
            # Data rows
            _tok("Tài sản ngắn hạn", 20, 100, 150, 112),
            _tok("100", 290, 100, 310, 112),
            _tok("1.200.000.000", 420, 100, 495, 112),
            _tok("1.500.000.000", 505, 100, 580, 112),
            _tok("Tổng cộng tài sản", 20, 125, 160, 137),
            _tok("270", 290, 125, 310, 137),
            _tok("3.000.000.000", 420, 125, 495, 137),
            _tok("3.600.000.000", 505, 125, 580, 137),
        ]
        page = PageExtractionResult(
            source_name="multirow.pdf",
            page_number=1,
            text="BẢNG CÂN ĐỐI KẾ TOÁN\nĐơn vị tính: VND\n",
            tokens=tokens,
            page_width=600.0,
        )
        report = FinancialStatementParser().parse([page])
        bs = report.balance_sheet

        assert bs.current_period_name == "31/12/2025"
        assert bs.previous_period_name == "01/01/2025"
        assert bs.current_assets == Decimal("1500000000")
        assert bs.items["current_assets"].previous_period_value == Decimal("1200000000")
        assert bs.total_assets == Decimal("3600000000")
        assert bs.items["total_assets"].previous_period_value == Decimal("3000000000")

    def test_ocr_px_spanning_box_unmerged_into_code_and_note(self):
        """Hộp chữ OCR (hệ tọa độ px) gộp dính '110 5.1' vắt qua 2 cột Mã số + Thuyết minh được tách chuẩn."""
        tokens = [
            # Header (px width = 1200)
            _tok("Chỉ tiêu", 40, 100, 220, 128),
            _tok("Mã số", 560, 100, 650, 128),
            _tok("Thuyết minh", 690, 100, 820, 128),
            _tok("Số cuối năm", 860, 100, 1000, 128),
            _tok("Số đầu năm", 1030, 100, 1170, 128),
            # Row 1: bình thường
            _tok("Tài sản ngắn hạn", 40, 160, 320, 186),
            _tok("100", 585, 160, 630, 186),
            _tok("800.000.000", 860, 160, 1000, 186),
            _tok("700.000.000", 1030, 160, 1170, 186),
            # Row 2: OCR gộp dính "110 5.1" thành 1 hộp vắt ngang từ x=585 đến x=780
            _tok("Tiền và các khoản tương đương tiền", 40, 210, 480, 236),
            _tok("110 5.1", 585, 210, 780, 236),
            _tok("250.000.000", 860, 210, 1000, 236),
            _tok("190.000.000", 1030, 210, 1170, 236),
            # Row 3: OCR gộp dính "140 12" thành 1 hộp vắt ngang
            _tok("Hàng tồn kho", 40, 260, 260, 286),
            _tok("140 12", 585, 260, 775, 286),
            _tok("320.000.000", 860, 260, 1000, 286),
            _tok("280.000.000", 1030, 260, 1170, 286),
        ]
        page = PageExtractionResult(
            source_name="scan_ocr.pdf",
            page_number=1,
            text="BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\nĐơn vị tính: VND\n",
            tokens=tokens,
            page_width=1200.0,
            page_height=1700.0,
        )
        report = FinancialStatementParser().parse([page])
        bs = report.balance_sheet

        assert bs.items["cash_and_equivalents"].item_code == "110"
        assert bs.cash_and_equivalents == Decimal("250000000")
        assert bs.items["cash_and_equivalents"].previous_period_value == Decimal("190000000")

        assert bs.items["inventory"].item_code == "140"
        assert bs.inventory == Decimal("320000000")
        assert bs.items["inventory"].previous_period_value == Decimal("280000000")

    def test_multipage_col_bounds_inheritance_without_repeated_header(self):
        """Trang 2 ('tiếp theo') không lặp header vẫn kế thừa col_bounds và giữ đúng ô trống."""
        p1_tokens = [
            _tok("Chỉ tiêu", 20, 40, 100, 52),
            _tok("Mã số", 280, 40, 320, 52),
            _tok("Thuyết minh", 345, 40, 405, 52),
            _tok("Số cuối năm", 430, 40, 495, 52),
            _tok("Số đầu năm", 515, 40, 580, 52),
            _tok("Tài sản ngắn hạn", 20, 80, 150, 92),
            _tok("100", 290, 80, 310, 92),
            _tok("500.000.000", 425, 80, 495, 92),
            _tok("400.000.000", 510, 80, 580, 92),
        ]
        # Trang 2 không có header, dòng 400 có kỳ hiện tại TRỐNG, chỉ có kỳ trước
        p2_tokens = [
            _tok("Tổng cộng tài sản", 20, 60, 160, 72),
            _tok("270", 290, 60, 310, 72),
            _tok("1.000.000.000", 420, 60, 495, 72),
            _tok("900.000.000", 510, 60, 580, 72),
            _tok("Dự phòng giảm giá chứng khoán kinh doanh", 20, 85, 240, 97),
            _tok("122", 290, 85, 310, 97),
            _tok("5.2", 365, 85, 385, 97),
            _tok("(50.000.000)", 515, 85, 580, 97),
        ]
        pages = [
            PageExtractionResult(
                source_name="multi.pdf",
                page_number=1,
                text="BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\nĐơn vị tính: VND\n",
                tokens=p1_tokens,
                page_width=600.0,
            ),
            PageExtractionResult(
                source_name="multi.pdf",
                page_number=2,
                text="BẢNG CÂN ĐỐI KẾ TOÁN (tiếp theo)\n",
                tokens=p2_tokens,
                page_width=600.0,
            ),
        ]
        report = FinancialStatementParser().parse(pages)
        bs = report.balance_sheet

        assert bs.total_assets == Decimal("1000000000")
        assert bs.items["total_assets"].previous_period_value == Decimal("900000000")
        assert bs.items["provision_trading_securities"].current_period_value is None
        assert bs.items["provision_trading_securities"].previous_period_value == Decimal("-50000000")

    def test_bilingual_subtitle_does_not_corrupt_next_row_label(self):
        """Dòng phụ đề tiếng Anh (song ngữ) ngay dưới dòng tiếng Việt không được nối vào nhãn dòng sau."""
        tokens = [
            _tok("Chỉ tiêu", 20, 40, 100, 52),
            _tok("Mã số", 280, 40, 320, 52),
            _tok("Thuyết minh", 345, 40, 405, 52),
            _tok("Số cuối năm", 430, 40, 495, 52),
            _tok("Số đầu năm", 515, 40, 580, 52),
            # Row 1: tiếng Việt + số liệu
            _tok("Tiền và các khoản tương đương tiền", 20, 75, 220, 87),
            _tok("110", 290, 75, 310, 87),
            _tok("4", 370, 75, 380, 87),
            _tok("250.000.000", 425, 75, 495, 87),
            _tok("200.000.000", 510, 75, 580, 87),
            # Row 1b: phụ đề tiếng Anh không có số
            _tok("Cash and cash equivalents", 20, 92, 180, 104),
            # Row 2: chỉ tiêu tiếp theo (không có mã số để ép map theo nhãn!)
            _tok("Hàng tồn kho", 20, 115, 110, 127),
            _tok("7", 370, 115, 380, 127),
            _tok("450.000.000", 425, 115, 495, 127),
            _tok("390.000.000", 510, 115, 580, 127),
        ]
        page = PageExtractionResult(
            source_name="bilingual.pdf",
            page_number=1,
            text="BẢNG CÂN ĐỐI KẾ TOÁN\nĐơn vị tính: VND\n",
            tokens=tokens,
            page_width=600.0,
        )
        report = FinancialStatementParser().parse([page])
        bs = report.balance_sheet

        assert bs.cash_and_equivalents == Decimal("250000000")
        assert bs.inventory == Decimal("450000000")
        assert "Cash" not in bs.items["inventory"].raw_label

    def test_graceful_fallback_when_no_header_in_tokens(self):
        """Nếu trang có tokens nhưng không tìm thấy header hoặc trục X nhiễu -> hạ cấp an toàn về text."""
        tokens = [
            _tok("Tài sản ngắn hạn", 20, 50, 150, 62),
            _tok("100", 200, 50, 220, 62),
            _tok("500.000.000", 300, 50, 380, 62),
        ]
        grid_res = SpatialTableGridBuilder.build(tokens, context="balance_sheet", page_width=600.0)
        assert grid_res.is_reliable is False

        # Parser vẫn bóc tách được qua fallback text
        page = PageExtractionResult(
            source_name="no_header.pdf",
            page_number=1,
            text=(
                "BẢNG CÂN ĐỐI KẾ TOÁN\n"
                "Đơn vị tính: VND\n"
                "Tài sản ngắn hạn\t100\t500.000.000\t400.000.000\n"
            ),
            tokens=tokens,
            page_width=600.0,
        )
        report = FinancialStatementParser().parse([page])
        assert report.balance_sheet.current_assets == Decimal("500000000")
        assert report.balance_sheet.items["current_assets"].previous_period_value == Decimal("400000000")

    def test_four_column_quarterly_and_ytd_table_picks_quarterly_pair(self):
        """Bảng B02 4 cột số (Quý 1/2026, Quý 1/2025, Lũy kế 2026, Lũy kế 2025) chọn đúng cặp quý, bỏ cột lũy kế."""
        tokens = [
            _tok("Chỉ tiêu", 20, 40, 110, 52),
            _tok("Mã số", 215, 40, 245, 52),
            _tok("Thuyết minh", 255, 40, 305, 52),
            _tok("Quý 1/2026", 320, 40, 385, 52),
            _tok("Quý 1/2025", 400, 40, 465, 52),
            _tok("Quý 1/2026", 480, 40, 545, 52),
            _tok("Quý 1/2025", 560, 40, 625, 52),
            # Row 1: Doanh thu thuần (cả 4 cột đều có số)
            _tok("Doanh thu thuần về bán hàng và cung cấp dịch vụ", 20, 75, 205, 87),
            _tok("10", 224, 75, 236, 87),
            _tok("25", 274, 75, 286, 87),
            _tok("650.000.000", 325, 75, 385, 87),
            _tok("500.000.000", 405, 75, 465, 87),
            _tok("1.800.000.000", 482, 75, 545, 87),
            _tok("1.400.000.000", 562, 75, 625, 87),
            # Row 2: Giá vốn (cột Quý 1/2026 trống, cột Quý 1/2025 có số)
            _tok("Giá vốn hàng bán", 20, 100, 140, 112),
            _tok("11", 224, 100, 236, 112),
            _tok("26", 274, 100, 286, 112),
            _tok("310.000.000", 405, 100, 465, 112),
            _tok("900.000.000", 485, 100, 545, 112),
            _tok("820.000.000", 565, 100, 625, 112),
        ]
        page = PageExtractionResult(
            source_name="quarterly_4col.pdf",
            page_number=1,
            text="BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH\nĐơn vị tính: VND\n",
            tokens=tokens,
            page_width=650.0,
        )
        report = FinancialStatementParser().parse([page])
        is_ = report.income_statement

        assert is_.net_revenue == Decimal("650000000")
        assert is_.items["net_revenue"].previous_period_value == Decimal("500000000")
        assert is_.items["cost_of_goods_sold"].current_period_value is None
        assert is_.items["cost_of_goods_sold"].previous_period_value == Decimal("310000000")
