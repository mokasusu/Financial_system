"""Từ điển danh mục chuẩn hóa chỉ tiêu Báo cáo tài chính theo Thông tư 200/2014/TT-BTC.

Module này cung cấp:
- BALANCE_SHEET_CANONICAL: Bảng ánh xạ mã số (100, 110, 200, 300, 400...), tên chuẩn,
  từ đồng nghĩa tiếng Việt (không dấu và có dấu) và từ phản mẫu (disambiguation_antipatterns)
  cho Bảng Cân Đối Kế Toán (Mẫu B01-DN).
- INCOME_STATEMENT_CANONICAL: Bảng ánh xạ cho Báo Cáo Kết Quả Hoạt Động Kinh Doanh (Mẫu B02-DN)
  (Mã số 01, 02, 10, 11, 20, 21, 22, 23, 25, 26, 30, 50, 51, 60...).
- GENERIC_FINANCIAL_WORDS: Tập hợp các từ vựng kế toán chung để tính toán điểm tương đồng.
"""
from typing import Any, Dict

# Từ điển chuẩn hóa Bảng Cân Đối Kế Toán (Mẫu B01-DN)
BALANCE_SHEET_CANONICAL: Dict[str, Dict[str, Any]] = {
    "current_assets": {
        "code": "100",
        "standard_label": "Tài sản ngắn hạn",
        "synonyms": ["tai san ngan han", "tsnh", "tai san luu dong", "a tai san ngan han", "tai sn ngn hn", "tai sn ngn han"],
        "disambiguation_antipatterns": ["dai han", "khac"],
    },
    "cash_and_equivalents": {
        "code": "110",
        "standard_label": "Tiền và các khoản tương đương tiền",
        "synonyms": ["tien va cac khoan tuong duong tien", "tien va tuong duong tien", "tien"],
        "disambiguation_antipatterns": ["dau tu", "phai thu"],
    },
    "short_term_investments": {
        "code": "120",
        "standard_label": "Đầu tư tài chính ngắn hạn",
        "synonyms": [
            "dau tu tai chinh ngan han",
            "dau tu ngan han",
            "cac khoan dau tu tai chinh ngan han",
        ],
        "disambiguation_antipatterns": ["dai han", "chung khoan", "du phong", "dao han"],
    },
    "trading_securities": {
        "code": "121",
        "standard_label": "Chứng khoán kinh doanh",
        "synonyms": [
            "chung khoan kinh doanh",
            "ckkd",
        ],
        "disambiguation_antipatterns": ["du phong", "dao han"],
    },
    "provision_trading_securities": {
        "code": "122",
        "standard_label": "Dự phòng giảm giá chứng khoán kinh doanh",
        "synonyms": [
            "du phong giam gia chung khoan kinh doanh",
            "du phong giam gia chung khoan",
            "du phong ckkd",
        ],
        "disambiguation_antipatterns": [],
    },
    "held_to_maturity_investments": {
        "code": "123",
        "standard_label": "Đầu tư nắm giữ đến ngày đáo hạn",
        "synonyms": [
            "dau tu nam giu den ngay dao han",
            "nam giu den ngay dao han",
        ],
        "disambiguation_antipatterns": ["kinh doanh", "chung khoan"],
    },
    "short_term_receivables": {
        "code": "130",
        "standard_label": "Các khoản phải thu ngắn hạn",
        "synonyms": ["cac khoan phai thu ngan han", "phai thu ngan han", "phai thu khach hang"],
        "disambiguation_antipatterns": ["dai han", "khac", "noi bo"],
    },
    "inventory": {
        "code": "140",
        "standard_label": "Hàng tồn kho",
        "synonyms": ["hang ton kho", "htk", "ton kho"],
        "disambiguation_antipatterns": ["du phong"],
    },
    "other_current_assets": {
        "code": "150",
        "standard_label": "Tài sản ngắn hạn khác",
        "synonyms": ["tai san ngan han khac", "tsnh khac"],
        "disambiguation_antipatterns": ["dai han"],
    },
    "non_current_assets": {
        "code": "200",
        "standard_label": "Tài sản dài hạn",
        "synonyms": ["tai san dai han", "tsdh", "tai san co dinh va dau tu dai han", "b tai san dai han", "tai sn dai hn"],
        "disambiguation_antipatterns": ["ngan han"],
    },
    "long_term_receivables": {
        "code": "210",
        "standard_label": "Các khoản phải thu dài hạn",
        "synonyms": ["cac khoan phai thu dai han", "phai thu dai han"],
        "disambiguation_antipatterns": ["ngan han"],
    },
    "fixed_assets": {
        "code": "220",
        "standard_label": "Tài sản cố định",
        "synonyms": ["tai san co dinh", "tscd"],
        "disambiguation_antipatterns": ["vo hinh", "thue tai chinh", "nguyen gia", "hao mon"],
    },
    "long_term_investments": {
        "code": "250",
        "standard_label": "Đầu tư tài chính dài hạn",
        "synonyms": ["dau tu tai chinh dai han", "dau tu dai han"],
        "disambiguation_antipatterns": ["ngan han"],
    },
    "total_assets": {
        "code": "270",
        "alt_codes": ["280"],
        "standard_label": "Tổng cộng tài sản",
        "synonyms": [
            "tong cong tai san",
            "tong tai san",
            "tong cong tai san 270",
            "tong cong tai san 280",
            "tong tai san 280",
        ],
        "disambiguation_antipatterns": ["nguon von", "ngan han", "dai han khac", "dai hn khac", "khac"],
    },
    "liabilities": {
        "code": "300",
        "standard_label": "Nợ phải trả",
        "synonyms": ["no phai tra", "tong no phai tra", "c no phai tra", "n phi tra", "n phai tra"],
        "disambiguation_antipatterns": ["von chu so huu", "ngan han", "dai han"],
    },
    "current_liabilities": {
        "code": "310",
        "standard_label": "Nợ ngắn hạn",
        "synonyms": ["no ngan han", "n ngn hn", "n ngan han"],
        "disambiguation_antipatterns": ["dai han"],
    },
    "non_current_liabilities": {
        "code": "330",
        "standard_label": "Nợ dài hạn",
        "synonyms": ["no dai han"],
        "disambiguation_antipatterns": ["ngan han"],
    },
    "equity": {
        "code": "400",
        "standard_label": "Vốn chủ sở hữu",
        "synonyms": [
            "von chu so huu",
            "vcsh",
            "d von chu so huu",
            "von chu so hu",
            "vn ch s hu",
            "von chu",
        ],
        "disambiguation_antipatterns": ["no phai tra", "nguon von"],
    },
    "total_equity_and_liabilities": {
        "code": "440",
        "standard_label": "Tổng cộng nguồn vốn",
        "synonyms": ["tong cong nguon von", "tong nguon von", "tong cong nguon von 440"],
        "disambiguation_antipatterns": ["tai san", "von chu so huu"],
    },
    "trade_receivables": {
        "code": "131",
        "standard_label": "Phải thu ngắn hạn của khách hàng",
        "synonyms": ["phai thu ngan han cua khach hang", "phai thu khach hang ngan han", "phai thu cua khach hang"],
        "disambiguation_antipatterns": ["dai han"],
    },
    "trade_payables": {
        "code": "311",
        "standard_label": "Phải trả người bán ngắn hạn",
        "synonyms": ["phai tra nguoi ban ngan han", "phai tra cho nguoi ban ngan han", "phai tra nguoi ban"],
        "disambiguation_antipatterns": ["dai han"],
    },
    "short_term_borrowings": {
        "code": "320",
        "alt_codes": [],
        "standard_label": "Vay và nợ thuê tài chính ngắn hạn",
        "synonyms": ["vay va no thue tai chinh ngan han", "vay ngan han", "vay va no ngan han"],
        "disambiguation_antipatterns": ["dai han", "du phong"],
    },
    "long_term_borrowings": {
        "code": "338",
        "alt_codes": [],
        "standard_label": "Vay và nợ thuê tài chính dài hạn",
        "synonyms": ["vay va no thue tai chinh dai han", "vay dai han", "vay va no dai han"],
        "disambiguation_antipatterns": ["ngan han", "du phong"],
    },
    "owners_capital": {
        "code": "411",
        "standard_label": "Vốn góp của chủ sở hữu",
        "synonyms": ["von gop cua chu so huu", "von dieu le"],
        "disambiguation_antipatterns": [],
    },
    "retained_earnings": {
        "code": "421",
        "standard_label": "Lợi nhuận sau thuế chưa phân phối",
        "synonyms": ["loi nhuan sau thue chua phan phoi", "loi nhuan chua phan phoi"],
        "disambiguation_antipatterns": ["nam nay", "nam truoc", "ky nay", "luy ke"],
    },
}

