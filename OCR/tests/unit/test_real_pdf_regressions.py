"""Kiểm thử hồi quy cho các tình huống thực tế từ PDF BCTC kiểm toán scan (KPMG/Big4/Vinamilk).

Bao phủ:
1. Phân loại loại báo cáo B03 không bị nhầm sang B02 bởi chuỗi OCR 'phân b\t02'.
2. Tách cặp số kế toán dính liền không khoảng trắng (split_glued_amounts).
3. Dựng lưới tọa độ X khi tiêu đề bảng bỏ trống cột 'Chỉ tiêu' (implicit label_col=0)
   và lọc bỏ các dòng tiêu đề hành chính phía trên bảng.
4. Lọc nhiễu dấu giáp lai lề phải (bất biến theo tọa độ pt và px) không làm hỏng cột kỳ trước.
5. Xác thực dòng công thức kế thừa pending_label và lọc dòng chân trang/chữ ký sau bảng.
"""
from decimal import Decimal
import pytest

from src.domain.accounting.cell_classifier import CellValueClassifier, TableValueProfile
from src.domain.accounting.metadata_extractor import (
    StatementMetadataExtractor,
    TableColumnSchema,
)
from src.domain.accounting.normalizer import AccountingNumberNormalizer
from src.domain.accounting.table_grid import GridCell, GridRow, SpatialTableGridBuilder
from src.domain.models.line_item import AccountingStandard
from src.domain.models.ocr import PositionedToken


def test_b03_not_misclassified_as_b02_by_lowercase_phan_b_02() -> None:
    """Chuỗi OCR 'Khấu hao và phân b\\t02' trên trang B03 không được khớp nhầm mẫu 'B 02'."""
    text = (
        "Công ty Cổ phần Sữa Việt Nam\n"
        "Báo cáo lưu chuyển tiền tệ riêng cho năm kết thúc ngày 31 tháng 12 năm 2025\n"
        "(Phương pháp gián tiếp)\n"
        "Mẫu B 03 - DN\n"
        "Khấu hao và phân b\t02\t1.113.338.463.424\t1.035.105.570.071\n"
    )
    assert StatementMetadataExtractor.detect_statement_type(text) == "cash_flow"


def test_split_glued_amounts_all_sign_combinations() -> None:
    """Tách chính xác 2 số tiền lớn dính liền không có khoảng trắng."""
    assert AccountingNumberNormalizer.split_glued_amounts(
        "45.952.496.972.63647.448.528.386.601"
    ) == ["45.952.496.972.636", "47.448.528.386.601"]

    assert AccountingNumberNormalizer.split_glued_amounts(
        "(675.543.695.238)(817.840.719.540)"
    ) == ["(675.543.695.238)", "(817.840.719.540)"]

    assert AccountingNumberNormalizer.split_glued_amounts(
        "2.608.662.395.779(1.232.840.887.367)"
    ) == ["2.608.662.395.779", "(1.232.840.887.367)"]

    # Số đơn hợp lệ không bị tách sai
    assert AccountingNumberNormalizer.split_glued_amounts("45.952.496.972.636") == [
        "45.952.496.972.636"
    ]


