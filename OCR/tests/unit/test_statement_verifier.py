"""Unit tests cho Lớp 4 (StatementVerifier), Lớp 2 (Y-clustering, pending_label, notes/footer) & Lớp 1 (Hough deskew, OCR digit guard)."""
from decimal import Decimal
import cv2
import numpy as np
import pytest

from src.application.services.parsing_service import FinancialStatementParser
from src.domain.accounting.metadata_extractor import StatementMetadataExtractor
from src.domain.accounting.normalizer import AccountingNumberNormalizer, NumberStatus
from src.domain.accounting.statement_verifier import StatementCandidatePool, StatementVerifier
from src.domain.accounting.table_grid import SpatialTableGridBuilder
from src.domain.models.bctc import BalanceSheet, IncomeStatement
from src.domain.models.line_item import AccountingStandard, LineItem, MappingMethod, MappingStatus
from src.domain.models.ocr import DocumentExtractionResult, PageExtractionResult, PositionedToken
from src.infrastructure.ocr.preprocessor import ImagePreprocessor


@pytest.fixture
def parser() -> FinancialStatementParser:
    return FinancialStatementParser()


class TestStatementVerifierLayer4:
    """Kiểm thử Bộ Trọng tài Cấp Báo cáo: thứ tự mã, cặp trùng nhãn & đẳng thức nội bộ."""

    def test_inventory_140_vs_141_never_overwritten_by_detail_row(self, parser: FinancialStatementParser):
        """Dòng 140 (Hàng tồn kho - tổng) phải được giữ nguyên, không bị dòng chi tiết 141 (cùng tên) ghi đè."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            "IV. Hàng tồn kho\t140\t950.000.000\t800.000.000\n"
            "1. Hàng tồn kho\t141\t1.000.000.000\t850.000.000\n"
            "2. Dự phòng giảm giá hàng tồn kho\t149\t(50.000.000)\t(50.000.000)\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.inventory == Decimal("950000000")
        assert bs.items["inventory"].item_code == "140"
        assert bs.items["inventory"].previous_period_value == Decimal("800000000")

    def test_equity_400_vs_410_keeps_400_summary(self, parser: FinancialStatementParser):
        """Dòng 400 (Vốn chủ sở hữu - tổng) không bị dòng 410 ghi đè."""
        text = (
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Đơn vị tính: VND\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            "C. NỢ PHẢI TRẢ\t300\t400.000.000\t350.000.000\n"
            "D. VỐN CHỦ SỞ HỮU\t400\t600.000.000\t550.000.000\n"
            "I. Vốn chủ sở hữu\t410\t580.000.000\t530.000.000\n"
            "TỔNG CỘNG NGUỒN VỐN\t440\t1.000.000.000\t900.000.000\n"
        )
        report = parser.parse(text)
        bs = report.balance_sheet
        assert bs.equity == Decimal("600000000")
        assert bs.items["equity"].item_code == "400"

    def test_identity_arbitration_picks_candidate_satisfying_accounting_equation(self):
        """Khi có 2 ứng viên tranh chấp cho non_current_assets, ứng viên thỏa 100 + 200 = 270 phải thắng."""
        pool = StatementCandidatePool(statement="balance_sheet")
        pool.add(
            LineItem(
                raw_label="A. Tài sản ngắn hạn",
                normalized_label="Tài sản ngắn hạn",
                canonical_key="current_assets",
                item_code="100",
                current_period_value=Decimal("400000000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
            ),
            row_order=1,
        )
        # Ứng viên sai nhưng có confidence cao hơn chút
        pool.add(
            LineItem(
                raw_label="B. Tài sản dài hạn",
                normalized_label="Tài sản dài hạn",
                canonical_key="non_current_assets",
                item_code="200",
                current_period_value=Decimal("999000000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
            ),
            row_order=2,
        )
        # Ứng viên đúng khớp đẳng thức 400 + 600 = 1000
        pool.add(
            LineItem(
                raw_label="B. Tài sản dài hạn",
                normalized_label="Tài sản dài hạn",
                canonical_key="non_current_assets",
                item_code="200",
                current_period_value=Decimal("600000000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.95,
                row_consistency=1.0,
            ),
            row_order=3,
        )
        pool.add(
            LineItem(
                raw_label="TỔNG CỘNG TÀI SẢN",
                normalized_label="Tổng cộng tài sản",
                canonical_key="total_assets",
                item_code="270",
                current_period_value=Decimal("1000000000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
            ),
            row_order=4,
        )

        bs = BalanceSheet()
        StatementVerifier.resolve(pool, bs, standard=AccountingStandard.TT200_2014)
        assert bs.non_current_assets == Decimal("600000000")
        # Ứng viên bị loại được chuyển vào unmapped_items
        assert any(u.current_period_value == Decimal("999000000") for u in bs.unmapped_items)

    def test_monotonic_sequence_violation_flags_suspicious_item_without_mutating_value(self):
        """Ứng viên phá vỡ thứ tự mã đơn điệu bị hạ NEEDS_REVIEW + cảnh báo, tuyệt đối không sửa giá trị số."""
        pool = StatementCandidatePool(statement="income_statement")
        pool.add(
            LineItem(
                raw_label="Doanh thu thuần",
                normalized_label="Doanh thu thuần về bán hàng và cung cấp dịch vụ",
                canonical_key="net_revenue",
                item_code="10",
                current_period_value=Decimal("500000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
                source_page=1,
            ),
            row_order=1,
        )
        pool.add(
            LineItem(
                raw_label="Giá vốn hàng bán",
                normalized_label="Giá vốn hàng bán",
                canonical_key="cost_of_goods_sold",
                item_code="11",
                current_period_value=Decimal("300000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
                source_page=1,
            ),
            row_order=2,
        )
        # Dòng có mã 60 (LNST) lại nằm kẹt giữa mã 11 và mã 20 -> vi phạm thứ tự tăng dần!
        pool.add(
            LineItem(
                raw_label="Lợi nhuận sau thuế thu nhập doanh nghiệp",
                normalized_label="Lợi nhuận sau thuế thu nhập doanh nghiệp",
                canonical_key="net_profit_after_tax",
                item_code="60",
                current_period_value=Decimal("123456"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
                source_page=1,
            ),
            row_order=3,
        )
        pool.add(
            LineItem(
                raw_label="Lợi nhuận gộp",
                normalized_label="Lợi nhuận gộp về bán hàng và cung cấp dịch vụ",
                canonical_key="gross_profit",
                item_code="20",
                current_period_value=Decimal("200000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
                source_page=1,
            ),
            row_order=4,
        )
        pool.add(
            LineItem(
                raw_label="Lợi nhuận thuần từ hoạt động kinh doanh",
                normalized_label="Lợi nhuận thuần từ hoạt động kinh doanh",
                canonical_key="operating_profit",
                item_code="30",
                current_period_value=Decimal("150000"),
                mapping_method=MappingMethod.CODE_EXACT,
                mapping_status=MappingStatus.MAPPED,
                confidence_score=0.98,
                row_consistency=1.0,
                source_page=1,
            ),
            row_order=5,
        )

        is_ = IncomeStatement()
        StatementVerifier.resolve(pool, is_, standard=AccountingStandard.TT200_2014)
        npat = is_.items["net_profit_after_tax"]
        assert npat.current_period_value == Decimal("123456")  # Không tự ý sửa số
        assert npat.mapping_status == MappingStatus.NEEDS_REVIEW
        assert any("thứ tự tăng dần" in w for w in npat.warnings)


class TestLayer2RowClusteringAndBoundaries:
    """Kiểm thử Lớp 2: chống trượt dòng Y, bảo vệ pending_label, chặn rò rỉ B09 & chữ ký."""

    def test_implicit_notes_page_blocks_leakage_into_balance_sheet(self, parser: FinancialStatementParser):
        """Trang Thuyết minh không lặp tiêu đề 'Mẫu B09' vẫn bị chặn không cho ghi đè B01."""
        doc = (
            "===== PAGE 1 =====\n"
            "BẢNG CÂN ĐỐI KẾ TOÁN TẠI NGÀY 31/12/2025\n"
            "Mẫu số B 01 - DN\n"
            "Chỉ tiêu\tMã số\tSố cuối năm\tSố đầu năm\n"
            "Tài sản ngắn hạn\t100\t500.000.000\t400.000.000\n"
            "Người lập biểu\tKế toán trưởng\tTổng Giám đốc\n"
            "Tài sản dài hạn\t200\t999.999.999\t888.888.888\n"
            "===== PAGE 2 =====\n"
            "1. ĐẶC ĐIỂM HOẠT ĐỘNG CỦA DOANH NGHIỆP\n"
            "2. KỲ KẾ TOÁN, ĐƠN VỊ TIỀN TỆ SỬ DỤNG TRONG KẾ TOÁN\n"
            "Tiền và các khoản tương đương tiền\t110\t777.777.777\t666.666.666\n"
        )
        report = parser.parse(doc)
        bs = report.balance_sheet
        assert bs.current_assets == Decimal("500000000")
        # Dòng sau khối chữ ký 'Người lập biểu / Kế toán trưởng' bị dừng bóc tách
        assert "non_current_assets" not in bs.items
        # Trang 2 bị nhận diện là Thuyết minh ngầm nên không rò rỉ vào B01
        assert "cash_and_equivalents" not in bs.items

    def test_rolling_y_baseline_keeps_slightly_tilted_row_aligned(self):
        """Token trên 1 dòng nghiêng nhẹ (tăng dần Y từ trái sang phải) vẫn gom đúng cùng 1 dòng."""
        tokens = [
            # Header
            PositionedToken(text="Chỉ tiêu", x0=20, y0=10, x1=150, y1=24),
            PositionedToken(text="Mã số", x0=260, y0=10, x1=300, y1=24),
            PositionedToken(text="Số cuối năm", x0=360, y0=10, x1=460, y1=24),
            PositionedToken(text="Số đầu năm", x0=490, y0=10, x1=580, y1=24),
            # Row 1 hơi nghiêng dần xuống 3px mỗi cột (trái y=50..64, phải y=58..72)
            PositionedToken(text="Hàng tồn kho", x0=20, y0=50, x1=140, y1=64),
            PositionedToken(text="140", x0=268, y0=53, x1=295, y1=67),
            PositionedToken(text="250.000.000", x0=375, y0=56, x1=458, y1=70),
            PositionedToken(text="210.000.000", x0=500, y0=59, x1=578, y1=73),
        ]
        grid = SpatialTableGridBuilder.build(tokens=tokens, context="balance_sheet", page_width=600.0)
        assert grid.is_reliable is True
        data_rows = [r for r in grid.rows if not r.is_header and not r.is_col_index_row]
        assert len(data_rows) == 1
        assert "Hàng tồn kho" in data_rows[0].cells[grid.schema.label_col].text
        assert data_rows[0].cells[grid.schema.code_col].text == "140"
        assert data_rows[0].cells[grid.schema.current_col].text == "250.000.000"
        assert data_rows[0].cells[grid.schema.previous_col].text == "210.000.000"


class TestLayer1DeskewAndStrictNumberGuard:
    """Kiểm thử Lớp 1: Hough deskew chống xoay nhầm và hiệu chỉnh ký tự nhiễu số có cảnh báo."""

    def test_hough_deskew_detects_slight_tilt_and_ignores_vertical_border(self):
        """Ảnh có nhiều dòng ngang nghiêng 3° được phát hiện đúng góc; ảnh thẳng có viền dọc không bị xoay sai."""
        preprocessor = ImagePreprocessor()

        # Ảnh thẳng gồm nhiều dòng ngang + viền bảng dọc
        upright = np.full((400, 600), 255, dtype=np.uint8)
        for y in range(60, 340, 35):
            cv2.line(upright, (50, y), (550, y), 0, 2)
        cv2.line(upright, (40, 20), (40, 380), 0, 3)  # Viền dọc
        assert abs(preprocessor.detect_skew_angle(upright)) < 0.5

        # Xoay ảnh đi +3.0 độ rồi kiểm tra detect_skew_angle phát hiện lại ~ -3.0 độ (góc bù)
        rot_mat = cv2.getRotationMatrix2D((300, 200), 3.0, 1.0)
        tilted = cv2.warpAffine(upright, rot_mat, (600, 400), borderValue=255)
        detected = preprocessor.detect_skew_angle(tilted)
        assert 2.0 <= abs(detected) <= 4.0

    def test_strict_amount_context_repairs_ocr_o_to_zero_with_warning(self):
        """Chỉ sửa 'O'->'0' trong chuỗi số hàng nghìn khi strict_amount_context=True và luôn kèm cảnh báo."""
        # Mặc định strict_amount_context=False -> giữ nguyên AMBIGUOUS
        res_default = AccountingNumberNormalizer.parse("15O.000.000")
        assert res_default.is_valid is False
        assert res_default.status == NumberStatus.AMBIGUOUS

        # Khi nằm chắc chắn trong cột tiền (strict_amount_context=True) -> sửa kèm cảnh báo để đánh dấu NEEDS_REVIEW
        res_strict = AccountingNumberNormalizer.parse("15O.000.000", strict_amount_context=True)
        assert res_strict.is_valid is True
        assert res_strict.value == Decimal("150000000")
        assert any("nhiễu OCR" in w for w in res_strict.warnings)