INCOME_STATEMENT_CANONICAL: Dict[str, Dict[str, Any]] = {
    "gross_revenue": {
        "code": "01",
        "standard_label": "Doanh thu bán hàng và cung cấp dịch vụ",
        "synonyms": [
            "doanh thu ban hang va cung cap dich vu",
            "doanh thu ban hang",
            "tong doanh thu ban hang",
        ],
        "disambiguation_antipatterns": ["thuan", "tai chinh"],
    },
    "revenue_deductions": {
        "code": "02",
        "standard_label": "Các khoản giảm trừ doanh thu",
        "synonyms": ["cac khoan giam tru doanh thu", "giam tru doanh thu"],
        "disambiguation_antipatterns": [],
    },
    "net_revenue": {
        "code": "10",
        "standard_label": "Doanh thu thuần về bán hàng và cung cấp dịch vụ",
        "synonyms": [
            "doanh thu thuan ve ban hang va cung cap dich vu",
            "doanh thu thuan",
            "doanh thu thuan ve ban hang",
            "doanh thu thun v ban hang va cung cp dch v",
        ],
        "disambiguation_antipatterns": ["chua giam tru"],
    },
    "cost_of_goods_sold": {
        "code": "11",
        "standard_label": "Giá vốn hàng bán",
        "synonyms": [
            "gia von hang ban",
            "gia von",
            "gia vn hang ban va dch v cung cp",
            "gia von hang ban va dich vu cung cap",
        ],
        "disambiguation_antipatterns": [],
    },
    "gross_profit": {
        "code": "20",
        "standard_label": "Lợi nhuận gộp về bán hàng và cung cấp dịch vụ",
        "synonyms": [
            "loi nhuan gop ve ban hang va cung cap dich vu",
            "loi nhuan gop",
            "lai gop",
            "li nhun gp v ban hang va cung cp dch v",
        ],
        "disambiguation_antipatterns": ["thuan", "truoc thue", "sau thue"],
    },
    "financial_income": {
        "code": "21",
        "alt_codes": ["22"],
        "standard_label": "Doanh thu hoạt động tài chính",
        "synonyms": [
            "doanh thu hoat dong tai chinh",
            "doanh thu tai chinh",
            "doanh thu hot dng tai chinh",
        ],
        "disambiguation_antipatterns": ["chi phi"],
    },
    "financial_expenses": {
        "code": "22",
        "alt_codes": ["23"],
        "standard_label": "Chi phí tài chính",
        "synonyms": ["chi phi tai chinh"],
        "disambiguation_antipatterns": ["lai vay", "doanh thu", "di vay"],
    },
    "interest_expenses": {
        "code": "23",
        "alt_codes": ["24"],
        "standard_label": "Chi phí lãi vay",
        "synonyms": [
            "chi phi lai vay",
            "trong do chi phi lai vay",
            "lai vay",
            "trong do chi phi di vay",
            "chi phi di vay",
        ],
        "disambiguation_antipatterns": [],
    },
    "selling_expenses": {
        "code": "25",
        "standard_label": "Chi phí bán hàng",
        "synonyms": ["chi phi ban hang"],
        "disambiguation_antipatterns": ["quan ly"],
    },
    "administrative_expenses": {
        "code": "26",
        "standard_label": "Chi phí quản lý doanh nghiệp",
        "synonyms": ["chi phi quan ly doanh nghiep", "chi phi quan ly", "cp qldn"],
        "disambiguation_antipatterns": ["ban hang"],
    },
    "operating_profit": {
        "code": "30",
        "standard_label": "Lợi nhuận thuần từ hoạt động kinh doanh",
        "synonyms": [
            "loi nhuan thuan tu hoat dong kinh doanh",
            "loi nhuan thuan hdkd",
            "loi nhuan tu hoat dong kinh doanh",
            "li nhun thun t hot dng kinh doanh",
            "li nhun thun tu hoat dong kinh doanh",
        ],
        "disambiguation_antipatterns": ["gop", "truoc thue", "sau thue"],
    },
    "other_income": {
        "code": "31",
        "standard_label": "Thu nhập khác",
        "synonyms": ["thu nhap khac"],
        "disambiguation_antipatterns": ["chi phi", "loi nhuan"],
    },
    "other_expenses": {
        "code": "32",
        "standard_label": "Chi phí khác",
        "synonyms": ["chi phi khac"],
        "disambiguation_antipatterns": ["thu nhap", "loi nhuan"],
    },
    "net_other_profit": {
        "code": "40",
        "standard_label": "Lợi nhuận khác",
        "synonyms": ["loi nhuan khac", "ket qua tu hoat dong khac", "kt qu t hot dng khac"],
        "disambiguation_antipatterns": [],
    },
    "net_profit_before_tax": {
        "code": "50",
        "standard_label": "Tổng lợi nhuận kế toán trước thuế",
        "synonyms": [
            "tong loi nhuan ke toan truoc thue",
            "loi nhuan truoc thue",
            "tong loi nhuan truoc thue",
            "li nhun k toan trưc thu",
            "li nhun ke toan truoc thue",
        ],
        "disambiguation_antipatterns": ["sau thue", "gop"],
    },
    "income_tax_expense": {
        "code": "51",
        "standard_label": "Chi phí thuế thu nhập doanh nghiệp hiện hành",
        "synonyms": [
            "chi phi thue thu nhap doanh nghiep hien hanh",
            "chi phi thue tndn",
            "thue thu nhap doanh nghiep",
        ],
        "disambiguation_antipatterns": [],
    },
    "deferred_tax_expense": {
        "code": "52",
        "standard_label": "Chi phí thuế thu nhập doanh nghiệp hoãn lại",
        "synonyms": [
            "chi phi thue tndn hoan lai",
            "chi phi thue thu nhap doanh nghiep hoan lai",
            "loi ich thue tndn hoan lai",
            "loi ich thue thu nhap doanh nghiep hoan lai",
        ],
        "disambiguation_antipatterns": ["hien hanh"],
    },
    "net_profit_after_tax": {
        "code": "60",
        "standard_label": "Lợi nhuận sau thuế thu nhập doanh nghiệp",
        "synonyms": [
            "loi nhuan sau thue thu nhap doanh nghiep",
            "loi nhuan sau thue",
            "lai sau thue",
            "loi nhuan thuan sau thue",
            "li nhun sau thu tndn",
            "li nhun sau thu",
        ],
        "disambiguation_antipatterns": ["truoc thue", "gop"],
    },
}