def test_spatial_grid_synthesizes_implicit_label_col_and_filters_right_margin_stamps_px() -> None:
    """Header thiếu cột 'Chỉ tiêu' tự tạo label_col=0 và lọc sạch dấu giáp lai ở lề phải (hệ px)."""
    page_w = 1654.0
    tokens = [
        # Dòng tiêu đề hành chính phía trên bảng (phải bị bỏ qua)
        PositionedToken(text="Công ty Cổ phần Sữa Việt Nam", x0=180, y0=50, x1=600, y1=80),
        # Header 2 tầng không có 'Chỉ tiêu'
        PositionedToken(text="Mã", x0=720, y0=200, x1=760, y1=225),
        PositionedToken(text="Thuyết", x0=810, y0=200, x1=885, y1=225),
        PositionedToken(text="31/12/2025", x0=1020, y0=200, x1=1180, y1=225),
        PositionedToken(text="1/1/2025", x0=1320, y0=200, x1=1455, y1=225),
        PositionedToken(text="số", x0=725, y0=230, x1=755, y1=255),
        PositionedToken(text="minh", x0=815, y0=230, x1=880, y1=255),
        PositionedToken(text="VND", x0=1120, y0=230, x1=1180, y1=255),
        PositionedToken(text="VND", x0=1395, y0=230, x1=1455, y1=255),
        # Dòng dữ liệu 1: bình thường
        PositionedToken(text="Tiền và các khoản tương đương tiền", x0=180, y0=300, x1=620, y1=330),
        PositionedToken(text="110", x0=720, y0=300, x1=765, y1=330),
        PositionedToken(text="V.1", x0=830, y0=300, x1=875, y1=330),
        PositionedToken(text="1.047.628.845.195", x0=945, y0=300, x1=1180, y1=330),
        PositionedToken(text="1.408.567.701.321", x0=1215, y0=300, x1=1455, y1=330),
        # Dòng dữ liệu 2: có dấu giáp lai 'wal' sát lề phải (x0=1605)
        PositionedToken(text="Dự phòng giảm giá hàng tồn kho", x0=210, y0=360, x1=620, y1=390),
        PositionedToken(text="149", x0=720, y0=360, x1=765, y1=390),
        PositionedToken(text="(5.842.272.188)", x0=985, y0=360, x1=1188, y1=390),
        PositionedToken(text="(3.238.060.589)", x0=1260, y0=360, x1=1465, y1=390),
        PositionedToken(text="wal", x0=1605, y0=360, x1=1644, y1=390),
        # Dòng dữ liệu 3: 2 số gộp trong 1 box + dấu giáp lai '|31' ở lề phải
        PositionedToken(text="VỐN CHỦ SỞ HỮU (400 = 410)", x0=180, y0=420, x1=600, y1=450),
        PositionedToken(text="400", x0=720, y0=420, x1=765, y1=450),
        PositionedToken(text="29.264.932.288.220 30.977.801.524.404", x0=930, y0=420, x1=1455, y1=450),
        PositionedToken(text="|31", x0=1607, y0=420, x1=1643, y1=450),
    ]

    grid = SpatialTableGridBuilder.build(tokens, context="balance_sheet", page_width=page_w)
    assert grid.is_reliable is True
    assert grid.schema is not None
    assert grid.schema.label_col == 0
    assert grid.schema.code_col == 1
    assert grid.schema.note_col == 2
    assert grid.schema.current_col == 3
    assert grid.schema.previous_col == 4

    data_rows = [r for r in grid.rows if not r.is_header and not r.is_col_index_row]
    assert len(data_rows) == 3

    # Dòng tiêu đề công ty phía trên header không xuất hiện trong grid_rows
    assert all("Sữa Việt Nam" not in r.cells[0].text for r in grid.rows)

    # Dấu giáp lai 'wal' và '|31' đã bị lọc sạch khỏi cột kỳ trước
    assert data_rows[1].cells[4].text == "(3.238.060.589)"
    assert data_rows[2].cells[4].text == ""

    profile = TableValueProfile.from_rows([r.texts() for r in data_rows], unit="VND", schema=grid.schema)
    resolved_400 = CellValueClassifier.resolve_grid_row(
        row=data_rows[2],
        schema=grid.schema,
        profile=profile,
        context="balance_sheet",
        standard=AccountingStandard.TT200_2014,
    )
    assert resolved_400 is not None
    assert resolved_400.item_code == "400"
    assert resolved_400.current_value == Decimal("29264932288220")
    assert resolved_400.previous_value == Decimal("30977801524404")


