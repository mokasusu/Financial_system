"""Gói quy tắc kế toán nghiệp vụ (Domain Accounting Rules) theo TT99/2025, TT200/2014 và TT133/2016.

Module này cung cấp:
- Từ điển chuẩn hóa chỉ tiêu BCTC (canonical).
- Chuẩn hóa số học Việt Nam, số âm ngoặc đơn và quy đổi đơn vị tính (normalizer).
- Động cơ kiểm định 4 đẳng thức cân đối kế toán bắt buộc (validator).
- Bộ hiệu đính lỗi chính tả OCR chuyên ngành kế toán (lexicon).
- Bộ trích xuất niên độ, ngày tháng và bộ lọc hãng kiểm toán (metadata_extractor).
- Danh mục và bộ trích xuất 19 chỉ tiêu tài chính cốt lõi (indicators).
"""
from src.domain.accounting.canonical import (
    BALANCE_SHEET_CANONICAL,
    CASH_FLOW_CANONICAL,
    GENERIC_FINANCIAL_WORDS,
    INCOME_STATEMENT_CANONICAL,
)
from src.domain.accounting.indicators import (
    STANDARD_INDICATOR_SPECS,
    StandardIndicatorKey,
    extract_standard_indicators,
)
from src.domain.accounting.lexicon import FinancialLexiconCorrector
from src.domain.accounting.vietnamese_ocr_dict import VietnameseOCRDictionary
from src.domain.accounting.metadata_extractor import (
    AUDITOR_BLACKLIST,
    StatementMetadataExtractor,
)
from src.domain.accounting.normalizer import (
    AccountingNumberNormalizer,
    NumberStatus,
    ParsedNumber,
    UNIT_MULTIPLIERS,
)
from src.domain.accounting.standards import (
    STANDARD_LABELS,
    detect_accounting_standard,
    get_canonical_for_standard,
)
from src.domain.accounting.validator import (
    DEFAULT_ROUNDING_TOLERANCE,
    FinancialValidator,
)

__all__ = [
    "BALANCE_SHEET_CANONICAL",
    "CASH_FLOW_CANONICAL",
    "INCOME_STATEMENT_CANONICAL",
    "GENERIC_FINANCIAL_WORDS",
    "FinancialLexiconCorrector",
    "VietnameseOCRDictionary",
    "AUDITOR_BLACKLIST",
    "StatementMetadataExtractor",
    "AccountingNumberNormalizer",
    "NumberStatus",
    "ParsedNumber",
    "UNIT_MULTIPLIERS",
    "DEFAULT_ROUNDING_TOLERANCE",
    "FinancialValidator",
    "StandardIndicatorKey",
    "STANDARD_INDICATOR_SPECS",
    "extract_standard_indicators",
    "detect_accounting_standard",
    "get_canonical_for_standard",
    "STANDARD_LABELS",
]
