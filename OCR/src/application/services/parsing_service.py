"""Dịch vụ trích xuất và ánh xạ ngữ nghĩa chỉ tiêu Báo cáo Tài chính (Thông tư 200/2014/TT-BTC).

Module này đóng vai trò phân tích cú pháp (parser) cấp ứng dụng (Application Layer),
chuyển đổi kết quả trích xuất văn bản OCR hoặc bảng biểu có cấu trúc thành mô hình thực thể
FinancialReport hoàn chỉnh, hỗ trợ nhận diện mẫu biểu BCTC, đơn vị tiền tệ, niên độ kế toán,
và thuật toán ánh xạ chỉ tiêu 3 cấp độ (Mã số -> Nhãn chuẩn -> Từ đồng nghĩa).
"""
from decimal import Decimal
import logging
import re
from typing import Any, Dict, List, Optional, Tuple, Union

from contextvars import ContextVar

from src.domain.accounting.standards import (
    code_for_label_correction,
    detect_accounting_standard,
    get_canonical_for_standard,
    infer_standard_from_codes,
)
from src.domain.accounting.canonical import (
    BALANCE_SHEET_CANONICAL,
    CASH_FLOW_CANONICAL,
    INCOME_STATEMENT_CANONICAL,
    GENERIC_FINANCIAL_WORDS,
)
from src.domain.accounting.cell_classifier import (
    CellValueClassifier,
    ResolvedRow,
    TableValueProfile,
)
from src.domain.accounting.lexicon import FinancialLexiconCorrector
from src.domain.accounting.metadata_extractor import (
    StatementMetadataExtractor,
    TableColumnSchema,
)
from src.domain.accounting.normalizer import AccountingNumberNormalizer, NumberStatus
from src.domain.accounting.statement_verifier import (
    StatementCandidatePool,
    StatementVerifier,
)
from src.domain.accounting.table_grid import (
    SpatialTableGridBuilder,
    TableGridResult,
)
from src.domain.accounting.vas_registry import (
    AgreementStatus,
    find_best_label_matches,
    verify_code_label_agreement,
)
from src.domain.models.bctc import (
    AccountingStandard,
    BalanceSheet,
    CashFlowStatement,
    FinancialReport,
    IncomeStatement,
)
from src.domain.models.line_item import (
    LineItem,
    MappingMethod,
    MappingStatus,
)
from src.domain.models.ocr import (
    DocumentExtractionResult,
    PageExtractionResult,
    PositionedToken,
)

logger = logging.getLogger(__name__)


# Chuẩn mực kế toán đang áp dụng cho lượt parse hiện tại (an toàn khi chạy đa luồng/đa request)
_CURRENT_STANDARD: ContextVar[AccountingStandard] = ContextVar(
    "current_accounting_standard", default=AccountingStandard.UNKNOWN
)

# Báo cáo lưu chuyển tiền tệ đang được dựng cho lượt parse hiện tại
_CURRENT_CASH_FLOW: ContextVar[Optional[CashFlowStatement]] = ContextVar("current_cash_flow", default=None)

# Bộ gom ứng viên cấp báo cáo (Lớp 4) và bộ đếm thứ tự dòng (an toàn đa luồng/đa request)
_CURRENT_POOLS: ContextVar[Optional[Dict[str, StatementCandidatePool]]] = ContextVar("current_candidate_pools", default=None)
_CURRENT_ROW_COUNTER: ContextVar[int] = ContextVar("current_row_counter", default=0)

# Các chỉ tiêu theo chuẩn kế toán VN (TT200/TT99/TT133) luôn có giá trị không âm.
# Nếu OCR nhận diện nhầm dấu ngoặc đơn bao quanh khiến giá trị bị âm, parser sẽ chuẩn hóa
# về số dương và ghi nhận cảnh báo kiểm toán (không áp dụng cho dự phòng, VCSH, lợi nhuận, LCTT).
NON_NEGATIVE_CANONICAL_KEYS = frozenset({
    "current_assets",
    "cash_and_equivalents",
    "short_term_investments",
    "trading_securities",
    "held_to_maturity_investments",
    "short_term_receivables",
    "trade_receivables",
    "inventory",
    "other_current_assets",
    "non_current_assets",
    "long_term_receivables",
    "fixed_assets",
    "long_term_investments",
    "total_assets",
    "liabilities",
    "current_liabilities",
    "trade_payables",
    "short_term_borrowings",
    "non_current_liabilities",
    "long_term_borrowings",
    "owners_capital",
    "total_equity_and_liabilities",
    "gross_revenue",
    "net_revenue",
    "cost_of_goods_sold",
    "financial_income",
    "other_income",
    "beginning_cash",
    "ending_cash",
})