def test_spatial_grid_filters_right_margin_stamp_in_pdf_points_scale() -> None:
    """Lọc dấu giáp lai tiếng Việt 'ÁNH' hoạt động chính xác ngay cả trong hệ tọa độ PDF points (~595pt)."""
    page_w = 595.3
    tokens = [
        PositionedToken(text="Mã số", x0=260, y0=140, x1=285, y1=155),
        PositionedToken(text="Thuyết minh", x0=305, y0=140, x1=345, y1=155),
        PositionedToken(text="Năm 2025", x0=380, y0=140, x1=433, y1=155),
        PositionedToken(text="Năm 2024", x0=480, y0=140, x1=532, y1=155),
        PositionedToken(text="Thu nhập khác", x0=63, y0=200, x1=150, y1=215),
        PositionedToken(text="31", x0=271, y0=200, x1=285, y1=215),
        PositionedToken(text="116.653.846.969", x0=360, y0=200, x1=432, y1=215),
        PositionedToken(text="110.508.071.750", x0=460, y0=200, x1=531, y1=215),
        PositionedToken(text="Chi phí khác", x0=63, y0=225, x1=145, y1=240),
        PositionedToken(text="32", x0=271, y0=225, x1=285, y1=240),
        PositionedToken(text="26.649.261.729", x0=365, y0=225, x1=432, y1=240),
        PositionedToken(text="21.592.652.515", x0=465, y0=225, x1=531, y1=240),
        PositionedToken(text="Kết quả từ hoạt động khác (40 = 31 - 32)", x0=63, y0=250, x1=254, y1=265),
        PositionedToken(text="40", x0=271, y0=250, x1=285, y1=265),
        PositionedToken(text="90.004.585.240", x0=362, y0=250, x1=432, y1=265),
        PositionedToken(text="88.915.419.235", x0=461, y0=250, x1=531, y1=265),
        PositionedToken(text="ÁNH", x0=563.6, y0=250, x1=588.5, y1=265),
    ]

    grid = SpatialTableGridBuilder.build(tokens, context="income_statement", page_width=page_w)
    assert grid.is_reliable is True
    assert grid.schema is not None
    data_rows = [r for r in grid.rows if not r.is_header]
    row_40 = [r for r in data_rows if r.cells[1].text == "40"][0]
    assert row_40.cells[4].text == "88.915.419.235"

    profile = TableValueProfile.from_rows([r.texts() for r in data_rows], unit="VND", schema=grid.schema)
    resolved_40 = CellValueClassifier.resolve_grid_row(
        row=row_40,
        schema=grid.schema,
        profile=profile,
        context="income_statement",
        standard=AccountingStandard.TT200_2014,
    )
    assert resolved_40 is not None
    assert resolved_40.item_code == "40"
    assert resolved_40.current_value == Decimal("90004585240")
    assert resolved_40.previous_value == Decimal("88915419235")


def test_resolve_grid_row_with_pending_label_for_formula_line() -> None:
    """Dòng công thức '(100 = 110 + ...)' dùng pending_label để xác thực mã 100 không bị báo mâu thuẫn."""
    schema = TableColumnSchema(
        label_col=0,
        code_col=1,
        note_col=2,
        current_col=3,
        previous_col=4,
        current_num_pos=0,
        previous_num_pos=1,
        total_numeric_cols=2,
        num_cols=5,
    )
    profile = TableValueProfile(unit="VND", formatted_amount_count=10, median_amount_digits=12)
    row = GridRow(
        cells=[
            GridCell(text="(100 = 110 + 120 + 130 + 140 + 150)", col_idx=0),
            GridCell(text="100", col_idx=1),
            GridCell(text="", col_idx=2),
            GridCell(text="27.309.234.148.199", col_idx=3),
            GridCell(text="29.011.829.291.350", col_idx=4),
        ],
        y0=600.0,
        y1=640.0,
    )
    resolved = CellValueClassifier.resolve_grid_row(
        row=row,
        schema=schema,
        profile=profile,
        context="balance_sheet",
        standard=AccountingStandard.TT200_2014,
        pending_label="A. TÀI SẢN NGẮN HẠN",
    )
    assert resolved is not None
    assert resolved.item_code == "100"
    assert resolved.is_ambiguous is False
    assert resolved.current_value == Decimal("27309234148199")
    assert resolved.previous_value == Decimal("29011829291350")


@pytest.mark.parametrize(
    "line",
    [
        "Ngày 27 tháng 2 năm 2026 2026",
        "Ngưi lp:   Ngưi soát xét:",
        "Các thuyt minh đinh kèm là b phn hp thành ca báo cáo tài chính riêng này",
    ],
)
def test_footer_markers_stop_parsing_after_statement(line: str) -> None:
    """Dòng ngày ký, chữ ký mất dấu OCR và ghi chú thuyết minh đính kèm đều được nhận diện là chân trang."""
    assert StatementMetadataExtractor.is_statement_footer_line(line) is True