# Từ điển chuẩn hóa Báo Cáo Lưu Chuyển Tiền Tệ (Mẫu B03-DN, phương pháp gián tiếp; mã số theo TT200,
# TT99 giữ cấu trúc B03 tương tự - chưa đối chiếu độc lập với văn bản TT99).
CASH_FLOW_CANONICAL: Dict[str, Dict[str, Any]] = {
    "profit_before_tax": {"code": "01", "standard_label": "Lợi nhuận trước thuế", "synonyms": ["loi nhuan truoc thue", "loi nhuan ke toan truoc thue"], "disambiguation_antipatterns": []},
    "depreciation": {"code": "02", "standard_label": "Khấu hao tài sản cố định và bất động sản đầu tư", "synonyms": ["khau hao tscd", "khau hao tai san co dinh", "khau hao va phan bo"], "disambiguation_antipatterns": []},
    "provisions": {"code": "03", "standard_label": "Các khoản dự phòng", "synonyms": ["cac khoan du phong"], "disambiguation_antipatterns": []},
    "fx_gain_loss_unrealized": {"code": "04", "standard_label": "Lãi, lỗ chênh lệch tỷ giá hối đoái do đánh giá lại các khoản mục tiền tệ có gốc ngoại tệ", "synonyms": ["chenh lech ty gia hoi doai do danh gia lai", "chenh lech ty gia do danh gia lai"], "disambiguation_antipatterns": []},
    "investing_gain_loss": {"code": "05", "standard_label": "Lãi, lỗ từ hoạt động đầu tư", "synonyms": ["lai lo tu hoat dong dau tu", "thu nhap tu co tuc lai tien gui va lai lo tu hoat dong dau tu"], "disambiguation_antipatterns": []},
    "interest_expense_cf": {"code": "06", "standard_label": "Chi phí lãi vay", "synonyms": ["chi phi lai vay"], "disambiguation_antipatterns": []},
    "operating_profit_before_wc": {"code": "08", "standard_label": "Lợi nhuận từ hoạt động kinh doanh trước thay đổi vốn lưu động", "synonyms": ["loi nhuan tu hoat dong kinh doanh truoc thay doi von luu dong", "loi nhuan tu hoat dong kinh doanh truoc nhung thay doi von luu dong"], "disambiguation_antipatterns": []},
    "change_in_receivables": {"code": "09", "standard_label": "Tăng, giảm các khoản phải thu", "synonyms": ["tang giam cac khoan phai thu", "bien dong cac khoan phai thu"], "disambiguation_antipatterns": []},
    "change_in_inventories": {"code": "10", "standard_label": "Tăng, giảm hàng tồn kho", "synonyms": ["tang giam hang ton kho", "bien dong hang ton kho"], "disambiguation_antipatterns": []},
    "change_in_payables": {"code": "11", "standard_label": "Tăng, giảm các khoản phải trả", "synonyms": ["tang giam cac khoan phai tra", "bien dong cac khoan phai tra"], "disambiguation_antipatterns": []},
    "change_in_prepaid": {"code": "12", "standard_label": "Tăng, giảm chi phí trả trước", "synonyms": ["tang giam chi phi tra truoc", "bien dong chi phi tra truoc"], "disambiguation_antipatterns": []},
    "change_in_trading_securities": {"code": "13", "standard_label": "Tăng, giảm chứng khoán kinh doanh", "synonyms": ["tang giam chung khoan kinh doanh"], "disambiguation_antipatterns": []},
    "interest_paid": {"code": "14", "standard_label": "Tiền lãi vay đã trả", "synonyms": ["tien lai vay da tra"], "disambiguation_antipatterns": []},
    "income_tax_paid": {"code": "15", "standard_label": "Thuế thu nhập doanh nghiệp đã nộp", "synonyms": ["thue thu nhap doanh nghiep da nop"], "disambiguation_antipatterns": []},
    "other_operating_receipts": {"code": "16", "standard_label": "Tiền thu khác từ hoạt động kinh doanh", "synonyms": ["tien thu khac tu hoat dong kinh doanh"], "disambiguation_antipatterns": []},
    "other_operating_payments": {"code": "17", "standard_label": "Tiền chi khác cho hoạt động kinh doanh", "synonyms": ["tien chi khac cho hoat dong kinh doanh"], "disambiguation_antipatterns": []},
    "net_cash_from_operating": {"code": "20", "standard_label": "Lưu chuyển tiền thuần từ hoạt động kinh doanh", "synonyms": ["luu chuyen tien thuan tu hoat dong kinh doanh", "luu chuyen tien tu hoat dong kinh doanh"], "disambiguation_antipatterns": []},
    "purchase_of_fixed_assets": {"code": "21", "standard_label": "Tiền chi để mua sắm, xây dựng TSCĐ và các tài sản dài hạn khác", "synonyms": ["tien chi de mua sam xay dung tscd", "tien chi mua tai san co dinh va tai san dai han khac"], "disambiguation_antipatterns": []},
    "proceeds_from_disposal_of_fixed_assets": {"code": "22", "standard_label": "Tiền thu từ thanh lý, nhượng bán TSCĐ và các tài sản dài hạn khác", "synonyms": ["tien thu tu thanh ly nhuong ban tscd", "tien thu tu thanh ly tai san co dinh"], "disambiguation_antipatterns": []},
    "loans_given": {"code": "23", "standard_label": "Tiền chi cho vay, mua các công cụ nợ của đơn vị khác", "synonyms": ["tien chi cho vay mua cac cong cu no", "tien chi tien gui co ky han", "tien chi tien gui co ki han"], "disambiguation_antipatterns": []},
    "loans_collected": {"code": "24", "standard_label": "Tiền thu hồi cho vay, bán lại các công cụ nợ của đơn vị khác", "synonyms": ["tien thu hoi cho vay ban lai cac cong cu no", "tien thu tu tien gui co ky han", "tien thu tu tien gui co ki han"], "disambiguation_antipatterns": []},
    "equity_investments_paid": {"code": "25", "standard_label": "Tiền chi đầu tư góp vốn vào đơn vị khác", "synonyms": ["tien chi dau tu gop von vao don vi khac", "tien chi dau tu gop von vao cong ty con"], "disambiguation_antipatterns": []},
    "equity_investments_collected": {"code": "26", "standard_label": "Tiền thu hồi đầu tư góp vốn vào đơn vị khác", "synonyms": ["tien thu hoi dau tu gop von vao don vi khac"], "disambiguation_antipatterns": []},
    "interest_dividends_received": {"code": "27", "standard_label": "Tiền thu lãi cho vay, cổ tức và lợi nhuận được chia", "synonyms": ["tien thu lai cho vay co tuc va loi nhuan duoc chia", "tien thu lai tien gui va co tuc"], "disambiguation_antipatterns": []},
    "net_cash_from_investing": {"code": "30", "standard_label": "Lưu chuyển tiền thuần từ hoạt động đầu tư", "synonyms": ["luu chuyen tien thuan tu hoat dong dau tu", "luu chuyen tien tu hoat dong dau tu"], "disambiguation_antipatterns": []},
    "proceeds_from_share_issuance": {"code": "31", "standard_label": "Tiền thu từ phát hành cổ phiếu, nhận vốn góp của chủ sở hữu", "synonyms": ["tien thu tu phat hanh co phieu nhan von gop"], "disambiguation_antipatterns": []},
    "share_repurchase": {"code": "32", "standard_label": "Tiền trả lại vốn góp cho các chủ sở hữu, mua lại cổ phiếu của doanh nghiệp đã phát hành", "synonyms": ["tien tra lai von gop cho cac chu so huu mua lai co phieu"], "disambiguation_antipatterns": []},
    "proceeds_from_borrowings": {"code": "33", "standard_label": "Tiền thu từ đi vay", "synonyms": ["tien thu tu di vay"], "disambiguation_antipatterns": []},
    "repayment_of_borrowings": {"code": "34", "standard_label": "Tiền trả nợ gốc vay", "synonyms": ["tien tra no goc vay"], "disambiguation_antipatterns": []},
    "repayment_of_finance_leases": {"code": "35", "standard_label": "Tiền trả nợ gốc thuê tài chính", "synonyms": ["tien tra no goc thue tai chinh"], "disambiguation_antipatterns": []},
    "dividends_paid": {"code": "36", "standard_label": "Cổ tức, lợi nhuận đã trả cho chủ sở hữu", "synonyms": ["co tuc loi nhuan da tra cho chu so huu"], "disambiguation_antipatterns": []},
    "net_cash_from_financing": {"code": "40", "standard_label": "Lưu chuyển tiền thuần từ hoạt động tài chính", "synonyms": ["luu chuyen tien thuan tu hoat dong tai chinh", "luu chuyen tien tu hoat dong tai chinh"], "disambiguation_antipatterns": []},
    "net_change_in_cash": {"code": "50", "standard_label": "Lưu chuyển tiền thuần trong kỳ", "synonyms": ["luu chuyen tien thuan trong ky", "luu chuyen tien thuan trong nam"], "disambiguation_antipatterns": []},
    "beginning_cash": {"code": "60", "standard_label": "Tiền và tương đương tiền đầu kỳ", "synonyms": ["tien va tuong duong tien dau ky", "tien va tuong duong tien dau nam"], "disambiguation_antipatterns": []},
    "fx_effect_on_cash": {"code": "61", "standard_label": "Ảnh hưởng của thay đổi tỷ giá hối đoái quy đổi ngoại tệ", "synonyms": ["anh huong cua thay doi ty gia hoi doai quy doi ngoai te"], "disambiguation_antipatterns": []},
    "ending_cash": {"code": "70", "standard_label": "Tiền và tương đương tiền cuối kỳ", "synonyms": ["tien va tuong duong tien cuoi ky", "tien va tuong duong tien cuoi nam"], "disambiguation_antipatterns": []},
}

GENERIC_FINANCIAL_WORDS = {
    "kinh doanh", "ngan han", "dai han", "khac", "chi phi",
    "doanh thu", "thu nhap", "loi nhuan", "tai san", "nguon von",
    "tien", "thue", "du phong", "dau tu", "phai thu", "phai tra"
}
