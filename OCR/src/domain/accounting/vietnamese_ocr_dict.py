"""Từ điển khôi phục từ/cụm từ tiếng Việt bị OCR đọc thiếu chữ cái (mất nguyên âm có dấu ghép).

Mô hình nhận diện Latin/Mobile OCR (như PaddleOCR `latin_PP-OCRv5_mobile_rec`) khi đọc ảnh scan
BCTC tiếng Việt thường xuyên bỏ sót nguyên âm mang dấu ghép (`ề`, `ệ`, `ộ`, `ổ`, `ồ`, `ỗ`, `ố`,
`ậ`, `ầ`, `ấ`, `ẩ`, `ẫ`, `ằ`, `ắ`, `ẳ`, `ẵ`, `ặ`, `ừ`, `ứ`, `ử`, `ữ`, `ự`, `ở`, `ờ`, `ớ`, `ỡ`,
`ợ`, `ả`, `ã`, `ạ`, `ỷ`, `ỹ`, `ỵ`, `ỉ`, `ĩ`, `ị`) hoặc nhận nhầm thành ký tự ngoại lai (`å`, `ü`,
`ū`, `ů`).

Ví dụ thực tế từ PDF kiểm toán:
- `"Tài sn c đnh hu hình"` -> `"Tài sản cố định hữu hình"`
- `"D phng phi thu khó đòi"` -> `"Dự phòng phải thu khó đòi"`
- `"Công ty C phn Sa Vit Nam"` -> `"Công ty Cổ phần Sữa Việt Nam"`
- `"Lưu chuyn tin thun t hot đng kinh doanh"` -> `"Lưu chuyển tiền thuần từ hoạt động kinh doanh"`

Thiết kế 3 tầng an toàn (Precision-first, không phá văn bản sạch, không chạm số liệu/mã số):
1. Chuẩn hóa ký tự ngoại lai OCR không tồn tại trong tiếng Việt (`å`->`ả`, `ü`/`ū`->`ũ`, `ů`->`ủ`, `Iưru`->`Lưu`...).
2. Từ điển cụm từ ngữ cảnh (Contextual Phrase Dictionary, ưu tiên cụm dài trước) để khôi phục an toàn
   các âm tiết rút gọn đa nghĩa (`c đnh`->`cố định`, `c phn`->`cổ phần`, `d phng`->`dự phòng`,
   `d dang`->`dở dang`, `phi thu`->`phải thu`, `phân phi`->`phân phối`, `thu TNDN`->`thuế TNDN`...).
3. Từ điển từ đơn đơn nghĩa (Unambiguous Word Dictionary) và nhãn nguyên ô (`"Tin"` -> `"Tiền"`).
"""
from functools import lru_cache
import re
from typing import Dict, List, Optional, Pattern, Tuple


# --- Tầng 1: Chuẩn hóa ký tự ngoại lai do OCR nhầm với dấu tiếng Việt ---
_OCR_FOREIGN_GLYPH_MAP: Tuple[Tuple[str, str], ...] = (
    ("å", "ả"),
    ("Å", "Ả"),
    ("ü", "ũ"),
    ("Ü", "Ũ"),
    ("ū", "ũ"),
    ("Ū", "Ũ"),
    ("ů", "ủ"),
    ("Ů", "Ủ"),
    ("lăi", "lãi"),
    ("Lăi", "Lãi"),
    ("LĂI", "LÃI"),
    ("lăo", "lao"),
)

# Chuẩn hóa lỗi dính chữ/nhầm chữ cái đầu điển hình trên từ tiếng Việt
_OCR_WORD_GLYPH_PATTERNS: Tuple[Tuple[Pattern[str], str], ...] = (
    (re.compile(r"(?<!\w)[Ii]ưru(?!\w)"), "Lưu"),
    (re.compile(r"(?<!\w)[Ii]ưu(?!\w)"), "Lưu"),
    (re.compile(r"(?<!\w)phưong(?!\w)", re.IGNORECASE), "phương"),
    (re.compile(r"(?<!\w)đưong(?!\w)", re.IGNORECASE), "đương"),
    (re.compile(r"(?<!\w)thưong(?!\w)", re.IGNORECASE), "thương"),
    (re.compile(r"(?<!\w)nhưong(?!\w)", re.IGNORECASE), "nhượng"),
    (re.compile(r"(?<!\w)ngưoi(?!\w)", re.IGNORECASE), "người"),
    (re.compile(r"(?<!\w)đu\s+tưr(?!\w)", re.IGNORECASE), "đầu tư"),
    (re.compile(r"(?<!\w)dđu\s+tư(?!\w)", re.IGNORECASE), "đầu tư"),
    (re.compile(r"(?<!\w)lũy\s+ké(?!\w)", re.IGNORECASE), "lũy kế"),
    (re.compile(r"(?<!\w)mãu\s+b(?!\w)", re.IGNORECASE), "Mẫu B"),
    (re.compile(r"(?<!\w)mu\s+b(?=\s*0[1239])", re.IGNORECASE), "Mẫu B"),
    (re.compile(r"(?<!\w)thông\s+tu\s+s[6oó]?(?!\w)", re.IGNORECASE), "Thông tư số"),
    (re.compile(r"(?<!\w)thông\s+tư\s+s[6oó]?(?!\w)", re.IGNORECASE), "Thông tư số"),
    (re.compile(r"(?<!\w)b[oô]?\s+tài\s+ch[ií]nh(?!\w)", re.IGNORECASE), "Bộ Tài chính"),
)


