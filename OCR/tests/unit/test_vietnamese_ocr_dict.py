"""Unit tests cho từ điển khôi phục lỗi OCR tiếng Việt đọc thiếu chữ cái (VietnameseOCRDictionary)."""
import pytest

from src.domain.accounting.lexicon import FinancialLexiconCorrector
from src.domain.accounting.metadata_extractor import StatementMetadataExtractor
from src.domain.accounting.vas_registry import AgreementStatus, verify_code_label_agreement
from src.domain.accounting.vietnamese_ocr_dict import VietnameseOCRDictionary
from src.domain.models.line_item import AccountingStandard


class TestVietnameseOCRDictionary:
    """Kiểm thử khôi phục chữ bị OCR bỏ sót trên nhãn BCTC, tên công ty, tiêu đề và chân trang."""

    @pytest.mark.parametrize(
        "corrupted,expected",
        [
            # B01 — Tài sản
            ("TÀI SN", "TÀI SẢN"),
            ("Tài sn ngn hn", "Tài sản ngắn hạn"),
            ("Tin và các khon tương đưong tin", "Tiền và các khoản tương đương tiền"),
            ("Tin", "Tiền"),
            ("Các khon đu tư tài chính ngn hn", "Các khoản đầu tư tài chính ngắn hạn"),
            ("Đu tư nm gi đn ngày đáo hn", "Đầu tư nắm giữ đến ngày đáo hạn"),
            ("Các khon phi thu ngn hn", "Các khoản phải thu ngắn hạn"),
            ("Trå trưc cho ngưi bán", "Trả trước cho người bán"),
            ("D phng phi thu khó đòi", "Dự phòng phải thu khó đòi"),
            ("Hàng tn kho", "Hàng tồn kho"),
            ("D phòng gim giá hàng tn kho", "Dự phòng giảm giá hàng tồn kho"),
            ("Chi phí tr trưc ngăn hn", "Chi phí trả trước ngắn hạn"),
            ("Thu giá tr gia tăng đưc khu tr", "Thuế giá trị gia tăng được khấu trừ"),
            ("Tài sn c đnh hu hình", "Tài sản cố định hữu hình"),
            ("Tài sn c đnh vô hình", "Tài sản cố định vô hình"),
            ("Giá tr hao mòn lüy ké", "Giá trị hao mòn lũy kế"),
            ("Giá tr hao mn ly k", "Giá trị hao mòn lũy kế"),
            ("Bt đng sn đu tư", "Bất động sản đầu tư"),
            ("Tài sn d dang dài hn", "Tài sản dở dang dài hạn"),
            ("Xây dng cơ bn d dang", "Xây dựng cơ bản dở dang"),
            ("Các khon đu tưr tài chính dài hn", "Các khoản đầu tư tài chính dài hạn"),
            ("Đu tư vào các công ty liên doanh, liên kt", "Đầu tư vào công ty liên doanh, liên kết"),
            ("Đu tư góp vn vào các đơn v khác", "Đầu tư góp vốn vào đơn vị khác"),
            ("Tài sån thu thu nhp hoãn li", "Tài sản thuế thu nhập hoãn lại"),
            ("TÔNG TÀI SÅN (270 = 100 + 200)", "TỔNG TÀI SẢN (270 = 100 + 200)"),
            # B01 — Nợ phải trả & Vốn chủ sở hữu
            ("NGUN VÓN", "NGUỒN VỐN"),
            ("N PHI TRÅ (300 = 310 + 330)", "NỢ PHẢI TRẢ (300 = 310 + 330)"),
            ("N ngăn hn", "Nợ ngắn hạn"),
            ("Ngưi mua trå tin trưc", "Người mua trả tiền trước"),
            ("Thu phi np Ngân sách Nhà nưc", "Thuế phải nộp Ngân sách Nhà nước"),
            ("Phi trå ngưi lao đng", "Phải trả người lao động"),
            ("Doanh thu chưa thc hin ngn hn", "Doanh thu chưa thực hiện ngắn hạn"),
            ("D phng phåi trå ngn hn", "Dự phòng phải trả ngắn hạn"),
            ("Qu khen thưng và phúc li", "Quỹ khen thưởng và phúc lợi"),
            ("VÔN CH S HU (400 = 410)", "VỐN CHỦ SỞ HỮU (400 = 410)"),
            ("Thng đư vn c phn", "Thặng dư vốn cổ phần"),
            ("Qu dđu tư phát trin", "Quỹ đầu tư phát triển"),
            ("Li nhun sau thu chưa phân phi", "Lợi nhuận sau thuế chưa phân phối"),
            ("- LNST chua phân phi lūy k đn cui năm trưc", "- LNST chưa phân phối lũy kế đến cuối năm trước"),
            ("TNG NGUN VÓN", "TỔNG NGUỒN VỐN"),
            # B02 — Kết quả kinh doanh
            ("Doanh thu bán hàng và cung cp dch v", "Doanh thu bán hàng và cung cấp dịch vụ"),
            ("Các khon gim tr doanh thu", "Các khoản giảm trừ doanh thu"),
            ("Doanh thu thun v bán hàng và cung cp dch v", "Doanh thu thuần về bán hàng và cung cấp dịch vụ"),
            ("Giá vn hàng bán và dch v cung cp", "Giá vốn hàng bán và dịch vụ cung cấp"),
            ("Li nhun gp v bán hàng và cung cp dch v", "Lợi nhuận gộp về bán hàng và cung cấp dịch vụ"),
            ("Trong đó: Chi phi lãi vay", "Trong đó: Chi phí lãi vay"),
            ("Chi phí qun lý doanh nghip", "Chi phí quản lý doanh nghiệp"),
            ("Li nhun thun t hot đng kinh doanh", "Lợi nhuận thuần từ hoạt động kinh doanh"),
            ("Kt qu t hot đng khác (40 = 31 - 32)", "Kết quả từ hoạt động khác (40 = 31 - 32)"),
            ("Li nhun k toán trưc thu", "Lợi nhuận kế toán trước thuế"),
            ("Chi phí thu TNDN hin hành", "Chi phí thuế TNDN hiện hành"),
            ("Li ích thu TNDN hoãn li", "Lợi ích thuế TNDN hoãn lại"),
            ("Li nhun sau thu TNDN", "Lợi nhuận sau thuế TNDN"),
            # B03 — Lưu chuyển tiền tệ
            ("Báo cáo Iưru chuyn tin t riêng cho năm kt thc ngày 31 tháng 12 năm 2025", "Báo cáo lưu chuyển tiền tệ riêng cho năm kết thúc ngày 31 tháng 12 năm 2025"),
            ("(Phưong pháp gián tip)", "(Phương pháp gián tiếp)"),
            ("LUU CHUYN TIN TÙ HOT ĐNG KINH DOANH", "LƯU CHUYỂN TIỀN TỪ HOẠT ĐỘNG KINH DOANH"),
            ("Khu hao và phân b", "Khấu hao và phân bổ"),
            ("L/(lãi) chênh lch t giá do đánh giá li các khon mc tin t có gc ngoi t", "Lỗ/(lãi) chênh lệch tỷ giá do đánh giá lại các khoản mục tiền tệ có gốc ngoại tệ"),
            ("Thu nhp t c tc, lãi tin gi và lãi/l t hot đng đu tư khác", "Thu nhập từ cổ tức, lãi tiền gửi và lãi/lỗ từ hoạt động đầu tư khác"),
            ("Bin đng các khon phi thu", "Biến động các khoản phải thu"),
            ("Tin lăi vay đã tr", "Tiền lãi vay đã trả"),
            ("Thu thu nhp doanh nghip đã np", "Thuế thu nhập doanh nghiệp đã nộp"),
            ("Tin chi tin gi có kì hn", "Tiền chi tiền gửi có kỳ hạn"),
            ("Tin thu t tin gi có k hn", "Tiền thu từ tiền gửi có kỳ hạn"),
            ("Lưu chuyn tin thun tr hot đng du tu", "Lưu chuyển tiền thuần từ hoạt động đầu tư"),
            # Doanh nghiệp & siêu dữ liệu
            ("Công ty C phn Sa Vit Nam", "Công ty Cổ phần Sữa Việt Nam"),
            ("Ngân hàng Thưng mi C phn Ngoi thương Vit Nam", "Ngân hàng Thương mại Cổ phần Ngoại thương Việt Nam"),
            ("(Ban hành theo Thông tu s 200/2014/TT-BTC ngày 22 tháng 12 năm 2014 cůa B Tài chính)", "(Ban hành theo Thông tư số 200/2014/TT-BTC ngày 22 tháng 12 năm 2014 của Bộ Tài chính)"),
            ("K ton trung", "Kế toán trưởng"),
            ("Tng Gim đc", "Tổng giám đốc"),
        ],
    )
    def test_restore_dropped_characters_financial_phrases(self, corrupted: str, expected: str) -> None:
        assert VietnameseOCRDictionary.restore(corrupted, is_line_label=True) == expected

    @pytest.mark.parametrize(
        "clean_text",
        [
            "Doanh thu cho thuê kho bãi phụ trợ Tân Bình",
            "V. Đầu tư tài chính dài hạn",
            "Trong đó: Chi phí đi vay",
            "Khu công nghiệp Tân Tạo nhưng không phát sinh",
            "1.047.628.845.195",
            "(3.238.060.589)",
            "V.4(a)",
            "VI.10",
            "(100 = 110 + 120 + 130 + 140 + 150)",
        ],
    )
    def test_clean_text_and_numbers_untouched(self, clean_text: str) -> None:
        """Văn bản tiếng Việt sạch, số tiền, mã thuyết minh và công thức không bị biến dạng."""
        assert VietnameseOCRDictionary.restore(clean_text, is_line_label=True) == clean_text

    def test_integration_with_metadata_vas_and_lexicon(self) -> None:
        """Từ điển khôi phục hoạt động xuyên suốt: tên công ty, kiểm tra chéo mã VAS và hiệu đính nhãn."""
        page_text = (
            "Công ty C phn Sa Vit Nam\n"
            "Báo cáo Iưru chuyn tin t riêng cho năm kt thc ngày 31 tháng 12 năm 2025\n"
            "(Phưong pháp gián tip)\n"
        )
        assert StatementMetadataExtractor.detect_company_name(page_text) == "Công ty Cổ phần Sữa Việt Nam"
        assert StatementMetadataExtractor.detect_statement_type(page_text) == "cash_flow"

        # Đối chiếu đồng thuận VAS đạt điểm cao sau khi khôi phục chữ thiếu
        verdict = verify_code_label_agreement(
            raw_label="D phng gim giá hàng tn kho",
            item_code="149",
            statement="balance_sheet",
            standard=AccountingStandard.TT200_2014,
        )
        assert verdict.status == AgreementStatus.AGREED
        assert verdict.code_compatibility >= 0.95

        # 'Vn c phn' -> 'Vốn cổ phần' khớp chuẩn mã 411 (Vốn góp của chủ sở hữu), KHÔNG nhầm sang 412 (Thặng dư vốn cổ phần)
        verdict_411 = verify_code_label_agreement(
            raw_label="Vn c phn",
            item_code="411",
            statement="balance_sheet",
            standard=AccountingStandard.TT200_2014,
        )
        assert verdict_411.status == AgreementStatus.AGREED
        assert verdict_411.matched_spec is not None
        assert verdict_411.matched_spec.code == "411"

        # Nhãn B03 bị thiếu chữ cũng được khôi phục sạch trong correct_label_agnostic
        restored_cf, changed = FinancialLexiconCorrector.correct_label_agnostic(
            raw_label="Tin chi tin gi có kì hn",
            context="cash_flow",
        )
        assert changed is True
        assert restored_cf == "Tiền chi tiền gửi có kỳ hạn"
