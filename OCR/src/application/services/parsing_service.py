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
from src.domain.accounting.lexicon import FinancialLexiconCorrector
from src.domain.accounting.metadata_extractor import (
    StatementMetadataExtractor,
    TableColumnSchema,
)
from src.domain.accounting.normalizer import AccountingNumberNormalizer, NumberStatus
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
)

logger = logging.getLogger(__name__)


# Chuẩn mực kế toán đang áp dụng cho lượt parse hiện tại (an toàn khi chạy đa luồng/đa request)
_CURRENT_STANDARD: ContextVar[AccountingStandard] = ContextVar(
    "current_accounting_standard", default=AccountingStandard.UNKNOWN
)

# Báo cáo lưu chuyển tiền tệ đang được dựng cho lượt parse hiện tại
_CURRENT_CASH_FLOW: ContextVar[Optional[CashFlowStatement]] = ContextVar("current_cash_flow", default=None)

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
        # Danh sách các trang cần xử lý dưới dạng tuple (số trang, nội dung text, danh sách bảng)
        pages_to_process: List[Tuple[int, str, List[List[List[Optional[str]]]]]] = []

        if isinstance(document_input, DocumentExtractionResult):
            doc_name = document_input.source_name
            for p in document_input.pages:
                pages_to_process.append((p.page_number, p.text, p.tables))
        elif isinstance(document_input, str):
            # Kiểm tra nếu chuỗi văn bản chứa phân cách trang chuẩn dạng ===== PAGE \d+ =====
            if re.search(r"=====\s*PAGE\s+\d+\s*=====", document_input):
                splits = re.split(r"=====\s*PAGE\s+(\d+)\s*=====", document_input)
                # splits[0] là header trước Trang 1; các phần tử tiếp theo là cặp (p_num, p_text)
                for i in range(1, len(splits), 2):
                    p_num = int(splits[i])
                    p_text = splits[i + 1]
                    pages_to_process.append((p_num, p_text, []))
            else:
                pages_to_process.append((1, document_input, []))
        elif isinstance(document_input, list):
            for p in document_input:
                pages_to_process.append((p.page_number, p.text, p.tables))

        balance_sheet = BalanceSheet()
        income_statement = IncomeStatement()
        cash_flow = CashFlowStatement()
        _CURRENT_CASH_FLOW.set(cash_flow)

        # Bước 1: Trích xuất siêu dữ liệu toàn văn (đơn vị tính, năm tài chính, tên công ty, ngày tháng)
        full_text: str = "\n".join(text for _, text, _ in pages_to_process)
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

        for page_num, text, tables in pages_to_process:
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

            # Phương pháp B: Xử lý dòng văn bản thuần hoặc các thẻ HTML <table> trong text
            self._parse_text_lines_or_html(
                text=text,
                page_num=page_num,
                context=current_context,
                unit=detected_unit,
                bs=balance_sheet,
                is_=income_statement,
                column_schemas=column_schemas,
            )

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

            # Ô toàn số tiền bị lẫn ký tự '=' do nhiễu OCR: bỏ '=' để tách số
            if "=" in cell_str and "+" not in cell_str and re.search(r"\d{1,3}(?:[.,]\d{3}){2,}", cell_str):
                cell_str = cell_str.replace("=", " ")
            # Các chuỗi công thức diễn giải (ví dụ: '100 = 110 + 120 + ...') không được tách nhỏ
            if any(op in cell_str for op in ["=", "+"]):
                expanded.append(cell_str)
                continue

            parts = [p.strip() for p in cell_str.split(" ") if p.strip()]
            if len(parts) > 1:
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

        existing = column_schemas.get(context)
        if existing is not None and not existing.has_period_columns() and detected.has_period_columns():
            schema = existing.merge_with(detected)
        elif detected.has_period_columns() or existing is None:
            schema = detected
        else:
            schema = existing

        column_schemas[context] = schema

        if schema.current_header:
            if context == "balance_sheet" and not bs.current_period_name:
                bs.current_period_name = schema.current_header
                bs.previous_period_name = schema.previous_header
                if not bs.as_of_date and re.fullmatch(r"\d{2}/\d{2}/\d{4}", schema.current_header):
                    bs.as_of_date = schema.current_header
            elif context == "income_statement" and not is_.current_period_name:
                is_.current_period_name = schema.current_header
                is_.previous_period_name = schema.previous_header

        return True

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
            for tr_content in tr_matches:
                clean_tds = self._extract_html_row_cells(tr_content)
                if not any(clean_tds):
                    continue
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
                )
            return

        # 2. Xử lý các dòng văn bản phân cách bởi khoảng trắng hoặc tab
        lines = text.splitlines()
        pending_label: str = ""
        for line in lines:
            line = line.strip()
            if not line:
                continue

            tokens = [t.strip() for t in re.split(r"\t+|\s{2,}", line) if t.strip()]
            if not tokens:
                continue

            # Kiểm tra dòng tiêu đề cột bảng trước khi tách token (giữ nguyên cụm như 'Số cuối năm')
            if self._update_column_schema(tokens, context, bs, is_, schemas):
                pending_label = ""
                continue

            expanded_tokens = self._expand_cell_tokens(tokens)

            # Kiểm tra lại trên expanded_tokens đề phòng tiêu đề bị dính vào cùng 1 ô
            if expanded_tokens != tokens and self._update_column_schema(expanded_tokens, context, bs, is_, schemas):
                pending_label = ""
                continue

            # Kiểm tra dòng có chứa số liệu tài chính không (kiểm tra tất cả cột để hỗ trợ đảo vị trí cột)
            has_numbers = False
            for idx, tok in enumerate(expanded_tokens):
                # Bỏ qua số thứ tự đơn lẻ ở đầu dòng nếu chỉ có 1 token
                if idx == 0 and len(expanded_tokens) == 1:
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
                if len(line) < 120 and not re.search(
                    r"BÁO CÁO|BẢNG CÂN ĐỐI|MẪU SỐ|NGÀY \d|ĐƠN VỊ TÍNH|Trang \d", line, re.I
                ):
                    pending_label = line
                else:
                    pending_label = ""
                continue

            # Nối nhãn bị ngắt từ dòng trước vào đúng cột nhãn hiện tại
            if pending_label:
                active_schema = schemas.get(context)
                l_idx = self._find_label_index(expanded_tokens, active_schema, unit)
                if l_idx is None:
                    l_idx = 0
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
                )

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
        for row in table:
            if not row:
                continue
            clean_row = [str(cell).strip() if cell is not None else "" for cell in row]
            if not any(clean_row):
                continue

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
            )

    @staticmethod
    def _is_note_reference(text: str) -> bool:
        """Kiểm tra chuỗi có phải tham chiếu thuyết minh (VD: V.1, VI.3(a), 5.1) không."""
        t = text.strip()
        if not t:
            return False
        return bool(
            re.fullmatch(r"[IVXLCDM]+\.\d+[a-z0-9().\-]*", t, re.I)
            or re.fullmatch(r"TM\s*\d+.*", t, re.I)
        )

    def _find_label_index(
        self,
        row_cells: List[str],
        schema: Optional[TableColumnSchema],
        unit: str,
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
            if cand and re.search(r"[A-Za-zÀ-ỹ]{2,}", cand) and not self._is_note_reference(cand):
                return schema.label_col

        # Tìm các ô ứng viên là nhãn chữ (không phải số, không phải mã số 2-3 chữ số, không phải thuyết minh)
        candidates: List[Tuple[int, int]] = []
        for idx, cell in enumerate(row_cells):
            c = cell.strip()
            if not c or len(c) <= 1:
                continue
            if re.fullmatch(r"\d{1,3}[a-z]?", c, re.I):
                continue
            if self._is_note_reference(c):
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
    ) -> None:
        """Phân tích các token của một dòng để nhận diện nhãn chỉ tiêu, mã số và giá trị số.

        Hỗ trợ 2 chế độ:
        1. Bảng có cấu trúc (pdfplumber/HTML) khớp sơ đồ cột động: đọc chính xác theo chỉ số cột
           (bảo toàn ô trống, không bị trôi số kỳ trước sang kỳ hiện tại).
        2. Dòng văn bản OCR/tab hoặc hàng không khớp số cột: trích xuất theo vai trò token và
           ánh xạ đúng thứ tự kỳ hiện tại / kỳ trước từ sơ đồ cột động.

        Args:
            row_cells (List[str]): Các ô của dòng.
            page_num (int): Số thứ tự trang.
            context (str): Ngữ cảnh loại báo cáo.
            unit (str): Đơn vị tính tiền tệ.
            bs (BalanceSheet): Bảng cân đối kế toán.
            is_ (IncomeStatement): Báo cáo kết quả kinh doanh.
            schema (Optional[TableColumnSchema]): Sơ đồ vị trí cột động nếu đã nhận diện từ header.
            is_structured (bool): True nếu đầu vào đến từ ma trận bảng có giữ nguyên ô trống.
        """
        if not row_cells or len(row_cells) < 2:
            return

        # Không bóc tách chỉ tiêu từ phần Thuyết minh BCTC (Mẫu B 09 - DN)
        if context == "notes":
            return

        raw_label: str = ""
        item_code: Optional[str] = None
        cur_val: Optional[Decimal] = None
        prev_val: Optional[Decimal] = None
        used_structured_schema = False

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
                        cur_res = AccountingNumberNormalizer.parse(
                            cur_cell, decimal_convention=self.decimal_convention, unit=unit
                        )
                        if cur_res.is_valid and cur_res.value is not None:
                            cur_val = cur_res.value
                    if prev_cell:
                        prev_res = AccountingNumberNormalizer.parse(
                            prev_cell, decimal_convention=self.decimal_convention, unit=unit
                        )
                        if prev_res.is_valid and prev_res.value is not None:
                            prev_val = prev_res.value

                    if cur_val is not None or prev_val is not None:
                        used_structured_schema = True
                        if schema.label_col is not None and row_cells[schema.label_col].strip():
                            raw_label = row_cells[schema.label_col].strip()
                        else:
                            l_idx = self._find_label_index(row_cells, schema, unit)
                            raw_label = row_cells[l_idx].strip() if l_idx is not None else ""

                        if schema.code_col is not None:
                            item_code = self._extract_code_from_cell(row_cells[schema.code_col])

        # Chế độ 2: Phân tích theo token (OCR, văn bản phân cách tab, hoặc bảng chưa có sơ đồ cột khớp)
        if not used_structured_schema:
            expanded_cells = self._expand_cell_tokens(row_cells)
            if not expanded_cells or len(expanded_cells) < 2:
                return

            label_idx = self._find_label_index(expanded_cells, schema, unit)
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

            number_values: List[Decimal] = []
            for idx, cell in enumerate(expanded_cells):
                if idx == label_idx:
                    continue
                if (
                    schema is not None
                    and schema.stt_col is not None
                    and idx == schema.stt_col
                    and len(expanded_cells) == schema.num_cols
                ):
                    continue
                cell_clean = cell.strip()
                if not cell_clean:
                    continue

                # Bỏ qua ký hiệu đầu mục ngắn ở cột 0 (VD: 'A', 'I', '1.') khi nhãn ở cột 1,
                # NHƯNG giữ lại nếu cột 0 là mã số chỉ tiêu BCTC (VD: '100', '01', '270')
                if (
                    label_idx == 1
                    and idx == 0
                    and not re.fullmatch(r"\d{2,3}[a-z]?", cell_clean, re.I)
                ):
                    norm_first = AccountingNumberNormalizer.parse(
                        cell_clean, decimal_convention=self.decimal_convention, unit=unit
                    )
                    if not norm_first.is_valid:
                        continue

                # Kiểm tra ô là mã số chỉ tiêu độc lập (ví dụ: "100", "110", "01", "420a")
                if allow_code_detection and re.fullmatch(r"\d{2,3}[a-z]?", cell_clean, re.I) and item_code is None:
                    item_code = cell_clean
                    continue

                # Kiểm tra ô chứa mã số kèm theo ghi chú thuyết minh (ví dụ: "121 V.4(a)")
                code_prefix_match = re.fullmatch(r"(\d{2,3}[a-z]?)\s+([A-Za-z0-9_(). -]+)", cell_clean, re.I)
                if allow_code_detection and code_prefix_match and item_code is None:
                    item_code = code_prefix_match.group(1)
                    continue

                # Bỏ qua các ô tham chiếu thuyết minh (ví dụ: 'VI.1.', 'V.3.')
                if self._is_note_reference(cell_clean):
                    continue

                norm_res = AccountingNumberNormalizer.parse(
                    cell_clean, decimal_convention=self.decimal_convention, unit=unit
                )
                if norm_res.is_valid and norm_res.value is not None:
                    number_values.append(norm_res.value)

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

        # Nếu mã số chưa tách được, kiểm tra mã số dính ở cuối nhãn (ví dụ: công thức kèm mã)
        if item_code is None:
            trailing_match = re.search(r"\b(\d{2,3}[a-z]?)\b\s*$", raw_label, re.I)
            if trailing_match and ("=" in raw_label or any(op in raw_label for op in ["+", "-"])):
                item_code = trailing_match.group(1).strip()
                raw_label = raw_label[:trailing_match.start(1)].strip()

        # Loại bỏ các biểu thức công thức như (100 = 110 + 120...) hoặc {30 = 20 + ...} khỏi nhãn
        while re.search(r"\{[^{}]*\}|\([^()]*\)", raw_label):
            raw_label = re.sub(r"\{[^{}]*\}|\([^()]*\)", "", raw_label).strip()
        raw_label = re.sub(r"\(mang sang trang sau\)|\(mang t trang trưc\)", "", raw_label, flags=re.I).strip()

        # Sửa lỗi chính tả và chuẩn hóa nhãn bằng từ điển kế toán Việt Nam (Lexicon Corrector)
        original_label = raw_label  # nhãn đúng như trên tài liệu, luôn trả về nguyên văn trong `raw_label`
        corrected_label, is_corrected = FinancialLexiconCorrector.correct_label(
            raw_label=raw_label,
            item_code=code_for_label_correction(_CURRENT_STANDARD.get(), item_code),
            context=context,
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
        )
        if is_corrected:
            line_item.raw_label = original_label

        # Gán chỉ tiêu vào báo cáo tương ứng (ưu tiên giữ chỉ tiêu có độ tin cậy cao hơn)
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
        # Sửa lỗi chính tả mờ nhòe bằng từ điển kế toán
        corr_label, is_corr = FinancialLexiconCorrector.correct_label(
            raw_label=raw_label,
            item_code=code_for_label_correction(_CURRENT_STANDARD.get(), item_code),
            context=context,
        )
        effective_label = corr_label if is_corr else raw_label
        cleaned_label = AccountingNumberNormalizer.clean_label(effective_label)
        unaccented_label = AccountingNumberNormalizer.strip_accents(cleaned_label)
        warnings: List[str] = []

        # Lựa chọn từ điển chuẩn dựa theo ngữ cảnh báo cáo
        bs_canon, is_canon = get_canonical_for_standard(_CURRENT_STANDARD.get())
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

        # Ưu tiên 1: Khớp chính xác Mã số chỉ tiêu (Exact Item Code Match)
        if item_code:
            clean_code = item_code.zfill(2)  # Chuẩn hóa ví dụ "1" -> "01"
            matching_keys: List[str] = []
            for c_key, c_meta in canon_dict.items():
                valid_codes = {c_meta["code"], c_meta["code"].zfill(2)}
                for ac in c_meta.get("alt_codes", []):
                    valid_codes.add(ac)
                    valid_codes.add(ac.zfill(2))
                if item_code in valid_codes or clean_code in valid_codes:
                    matching_keys.append(c_key)

            clean_candidates: List[str] = []
            conflict_candidates: List[str] = []

            for c_key in matching_keys:
                c_meta = canon_dict[c_key]
                antipatterns = c_meta.get("disambiguation_antipatterns", [])
                has_antipattern = any(
                    anti in unaccented_label or anti in cleaned_label for anti in antipatterns
                )
                if c_key == "total_assets" and ("khac" in unaccented_label or "khac" in cleaned_label):
                    has_antipattern = True
                if c_key == "financial_expenses" and ("doanh thu" in unaccented_label or "doanh thu" in cleaned_label):
                    has_antipattern = True
                if c_key == "financial_income" and ("chi phi" in unaccented_label or "chi phi" in cleaned_label):
                    has_antipattern = True

                if has_antipattern:
                    if not (c_key == "total_assets" and ("khac" in unaccented_label or "khac" in cleaned_label)):
                        conflict_candidates.append(c_key)
                else:
                    clean_candidates.append(c_key)

            if clean_candidates:
                c_key = clean_candidates[0]
                c_meta = canon_dict[c_key]
                std_lbl = c_meta.get("standard_label", effective_label)
                return self._apply_sign_guard(LineItem(
                    raw_label=raw_label,
                    normalized_label=std_lbl,
                    canonical_key=c_key,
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

            if conflict_candidates and not clean_candidates:
                c_key = conflict_candidates[0]
                c_meta = canon_dict[c_key]
                return LineItem(
                    raw_label=raw_label,
                    normalized_label=effective_label,
                    canonical_key=c_key,
                    item_code=item_code,
                    current_period_value=cur_val,
                    previous_period_value=prev_val,
                    unit=unit,
                    source_page=source_page,
                    mapping_method=MappingMethod.CODE_EXACT,
                    mapping_status=MappingStatus.NEEDS_REVIEW,
                    confidence_score=0.40,
                    ocr_confidence=ocr_confidence,
                    mapping_confidence=0.50,
                    row_consistency=0.20,
                    warnings=[
                        f"Mâu thuẫn dòng: Mã số {item_code} ({c_meta['standard_label']}) xung đột với tên chỉ tiêu '{raw_label}'"
                    ],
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