# --- Tầng 2: Từ điển cụm từ ngữ cảnh (Contextual Phrase Dictionary) ---
# Mỗi phần tử: (regex_pattern_str, replacement, preserve_proper_case)
# Lưu ý: pattern chạy trên văn bản đã qua Tầng 1; tự động sắp theo độ dài mẫu giảm dần khi biên dịch.
_RAW_PHRASE_RULES: Tuple[Tuple[str, str, bool], ...] = (
    # --- Doanh nghiệp, pháp nhân & tiêu đề báo cáo ---
    (r"công\s+ty\s+c[oổ]?\s+ph[aầ]?n\s+s[uữ]?a\s+vi[eệ]?t\s+nam", "Công ty Cổ phần Sữa Việt Nam", True),
    (r"ngân\s+hàng\s+thư[oơ]?ng\s+m[aạ]?i\s+c[oổ]?\s+ph[aầ]?n", "Ngân hàng Thương mại Cổ phần", True),
    (r"công\s+ty\s+trách\s+nhi[eệ]?m\s+h[uữ]?u\s+h[aạ]?n\s+m[oộ]?t\s+thành\s+viên", "Công ty Trách nhiệm hữu hạn Một thành viên", True),
    (r"công\s+ty\s+trách\s+nhi[eệ]?m\s+h[uữ]?u\s+h[aạ]?n", "Công ty Trách nhiệm hữu hạn", True),
    (r"công\s+ty\s+tnhh\s+m[oộ]?t\s+thành\s+viên", "Công ty TNHH Một thành viên", True),
    (r"công\s+ty\s+c[oổ]?\s+ph[aầ]?n", "Công ty Cổ phần", True),
    (r"t[oổ]?ng\s+công\s+ty", "Tổng Công ty", True),
    (r"t[aậ]?p\s+đo[aà]?n", "Tập đoàn", True),
    (r"vi[eệ]?t\s+nam", "Việt Nam", True),
    (r"c[oổ]?\s+ph[aầ]?n", "cổ phần", False),
    (r"trách\s+nhi[eệ]?m\s+h[uữ]?u\s+h[aạ]?n", "trách nhiệm hữu hạn", False),
    (r"m[oộ]?t\s+thành\s+viên", "một thành viên", False),
    (r"thư[oơ]?ng\s+m[aạ]?i", "thương mại", False),

    # --- Tiêu đề báo cáo, kỳ báo cáo, cột bảng & chân trang ---
    (r"báo\s+cáo\s+tình\s+hình\s+tài\s+ch[ií]nh", "báo cáo tình hình tài chính", False),
    (r"b[aả]?ng\s+cân\s+đ[oố]?i\s+k[eế]?\s+to[aá]?n", "bảng cân đối kế toán", False),
    (r"báo\s+cáo\s+k[eế]?t\s+qu[aả]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+kinh\s+doanh", "báo cáo kết quả hoạt động kinh doanh", False),
    (r"báo\s+cáo\s+lưu\s+chuy[eể]?n\s+ti[eề]?n\s+t[eệ]?", "báo cáo lưu chuyển tiền tệ", False),
    (r"b[aả]?n\s+thuy[eế]?t\s+minh\s+b[aá]?o\s+cáo\s+tài\s+ch[ií]nh", "bản thuyết minh báo cáo tài chính", False),
    (r"b[aá]?o\s+cáo\s+tài\s+ch[ií]nh", "báo cáo tài chính", False),
    (r"phư[oơ]?ng\s+pháp\s+gián\s+ti[eế]?p", "phương pháp gián tiếp", False),
    (r"phư[oơ]?ng\s+pháp\s+tr[uự]?c\s+ti[eế]?p", "phương pháp trực tiếp", False),
    (r"t[aạ]?i\s+ngày", "tại ngày", False),
    (r"k[eế]?t\s+th[uú]?c\s+(?:vào\s+)?ngày", "kết thúc ngày", False),
    (r"k[eế]?t\s+th[uú]?c", "kết thúc", False),
    (r"ti[eế]?p\s+theo", "tiếp theo", False),
    (r"mã\s+s[oốó]?", "mã số", False),
    (r"ch[iỉ]?\s+tiêu", "chỉ tiêu", False),
    (r"thuy[eế]?t\s+minh", "thuyết minh", False),
    (r"đơn\s+v[iị]?\s+tính", "đơn vị tính", False),
    (r"m[aẫ]?u\s+s[oốó]?", "mẫu số", False),
    (r"s[oố]?\s+cu[oố]?i\s+năm", "số cuối năm", False),
    (r"s[oố]?\s+đ[aầ]?u\s+năm", "số đầu năm", False),
    (r"s[oố]?\s+cu[oố]?i\s+k[yỳ]?", "số cuối kỳ", False),
    (r"s[oố]?\s+đ[aầ]?u\s+k[yỳ]?", "số đầu kỳ", False),
    (r"các\s+thuy[eế]?t\s+minh\s+đ[ií]?nh\s+kèm\s+là\s+b[oộ]?\s+ph[aậ]?n\s+h[oợ]?p\s+thành\s+c[uủ]?a", "các thuyết minh đính kèm là bộ phận hợp thành của", False),
    (r"c[uủ]?a\s+b[oộ]?\s+tài\s+ch[ií]nh", "của Bộ Tài chính", True),
    (r"b[oộ]?\s+ph[aậ]?n\s+h[oợ]?p\s+thành\s+c[uủ]?a", "bộ phận hợp thành của", False),
    (r"đ[ií]?nh\s+kèm", "đính kèm", False),
    (r"ngư[oờ]?i\s+l[aậ]?p\s+bi[eể]?u", "người lập biểu", False),
    (r"ngư[oờ]?i\s+l[aậ]?p", "người lập", False),
    (r"ngư[oờ]?i\s+soát\s+xét", "người soát xét", False),
    (r"ngư[oờ]?i\s+duy[eệ]?t", "người duyệt", False),
    (r"k[eế]?\s+to[aá]?n\s+trư[oở]?ng", "kế toán trưởng", False),
    (r"k[eế]?\s+ton\s+tr[uư][oở]?ng", "kế toán trưởng", False),
    (r"t[oổ]?ng\s+gi[aá]?m\s+đ[oố]?c", "tổng giám đốc", False),
    (r"gi[aá]?m\s+đ[oố]?c\s+đi[eề]?u\s+hành\s+tài\s+ch[ií]nh", "giám đốc điều hành tài chính", False),
    (r"gi[aá]?m\s+đ[oố]?c", "giám đốc", False),
    (r"ch[uủ]?\s+t[iị]?ch\s+h[oộ]?i\s+đ[oồ]?ng\s+qu[aả]?n\s+tr[iị]?", "chủ tịch hội đồng quản trị", False),

    # --- B01: Tài sản ngắn hạn & dài hạn ---
    (r"t[oổô]?ng\s+c[oộ]?ng\s+tài\s+s[aả]?n", "tổng cộng tài sản", False),
    (r"t[oổô]?ng\s+tài\s+s[aả]?n", "tổng tài sản", False),
    (r"t[oổô]?ng\s+c[oộ]?ng\s+ngu[oồ]?n\s+v[oốó]?n", "tổng cộng nguồn vốn", False),
    (r"t[oổô]?ng\s+ngu[oồ]?n\s+v[oốó]?n", "tổng nguồn vốn", False),
    (r"ti[eề]?n\s+và\s+các\s+kho[aả]?n\s+tương\s+đương\s+ti[eề]?n", "tiền và các khoản tương đương tiền", False),
    (r"các\s+kho[aả]?n\s+tương\s+đương\s+ti[eề]?n", "các khoản tương đương tiền", False),
    (r"ti[eề]?n\s+và\s+tương\s+đương\s+ti[eề]?n", "tiền và tương đương tiền", False),
    (r"tương\s+đư[oơ]?ng\s+ti[eề]?n", "tương đương tiền", False),
    (r"t[uư][oơ]?ng\s+đư[oơ]?ng", "tương đương", False),
    (r"đ[aầ]?u\s+tư\s+n[aắ]?m\s+gi[uữ]?\s+đ[eế]?n\s+ngày\s+đáo\s+h[aạ]?n", "đầu tư nắm giữ đến ngày đáo hạn", False),
    (r"n[aắ]?m\s+gi[uữ]?\s+đ[eế]?n\s+ngày\s+đáo\s+h[aạ]?n", "nắm giữ đến ngày đáo hạn", False),
    (r"ch[uứ]?ng\s+khoán\s+kinh\s+doanh", "chứng khoán kinh doanh", False),
    (r"d[uự]?\s+ph[oò]?ng\s+gi[aả]?m\s+giá\s+ch[uứ]?ng\s+khoán\s+kinh\s+doanh", "dự phòng giảm giá chứng khoán kinh doanh", False),
    (r"d[uự]?\s+ph[oò]?ng\s+gi[aả]?m\s+giá\s+hàng\s+t[oồ]?n\s+kho", "dự phòng giảm giá hàng tồn kho", False),
    (r"d[uự]?\s+ph[oò]?ng\s+gi[aả]?m\s+giá\s+đ[aầ]?u\s+tư\s+tài\s+ch[ií]nh", "dự phòng giảm giá đầu tư tài chính", False),
    (r"d[uự]?\s+ph[oò]?ng\s+đ[aầ]?u\s+tư\s+tài\s+ch[ií]nh", "dự phòng đầu tư tài chính", False),
    (r"d[uự]?\s+ph[oò]?ng\s+ph[aả]?i\s+thu\s+(?:ng[aắă]?n\s+h[aạ]?n\s+|dài\s+h[aạ]?n\s+)?khó\s+đòi", "dự phòng phải thu khó đòi", False),
    (r"d[uự]?\s+ph[oò]?ng\s+ph[aả]?i\s+tr[aả]?", "dự phòng phải trả", False),
    (r"d[uự]?\s+ph[oò]?ng\s+gi[aả]?m\s+giá", "dự phòng giảm giá", False),
    (r"d[uự]?\s+ph[oò]?ng", "dự phòng", False),
    (r"tr[aả]?\s+trư[oớ]?c\s+cho\s+ngư[oờ]?i\s+bán", "trả trước cho người bán", False),
    (r"ngư[oờ]?i\s+mua\s+tr[aả]?\s+ti[eề]?n\s+trư[oớ]?c", "người mua trả tiền trước", False),
    (r"ph[aả]?i\s+thu\s+n[oộ]?i\s+b[oộ]?", "phải thu nội bộ", False),
    (r"ph[aả]?i\s+tr[aả]?\s+n[oộ]?i\s+b[oộ]?", "phải trả nội bộ", False),
    (r"ph[aả]?i\s+thu\s+v[eề]?\s+cho\s+vay", "phải thu về cho vay", False),
    (r"ph[aả]?i\s+thu\s+c[uủ]?a\s+khách\s+hàng", "phải thu của khách hàng", False),
    (r"ph[aả]?i\s+thu\s+khách\s+hàng", "phải thu khách hàng", False),
    (r"ph[aả]?i\s+thu", "phải thu", False),
    (r"ph[aả]?i\s+tr[aả]?\s+ngư[oờ]?i\s+bán", "phải trả người bán", False),
    (r"ph[aả]?i\s+tr[aả]?\s+ngư[oờ]?i\s+lao\s+đ[oộ]?ng", "phải trả người lao động", False),
    (r"chi\s+phí\s+ph[aả]?i\s+tr[aả]?", "chi phí phải trả", False),
    (r"ph[aả]?i\s+tr[aả]?", "phải trả", False),
    (r"hàng\s+t[oồ]?n\s+kho", "hàng tồn kho", False),
    (r"tài\s+s[aả]?n\s+thi[eế]?u\s+ch[oờ]?\s+x[uử]?\s+lý", "tài sản thiếu chờ xử lý", False),
    (r"chi\s+phí\s+tr[aả]?\s+trư[oớ]?c", "chi phí trả trước", False),
    (r"thu[eế]?\s+giá\s+tr[iị]?\s+gia\s+tăng\s+đư[oợ]?c\s+kh[aấ]?u\s+tr[uừ]?", "thuế giá trị gia tăng được khấu trừ", False),
    (r"thu[eế]?\s+gtgt\s+đư[oợ]?c\s+kh[aấ]?u\s+tr[uừ]?", "thuế GTGT được khấu trừ", False),
    (r"đư[oợ]?c\s+kh[aấ]?u\s+tr[uừ]?", "được khấu trừ", False),
    (r"thu[eế]?\s+và\s+các\s+kho[aả]?n\s+khác\s+ph[aả]?i\s+thu\s+nhà\s+nư[oớ]?c", "thuế và các khoản khác phải thu Nhà nước", False),
    (r"thu[eế]?\s+và\s+các\s+kho[aả]?n\s+ph[aả]?i\s+n[oộ]?p\s+nhà\s+nư[oớ]?c", "thuế và các khoản phải nộp Nhà nước", False),
    (r"thu[eế]?\s+ph[aả]?i\s+n[oộ]?p\s+ngân\s+sách\s+nhà\s+nư[oớ]?c", "thuế phải nộp Ngân sách Nhà nước", False),
    (r"ngân\s+sách\s+nhà\s+nư[oớ]?c", "Ngân sách Nhà nước", True),
    (r"nhà\s+nư[oớ]?c", "Nhà nước", True),
    (r"tài\s+s[aả]?n\s+c[oố]?\s+đ[iị]?nh\s+h[uữ]?u\s+hình", "tài sản cố định hữu hình", False),
    (r"tài\s+s[aả]?n\s+c[oố]?\s+đ[iị]?nh\s+vô\s+hình", "tài sản cố định vô hình", False),
    (r"tài\s+s[aả]?n\s+c[oố]?\s+đ[iị]?nh\s+thuê\s+tài\s+ch[ií]nh", "tài sản cố định thuê tài chính", False),
    (r"tài\s+s[aả]?n\s+c[oố]?\s+đ[iị]?nh", "tài sản cố định", False),
    (r"c[oố]?\s+đ[iị]?nh", "cố định", False),
    (r"giá\s+tr[iị]?\s+hao\s+m[oò]?n\s+l[uũ]?y\s+k[eếé]?", "giá trị hao mòn lũy kế", False),
    (r"hao\s+m[oò]?n\s+l[uũ]?y\s+k[eếé]?", "hao mòn lũy kế", False),
    (r"l[uũ]?y\s+k[eếé]?\s+đ[eế]?n\s+cu[oố]?i\s+năm\s+trư[oớ]?c", "lũy kế đến cuối năm trước", False),
    (r"l[uũ]?y\s+k[eếé]?\s+đ[eế]?n\s+cu[oố]?i\s+k[yỳ]?\s+trư[oớ]?c", "lũy kế đến cuối kỳ trước", False),
    (r"l[uũ]?y\s+k[eếé]?", "lũy kế", False),
    (r"b[aấ]?t\s+đ[oộ]?ng\s+s[aả]?n\s+đ[aầ]?u\s+tư", "bất động sản đầu tư", False),
    (r"b[aấ]?t\s+đ[oộ]?ng\s+s[aả]?n", "bất động sản", False),
    (r"tài\s+s[aả]?n\s+d[oở]?\s+dang", "tài sản dở dang", False),
    (r"xây\s+d[uự]?ng\s+cơ\s+b[aả]?n\s+d[oở]?\s+dang", "xây dựng cơ bản dở dang", False),
    (r"chi\s+phí\s+s[aả]?n\s+xu[aấ]?t,?\s+kinh\s+doanh\s+d[oở]?\s+dang", "chi phí sản xuất, kinh doanh dở dang", False),
    (r"xây\s+d[uự]?ng\s+cơ\s+b[aả]?n", "xây dựng cơ bản", False),
    (r"cơ\s+b[aả]?n\s+d[oở]?\s+dang", "cơ bản dở dang", False),
    (r"d[oở]?\s+dang", "dở dang", False),
    (r"đ[aầ]?u\s+tư\s+góp\s+v[oốó]?n\s+vào\s+(?:các\s+)?đơn\s+v[iị]?\s+khác", "đầu tư góp vốn vào đơn vị khác", False),
    (r"đ[aầ]?u\s+tư\s+vào\s+(?:các\s+)?công\s+ty\s+liên\s+doanh,?\s+liên\s+k[eế]?t", "đầu tư vào công ty liên doanh, liên kết", False),
    (r"đ[aầ]?u\s+tư\s+vào\s+(?:các\s+)?công\s+ty\s+con", "đầu tư vào công ty con", False),
    (r"liên\s+doanh,?\s+liên\s+k[eế]?t", "liên doanh, liên kết", False),
    (r"công\s+ty\s+liên\s+k[eế]?t", "công ty liên kết", False),
    (r"liên\s+k[eế]?t", "liên kết", False),
    (r"đơn\s+v[iị]?\s+khác", "đơn vị khác", False),
    (r"đ[aầ]?u\s+tư\s+tài\s+ch[ií]nh", "đầu tư tài chính", False),
    (r"đ[aầ]?u\s+tư\s+góp\s+v[oốó]?n", "đầu tư góp vốn", False),
    (r"đ[aầ]?u\s+tư\s+phát\s+tri[eể]?n", "đầu tư phát triển", False),
    (r"đ[aầ]?u\s+tư", "đầu tư", False),
    (r"tài\s+s[aả]?n\s+thu[eế]?\s+thu\s+nh[aậ]?p\s+hoãn\s+l[aạ]?i", "tài sản thuế thu nhập hoãn lại", False),
    (r"thu[eế]?\s+thu\s+nh[aậ]?p\s+hoãn\s+l[aạ]?i\s+ph[aả]?i\s+tr[aả]?", "thuế thu nhập hoãn lại phải trả", False),
    (r"hoãn\s+l[aạ]?i", "hoãn lại", False),
    (r"tài\s+s[aả]?n", "tài sản", False),

    # --- B01: Nợ phải trả & Vốn chủ sở hữu ---
    (r"ngu[oồ]?n\s+v[oốó]?n", "nguồn vốn", False),
    (r"n[oợ]?\s+ph[aả]?i\s+tr[aả]?", "nợ phải trả", False),
    (r"n[oợ]?\s+ng[aắă]?n\s+h[aạ]?n", "nợ ngắn hạn", False),
    (r"n[oợ]?\s+dài\s+h[aạ]?n", "nợ dài hạn", False),
    (r"và\s+n[oợ]?\s+thuê\s+tài\s+ch[ií]nh", "và nợ thuê tài chính", False),
    (r"vay\s+và\s+n[oợ]?", "vay và nợ", False),
    (r"doanh\s+thu\s+chưa\s+th[uự]?c\s+hi[eệ]?n", "doanh thu chưa thực hiện", False),
    (r"qu[yỹ]?\s+khen\s+thư[oở]?ng\s+và\s+phúc\s+l[oợ]?i", "quỹ khen thưởng và phúc lợi", False),
    (r"qu[yỹ]?\s+khen\s+thư[oở]?ng,?\s+phúc\s+l[oợ]?i", "quỹ khen thưởng, phúc lợi", False),
    (r"qu[yỹ]?\s+đ[aầ]?u\s+tư\s+phát\s+tri[eể]?n", "quỹ đầu tư phát triển", False),
    (r"qu[yỹ]?\s+bình\s+[oổ]?n\s+giá", "quỹ bình ổn giá", False),
    (r"qu[yỹ]?\s+phát\s+tri[eể]?n\s+khoa\s+h[oọ]?c", "quỹ phát triển khoa học", False),
    (r"qu[yỹ]?\s+khác", "quỹ khác", False),
    (r"v[oốóô]?n\s+ch[uủ]?\s+s[oở]?\s+h[uữ]?u", "vốn chủ sở hữu", False),
    (r"v[oốóô]?n\s+góp\s+c[uủ]?a\s+ch[uủ]?\s+s[oở]?\s+h[uữ]?u", "vốn góp của chủ sở hữu", False),
    (r"c[uủ]?a\s+ch[uủ]?\s+s[oở]?\s+h[uữ]?u", "của chủ sở hữu", False),
    (r"ch[uủ]?\s+s[oở]?\s+h[uữ]?u", "chủ sở hữu", False),
    (r"th[aặ]?ng\s+[dđ]ư\s+v[oốó]?n\s+c[oổ]?\s+ph[aầ]?n", "thặng dư vốn cổ phần", False),
    (r"v[oốó]?n\s+c[oổ]?\s+ph[aầ]?n", "vốn cổ phần", False),
    (r"v[oốó]?n\s+khác", "vốn khác", False),
    (r"c[oổ]?\s+phi[eế]?u\s+qu[yỹ]?", "cổ phiếu quỹ", False),
    (r"c[oổ]?\s+phi[eế]?u\s+ph[oổ]?\s+thông", "cổ phiếu phổ thông", False),
    (r"c[oổ]?\s+phi[eế]?u\s+ưu\s+đãi", "cổ phiếu ưu đãi", False),
    (r"c[oổ]?\s+phi[eế]?u", "cổ phiếu", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+sau\s+thu[eế]?\s+ch[uư]?a\s+phân\s+ph[oố]?i", "lợi nhuận sau thuế chưa phân phối", False),
    (r"lnst\s+ch[uư]?a\s+phân\s+ph[oố]?i", "LNST chưa phân phối", True),
    (r"ch[uư]?a\s+phân\s+ph[oố]?i", "chưa phân phối", False),
    (r"l[oợ]?i\s+ích\s+c[oổ]?\s+đ[oô]?ng\s+không\s+ki[eể]?m\s+soát", "lợi ích cổ đông không kiểm soát", False),
    (r"c[oổ]?\s+đ[oô]?ng\s+không\s+ki[eể]?m\s+soát", "cổ đông không kiểm soát", False),
    (r"ngu[oồ]?n\s+kinh\s+phí", "nguồn kinh phí", False),

    # --- B02: Kết quả hoạt động kinh doanh ---
    (r"doanh\s+thu\s+bán\s+hàng\s+và\s+cung\s+c[aấ]?p\s+d[iị]?ch\s+v[uụ]?", "doanh thu bán hàng và cung cấp dịch vụ", False),
    (r"các\s+kho[aả]?n\s+gi[aả]?m\s+tr[uừ]?\s+doanh\s+thu", "các khoản giảm trừ doanh thu", False),
    (r"doanh\s+thu\s+thu[aầ]?n\s+v[eề]?\s+bán\s+hàng\s+và\s+cung\s+c[aấ]?p\s+d[iị]?ch\s+v[uụ]?", "doanh thu thuần về bán hàng và cung cấp dịch vụ", False),
    (r"doanh\s+thu\s+thu[aầ]?n\s+v[eề]?\s+bán\s+hàng", "doanh thu thuần về bán hàng", False),
    (r"giá\s+v[oốó]?n\s+hàng\s+bán\s+và\s+d[iị]?ch\s+v[uụ]?\s+cung\s+c[aấ]?p", "giá vốn hàng bán và dịch vụ cung cấp", False),
    (r"giá\s+v[oốó]?n\s+hàng\s+bán", "giá vốn hàng bán", False),
    (r"cung\s+c[aấ]?p\s+d[iị]?ch\s+v[uụ]?", "cung cấp dịch vụ", False),
    (r"c[aấ]?p\s+d[iị]?ch\s+v[uụ]?", "cấp dịch vụ", False),
    (r"cung\s+c[aấ]?p", "cung cấp", False),
    (r"d[iị]?ch\s+v[uụ]?\s+cung\s+c[aấ]?p", "dịch vụ cung cấp", False),
    (r"d[iị]?ch\s+v[uụ]?", "dịch vụ", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+g[oộ]?p\s+v[eề]?\s+bán\s+hàng", "lợi nhuận gộp về bán hàng", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+g[oộ]?p", "lợi nhuận gộp", False),
    (r"doanh\s+thu\s+ho[aạ]?t\s+đ[oộ]?ng\s+tài\s+ch[ií]nh", "doanh thu hoạt động tài chính", False),
    (r"chi\s+ph[ií]\s+lãi\s+vay", "chi phí lãi vay", False),
    (r"chi\s+ph[ií]\s+đi\s+vay", "chi phí đi vay", False),
    (r"chi\s+ph[ií]\s+qu[aả]?n\s+lý\s+doanh\s+nghi[eệ]?p", "chi phí quản lý doanh nghiệp", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+thu[aầ]?n\s+t[uừ]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+kinh\s+doanh", "lợi nhuận thuần từ hoạt động kinh doanh", False),
    (r"k[eế]?t\s+qu[aả]?\s+t[uừ]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+khác", "kết quả từ hoạt động khác", False),
    (r"t[oổô]?ng\s+l[oợ]?i\s+nhu[aậ]?n\s+k[eế]?\s+to[aá]?n\s+trư[oớ]?c\s+thu[eế]?", "tổng lợi nhuận kế toán trước thuế", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+k[eế]?\s+to[aá]?n\s+trư[oớ]?c\s+thu[eế]?", "lợi nhuận kế toán trước thuế", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+trư[oớ]?c\s+thu[eế]?", "lợi nhuận trước thuế", False),
    (r"chi\s+ph[ií]\s+thu[eế]?\s+thu\s+nh[aậ]?p\s+doanh\s+nghi[eệ]?p\s+hi[eệ]?n\s+hành", "chi phí thuế thu nhập doanh nghiệp hiện hành", False),
    (r"chi\s+ph[ií]\s+thu[eế]?\s+thu\s+nh[aậ]?p\s+doanh\s+nghi[eệ]?p\s+hoãn\s+l[aạ]?i", "chi phí thuế thu nhập doanh nghiệp hoãn lại", False),
    (r"chi\s+ph[ií]\s+thu[eế]?\s+tndn\s+hi[eệ]?n\s+hành", "chi phí thuế TNDN hiện hành", False),
    (r"chi\s+ph[ií]\s+thu[eế]?\s+tndn\s+hoãn\s+l[aạ]?i", "chi phí thuế TNDN hoãn lại", False),
    (r"l[oợ]?i\s+ích\s+thu[eế]?\s+tndn\s+hoãn\s+l[aạ]?i", "lợi ích thuế TNDN hoãn lại", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+sau\s+thu[eế]?\s+thu\s+nh[aậ]?p\s+doanh\s+nghi[eệ]?p", "lợi nhuận sau thuế thu nhập doanh nghiệp", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+sau\s+thu[eế]?\s+tndn", "lợi nhuận sau thuế TNDN", False),
    (r"l[oợ]?i\s+nhu[aậ]?n\s+sau\s+thu[eế]?", "lợi nhuận sau thuế", False),
    (r"l[oợ]?i\s+nhu[aậ]?n", "lợi nhuận", False),
    (r"l[oợ]?i\s+ích", "lợi ích", False),
    (r"lãi\s+cơ\s+b[aả]?n\s+trên\s+c[oổ]?\s+phi[eế]?u", "lãi cơ bản trên cổ phiếu", False),
    (r"lãi\s+suy\s+gi[aả]?m\s+trên\s+c[oổ]?\s+phi[eế]?u", "lãi suy giảm trên cổ phiếu", False),

    # --- B03: Lưu chuyển tiền tệ ---
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+thu[aầ]?n\s+t[uừr]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+kinh\s+doanh", "lưu chuyển tiền thuần từ hoạt động kinh doanh", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+thu[aầ]?n\s+t[uừr]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+[dđ][aầ]?u\s+t[uư]", "lưu chuyển tiền thuần từ hoạt động đầu tư", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+thu[aầ]?n\s+t[uừr]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+tài\s+ch[ií]nh", "lưu chuyển tiền thuần từ hoạt động tài chính", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+t[uừù]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+kinh\s+doanh", "lưu chuyển tiền từ hoạt động kinh doanh", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+t[uừù]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+[dđ][aầ]?u\s+t[uư]", "lưu chuyển tiền từ hoạt động đầu tư", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+t[uừù]?\s+ho[aạ]?t\s+đ[oộ]?ng\s+tài\s+ch[ií]nh", "lưu chuyển tiền từ hoạt động tài chính", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+thu[aầ]?n", "lưu chuyển tiền thuần", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n\s+t[eệ]?", "lưu chuyển tiền tệ", False),
    (r"l[uư]u\s+chuy[eể]?n\s+ti[eề]?n", "lưu chuyển tiền", False),
    (r"đi[eề]?u\s+ch[iỉ]?nh\s+cho\s+các\s+kho[aả]?n", "điều chỉnh cho các khoản", False),
    (r"kh[aấ]?u\s+hao\s+và\s+phân\s+b[oổ]?", "khấu hao và phân bổ", False),
    (r"kh[aấ]?u\s+hao", "khấu hao", False),
    (r"phân\s+b[oổ]?", "phân bổ", False),
    (r"l[oỗ]?/\(lãi\)", "lỗ/(lãi)", False),
    (r"lãi/l[oỗ]?", "lãi/lỗ", False),
    (r"chênh\s+l[eệ]?ch\s+t[yỷ]?\s+giá", "chênh lệch tỷ giá", False),
    (r"đánh\s+giá\s+l[aạ]?i", "đánh giá lại", False),
    (r"kho[aả]?n\s+m[uụ]?c\s+ti[eề]?n\s+t[eệ]?\s+có\s+g[oố]?c\s+ngo[aạ]?i\s+t[eệ]?", "khoản mục tiền tệ có gốc ngoại tệ", False),
    (r"có\s+g[oố]?c\s+ngo[aạ]?i\s+t[eệ]?", "có gốc ngoại tệ", False),
    (r"ngo[aạ]?i\s+t[eệ]?", "ngoại tệ", False),
    (r"ti[eề]?n\s+t[eệ]?", "tiền tệ", False),
    (r"thu\s+nh[aậ]?p\s+t[uừ]?\s+c[oổ]?\s+t[uứ]?c", "thu nhập từ cổ tức", False),
    (r"c[oổ]?\s+t[uứ]?c", "cổ tức", False),
    (r"lãi\s+ti[eề]?n\s+g[uử]?i", "lãi tiền gửi", False),
    (r"ti[eề]?n\s+g[uử]?i\s+có\s+k[yì]?\s+h[aạ]?n", "tiền gửi có kỳ hạn", False),
    (r"ti[eề]?n\s+g[uử]?i", "tiền gửi", False),
    (r"có\s+k[yì]?\s+h[aạ]?n", "có kỳ hạn", False),
    (r"trư[oớ]?c\s+nh[uữ]?ng\s+thay\s+đ[oổ]?i\s+v[oốó]?n\s+lưu\s+đ[oộ]?ng", "trước những thay đổi vốn lưu động", False),
    (r"thay\s+đ[oổ]?i\s+v[oốó]?n\s+lưu\s+đ[oộ]?ng", "thay đổi vốn lưu động", False),
    (r"v[oốó]?n\s+lưu\s+đ[oộ]?ng", "vốn lưu động", False),
    (r"bi[eế]?n\s+đ[oộ]?ng", "biến động", False),
    (r"ti[eề]?n\s+lãi\s+vay\s+đã\s+tr[aả]?", "tiền lãi vay đã trả", False),
    (r"thu[eế]?\s+thu\s+nh[aậ]?p\s+doanh\s+nghi[eệ]?p\s+đã\s+n[oộ]?p", "thuế thu nhập doanh nghiệp đã nộp", False),
    (r"ti[eề]?n\s+chi\s+khác\s+cho\s+ho[aạ]?t\s+đ[oộ]?ng\s+kinh\s+doanh", "tiền chi khác cho hoạt động kinh doanh", False),
    (r"ti[eề]?n\s+chi\s+mua", "tiền chi mua", False),
    (r"ti[eề]?n\s+chi\s+ti[eề]?n\s+g[uử]?i", "tiền chi tiền gửi", False),
    (r"ti[eề]?n\s+chi\s+đ[aầ]?u\s+tư", "tiền chi đầu tư", False),
    (r"ti[eề]?n\s+chi\s+cho\s+vay", "tiền chi cho vay", False),
    (r"ti[eề]?n\s+chi", "tiền chi", False),
    (r"ti[eề]?n\s+thu\s+t[uừ]?\s+thanh\s+lý", "tiền thu từ thanh lý", False),
    (r"ti[eề]?n\s+thu\s+t[uừ]?\s+ti[eề]?n\s+g[uử]?i", "tiền thu từ tiền gửi", False),
    (r"ti[eề]?n\s+thu\s+t[uừ]?\s+phát\s+hành", "tiền thu từ phát hành", False),
    (r"ti[eề]?n\s+thu\s+t[uừ]?\s+đi\s+vay", "tiền thu từ đi vay", False),
    (r"ti[eề]?n\s+thu\s+h[oồ]?i", "tiền thu hồi", False),
    (r"ti[eề]?n\s+thu\s+lãi", "tiền thu lãi", False),
    (r"ti[eề]?n\s+thu\s+khác", "tiền thu khác", False),
    (r"ti[eề]?n\s+thu", "tiền thu", False),
    (r"ti[eề]?n\s+tr[aả]?\s+n[oợ]?\s+g[oố]?c", "tiền trả nợ gốc", False),
    (r"ti[eề]?n\s+tr[aả]?\s+l[aạ]?i", "tiền trả lại", False),
    (r"như[oợ]?ng\s+bán", "nhượng bán", False),
    (r"công\s+c[uụ]?\s+n[oợ]?", "công cụ nợ", False),

    # --- Cụm bổ nghĩa phổ biến trong toàn bộ BCTC ---
    (r"ho[aạ]?t\s+đ[oộ]?ng\s+kinh\s+doanh", "hoạt động kinh doanh", False),
    (r"ho[aạ]?t\s+đ[oộ]?ng\s+tài\s+ch[ií]nh", "hoạt động tài chính", False),
    (r"ho[aạ]?t\s+đ[oộ]?ng\s+đ[aầ]?u\s+tư", "hoạt động đầu tư", False),
    (r"ho[aạ]?t\s+đ[oộ]?ng\s+khác", "hoạt động khác", False),
    (r"t[uừr]?\s+ho[aạ]?t\s+đ[oộ]?ng", "từ hoạt động", False),
    (r"ho[aạ]?t\s+đ[oộ]?ng", "hoạt động", False),
    (r"ng[aắă]?n\s+h[aạ]?n", "ngắn hạn", False),
    (r"dài\s+h[aạ]?n", "dài hạn", False),
    (r"đáo\s+h[aạ]?n", "đáo hạn", False),
    (r"h[uữ]?u\s+h[aạ]?n", "hữu hạn", False),
    (r"k[yì]?\s+h[aạ]?n", "kỳ hạn", False),
    (r"gi[aả]?m\s+giá", "giảm giá", False),
    (r"gi[aả]?m\s+tr[uừ]?", "giảm trừ", False),
    (r"giá\s+tr[iị]?", "giá trị", False),
    (r"thu\s+nh[aậ]?p", "thu nhập", False),
    (r"doanh\s+nghi[eệ]?p", "doanh nghiệp", False),
    (r"lao\s+đ[oộ]?ng", "lao động", False),
    (r"h[oợ]?p\s+đ[oồ]?ng", "hợp đồng", False),
    (r"n[oộ]?i\s+b[oộ]?", "nội bộ", False),
    (r"th[uự]?c\s+hi[eệ]?n", "thực hiện", False),
    (r"th[uự]?c\s+t[eế]?", "thực tế", False),
    (r"ph[aả]?i\s+n[oộ]?p", "phải nộp", False),
    (r"đã\s+n[oộ]?p", "đã nộp", False),
    (r"đã\s+tr[aả]?", "đã trả", False),
    (r"tr[aả]?\s+trư[oớ]?c", "trả trước", False),
    (r"tr[aả]?\s+l[aạ]?i", "trả lại", False),
    (r"bán\s+l[aạ]?i", "bán lại", False),
    (r"mua\s+l[aạ]?i", "mua lại", False),
    (r"chi\s+ph[ií]", "chi phí", False),
    (r"k[eế]?t\s+qu[aả]?", "kết quả", False),
    (r"s[aả]?n\s+xu[aấ]?t", "sản xuất", False),
    (r"xu[aấ]?t\s+kh[aẩ]?u", "xuất khẩu", False),
    (r"nh[aậ]?p\s+kh[aẩ]?u", "nhập khẩu", False),
    (r"chi[eế]?t\s+kh[aấ]?u", "chiết khấu", False),
    (r"tài\s+tr[oợ]?", "tài trợ", False),
    (r"b[aả]?o\s+hi[eể]?m", "bảo hiểm", False),
    (r"ký\s+qu[yỹ]?", "ký quỹ", False),
    (r"ký\s+cư[oợ]?c", "ký cược", False),
    (r"ki[eể]?m\s+toán", "kiểm toán", False),
    (r"ki[eể]?m\s+soát", "kiểm soát", False),
    (r"tài\s+ch[ií]nh", "tài chính", False),
)


# --- Tầng 3: Từ đơn đơn nghĩa (chắc chắn là lỗi OCR mất chữ, không trùng từ tiếng Việt/Anh hợp lệ) ---
_UNAMBIGUOUS_WORD_MAP: Dict[str, str] = {
    "thuyt": "thuyết",
    "ngưi": "người",
    "ngui": "người",
    "trưc": "trước",
    "đưc": "được",
    "ngn": "ngắn",
    "khon": "khoản",
    "nhun": "nhuận",
    "nghip": "nghiệp",
    "chuyn": "chuyển",
    "nhp": "nhập",
    "hin": "hiện",
    "thun": "thuần",
    "dch": "dịch",
    "trin": "triển",
    "nưc": "nước",
    "phng": "phòng",
    "qun": "quản",
    "đn": "đến",
    "lch": "lệch",
    "ngun": "nguồn",
    "vón": "vốn",
    "tông": "tổng",
    "cui": "cuối",
    "nhng": "những",
    "triu": "triệu",
    "nghn": "nghìn",
    "mưi": "mười",
    "thưng": "thưởng",
    "trưng": "trưởng",
    "điu": "điều",
    "chnh": "chỉnh",
    "ngoi": "ngoại",
    "tưc": "tức",
    "hiu": "hiệu",
    "nhưng": "nhưng",  # Giữ nguyên từ hợp lệ 'nhưng' (không sửa đơn lẻ)
    "đnh": "định",
    "phåi": "phải",
    "trå": "trả",
    "sån": "sản",
    "lüy": "lũy",
    "lūy": "lũy",
    "cůa": "của",
    "lăi": "lãi",
}
# Loại bỏ các mục giữ nguyên để regex gọn hơn
_UNAMBIGUOUS_WORD_MAP = {k: v for k, v in _UNAMBIGUOUS_WORD_MAP.items() if k != v}


# Nhãn nguyên ô đặc biệt (chỉ áp dụng khi toàn bộ nhãn chỉ tiêu khớp nguyên chuỗi)
_EXACT_LABEL_MAP: Dict[str, str] = {
    "tin": "Tiền",
    "tài sn": "Tài sản",
    "ngun vn": "Nguồn vốn",
    "ngun vón": "Nguồn vốn",
    "n phi tr": "Nợ phải trả",
    "n ngn hn": "Nợ ngắn hạn",
    "n dài hn": "Nợ dài hạn",
    "vn ch s hu": "Vốn chủ sở hữu",
    "vn c phn": "Vốn cổ phần",
    "hàng tn kho": "Hàng tồn kho",
}


class VietnameseOCRDictionary:
    """Bộ khôi phục từ điển tiếng Việt chuyên biệt cho lỗi OCR đọc thiếu ký tự trên BCTC."""

    _COMPILED_PHRASES: Optional[List[Tuple[Pattern[str], str, bool]]] = None
    _COMPILED_WORD_RE: Optional[Pattern[str]] = None

    @classmethod
    def _ensure_compiled(cls) -> None:
        if cls._COMPILED_PHRASES is not None:
            return
        # Sắp xếp cụm dài trước để ưu tiên khớp ngữ cảnh rộng nhất
        ordered = sorted(_RAW_PHRASE_RULES, key=lambda item: len(item[1]), reverse=True)
        cls._COMPILED_PHRASES = [
            (re.compile(rf"(?<!\w){pat}(?!\w)", re.IGNORECASE), repl, keep_proper)
            for pat, repl, keep_proper in ordered
        ]
        # Biên dịch regex 1 lượt cho từ điển từ đơn đơn nghĩa
        sorted_words = sorted(_UNAMBIGUOUS_WORD_MAP.keys(), key=len, reverse=True)
        cls._COMPILED_WORD_RE = re.compile(
            r"(?<!\w)(?:" + "|".join(re.escape(w) for w in sorted_words) + r")(?!\w)",
            re.IGNORECASE,
        )

    @staticmethod
    def _match_case(original: str, replacement: str, preserve_proper_case: bool = False) -> str:
        """Bảo toàn kiểu chữ hoa/thường của chuỗi gốc khi khôi phục."""
        letters = [ch for ch in original if ch.isalpha()]
        if letters and all(ch.isupper() for ch in letters):
            return replacement.upper()
        if preserve_proper_case:
            return replacement
        if original and original[0].isupper():
            # Nếu từng từ của cụm gốc đều viết hoa chữ cái đầu (Title Case), giữ Title Case cho từng từ
            orig_words = original.split()
            repl_words = replacement.split()
            if len(orig_words) >= 2 and all(w and w[0].isupper() for w in orig_words):
                return " ".join(
                    (rw[0].upper() + rw[1:]) if rw and not rw.isupper() else rw
                    for rw in repl_words
                )
            return replacement[0].upper() + replacement[1:]
        return replacement

    @classmethod
    def restore(cls, text: str, *, is_line_label: bool = False) -> str:
        """Khôi phục các từ/cụm từ tiếng Việt bị OCR đọc thiếu chữ cái.

        An toàn với số tiền, mã số chỉ tiêu, công thức và văn bản tiếng Việt đã chuẩn:
        nếu chuỗi đầu vào đã đúng chính tả, trả về nguyên trạng không thay đổi.

        Args:
            text: Chuỗi văn bản thô từ OCR (nhãn chỉ tiêu, tên công ty, tiêu đề hoặc toàn trang).
            is_line_label: True khi xử lý một nhãn chỉ tiêu đơn lẻ (bật thêm ánh xạ nguyên ô như `"Tin"` -> `"Tiền"`).

        Returns:
            Chuỗi đã được khôi phục đầy đủ chữ cái tiếng Việt.
        """
        if not text or not text.strip():
            return text
        return _restore_cached(text, is_line_label)

    @classmethod
    def _restore_impl(cls, text: str, is_line_label: bool = False) -> str:
        cls._ensure_compiled()
        out = text

        # Kiểm tra nhanh nhãn nguyên ô (VD: 'Tin' -> 'Tiền')
        if is_line_label:
            stripped = out.strip()
            exact = _EXACT_LABEL_MAP.get(stripped.lower())
            if exact is not None:
                return cls._match_case(stripped, exact)

        # Tầng 1: Chuẩn hóa ký tự ngoại lai không thuộc bảng chữ cái tiếng Việt
        for bad, good in _OCR_FOREIGN_GLYPH_MAP:
            if bad in out:
                out = out.replace(bad, good)

        for pat, repl in _OCR_WORD_GLYPH_PATTERNS:
            out = pat.sub(lambda m, r=repl: cls._match_case(m.group(0), r, preserve_proper_case=r[0].isupper()), out)

        # Tầng 2: Khôi phục theo cụm từ ngữ cảnh (dài -> ngắn)
        assert cls._COMPILED_PHRASES is not None
        for pat, repl, keep_proper in cls._COMPILED_PHRASES:
            def _sub_phrase(m: re.Match, r: str = repl, kp: bool = keep_proper) -> str:
                src = m.group(0)
                if src.lower() == r.lower():
                    return src  # Đã khớp chuẩn -> giữ nguyên cách viết hoa gốc
                return cls._match_case(src, r, preserve_proper_case=kp)

            out = pat.sub(_sub_phrase, out)

        # Tầng 3: Khôi phục từ đơn đơn nghĩa còn sót
        assert cls._COMPILED_WORD_RE is not None

        def _sub_word(m: re.Match) -> str:
            src = m.group(0)
            target = _UNAMBIGUOUS_WORD_MAP.get(src.lower())
            if not target or src.lower() == target.lower():
                return src
            return cls._match_case(src, target)

        out = cls._COMPILED_WORD_RE.sub(_sub_word, out)

        # Nếu là nhãn dòng và sau Tầng 1-3 khớp nhãn nguyên ô (VD: 'Tin' có khoảng trắng)
        if is_line_label:
            stripped = out.strip()
            exact = _EXACT_LABEL_MAP.get(stripped.lower())
            if exact is not None and stripped.lower() != exact.lower():
                return cls._match_case(stripped, exact)

        return out


@lru_cache(maxsize=4096)
def _restore_cached(text: str, is_line_label: bool) -> str:
    return VietnameseOCRDictionary._restore_impl(text, is_line_label=is_line_label)