class FinancialStatementParser:
    """Bộ phân tích cú pháp chuyển đổi tài liệu OCR/bảng biểu thành FinancialReport chuẩn hóa.

    Attributes:
        decimal_convention (str): Quy ước dấu phân cách số ("auto", "vietnamese", "international").
    """

    def __init__(self, decimal_convention: str = "auto") -> None:
        """Khởi tạo bộ phân tích cú pháp báo cáo tài chính.

        Args:
            decimal_convention (str): Quy ước dấu thập phân và hàng nghìn.
                Mặc định là "auto" để thuật toán tự động nhận diện dựa trên mật độ dấu.
        """
        self.decimal_convention: str = decimal_convention

    def parse(
        self,
        document_input: Union[DocumentExtractionResult, str, List[PageExtractionResult]],
        source_name: Optional[str] = None,
        force_standard: Optional[AccountingStandard] = None,
    ) -> FinancialReport:
        """Phân tích kết quả trích xuất thành FinancialReport (luôn dọn trạng thái chuẩn mực khi kết thúc).

        Xem `_parse_impl` để biết chi tiết thuật toán.
        """
        try:
            return self._parse_impl(document_input, source_name=source_name, force_standard=force_standard)
        finally:
            _CURRENT_STANDARD.set(AccountingStandard.UNKNOWN)
            _CURRENT_CASH_FLOW.set(None)
            _CURRENT_POOLS.set(None)
            _CURRENT_ROW_COUNTER.set(0)

    def _parse_impl(
        self,
        document_input: Union[DocumentExtractionResult, str, List[PageExtractionResult]],
        source_name: Optional[str] = None,
        force_standard: Optional[AccountingStandard] = None,
    ) -> FinancialReport:
        """Phân tích kết quả trích xuất tài liệu thành mô hình FinancialReport hoàn chỉnh.

        Hàm thực hiện quy trình 3 giai đoạn:
        1. Nhận diện siêu dữ liệu tài liệu (tên công ty, đơn vị tiền tệ, niên độ, ngày lập).
        2. Duyệt qua từng trang tài liệu, xác định ngữ cảnh báo cáo (Bảng cân đối kế toán hoặc
           Kết quả kinh doanh), bóc tách bảng cấu trúc (pdfplumber) hoặc dòng văn bản OCR/HTML.
        3. Tổng hợp các chỉ tiêu đã ánh xạ, chuẩn hóa niên độ và đối chiếu thời điểm báo cáo.

        Args:
            document_input (Union[DocumentExtractionResult, str, List[PageExtractionResult]]):
                Dữ liệu đầu vào từ OCR hoặc trích xuất PDF dạng chuỗi ký tự, danh sách trang
                hoặc đối tượng DocumentExtractionResult.
            source_name (Optional[str]): Tên định danh tài liệu nguồn (ví dụ: tên tệp PDF).

        Returns:
            FinancialReport: Báo cáo tài chính chứa Bảng cân đối kế toán và Báo cáo kết quả kinh doanh.
        """
        doc_name: str = source_name or "Financial Document"
        # Danh sách các trang cần xử lý: (số trang, text, tables, tokens có tọa độ, chiều rộng trang)
        pages_to_process: List[
            Tuple[int, str, List[List[List[Optional[str]]]], List[PositionedToken], Optional[float]]
        ] = []

        if isinstance(document_input, DocumentExtractionResult):
            doc_name = document_input.source_name
            for p in document_input.pages:
                pages_to_process.append((p.page_number, p.text, p.tables, p.tokens, p.page_width))
        elif isinstance(document_input, str):
            # Kiểm tra nếu chuỗi văn bản chứa phân cách trang chuẩn dạng ===== PAGE \d+ =====
            if re.search(r"=====\s*PAGE\s+\d+\s*=====", document_input):
                splits = re.split(r"=====\s*PAGE\s+(\d+)\s*=====", document_input)
                # splits[0] là header trước Trang 1; các phần tử tiếp theo là cặp (p_num, p_text)
                for i in range(1, len(splits), 2):
                    p_num = int(splits[i])
                    p_text = splits[i + 1]
                    pages_to_process.append((p_num, p_text, [], [], None))
            else:
                pages_to_process.append((1, document_input, [], [], None))
        elif isinstance(document_input, list):
            for p in document_input:
                pages_to_process.append((p.page_number, p.text, p.tables, p.tokens, p.page_width))

        balance_sheet = BalanceSheet()
        income_statement = IncomeStatement()
        cash_flow = CashFlowStatement()
        _CURRENT_CASH_FLOW.set(cash_flow)
        candidate_pools: Dict[str, StatementCandidatePool] = {
            "balance_sheet": StatementCandidatePool(statement="balance_sheet"),
            "income_statement": StatementCandidatePool(statement="income_statement"),
            "cash_flow": StatementCandidatePool(statement="cash_flow"),
        }
        _CURRENT_POOLS.set(candidate_pools)
        _CURRENT_ROW_COUNTER.set(0)

        # Bước 1: Trích xuất siêu dữ liệu toàn văn (đơn vị tính, năm tài chính, tên công ty, ngày tháng)
        full_text: str = "\n".join(text for _, text, _, _, _ in pages_to_process)
        detected_unit: str = self._detect_unit(full_text)
        company_name: Optional[str] = self._detect_company_name(full_text)
        detected_as_of_date, detected_year = self._detect_as_of_date(full_text)
        detected_period, is_year = self._detect_period_label(full_text)
        fiscal_year: Optional[int] = detected_year or is_year or self._detect_fiscal_year(full_text)

        balance_sheet.currency = detected_unit
        income_statement.currency = detected_unit
        cash_flow.currency = detected_unit

        # Nhận diện chế độ kế toán (TT99/TT200) để ánh xạ đúng mã số chỉ tiêu
        if force_standard is not None:
            standard, std_evidence = force_standard, {"forced": True}
        else:
            standard, std_evidence = detect_accounting_standard(full_text)
        token = _CURRENT_STANDARD.set(standard)

        # Bước 2: Duyệt từng trang và nhận diện ngữ cảnh báo cáo
        current_context: str = "unknown"
        column_schemas: Dict[str, TableColumnSchema] = {}

        for page_num, text, tables, tokens, page_width in pages_to_process:
            page_context = self._detect_statement_type(text)
            if page_context != "unknown":
                current_context = page_context
            # (Trang chứa chỉ tiêu được suy ra từ source_page của các dòng đã ánh xạ ở cuối hàm)

            # Nếu trang là Bảng cân đối kế toán, cập nhật ngày báo cáo và niên độ từ tiêu đề trang
            if current_context == "balance_sheet":
                page_date, page_year = self._detect_as_of_date(text)
                # Trang tiêu đề đầu tiên của báo cáo quyết định; trang sau (tiếp theo/thuyết minh) không được ghi đè
                if page_date and not balance_sheet.as_of_date:
                    balance_sheet.as_of_date = page_date
                    detected_as_of_date = page_date
                    if page_year:
                        fiscal_year = page_year
            elif current_context == "income_statement":
                page_period, page_is_year = self._detect_period_label(text)
                if page_period and not income_statement.period:
                    income_statement.period = page_period
                    detected_period = page_period
                if page_is_year and not fiscal_year:
                    fiscal_year = page_is_year

            # Phương pháp A: Xử lý bảng có cấu trúc nếu có sẵn (từ pdfplumber)
            if tables:
                for table in tables:
                    self._parse_raw_table(
                        table=table,
                        page_num=page_num,
                        context=current_context,
                        unit=detected_unit,
                        bs=balance_sheet,
                        is_=income_statement,
                        column_schemas=column_schemas,
                    )

            # Phương pháp B (Ưu tiên 2): Dựng lưới tọa độ X nếu trang có PositionedToken (Native/OCR/Hybrid)
            used_spatial_grid = False
            if tokens and current_context != "notes" and not tables and "<tr" not in text.lower():
                grid_result = SpatialTableGridBuilder.build(
                    tokens=tokens,
                    context=current_context,
                    page_width=page_width,
                    inherited_schema=column_schemas.get(current_context),
                )
                if grid_result.is_reliable and grid_result.schema is not None:
                    self._apply_detected_schema(
                        schema=grid_result.schema,
                        context=current_context,
                        bs=balance_sheet,
                        is_=income_statement,
                        column_schemas=column_schemas,
                    )
                    extracted_count = self._parse_spatial_grid(
                        grid_result=grid_result,
                        page_num=page_num,
                        context=current_context,
                        unit=detected_unit,
                        bs=balance_sheet,
                        is_=income_statement,
                    )
                    if extracted_count > 0:
                        used_spatial_grid = True

            # Phương pháp C (Fallback): Xử lý dòng văn bản thuần hoặc HTML <table> (kết hợp CellValueClassifier)
            if not used_spatial_grid:
                self._parse_text_lines_or_html(
                    text=text,
                    page_num=page_num,
                    context=current_context,
                    unit=detected_unit,
                    bs=balance_sheet,
                    is_=income_statement,
                    column_schemas=column_schemas,
                )

        # Lớp 4: Trọng tài cấp báo cáo (kiểm tra thứ tự mã đơn điệu, phân giải trùng nhãn & đẳng thức nội bộ)
        StatementVerifier.resolve(candidate_pools["balance_sheet"], balance_sheet, standard=standard)
        StatementVerifier.resolve(candidate_pools["income_statement"], income_statement, standard=standard)
        StatementVerifier.resolve(candidate_pools["cash_flow"], cash_flow, standard=standard)

        # Bước 3: Hoàn thiện thông tin ngày báo cáo và niên độ tài chính
        final_as_of: Optional[str] = balance_sheet.as_of_date or detected_as_of_date
        final_period: Optional[str] = income_statement.period or detected_period
        if not fiscal_year:
            if final_as_of:
                m_y = re.search(r"\b((?:19|20)\d{2})\b", final_as_of)
                if m_y:
                    fiscal_year = int(m_y.group(1))
            elif final_period:
                m_y = re.search(r"\b((?:19|20)\d{2})\b", final_period)
                if m_y:
                    fiscal_year = int(m_y.group(1))

        if not balance_sheet.as_of_date and final_as_of:
            balance_sheet.as_of_date = final_as_of
        if not income_statement.period and final_period:
            income_statement.period = final_period

        _CURRENT_STANDARD.reset(token)

        # Nếu văn bản không nêu rõ chuẩn mực, suy luận từ mã số Tổng cộng tài sản (270 vs 280)
        if standard == AccountingStandard.UNKNOWN and force_standard is None:
            ta = balance_sheet.items.get("total_assets")
            inferred = infer_standard_from_codes([ta.item_code] if ta and ta.item_code else [], [])
            if inferred != AccountingStandard.UNKNOWN:
                reparsed = self.parse(document_input, source_name=source_name, force_standard=inferred)
                reparsed.accounting_standard_evidence = {**std_evidence, "inferred_from": "total_assets_code"}
                return reparsed

        statement_pages = {
            "balance_sheet": self._pages_with_extracted_items(balance_sheet),
            "income_statement": self._pages_with_extracted_items(income_statement),
        }
        cf_pages = self._pages_with_extracted_items(cash_flow)
        if cf_pages:
            statement_pages["cash_flow"] = cf_pages

        return FinancialReport(
            accounting_standard=standard,
            accounting_standard_evidence=std_evidence,
            statement_pages=statement_pages,
            company_name=company_name,
            fiscal_year=fiscal_year,
            as_of_date=final_as_of,
            period=final_period,
            unit=detected_unit,
            source_document=doc_name,
            balance_sheet=balance_sheet,
            income_statement=income_statement,
            cash_flow_statement=cash_flow if cash_flow.items else None,
        )

    @staticmethod
    def _pages_with_extracted_items(statement: Any, max_pages: int = 6) -> List[int]:
        """Các trang thực sự cung cấp chỉ tiêu cho báo cáo (dùng để cắt ảnh bằng chứng).

        Giữ trang đóng góp đáng kể (>= 25% số chỉ tiêu của trang nhiều nhất và tối thiểu 3 chỉ tiêu, hoặc
        là trang duy nhất), loại các trang thuyết minh chỉ vô tình khớp 1-2 từ khóa.
        """
        counts: Dict[int, int] = {}
        for item in statement.items.values():
            if item.source_page:
                counts[item.source_page] = counts.get(item.source_page, 0) + 1
        if not counts:
            return []
        top = max(counts.values())
        keep = [pg for pg, c in counts.items() if c >= max(3, top * 0.25) or len(counts) == 1]
        if not keep:
            keep = [max(counts, key=counts.get)]
        return sorted(keep)[:max_pages]

    @staticmethod
    def _expand_cell_tokens(row_cells: List[str]) -> List[str]:
        """Tách các token trong ô khi nhiều cột hoặc số bị gộp chung vào một chuỗi ký tự.

        Args:
            row_cells (List[str]): Danh sách chuỗi các ô trong dòng.

        Returns:
            List[str]: Danh sách ô đã được tách rời hợp lệ.
        """
        expanded: List[str] = []
        for cell in row_cells:
            cell_str = cell.strip()
            if not cell_str:
                continue

            # Không tách nhỏ các ô đã xác định chắc chắn là tham chiếu thuyết minh (VD: '5, 6', 'TM 5', 'V.1, V.2')
            if CellValueClassifier.is_explicit_note_reference(cell_str):
                expanded.append(cell_str)
                continue

            # Ô toàn số tiền bị lẫn ký tự '=' do nhiễu OCR: bỏ '=' để tách số
            if "=" in cell_str and "+" not in cell_str and re.search(r"\d{1,3}(?:[.,]\d{3}){2,}", cell_str):
                cell_str = cell_str.replace("=", " ")
            # Các chuỗi công thức diễn giải (ví dụ: '100 = 110 + 120 + ...') không được tách nhỏ
            if any(op in cell_str for op in ["=", "+"]):
                expanded.append(cell_str)
                continue

            parts = [p.strip() for p in cell_str.split(" ") if p.strip()]
            if len(parts) == 1:
                glued = AccountingNumberNormalizer.split_glued_amounts(parts[0])
                if len(glued) > 1:
                    expanded.extend(glued)
                    continue
            if len(parts) > 1:
                # Tách các số bị dính liền nhau bên trong từng phần tử con (nếu có)
                unpacked_parts: List[str] = []
                for p in parts:
                    unpacked_parts.extend(AccountingNumberNormalizer.split_glued_amounts(p))
                parts = unpacked_parts
                # Kiểm tra từng phần xem có phải số tiền, mã số la mã hoặc mã số chỉ tiêu không
                is_num_or_code = [
                    bool(
                        re.fullmatch(r"\(?[\d.,]+[A-Za-z]?\)?", p)
                        or re.fullmatch(r"[IVXLCDM]+\.\d+.*", p, re.I)
                        or re.fullmatch(r"\d{2,3}", p)
                    )
                    for p in parts
                ]
                # Chỉ tách nếu tất cả phần đều là số/mã, hoặc cụm 2-3 phần tử gồm mã số + số tiền
                if all(is_num_or_code) or (len(parts) <= 3 and is_num_or_code[0] and is_num_or_code[1]):
                    expanded.extend(parts)
                    continue
            expanded.append(cell_str)
        return expanded

    @staticmethod
    def _extract_html_row_cells(tr_content: str) -> List[str]:
        """Tách các ô <td>/<th> trong một hàng HTML và giữ nguyên vị trí cột kể cả colspan."""
        cells: List[str] = []
        for attrs, inner in re.findall(r"<t[dh]([^>]*)>(.*?)</t[dh]>", tr_content, flags=re.IGNORECASE | re.DOTALL):
            clean = re.sub(r"<[^>]+>", "", inner).strip()
            m_span = re.search(r'colspan\s*=\s*["\']?(\d+)', attrs, flags=re.IGNORECASE)
            span = max(1, int(m_span.group(1))) if m_span else 1
            cells.append(clean)
            for _ in range(span - 1):
                cells.append("")
        return cells

    def _apply_detected_schema(
        self,
        schema: TableColumnSchema,
        context: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
        column_schemas: Dict[str, TableColumnSchema],
    ) -> None:
        """Lưu sơ đồ cột đã phát hiện và cập nhật tiêu đề kỳ báo cáo tương ứng."""
        existing = column_schemas.get(context)
        if existing is not None and not existing.has_period_columns() and schema.has_period_columns():
            merged = existing.merge_with(schema)
        elif schema.has_period_columns() or existing is None:
            merged = schema
        else:
            merged = existing

        column_schemas[context] = merged

        if merged.current_header:
            if context == "balance_sheet" and not bs.current_period_name:
                bs.current_period_name = merged.current_header
                bs.previous_period_name = merged.previous_header
                if not bs.as_of_date and re.fullmatch(r"\d{2}/\d{2}/\d{4}", merged.current_header):
                    bs.as_of_date = merged.current_header
            elif context == "income_statement" and not is_.current_period_name:
                is_.current_period_name = merged.current_header
                is_.previous_period_name = merged.previous_header

    def _update_column_schema(
        self,
        row_cells: List[str],
        context: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
        column_schemas: Dict[str, TableColumnSchema],
    ) -> bool:
        """Nhận diện dòng tiêu đề bảng để cập nhật sơ đồ vị trí cột động và tên kỳ báo cáo.

        Returns:
            bool: True nếu dòng hiện tại là dòng tiêu đề cột bảng (không phải dòng dữ liệu).
        """
        detected = StatementMetadataExtractor.detect_column_schema(row_cells, context)
        if detected is None:
            return False

        self._apply_detected_schema(detected, context, bs, is_, column_schemas)
        return True

    @staticmethod
    def _is_likely_bilingual_subtitle(text: str, prev_row_had_data: bool) -> bool:
        """Nhận diện dòng phụ đề tiếng Anh (song ngữ) ngay dưới dòng dữ liệu tiếng Việt."""
        if not prev_row_had_data:
            return False
        clean = text.strip()
        if not clean or len(clean) > 120:
            return False
        # Không có dấu tiếng Việt (thuần ASCII) và chứa chữ cái tiếng Anh
        has_vi_accents = clean.lower() != AccountingNumberNormalizer.strip_accents(clean)
        if has_vi_accents:
            return False
        return bool(re.search(r"[A-Za-z]{3,}", clean))

    @staticmethod
    def _is_non_continuable_heading(text: str) -> bool:
        """Nhận diện tiêu đề mục cha / dòng không được nối vào `pending_label` của dòng dữ liệu kế tiếp."""
        clean = text.strip()
        if not clean:
            return True
        restored = FinancialLexiconCorrector.restore_dropped_chars(clean, is_line_label=True)
        u = AccountingNumberNormalizer.strip_accents(restored).upper()
        # Tiêu đề phần bảng độc lập ('TÀI SẢN', 'NGUỒN VỐN') không phải tiền tố của dòng chỉ tiêu kế tiếp
        if u in {"TAI SAN", "NGUON VON", "ASSETS", "RESOURCES", "EQUITY AND LIABILITIES"}:
            return True
        # Tiêu đề phân mục lớn kiểu "A. TÀI SẢN NGẮN HẠN", "B - TÀI SẢN DÀI HẠN", "I. TIỀN..." (khi không có số)
        if re.match(r"^[A-D][\.\-\:\s]+(?:TAI SAN|NGUON VON|NO PHAI TRA|VON CHU SO HUU)", u):
            return True
        if re.match(r"^PHAN\s+[IVX0-9]+", u):
            return True
        if StatementMetadataExtractor.is_statement_footer_line(restored):
            return True
        if re.search(r"BÁO CÁO|BẢNG CÂN ĐỐI|MẪU SỐ|NGÀY \d|ĐƠN VỊ TÍNH|Trang \d", restored, re.I):
            return True
        return False

    def _parse_spatial_grid(
        self,
        grid_result: TableGridResult,
        page_num: int,
        context: str,
        unit: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
    ) -> int:
        """Phân tích ma trận lưới tọa độ X (Tầng 1) qua bộ phân loại ngữ nghĩa giá trị (Tầng 2).

        Returns:
            int: Số dòng chỉ tiêu đã trích xuất thành công từ lưới.
        """
        schema = grid_result.schema
        if schema is None or not grid_result.rows:
            return 0

        standard = _CURRENT_STANDARD.get()
        data_rows = [r for r in grid_result.rows if not r.is_header and not r.is_col_index_row]
        profile = TableValueProfile.from_rows(
            rows=[r.texts() for r in data_rows],
            unit=unit,
            schema=schema,
        )

        row_heights = [max(1.0, r.y1 - r.y0) for r in data_rows if r.y1 > r.y0]
        med_row_h = sorted(row_heights)[len(row_heights) // 2] if row_heights else 12.0

        extracted_count = 0
        pending_label = ""
        pending_y1: Optional[float] = None
        prev_row_had_data = False

        for row in data_rows:
            row_joined = " ".join(c.text.strip() for c in row.cells if c.text.strip())
            if extracted_count > 0 and StatementMetadataExtractor.is_statement_footer_line(row_joined):
                break

            resolved = CellValueClassifier.resolve_grid_row(
                row=row,
                schema=schema,
                profile=profile,
                context=context,
                standard=standard,
                decimal_convention=self.decimal_convention,
                pending_label=pending_label,
            )

            if resolved is None:
                # Kiểm tra dòng chỉ chứa nhãn bị xuống dòng (không có số tiền ở cột kỳ)
                lbl_text = (
                    row.cells[schema.label_col].text.strip()
                    if (schema.label_col is not None and schema.label_col < len(row.cells))
                    else ""
                )
                other_non_empty = any(
                    c.text.strip() for idx, c in enumerate(row.cells) if idx != schema.label_col
                )
                if (
                    lbl_text
                    and not other_non_empty
                    and len(lbl_text) < 120
                    and not self._is_non_continuable_heading(lbl_text)
                ):
                    if not self._is_likely_bilingual_subtitle(lbl_text, prev_row_had_data):
                        if pending_label and pending_y1 is not None and (row.y0 - pending_y1) > max(18.0, med_row_h * 1.8):
                            pending_label = lbl_text
                        else:
                            pending_label = f"{pending_label} {lbl_text}".strip() if pending_label else lbl_text
                        pending_y1 = row.y1
                else:
                    pending_label = ""
                    pending_y1 = None
                prev_row_had_data = False
                continue

            raw_label = resolved.raw_label
            if pending_label:
                if pending_y1 is None or (row.y0 - pending_y1) <= max(18.0, med_row_h * 1.8):
                    raw_label = f"{pending_label} {raw_label}".strip()
                pending_label = ""
                pending_y1 = None

            if not raw_label or raw_label.lower() in {"chỉ tiêu", "chi tieu", "tài sản", "nguồn vốn", "mã số"}:
                prev_row_had_data = False
                continue

            self._finalize_and_store_item(
                raw_label=raw_label,
                item_code=resolved.item_code,
                cur_val=resolved.current_value,
                prev_val=resolved.previous_value,
                unit=unit,
                page_num=page_num,
                context=context,
                bs=bs,
                is_=is_,
                ocr_confidence=resolved.ocr_confidence,
                is_ambiguous=resolved.is_ambiguous,
                confidence_penalty=resolved.confidence_penalty,
                extra_warnings=resolved.warnings,
            )
            extracted_count += 1
            prev_row_had_data = True

        return extracted_count

    def _parse_text_lines_or_html(
        self,
        text: str,
        page_num: int,
        context: str,
        unit: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
        column_schemas: Optional[Dict[str, TableColumnSchema]] = None,
    ) -> None:
        """Phân tích các dòng văn bản thô hoặc các hàng HTML <table> nhúng trong text trang.

        Args:
            text (str): Toàn bộ văn bản trang.
            page_num (int): Số thứ tự trang hiện tại.
            context (str): Ngữ cảnh loại báo cáo ("balance_sheet", "income_statement", v.v.).
            unit (str): Đơn vị tiền tệ tính toán ("VND", "USD", v.v.).
            bs (BalanceSheet): Đối tượng Bảng cân đối kế toán đang ghi nhận.
            is_ (IncomeStatement): Đối tượng Báo cáo kết quả kinh doanh đang ghi nhận.
            column_schemas (Optional[Dict[str, TableColumnSchema]]): Bộ nhớ sơ đồ cột động theo ngữ cảnh.
        """
        schemas = column_schemas if column_schemas is not None else {}

        # 1. Kiểm tra cấu trúc hàng bảng HTML: <tr><td>...</td></tr>
        tr_matches = re.findall(r"<tr[^>]*>(.*?)</tr>", text, flags=re.IGNORECASE | re.DOTALL)
        if tr_matches:
            html_rows = [self._extract_html_row_cells(tr_content) for tr_content in tr_matches]
            html_rows = [r for r in html_rows if any(r)]
            profile = TableValueProfile.from_rows(html_rows, unit=unit, schema=schemas.get(context))
            for clean_tds in html_rows:
                if self._update_column_schema(clean_tds, context, bs, is_, schemas):
                    continue
                self._process_row_tokens(
                    clean_tds,
                    page_num,
                    context,
                    unit,
                    bs,
                    is_,
                    schema=schemas.get(context),
                    is_structured=True,
                    profile=profile,
                )
            return

        # 2. Xử lý các dòng văn bản phân cách bởi khoảng trắng hoặc tab
        lines = text.splitlines()
        tokenized_lines: List[Tuple[str, List[str], List[str]]] = []
        for raw_line in lines:
            line = raw_line.strip()
            if not line:
                continue
            tokens = [t.strip() for t in re.split(r"\t+|\s{2,}", line) if t.strip()]
            if not tokens:
                continue
            expanded = self._expand_cell_tokens(tokens)
            tokenized_lines.append((line, tokens, expanded))

        profile = TableValueProfile.from_rows(
            [exp for _, _, exp in tokenized_lines],
            unit=unit,
            schema=schemas.get(context),
        )

        pending_label: str = ""
        prev_row_had_data: bool = False
        seen_data_rows: int = 0
        for line, tokens, expanded_tokens in tokenized_lines:
            # Dừng bóc tách nếu gặp khối chữ ký cuối báo cáo sau khi đã đọc dữ liệu
            if seen_data_rows > 0 and StatementMetadataExtractor.is_statement_footer_line(line):
                break

            # Kiểm tra dòng tiêu đề cột bảng trước khi tách token (giữ nguyên cụm như 'Số cuối năm')
            if self._update_column_schema(tokens, context, bs, is_, schemas):
                pending_label = ""
                prev_row_had_data = False
                continue

            # Kiểm tra lại trên expanded_tokens đề phòng tiêu đề bị dính vào cùng 1 ô
            if expanded_tokens != tokens and self._update_column_schema(expanded_tokens, context, bs, is_, schemas):
                pending_label = ""
                prev_row_had_data = False
                continue

            # Kiểm tra dòng có chứa số liệu tài chính không (kiểm tra tất cả cột để hỗ trợ đảo vị trí cột)
            has_numbers = False
            for idx, tok in enumerate(expanded_tokens):
                # Bỏ qua số thứ tự đơn lẻ ở đầu dòng nếu chỉ có 1 token
                if idx == 0 and len(expanded_tokens) == 1:
                    continue
                if CellValueClassifier.is_note_reference(tok, profile=profile):
                    continue
                res = AccountingNumberNormalizer.parse(
                    tok, decimal_convention=self.decimal_convention, unit=unit
                )
                if res.is_valid and res.value is not None:
                    # Tránh nhầm dòng chỉ có 1 mã/số đầu dòng mà không có số tiền nào khác
                    if idx == 0 and re.fullmatch(r"\d{1,3}", tok.strip()) and len(expanded_tokens) <= 2:
                        continue
                    has_numbers = True
                    break

            if not has_numbers:
                # Dòng tên chỉ tiêu bị xuống dòng (ví dụ: "Dự phòng giảm giá chứng khoán...")
                if (
                    len(line) < 120
                    and not self._is_non_continuable_heading(line)
                    and not self._is_likely_bilingual_subtitle(line, prev_row_had_data)
                ):
                    pending_label = line
                else:
                    pending_label = ""
                prev_row_had_data = False
                continue

            # Nối nhãn bị ngắt từ dòng trước vào đúng cột nhãn hiện tại
            if pending_label:
                active_schema = schemas.get(context)
                l_idx = self._find_label_index(expanded_tokens, active_schema, unit, profile=profile)
                if l_idx is None:
                    l_idx = 0
                expanded_tokens = list(expanded_tokens)
                expanded_tokens[l_idx] = f"{pending_label} {expanded_tokens[l_idx]}".strip()
                pending_label = ""

            if len(expanded_tokens) >= 2:
                self._process_row_tokens(
                    expanded_tokens,
                    page_num,
                    context,
                    unit,
                    bs,
                    is_,
                    schema=schemas.get(context),
                    is_structured=False,
                    profile=profile,
                )
                prev_row_had_data = True
                seen_data_rows += 1

    def _parse_raw_table(
        self,
        table: List[List[Optional[str]]],
        page_num: int,
        context: str,
        unit: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
        column_schemas: Optional[Dict[str, TableColumnSchema]] = None,
    ) -> None:
        """Phân tích ma trận 2 chiều các ô bảng biểu do thư viện trích xuất (pdfplumber).

        Args:
            table (List[List[Optional[str]]]): Ma trận các dòng và cột trong bảng.
            page_num (int): Số trang chứa bảng.
            context (str): Ngữ cảnh báo cáo hiện tại.
            unit (str): Đơn vị tiền tệ.
            bs (BalanceSheet): Bảng cân đối kế toán đang ghi nhận.
            is_ (IncomeStatement): Báo cáo kết quả kinh doanh đang ghi nhận.
            column_schemas (Optional[Dict[str, TableColumnSchema]]): Bộ nhớ sơ đồ cột động theo ngữ cảnh.
        """
        schemas = column_schemas if column_schemas is not None else {}
        clean_rows: List[List[str]] = []
        for row in table:
            if not row:
                continue
            clean_row = [str(cell).strip() if cell is not None else "" for cell in row]
            if any(clean_row):
                clean_rows.append(clean_row)

        profile = TableValueProfile.from_rows(clean_rows, unit=unit, schema=schemas.get(context))

        for clean_row in clean_rows:
            if self._update_column_schema(clean_row, context, bs, is_, schemas):
                continue

            self._process_row_tokens(
                clean_row,
                page_num,
                context,
                unit,
                bs,
                is_,
                schema=schemas.get(context),
                is_structured=True,
                profile=profile,
            )

    @staticmethod
    def _is_note_reference(
        text: str,
        profile: Optional[TableValueProfile] = None,
        in_note_col: bool = False,
    ) -> bool:
        """Kiểm tra chuỗi có phải tham chiếu thuyết minh (VD: V.1, VI.3(a), 4.1, 5.2a, TM 5) không."""
        return CellValueClassifier.is_note_reference(text, profile=profile, in_note_col=in_note_col)

    def _find_label_index(
        self,
        row_cells: List[str],
        schema: Optional[TableColumnSchema],
        unit: str,
        profile: Optional[TableValueProfile] = None,
    ) -> Optional[int]:
        """Xác định chỉ số cột chứa tên chỉ tiêu bất kể vị trí cột trong dòng."""
        if not row_cells:
            return None

        # Nếu sơ đồ cột chỉ định rõ label_col và ô tại đó là văn bản hợp lệ
        if (
            schema is not None
            and schema.label_col is not None
            and schema.label_col < len(row_cells)
            and len(row_cells) == schema.num_cols
        ):
            cand = row_cells[schema.label_col].strip()
            if cand and re.search(r"[A-Za-zÀ-ỹ]{2,}", cand) and not self._is_note_reference(cand, profile=profile):
                return schema.label_col

        # Tìm các ô ứng viên là nhãn chữ (không phải số, không phải mã số 2-3 chữ số, không phải thuyết minh)
        candidates: List[Tuple[int, int]] = []
        for idx, cell in enumerate(row_cells):
            c = cell.strip()
            if not c or len(c) <= 1:
                continue
            if re.fullmatch(r"\d{1,3}[a-z]?", c, re.I):
                continue
            if self._is_note_reference(c, profile=profile):
                continue
            if re.fullmatch(r"(\d{2,3}[a-z]?)\s+[IVXLCDM]+\.\d+.*", c, re.I):
                continue
            res = AccountingNumberNormalizer.parse(c, decimal_convention=self.decimal_convention, unit=unit)
            if res.is_valid:
                continue
            if re.search(r"[A-Za-zÀ-ỹ]{2,}", c):
                candidates.append((idx, len(c)))

        if not candidates:
            # Dự phòng hành vi cũ
            if len(row_cells[0]) <= 3 and len(row_cells) > 1 and len(row_cells[1]) > 3:
                return 1
            return 0

        # Ưu tiên ô văn bản dài nhất (tên chỉ tiêu luôn dài hơn mã số / thuyết minh / ký hiệu mục)
        candidates.sort(key=lambda pair: pair[1], reverse=True)
        return candidates[0][0]

    @staticmethod
    def _extract_code_from_cell(cell_text: str) -> Optional[str]:
        """Trích xuất mã số chỉ tiêu (VD: '100', '01', '420a') từ một ô bảng."""
        c = cell_text.strip()
        if not c:
            return None
        if re.fullmatch(r"\d{2,3}[a-z]?", c, re.I):
            return c
        m = re.fullmatch(r"(\d{2,3}[a-z]?)\s+([A-Za-z0-9_(). -]+)", c, re.I)
        if m:
            return m.group(1)
        return None

    @staticmethod
    def _apply_sign_guard(item: LineItem) -> LineItem:
        """Chuẩn hóa dấu cho các chỉ tiêu không thể âm theo chuẩn kế toán VN."""
        if item.canonical_key not in NON_NEGATIVE_CANONICAL_KEYS:
            return item
        if item.current_period_value is not None and item.current_period_value < 0:
            item.current_period_value = abs(item.current_period_value)
            item.warnings.append(
                f"Chỉ tiêu '{item.normalized_label}' không thể âm theo chuẩn kế toán; "
                "đã chuẩn hóa giá trị kỳ hiện tại từ âm sang dương"
            )
        if item.previous_period_value is not None and item.previous_period_value < 0:
            item.previous_period_value = abs(item.previous_period_value)
            item.warnings.append(
                f"Chỉ tiêu '{item.normalized_label}' không thể âm theo chuẩn kế toán; "
                "đã chuẩn hóa giá trị kỳ trước từ âm sang dương"
            )
        return item

    def _process_row_tokens(
        self,
        row_cells: List[str],
        page_num: int,
        context: str,
        unit: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
        schema: Optional[TableColumnSchema] = None,
        is_structured: bool = False,
        profile: Optional[TableValueProfile] = None,
    ) -> None:
        """Phân tích các token của một dòng để nhận diện nhãn chỉ tiêu, mã số và giá trị số.

        Hỗ trợ 2 chế độ:
        1. Bảng có cấu trúc (pdfplumber/HTML) khớp sơ đồ cột động: đọc chính xác theo chỉ số cột
           (bảo toàn ô trống, không bị trôi số kỳ trước sang kỳ hiện tại) kết hợp kiểm tra ngữ nghĩa.
        2. Dòng văn bản OCR/tab hoặc hàng không khớp số cột: phân loại vai trò token qua
           CellValueClassifier (chống nhầm thuyết minh thành mã số/tiền) và ánh xạ đúng thứ tự kỳ.
        """
        if not row_cells or len(row_cells) < 2:
            return

        # Không bóc tách chỉ tiêu từ phần Thuyết minh BCTC (Mẫu B 09 - DN)
        if context == "notes":
            return

        standard = _CURRENT_STANDARD.get()
        eff_profile = profile or TableValueProfile.from_rows([row_cells], unit=unit, schema=schema)

        raw_label: str = ""
        item_code: Optional[str] = None
        cur_val: Optional[Decimal] = None
        prev_val: Optional[Decimal] = None
        used_structured_schema = False
        is_ambiguous = False
        extra_warnings: List[str] = []

        # Chế độ 1: Bảng có cấu trúc với sơ đồ cột chính xác (giữ nguyên ô trống)
        if is_structured and schema is not None and schema.current_col is not None:
            needed_cols = [
                c for c in (schema.label_col, schema.code_col, schema.current_col, schema.previous_col)
                if c is not None
            ]
            if needed_cols and len(row_cells) >= max(needed_cols) + 1:
                cur_cell = row_cells[schema.current_col].strip()
                prev_cell = row_cells[schema.previous_col].strip() if schema.previous_col is not None else ""
                # Nếu một ô kỳ chứa nhiều số bị gộp bằng khoảng trắng và ô kia trống, chuyển sang chế độ token
                cur_expanded = self._expand_cell_tokens([cur_cell]) if cur_cell else []
                prev_expanded = self._expand_cell_tokens([prev_cell]) if prev_cell else []
                merged_in_single_cell = (len(cur_expanded) > 1 and not prev_cell) or (len(prev_expanded) > 1 and not cur_cell)

                if not merged_in_single_cell:
                    if cur_cell:
                        cur_val, cw, ca = CellValueClassifier._parse_amount_cell(
                            cur_cell, "kỳ hiện tại", eff_profile, self.decimal_convention
                        )
                        extra_warnings.extend(cw)
                        is_ambiguous = is_ambiguous or ca
                    if prev_cell:
                        prev_val, pw, pa = CellValueClassifier._parse_amount_cell(
                            prev_cell, "kỳ trước", eff_profile, self.decimal_convention
                        )
                        extra_warnings.extend(pw)
                        is_ambiguous = is_ambiguous or pa

                    if cur_val is not None or prev_val is not None:
                        used_structured_schema = True
                        if schema.label_col is not None:
                            # Hỗ trợ bảng HTML có tiêu đề Chỉ tiêu/Tài sản vắt ngang colspan="2"
                            # (cột 0 chứa ký hiệu mục 'A', 'I', 'IV', '1'; cột 1 chứa tên chỉ tiêu thật)
                            lbl_parts: List[str] = []
                            base_lbl = row_cells[schema.label_col].strip()
                            if base_lbl:
                                lbl_parts.append(base_lbl)
                            next_col = schema.label_col + 1
                            if (
                                next_col < len(row_cells)
                                and schema.role_of_col(next_col) == "unknown"
                                and row_cells[next_col].strip()
                                and not CellValueClassifier.is_explicit_note_reference(row_cells[next_col].strip())
                                and re.search(r"[A-Za-zÀ-ỹ]{2,}", row_cells[next_col].strip())
                            ):
                                lbl_parts.append(row_cells[next_col].strip())
                            if lbl_parts:
                                raw_label = " ".join(lbl_parts).strip()
                            else:
                                l_idx = self._find_label_index(row_cells, schema, unit, profile=eff_profile)
                                raw_label = row_cells[l_idx].strip() if l_idx is not None else ""
                        else:
                            l_idx = self._find_label_index(row_cells, schema, unit, profile=eff_profile)
                            raw_label = row_cells[l_idx].strip() if l_idx is not None else ""

                        if schema.code_col is not None:
                            raw_code = row_cells[schema.code_col].strip()
                            if raw_code and not CellValueClassifier.is_explicit_note_reference(raw_code):
                                cand_code = self._extract_code_from_cell(raw_code)
                                if cand_code and not (
                                    not CellValueClassifier.is_valid_item_code(cand_code, context, standard)
                                    and re.fullmatch(r"[1-9]\d?", cand_code)
                                ):
                                    item_code = cand_code

        # Chế độ 2: Phân tích theo token (OCR, văn bản phân cách tab, hoặc bảng chưa có sơ đồ cột khớp)
        if not used_structured_schema:
            expanded_cells = self._expand_cell_tokens(row_cells)
            if not expanded_cells or len(expanded_cells) < 2:
                return

            label_idx = self._find_label_index(expanded_cells, schema, unit, profile=eff_profile)
            if label_idx is None:
                return

            raw_label = expanded_cells[label_idx]
            if not raw_label or raw_label.lower() in {"chỉ tiêu", "chi tieu", "tài sản", "nguồn vốn", "mã số"}:
                return

            # Nếu header xác nhận rõ không có cột Mã số, không tự động lấy số 2-3 chữ số làm mã chỉ tiêu
            allow_code_detection = not (
                schema is not None
                and schema.has_period_columns()
                and schema.label_col is not None
                and schema.code_col is None
            )

            item_code, _, number_values, is_ambiguous, cls_warnings = (
                CellValueClassifier.classify_non_label_tokens(
                    expanded_cells=expanded_cells,
                    label_idx=label_idx,
                    raw_label=raw_label,
                    schema=schema,
                    profile=eff_profile,
                    context=context,
                    standard=standard,
                    decimal_convention=self.decimal_convention,
                    allow_code_detection=allow_code_detection,
                )
            )
            extra_warnings.extend(cls_warnings)

            if not number_values:
                return

            # Ánh xạ giá trị số vào kỳ hiện tại / kỳ trước theo sơ đồ cột động
            if schema is not None and schema.has_period_columns():
                c_pos = schema.current_num_pos
                p_pos = schema.previous_num_pos
                max_needed = max([p for p in (c_pos, p_pos) if p is not None], default=0)
                if len(number_values) > max_needed:
                    cur_val = number_values[c_pos]
                    prev_val = number_values[p_pos] if p_pos is not None else None
                elif len(number_values) == 2 and p_pos is not None:
                    if c_pos > p_pos:
                        prev_val, cur_val = number_values[0], number_values[1]
                    else:
                        cur_val, prev_val = number_values[0], number_values[1]
                elif len(number_values) == 1:
                    cur_val = number_values[0]
                    prev_val = None
            else:
                cur_val = number_values[0] if len(number_values) > 0 else None
                prev_val = number_values[1] if len(number_values) > 1 else None

        if not raw_label or raw_label.lower() in {"chỉ tiêu", "chi tieu", "tài sản", "nguồn vốn", "mã số"}:
            return

        self._finalize_and_store_item(
            raw_label=raw_label,
            item_code=item_code,
            cur_val=cur_val,
            prev_val=prev_val,
            unit=unit,
            page_num=page_num,
            context=context,
            bs=bs,
            is_=is_,
            ocr_confidence=None,
            is_ambiguous=is_ambiguous,
            confidence_penalty=0.25 if is_ambiguous else 0.0,
            extra_warnings=extra_warnings,
        )

    def _finalize_and_store_item(
        self,
        raw_label: str,
        item_code: Optional[str],
        cur_val: Optional[Decimal],
        prev_val: Optional[Decimal],
        unit: str,
        page_num: int,
        context: str,
        bs: BalanceSheet,
        is_: IncomeStatement,
        ocr_confidence: Optional[float] = None,
        is_ambiguous: bool = False,
        confidence_penalty: float = 0.0,
        extra_warnings: Optional[List[str]] = None,
    ) -> None:
        """Làm sạch nhãn, hiệu đính chính tả, ánh xạ chỉ tiêu, áp dụng cảnh báo mơ hồ và lưu vào báo cáo."""
        # Nếu mã số chưa tách được, kiểm tra mã số dính ở cuối nhãn (ví dụ: công thức kèm mã)
        if item_code is None:
            trailing_match = re.search(r"\b(\d{2,3}[a-z]?)\b\s*$", raw_label, re.I)
            if trailing_match and ("=" in raw_label or any(op in raw_label for op in ["+", "-"])):
                item_code = trailing_match.group(1).strip()
                raw_label = raw_label[:trailing_match.start(1)].strip()

        # Loại bỏ các biểu thức công thức như (100 = 110 + 120...) hoặc {30 = 20 + ...} và nhiễu dấu giáp lai đầu dòng
        while re.search(r"\{[^{}]*\}|\([^()]*\)", raw_label):
            raw_label = re.sub(r"\{[^{}]*\}|\([^()]*\)", "", raw_label).strip()
        raw_label = re.sub(r"\(mang sang trang sau\)|\(mang t trang trưc\)", "", raw_label, flags=re.I).strip()
        raw_label = re.sub(r"^0\d{2}\s*[-–—]\s*", "", raw_label).strip()

        # Sửa lỗi chính tả thuần theo nhãn (KHÔNG định kiến theo item_code chưa xác thực)
        original_label = raw_label  # nhãn đúng như trên tài liệu, luôn trả về nguyên văn trong `raw_label`
        corrected_label, is_corrected = FinancialLexiconCorrector.correct_label_agnostic(
            raw_label=raw_label,
            context=context,
            standard=_CURRENT_STANDARD.get(),
        )
        display_label = corrected_label if is_corrected else raw_label

        # Thực hiện ánh xạ ngữ nghĩa chỉ tiêu (Semantic Mapping)
        line_item = self.map_line_item(
            raw_label=display_label,
            item_code=item_code,
            cur_val=cur_val,
            prev_val=prev_val,
            unit=unit,
            source_page=page_num,
            context=context,
            ocr_confidence=ocr_confidence,
        )
        if is_corrected:
            line_item.raw_label = original_label

        if extra_warnings:
            line_item.warnings.extend(extra_warnings)
        if is_ambiguous:
            line_item.confidence_score = round(max(0.0, min(0.75, line_item.confidence_score - confidence_penalty)), 4)
            if line_item.mapping_status == MappingStatus.MAPPED:
                line_item.mapping_status = MappingStatus.NEEDS_REVIEW
            line_item.row_consistency = min(line_item.row_consistency or 1.0, 0.65)

        # Gán chỉ tiêu vào bộ gom ứng viên cấp báo cáo (Lớp 4) để trọng tài toàn bảng
        pools = _CURRENT_POOLS.get()
        if pools is not None:
            row_idx = _CURRENT_ROW_COUNTER.get() + 1
            _CURRENT_ROW_COUNTER.set(row_idx)
            if context == "cash_flow":
                pools["cash_flow"].add(line_item, row_order=row_idx)
            elif line_item.canonical_key in BALANCE_SHEET_CANONICAL:
                pools["balance_sheet"].add(line_item, row_order=row_idx)
            elif line_item.canonical_key in INCOME_STATEMENT_CANONICAL:
                pools["income_statement"].add(line_item, row_order=row_idx)
            elif context == "income_statement":
                pools["income_statement"].add(line_item, row_order=row_idx)
            else:
                pools["balance_sheet"].add(line_item, row_order=row_idx)
            return

        # Dự phòng khi caller gọi trực tiếp _finalize_and_store_item ngoài luồng parse()
        cf = _CURRENT_CASH_FLOW.get()
        if context == "cash_flow" and cf is not None:
            existing = cf.items.get(line_item.canonical_key) if line_item.canonical_key else None
            if line_item.canonical_key and (
                existing is None
                or existing.mapping_status != MappingStatus.MAPPED
                or line_item.confidence_score > existing.confidence_score
            ):
                cf.items[line_item.canonical_key] = line_item
            else:
                cf.unmapped_items.append(line_item)
        elif line_item.canonical_key in BALANCE_SHEET_CANONICAL:
            existing = bs.items.get(line_item.canonical_key)
            if (
                existing is None
                or existing.mapping_status != MappingStatus.MAPPED
                or line_item.confidence_score > existing.confidence_score
            ):
                bs.items[line_item.canonical_key] = line_item
            else:
                bs.unmapped_items.append(line_item)
        elif line_item.canonical_key in INCOME_STATEMENT_CANONICAL:
            existing = is_.items.get(line_item.canonical_key)
            if (
                existing is None
                or existing.mapping_status != MappingStatus.MAPPED
                or line_item.confidence_score > existing.confidence_score
            ):
                is_.items[line_item.canonical_key] = line_item
            else:
                is_.unmapped_items.append(line_item)
        else:
            if context == "income_statement":
                is_.unmapped_items.append(line_item)
            else:
                bs.unmapped_items.append(line_item)

    def map_line_item(
        self,
        raw_label: str,
        item_code: Optional[str],
        cur_val: Optional[Any],
        prev_val: Optional[Any],
        unit: str,
        source_page: int,
        context: str = "unknown",
        ocr_confidence: Optional[float] = None,
    ) -> LineItem:
        """Ánh xạ một dòng tài chính thành LineItem chuẩn mực bằng thuật toán ưu tiên 3 cấp.

        Thứ tự ưu tiên ánh xạ:
        1. Khớp chính xác Mã số chỉ tiêu TT200 (Code Exact Match) kèm kiểm tra mẫu phản diện.
        2. Khớp chính xác Nhãn chuẩn hóa (Normalized Label Match).
        3. Khớp Từ đồng nghĩa (Synonym Match) kết hợp lọc từ mơ hồ (Anti-patterns).
        Nếu không khớp mức nào, đánh dấu UNMAPPED để phục vụ kiểm tra thủ công.

        Args:
            raw_label (str): Tên nhãn chỉ tiêu trích xuất từ tài liệu.
            item_code (Optional[str]): Mã số chỉ tiêu (ví dụ: '100', '110', '01').
            cur_val (Optional[Any]): Giá trị số kỳ hiện tại (Decimal hoặc None).
            prev_val (Optional[Any]): Giá trị số kỳ trước (Decimal hoặc None).
            unit (str): Đơn vị tiền tệ.
            source_page (int): Trang chứa chỉ tiêu.
            context (str): Ngữ cảnh báo cáo ("balance_sheet", "income_statement", "unknown").
            ocr_confidence (Optional[float]): Độ tin cậy OCR nếu có.

        Returns:
            LineItem: Đối tượng chỉ tiêu tài chính đã chuẩn hóa kèm trạng thái và điểm tin cậy.
        """
        # Sửa lỗi chính tả thuần theo nhãn (không định kiến theo item_code chưa xác thực)
        current_standard = _CURRENT_STANDARD.get()
        corr_label, is_corr = FinancialLexiconCorrector.correct_label_agnostic(
            raw_label=raw_label,
            context=context,
            standard=current_standard,
        )
        effective_label = corr_label if is_corr else raw_label
        cleaned_label = AccountingNumberNormalizer.clean_label(effective_label)
        unaccented_label = AccountingNumberNormalizer.strip_accents(cleaned_label)
        warnings: List[str] = []

        # Lựa chọn từ điển chuẩn dựa theo ngữ cảnh báo cáo
        bs_canon, is_canon = get_canonical_for_standard(current_standard)
        canon_dict: Dict[str, Dict[str, Any]] = {}
        if context == "balance_sheet":
            canon_dict = bs_canon
        elif context == "income_statement":
            canon_dict = is_canon
        elif context == "cash_flow":
            canon_dict = CASH_FLOW_CANONICAL
        elif context == "notes":
            canon_dict = {}
        else:
            canon_dict = {**bs_canon, **is_canon}

        # Ưu tiên 1: Đối chiếu Đồng thuận 2 chiều Mã số – Nhãn trên Full VAS Registry (Precision-first)
        if item_code and context != "notes":
            verdict = verify_code_label_agreement(
                raw_label=effective_label,
                item_code=item_code,
                statement=context,
                standard=current_standard,
            )

            if verdict.status == AgreementStatus.AGREED and verdict.matched_spec is not None:
                spec = verdict.matched_spec
                if spec.canonical_key and spec.canonical_key in canon_dict:
                    c_meta = canon_dict[spec.canonical_key]
                    std_lbl = c_meta.get("standard_label", spec.standard_label)
                    return self._apply_sign_guard(LineItem(
                        raw_label=raw_label,
                        normalized_label=std_lbl,
                        canonical_key=spec.canonical_key,
                        item_code=item_code,
                        current_period_value=cur_val,
                        previous_period_value=prev_val,
                        unit=unit,
                        source_page=source_page,
                        mapping_method=MappingMethod.CODE_EXACT,
                        mapping_status=MappingStatus.MAPPED,
                        confidence_score=0.98,
                        ocr_confidence=ocr_confidence,
                        mapping_confidence=0.98,
                        row_consistency=1.0,
                    ))
                # Dòng chi tiết hợp lệ ngoài tập canonical cốt lõi (VD: 111, 132, 141, 149, 151, 221, 312, 410, 412, 429)
                # Trả UNMAPPED ngay để không lọt xuống Ưu tiên 2/3 và cướp mã dòng tổng
                return LineItem(
                    raw_label=raw_label,
                    normalized_label=spec.standard_label,
                    canonical_key=None,
                    item_code=item_code,
                    current_period_value=cur_val,
                    previous_period_value=prev_val,
                    unit=unit,
                    source_page=source_page,
                    mapping_method=MappingMethod.UNMAPPED,
                    mapping_status=MappingStatus.UNMAPPED,
                    confidence_score=0.0,
                    ocr_confidence=ocr_confidence,
                    mapping_confidence=0.0,
                    row_consistency=1.0,
                    warnings=["Detail line item outside canonical core indicators"],
                )

            if verdict.status == AgreementStatus.CONFLICT_RECOVERED and verdict.matched_spec is not None:
                recovered = verdict.matched_spec
                if recovered.canonical_key and recovered.canonical_key in canon_dict:
                    c_meta = canon_dict[recovered.canonical_key]
                    return self._apply_sign_guard(LineItem(
                        raw_label=raw_label,
                        normalized_label=c_meta.get("standard_label", recovered.standard_label),
                        canonical_key=recovered.canonical_key,
                        item_code=None,  # Hủy mã số OCR sai, không gắn mã mâu thuẫn
                        current_period_value=cur_val,
                        previous_period_value=prev_val,
                        unit=unit,
                        source_page=source_page,
                        mapping_method=MappingMethod.LABEL_EXACT,
                        mapping_status=MappingStatus.NEEDS_REVIEW,
                        confidence_score=0.45,
                        ocr_confidence=ocr_confidence,
                        mapping_confidence=0.50,
                        row_consistency=0.25,
                        warnings=[verdict.reason],
                    ))
                # Nhãn thực chất là dòng chi tiết ngoài canonical -> chặn cướp mã chỉ tiêu tổng!
                return LineItem(
                    raw_label=raw_label,
                    normalized_label=recovered.standard_label,
                    canonical_key=None,
                    item_code=item_code,
                    current_period_value=cur_val,
                    previous_period_value=prev_val,
                    unit=unit,
                    source_page=source_page,
                    mapping_method=MappingMethod.UNMAPPED,
                    mapping_status=MappingStatus.UNMAPPED,
                    confidence_score=0.0,
                    ocr_confidence=ocr_confidence,
                    mapping_confidence=0.0,
                    row_consistency=0.20,
                    warnings=[verdict.reason],
                )

            if verdict.status == AgreementStatus.CONFLICT_REJECTED:
                # Mâu thuẫn nghiêm trọng & không khôi phục chắc chắn được -> từ chối gắn canonical_key!
                return LineItem(
                    raw_label=raw_label,
                    normalized_label=effective_label,
                    canonical_key=None,
                    item_code=item_code,
                    current_period_value=cur_val,
                    previous_period_value=prev_val,
                    unit=unit,
                    source_page=source_page,
                    mapping_method=MappingMethod.UNMAPPED,
                    mapping_status=MappingStatus.NEEDS_REVIEW,
                    confidence_score=0.35,
                    ocr_confidence=ocr_confidence,
                    mapping_confidence=0.0,
                    row_consistency=0.20,
                    warnings=[verdict.reason],
                )

        # Bảo vệ khi không có mã số: nếu nhãn khớp chắc chắn với 1 dòng chi tiết ngoài canonical
        # (như 'Tiền' 111, 'Trả trước người bán' 132, 'Chi phí trả trước' 151, 'Dự phòng giảm giá HTK' 149)
        # thì không cho trượt xuống khớp từ đồng nghĩa vào chỉ tiêu tổng hợp
        if not item_code and context != "notes":
            top_registry = find_best_label_matches(
                raw_label=effective_label,
                statement=context,
                standard=current_standard,
                top_k=3,
            )
            if top_registry:
                top_spec, top_sc = top_registry[0]
                if top_spec.canonical_key is None and top_sc >= 0.90:
                    # Kiểm tra có chỉ tiêu canonical nào cùng tên chuẩn không (như 140/141, 400/410)
                    top_norm_lbl = AccountingNumberNormalizer.strip_accents(
                        AccountingNumberNormalizer.clean_label(top_spec.standard_label)
                    )
                    shares_canonical_label = any(
                        sp.canonical_key is not None
                        and AccountingNumberNormalizer.strip_accents(
                            AccountingNumberNormalizer.clean_label(sp.standard_label)
                        ) == top_norm_lbl
                        for sp, _ in top_registry
                    )
                    if not shares_canonical_label:
                        return LineItem(
                            raw_label=raw_label,
                            normalized_label=top_spec.standard_label,
                            canonical_key=None,
                            item_code=None,
                            current_period_value=cur_val,
                            previous_period_value=prev_val,
                            unit=unit,
                            source_page=source_page,
                            mapping_method=MappingMethod.UNMAPPED,
                            mapping_status=MappingStatus.UNMAPPED,
                            confidence_score=0.0,
                            ocr_confidence=ocr_confidence,
                            mapping_confidence=0.0,
                            row_consistency=0.9,
                            warnings=["Detail line item outside canonical core indicators"],
                        )

        # Ưu tiên 2: Khớp chính xác Tên nhãn chuẩn hóa (Exact Normalized Label Match)
        clean_code = item_code.zfill(2) if item_code else None
        for c_key, c_meta in canon_dict.items():
            valid_codes = {c_meta["code"], c_meta["code"].zfill(2)}
            for ac in c_meta.get("alt_codes", []):
                valid_codes.add(ac)
                valid_codes.add(ac.zfill(2))
            # Nếu có mã số và mã số khác biệt hoàn toàn với mã chuẩn của chỉ tiêu thì bỏ qua
            if item_code and item_code not in valid_codes and clean_code not in valid_codes:
                continue

            std_cleaned = AccountingNumberNormalizer.clean_label(c_meta["standard_label"])
            std_unaccented = AccountingNumberNormalizer.strip_accents(std_cleaned)
            if cleaned_label == std_cleaned or unaccented_label == std_unaccented:
                return self._apply_sign_guard(LineItem(
                    raw_label=raw_label,
                    normalized_label=c_meta["standard_label"],
                    canonical_key=c_key,
                    item_code=item_code or c_meta["code"],
                    current_period_value=cur_val,
                    previous_period_value=prev_val,
                    unit=unit,
                    source_page=source_page,
                    mapping_method=MappingMethod.LABEL_EXACT,
                    mapping_status=MappingStatus.MAPPED,
                    confidence_score=0.95,
                    ocr_confidence=ocr_confidence,
                    mapping_confidence=0.95,
                    row_consistency=1.0 if item_code else 0.9,
                ))

        # Ưu tiên 3: Khớp Từ đồng nghĩa kèm kiểm tra mẫu chống trùng lặp (Synonym Match)
        candidate_matches: List[Tuple[str, float]] = []

        for c_key, c_meta in canon_dict.items():
            valid_codes = {c_meta["code"], c_meta["code"].zfill(2)}
            for ac in c_meta.get("alt_codes", []):
                valid_codes.add(ac)
                valid_codes.add(ac.zfill(2))
            # Bỏ qua nếu mã số không khớp với mã của chỉ tiêu ứng viên
            if item_code and item_code not in valid_codes and clean_code not in valid_codes:
                continue

            # Kiểm tra mẫu chống trùng lặp (ví dụ: phân biệt ngắn hạn vs dài hạn, chi phí vs doanh thu)
            has_antipattern = any(
                anti in unaccented_label for anti in c_meta.get("disambiguation_antipatterns", [])
            )
            if c_key == "total_assets" and ("khac" in unaccented_label or "khac" in cleaned_label):
                has_antipattern = True
            if c_key == "financial_expenses" and ("doanh thu" in unaccented_label or "doanh thu" in cleaned_label):
                has_antipattern = True
            if c_key == "financial_income" and ("chi phi" in unaccented_label or "chi phi" in cleaned_label):
                has_antipattern = True
            if has_antipattern:
                continue

            for syn in c_meta["synonyms"]:
                syn_clean = AccountingNumberNormalizer.clean_label(syn)
                syn_unaccented = AccountingNumberNormalizer.strip_accents(syn_clean)
                if syn_clean == cleaned_label or syn_unaccented == unaccented_label:
                    candidate_matches.append((c_key, 0.90))
                    break

                # Không cho phép khớp với các từ tài chính chung chung như 'kinh doanh'
                if unaccented_label in GENERIC_FINANCIAL_WORDS or cleaned_label in GENERIC_FINANCIAL_WORDS:
                    continue

                if syn_unaccented in unaccented_label or syn_clean in cleaned_label:
                    candidate_matches.append((c_key, 0.85))
                    break
                elif unaccented_label in syn_unaccented and len(unaccented_label) >= 8:
                    # Yêu cầu trùng lặp ít nhất 70% số từ để ngăn chặn khớp từ con tùy tiện
                    syn_words = set(syn_unaccented.split())
                    lbl_words = set(unaccented_label.split())
                    if syn_words and (len(lbl_words & syn_words) / len(syn_words)) >= 0.70:
                        candidate_matches.append((c_key, 0.75))
                        break

        if len(candidate_matches) == 1:
            best_key, conf = candidate_matches[0]
            status = MappingStatus.MAPPED if conf >= 0.85 else MappingStatus.NEEDS_REVIEW
            final_code = item_code if item_code else None
            return self._apply_sign_guard(LineItem(
                raw_label=raw_label,
                normalized_label=canon_dict[best_key].get("standard_label", effective_label),
                canonical_key=best_key,
                item_code=final_code,
                current_period_value=cur_val,
                previous_period_value=prev_val,
                unit=unit,
                source_page=source_page,
                mapping_method=MappingMethod.LABEL_SYNONYM,
                mapping_status=status,
                confidence_score=conf,
                ocr_confidence=ocr_confidence,
                mapping_confidence=conf,
                row_consistency=1.0 if item_code else 0.75,
                warnings=warnings,
            ))
        elif len(candidate_matches) > 1:
            warnings.append(
                f"Multiple mapping candidates found ({[k for k, _ in candidate_matches]}); marked for review"
            )
            candidate_matches.sort(key=lambda x: x[1], reverse=True)
            top_key, top_conf = candidate_matches[0]
            final_code = item_code if item_code else None
            return LineItem(
                raw_label=raw_label,
                normalized_label=canon_dict[top_key].get("standard_label", effective_label),
                canonical_key=top_key,
                item_code=final_code,
                current_period_value=cur_val,
                previous_period_value=prev_val,
                unit=unit,
                source_page=source_page,
                mapping_method=MappingMethod.LABEL_SYNONYM,
                mapping_status=MappingStatus.NEEDS_REVIEW,
                confidence_score=top_conf * 0.8,
                ocr_confidence=ocr_confidence,
                mapping_confidence=top_conf,
                row_consistency=0.5,
                warnings=warnings,
            )

        # Trạng thái không thể ánh xạ (Unmapped)
        return LineItem(
            raw_label=raw_label,
            normalized_label=effective_label,
            canonical_key=None,
            item_code=item_code,
            current_period_value=cur_val,
            previous_period_value=prev_val,
            unit=unit,
            source_page=source_page,
            mapping_method=MappingMethod.UNMAPPED,
            mapping_status=MappingStatus.UNMAPPED,
            confidence_score=0.0,
            ocr_confidence=ocr_confidence,
            mapping_confidence=0.0,
            row_consistency=0.5 if item_code else 0.0,
            warnings=["No canonical financial key matched"],
        )

    # Các phương thức trích xuất siêu dữ liệu ủy quyền từ StatementMetadataExtractor
    @staticmethod
    def _detect_statement_type(text: str) -> str:
        """Nhận diện loại báo cáo tài chính của một trang văn bản.

        Args:
            text (str): Nội dung văn bản trang.

        Returns:
            str: "balance_sheet", "income_statement", "cash_flow", "notes", hoặc "unknown".
        """
        return StatementMetadataExtractor.detect_statement_type(text)

    @staticmethod
    def _detect_unit(text: str) -> str:
        """Nhận diện đơn vị tiền tệ báo cáo từ tiêu đề tài liệu.

        Args:
            text (str): Nội dung văn bản phần đầu tài liệu.

        Returns:
            str: Đơn vị tiền tệ (ví dụ: 'VND', 'triệu VND', 'nghìn USD').
        """
        return StatementMetadataExtractor.detect_unit(text)

    @staticmethod
    def _detect_as_of_date(text: str) -> Tuple[Optional[str], Optional[int]]:
        """Bóc tách ngày lập báo cáo (DD/MM/YYYY) và niên độ tài chính.

        Args:
            text (str): Văn bản tiêu đề báo cáo.

        Returns:
            Tuple[Optional[str], Optional[int]]: (Chuỗi ngày định dạng DD/MM/YYYY, Năm tài chính).
        """
        return StatementMetadataExtractor.detect_as_of_date(text)

    @staticmethod
    def _detect_period_label(text: str) -> Tuple[Optional[str], Optional[int]]:
        """Bóc tách nhãn thời kỳ báo cáo (ví dụ: 'Năm 2020', 'Quý 1/2026', '6 tháng 2024').

        Args:
            text (str): Văn bản tiêu đề báo cáo.

        Returns:
            Tuple[Optional[str], Optional[int]]: (Nhãn thời kỳ, Năm tài chính).
        """
        return StatementMetadataExtractor.detect_period_label(text)

    @staticmethod
    def _detect_column_headers(row_cells: List[str], context: str) -> Tuple[Optional[str], Optional[str]]:
        """Nhận diện tiêu đề cột kỳ hiện tại và kỳ trước từ một dòng bảng hoặc danh sách token.

        Args:
            row_cells (List[str]): Các ô trong dòng tiêu đề.
            context (str): Ngữ cảnh báo cáo ("balance_sheet" hoặc "income_statement").

        Returns:
            Tuple[Optional[str], Optional[str]]: (Tên cột kỳ hiện tại, Tên cột kỳ trước).
        """
        return StatementMetadataExtractor.detect_column_headers(row_cells, context)

    @classmethod
    def _detect_fiscal_year(cls, text: str) -> Optional[int]:
        """Nhận diện năm tài chính từ nội dung văn bản (ví dụ: 2020 hoặc 31/12/2020).

        Args:
            text (str): Nội dung văn bản.

        Returns:
            Optional[int]: Năm tài chính dạng số nguyên hoặc None nếu không tìm thấy.
        """
        return StatementMetadataExtractor.detect_fiscal_year(text)

    @staticmethod
    def _detect_company_name(text: str) -> Optional[str]:
        """Trích xuất tên công ty được kiểm toán, loại trừ các công ty kiểm toán độc lập.

        Args:
            text (str): Văn bản trang bìa hoặc tiêu đề báo cáo.

        Returns:
            Optional[str]: Tên công ty hoặc None nếu không nhận diện được.
        """
        return StatementMetadataExtractor.detect_company_name(text)
