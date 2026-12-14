"""Danh mục đầy đủ các dòng chỉ tiêu BCTC Việt Nam (Full VAS Line-Item Registry).

Bao phủ toàn bộ dòng tổng hợp lẫn ~70 dòng chi tiết của 3 báo cáo chính:
- Bảng cân đối kế toán / Báo cáo tình hình tài chính (B01-DN / B01a-DNN)
- Báo cáo kết quả hoạt động kinh doanh (B02-DN / B02-DNN)
- Báo cáo lưu chuyển tiền tệ (B03-DN)

Hỗ trợ đầy đủ 3 chế độ kế toán: TT200/2014, TT99/2025 và TT133/2016.
Mục đích cốt lõi:
- Cung cấp đối chiếu dương tính 2 chiều giữa Mã số và Nhãn chỉ tiêu (Positive Label Verification).
- Ngăn chặn tuyệt đối dòng chi tiết (VD: 111, 131, 132, 141, 149, 221, 311, 411)
  bị đọc sai mã 1 chữ số rồi cướp mất mã chỉ tiêu tổng hợp (110, 130, 140, 220, 310, 400).
"""
from dataclasses import dataclass, field
import difflib
from enum import Enum
from functools import lru_cache
import re
from typing import Dict, List, Optional, Tuple

from src.domain.accounting.canonical import CASH_FLOW_CANONICAL
from src.domain.accounting.normalizer import AccountingNumberNormalizer
from src.domain.accounting.vietnamese_ocr_dict import VietnameseOCRDictionary
from src.domain.models.line_item import AccountingStandard


@dataclass(frozen=True)
class VASLineSpec:
    """Đặc tả chuẩn của một dòng chỉ tiêu trên BCTC Việt Nam."""

    code: str
    standard_label: str
    statement: str  # "balance_sheet" | "income_statement" | "cash_flow"
    canonical_key: Optional[str] = None
    parent_code: Optional[str] = None
    is_summary: bool = False
    aliases: Tuple[str, ...] = ()
    antipatterns: Tuple[str, ...] = ()
    alt_codes: Tuple[str, ...] = ()

    @property
    def all_codes(self) -> Tuple[str, ...]:
        codes = [self.code]
        if self.code.isdigit() and len(self.code) == 1:
            codes.append(self.code.zfill(2))
        for ac in self.alt_codes:
            codes.append(ac)
            if ac.isdigit() and len(ac) == 1:
                codes.append(ac.zfill(2))
        return tuple(dict.fromkeys(codes))


class AgreementStatus(str, Enum):
    """Kết quả đối chiếu đồng thuận 2 chiều giữa Mã số và Nhãn chỉ tiêu."""

    AGREED = "agreed"                      # Mã và Nhãn đồng thuận rõ ràng
    CONFLICT_RECOVERED = "conflict_recovered"  # Mã sai nhưng Nhãn khớp chắc chắn với 1 dòng chuẩn khác
    CONFLICT_REJECTED = "conflict_rejected"    # Mã mâu thuẫn với Nhãn và không thể khôi phục an toàn
    CODE_UNKNOWN = "code_unknown"          # Mã không tồn tại trong danh mục báo cáo


@dataclass
class CodeLabelVerdict:
    """Phán quyết đối chiếu giữa item_code và raw_label trên Full VAS Registry."""

    status: AgreementStatus
    matched_spec: Optional[VASLineSpec] = None
    code_spec: Optional[VASLineSpec] = None
    label_spec: Optional[VASLineSpec] = None
    code_compatibility: float = 0.0
    label_score: float = 0.0
    reason: str = ""


# ==============================================================================
# 1. BẢNG CÂN ĐỐI KẾ TOÁN — CHUẨN TT200/2014/TT-BTC (B01-DN)
# ==============================================================================
_TT200_BS_SPECS: Tuple[VASLineSpec, ...] = (
    # --- A. TÀI SẢN NGẮN HẠN (100) ---
    VASLineSpec(
        code="100",
        standard_label="Tài sản ngắn hạn",
        statement="balance_sheet",
        canonical_key="current_assets",
        is_summary=True,
        aliases=("tsnh", "tai san luu dong", "a tai san ngan han", "tai sn ngn hn", "tai sn ngn han"),
        antipatterns=("dai han", "khac", "co dinh", "do dang", "thieu cho xu ly"),
    ),
    VASLineSpec(
        code="110",
        standard_label="Tiền và các khoản tương đương tiền",
        statement="balance_sheet",
        canonical_key="cash_and_equivalents",
        parent_code="100",
        is_summary=True,
        aliases=("tien va tuong duong tien", "tien va cac khoan tuong duong tien"),
        antipatterns=("dau tu", "phai thu", "phai tra", "luu chuyen"),
    ),
    VASLineSpec(
        code="111",
        standard_label="Tiền",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="110",
        aliases=("tien mat va tien gui ngan hang", "tien tai quy"),
        antipatterns=("tuong duong", "dau tu", "phai thu", "gui ngan hang ky han"),
    ),
    VASLineSpec(
        code="112",
        standard_label="Các khoản tương đương tiền",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="110",
        aliases=("tuong duong tien",),
        antipatterns=("tien va cac khoan", "tien va tuong duong"),
    ),
    VASLineSpec(
        code="120",
        standard_label="Đầu tư tài chính ngắn hạn",
        statement="balance_sheet",
        canonical_key="short_term_investments",
        parent_code="100",
        is_summary=True,
        aliases=("cac khoan dau tu tai chinh ngan han", "dau tu ngan han"),
        antipatterns=("dai han", "chung khoan", "du phong", "dao han", "cong ty con", "lien doanh"),
    ),
    VASLineSpec(
        code="121",
        standard_label="Chứng khoán kinh doanh",
        statement="balance_sheet",
        canonical_key="trading_securities",
        parent_code="120",
        aliases=("ckkd",),
        antipatterns=("du phong", "dao han"),
    ),
    VASLineSpec(
        code="122",
        standard_label="Dự phòng giảm giá chứng khoán kinh doanh",
        statement="balance_sheet",
        canonical_key="provision_trading_securities",
        parent_code="120",
        aliases=("du phong giam gia chung khoan", "du phong ckkd"),
        antipatterns=("hang ton kho", "phai thu", "dai han"),
    ),
    VASLineSpec(
        code="123",
        standard_label="Đầu tư nắm giữ đến ngày đáo hạn",
        statement="balance_sheet",
        canonical_key="held_to_maturity_investments",
        parent_code="120",
        aliases=("nam giu den ngay dao han", "dau tu nam giu den ngay dao han ngan han"),
        antipatterns=("kinh doanh", "chung khoan", "dai han"),
    ),
    VASLineSpec(
        code="130",
        standard_label="Các khoản phải thu ngắn hạn",
        statement="balance_sheet",
        canonical_key="short_term_receivables",
        parent_code="100",
        is_summary=True,
        aliases=("phai thu ngan han",),
        antipatterns=(
            "dai han", "khac", "noi bo", "khach hang", "tra truoc",
            "cho vay", "du phong", "thieu cho xu ly", "tien do ke hoach",
        ),
    ),
    VASLineSpec(
        code="131",
        standard_label="Phải thu ngắn hạn của khách hàng",
        statement="balance_sheet",
        canonical_key="trade_receivables",
        parent_code="130",
        aliases=("phai thu khach hang ngan han", "phai thu cua khach hang", "phai thu khach hang"),
        antipatterns=("dai han", "tra truoc", "du phong", "khac"),
    ),
    VASLineSpec(
        code="132",
        standard_label="Trả trước cho người bán ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
        aliases=("tra truoc cho nguoi ban", "tra truoc nguoi ban ngan han"),
        antipatterns=("dai han", "nguoi mua"),
    ),
    VASLineSpec(
        code="133",
        standard_label="Phải thu nội bộ ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
        aliases=("phai thu noi bo",),
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="134",
        standard_label="Phải thu theo tiến độ kế hoạch hợp đồng xây dựng",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
        aliases=("phai thu theo tien do ke hoach",),
    ),
    VASLineSpec(
        code="135",
        standard_label="Phải thu về cho vay ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
        aliases=("phai thu ve cho vay", "cho vay ngan han"),
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="136",
        standard_label="Phải thu ngắn hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
        aliases=("cac khoan phai thu ngan han khac",),
        antipatterns=("dai han", "khach hang"),
    ),
    VASLineSpec(
        code="137",
        standard_label="Dự phòng phải thu ngắn hạn khó đòi",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
        aliases=("du phong phai thu kho doi", "du phong cac khoan phai thu ngan han kho doi"),
        antipatterns=("dai han", "hang ton kho"),
    ),
    VASLineSpec(
        code="139",
        standard_label="Tài sản thiếu chờ xử lý",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="130",
    ),
    VASLineSpec(
        code="140",
        standard_label="Hàng tồn kho",
        statement="balance_sheet",
        canonical_key="inventory",
        parent_code="100",
        is_summary=True,
        aliases=("htk", "ton kho"),
        antipatterns=("du phong", "giam gia"),
    ),
    VASLineSpec(
        code="141",
        standard_label="Hàng tồn kho",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="140",
        is_summary=False,
        aliases=("hang ton kho chi tiet",),
        antipatterns=("du phong", "giam gia"),
    ),
    VASLineSpec(
        code="149",
        standard_label="Dự phòng giảm giá hàng tồn kho",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="140",
        aliases=("du phong giam gia htk",),
        antipatterns=("chung khoan", "phai thu"),
    ),
    VASLineSpec(
        code="150",
        standard_label="Tài sản ngắn hạn khác",
        statement="balance_sheet",
        canonical_key="other_current_assets",
        parent_code="100",
        is_summary=True,
        aliases=("tsnh khac",),
        antipatterns=("dai han", "chi phi tra truoc", "thue gtgt", "thue gia tri gia tang", "trai phieu"),
    ),
    VASLineSpec(
        code="151",
        standard_label="Chi phí trả trước ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="150",
        aliases=("chi phi cho phan bo ngan han",),
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="152",
        standard_label="Thuế giá trị gia tăng được khấu trừ",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="150",
        aliases=("thue gtgt duoc khau tru",),
    ),
    VASLineSpec(
        code="153",
        standard_label="Thuế và các khoản khác phải thu Nhà nước",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="150",
        aliases=("thue va cac khoan phai thu nha nuoc",),
        antipatterns=("phai nop",),
    ),
    VASLineSpec(
        code="154",
        standard_label="Giao dịch mua bán lại trái phiếu Chính phủ",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="150",
    ),
    VASLineSpec(
        code="155",
        standard_label="Tài sản ngắn hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="150",
        antipatterns=("dai han",),
    ),

    # --- B. TÀI SẢN DÀI HẠN (200) ---
    VASLineSpec(
        code="200",
        standard_label="Tài sản dài hạn",
        statement="balance_sheet",
        canonical_key="non_current_assets",
        is_summary=True,
        aliases=("tsdh", "b tai san dai han", "tai sn dai hn", "tai san co dinh va dau tu dai han"),
        antipatterns=("ngan han", "khac", "do dang", "thue thu nhap", "sinh hoc"),
    ),
    VASLineSpec(
        code="210",
        standard_label="Các khoản phải thu dài hạn",
        statement="balance_sheet",
        canonical_key="long_term_receivables",
        parent_code="200",
        is_summary=True,
        aliases=("phai thu dai han",),
        antipatterns=("ngan han", "khach hang", "tra truoc", "cho vay", "du phong", "noi bo", "khac", "von kinh doanh"),
    ),
    VASLineSpec(
        code="211",
        standard_label="Phải thu dài hạn của khách hàng",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="212",
        standard_label="Trả trước cho người bán dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="213",
        standard_label="Vốn kinh doanh ở đơn vị trực thuộc",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
    ),
    VASLineSpec(
        code="214",
        standard_label="Phải thu nội bộ dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="215",
        standard_label="Phải thu về cho vay dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="216",
        standard_label="Phải thu dài hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="219",
        standard_label="Dự phòng phải thu dài hạn khó đòi",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="210",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="220",
        standard_label="Tài sản cố định",
        statement="balance_sheet",
        canonical_key="fixed_assets",
        parent_code="200",
        is_summary=True,
        aliases=("tscd",),
        antipatterns=("huu hinh", "vo hinh", "thue tai chinh", "nguyen gia", "hao mon", "nguon kinh phi"),
    ),
    VASLineSpec(
        code="221",
        standard_label="Tài sản cố định hữu hình",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="220",
        aliases=("tscd huu hinh",),
        antipatterns=("vo hinh", "thue tai chinh"),
    ),
    VASLineSpec(
        code="222",
        standard_label="Nguyên giá",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="221",
        antipatterns=("hao mon",),
    ),
    VASLineSpec(
        code="223",
        standard_label="Giá trị hao mòn lũy kế",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="221",
        aliases=("hao mon luy ke",),
        antipatterns=("nguyen gia",),
    ),
    VASLineSpec(
        code="224",
        standard_label="Tài sản cố định thuê tài chính",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="220",
        aliases=("tscd thue tai chinh",),
    ),
    VASLineSpec(
        code="225",
        standard_label="Nguyên giá",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="224",
        antipatterns=("hao mon",),
    ),
    VASLineSpec(
        code="226",
        standard_label="Giá trị hao mòn lũy kế",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="224",
        antipatterns=("nguyen gia",),
    ),
    VASLineSpec(
        code="227",
        standard_label="Tài sản cố định vô hình",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="220",
        aliases=("tscd vo hinh",),
        antipatterns=("huu hinh",),
    ),
    VASLineSpec(
        code="228",
        standard_label="Nguyên giá",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="227",
        antipatterns=("hao mon",),
    ),
    VASLineSpec(
        code="229",
        standard_label="Giá trị hao mòn lũy kế",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="227",
        antipatterns=("nguyen gia",),
    ),
    VASLineSpec(
        code="230",
        standard_label="Bất động sản đầu tư",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="200",
        is_summary=True,
        antipatterns=("nguyen gia", "hao mon"),
    ),
    VASLineSpec(
        code="231",
        standard_label="Nguyên giá",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="230",
        antipatterns=("hao mon",),
    ),
    VASLineSpec(
        code="232",
        standard_label="Giá trị hao mòn lũy kế",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="230",
        antipatterns=("nguyen gia",),
    ),
    VASLineSpec(
        code="240",
        standard_label="Tài sản dở dang dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="200",
        is_summary=True,
        antipatterns=("ngan han", "xay dung co ban", "san xuat kinh doanh"),
    ),
    VASLineSpec(
        code="241",
        standard_label="Chi phí sản xuất, kinh doanh dở dang dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="240",
    ),
    VASLineSpec(
        code="242",
        standard_label="Chi phí xây dựng cơ bản dở dang",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="240",
        aliases=("xay dung co ban do dang", "chi phi xdcb do dang"),
    ),
    VASLineSpec(
        code="250",
        standard_label="Đầu tư tài chính dài hạn",
        statement="balance_sheet",
        canonical_key="long_term_investments",
        parent_code="200",
        is_summary=True,
        aliases=("dau tu dai han", "cac khoan dau tu tai chinh dai han"),
        antipatterns=("ngan han", "cong ty con", "lien doanh", "lien ket", "gop von", "du phong", "dao han"),
    ),
    VASLineSpec(
        code="251",
        standard_label="Đầu tư vào công ty con",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="250",
    ),
    VASLineSpec(
        code="252",
        standard_label="Đầu tư vào công ty liên doanh, liên kết",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="250",
        aliases=("dau tu vao cong ty lien ket lien doanh",),
    ),
    VASLineSpec(
        code="253",
        standard_label="Đầu tư góp vốn vào đơn vị khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="250",
    ),
    VASLineSpec(
        code="254",
        standard_label="Dự phòng đầu tư tài chính dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="250",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="255",
        standard_label="Đầu tư nắm giữ đến ngày đáo hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="250",
        aliases=("dau tu nam giu den ngay dao han dai han",),
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="260",
        standard_label="Tài sản dài hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="200",
        is_summary=True,
        aliases=("tsdh khac", "tai sn dai hn khac"),
        antipatterns=("ngan han", "chi phi tra truoc", "thue thu nhap", "thiet bi", "loi the thuong mai"),
    ),
    VASLineSpec(
        code="261",
        standard_label="Chi phí trả trước dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="260",
        aliases=("chi phi cho phan bo dai han",),
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="262",
        standard_label="Tài sản thuế thu nhập hoãn lại",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="260",
        antipatterns=("phai tra",),
    ),
    VASLineSpec(
        code="263",
        standard_label="Thiết bị, vật tư, phụ tùng thay thế dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="260",
    ),
    VASLineSpec(
        code="268",
        standard_label="Tài sản dài hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="260",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="269",
        standard_label="Lợi thế thương mại",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="260",
    ),
    VASLineSpec(
        code="270",
        standard_label="Tổng cộng tài sản",
        statement="balance_sheet",
        canonical_key="total_assets",
        is_summary=True,
        alt_codes=("280",),
        aliases=("tong tai san", "tong cong tai san 270", "tong cong tai san 280", "tong tai san 280"),
        antipatterns=("nguon von", "ngan han", "dai han", "khac"),
    ),

    # --- C. NỢ PHẢI TRẢ (300) ---
    VASLineSpec(
        code="300",
        standard_label="Nợ phải trả",
        statement="balance_sheet",
        canonical_key="liabilities",
        is_summary=True,
        aliases=("tong no phai tra", "c no phai tra", "n phi tra", "n phai tra"),
        antipatterns=("von chu so huu", "ngan han", "dai han", "nguon von", "nguoi ban", "nha nuoc"),
    ),
    VASLineSpec(
        code="310",
        standard_label="Nợ ngắn hạn",
        statement="balance_sheet",
        canonical_key="current_liabilities",
        parent_code="300",
        is_summary=True,
        aliases=("n ngn hn", "n ngan han", "tong no ngan han"),
        antipatterns=(
            "dai han", "nguoi ban", "tra tien truoc", "thue", "nguoi lao dong",
            "chi phi phai tra", "noi bo", "chua thuc hien", "cho phan bo",
            "phai tra ngan han khac", "vay", "du phong", "quy khen thuong",
            "quy binh on", "trai phieu",
        ),
    ),
    VASLineSpec(
        code="311",
        standard_label="Phải trả người bán ngắn hạn",
        statement="balance_sheet",
        canonical_key="trade_payables",
        parent_code="310",
        aliases=("phai tra cho nguoi ban ngan han", "phai tra nguoi ban"),
        antipatterns=("dai han", "nguoi mua", "nguoi lao dong"),
    ),
    VASLineSpec(
        code="312",
        standard_label="Người mua trả tiền trước ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        aliases=("nguoi mua tra tien truoc",),
        antipatterns=("dai han", "nguoi ban"),
    ),
    VASLineSpec(
        code="313",
        standard_label="Thuế và các khoản phải nộp Nhà nước",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        aliases=("thue va cac khoan phai nop nha nuoc",),
        antipatterns=("phai thu",),
    ),
    VASLineSpec(
        code="314",
        standard_label="Phải trả người lao động",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
    ),
    VASLineSpec(
        code="315",
        standard_label="Chi phí phải trả ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="316",
        standard_label="Phải trả nội bộ ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="317",
        standard_label="Phải trả theo tiến độ kế hoạch hợp đồng xây dựng",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
    ),
    VASLineSpec(
        code="318",
        standard_label="Doanh thu chưa thực hiện ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        aliases=("doanh thu cho phan bo ngan han",),
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="319",
        standard_label="Phải trả ngắn hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        aliases=("cac khoan phai tra phai nop ngan han khac",),
        antipatterns=("dai han",),
    ),
    VASLineSpec(
        code="320",
        standard_label="Vay và nợ thuê tài chính ngắn hạn",
        statement="balance_sheet",
        canonical_key="short_term_borrowings",
        parent_code="310",
        aliases=("vay ngan han", "vay va no ngan han"),
        antipatterns=("dai han", "du phong"),
    ),
    VASLineSpec(
        code="321",
        standard_label="Dự phòng phải trả ngắn hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        antipatterns=("dai han", "vay"),
    ),
    VASLineSpec(
        code="322",
        standard_label="Quỹ khen thưởng, phúc lợi",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
        aliases=("quy khen thuong phuc loi",),
    ),
    VASLineSpec(
        code="323",
        standard_label="Quỹ bình ổn giá",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
    ),
    VASLineSpec(
        code="324",
        standard_label="Giao dịch mua bán lại trái phiếu Chính phủ",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="310",
    ),
    VASLineSpec(
        code="330",
        standard_label="Nợ dài hạn",
        statement="balance_sheet",
        canonical_key="non_current_liabilities",
        parent_code="300",
        is_summary=True,
        aliases=("tong no dai han",),
        antipatterns=(
            "ngan han", "nguoi ban", "tra tien truoc", "chi phi phai tra",
            "noi bo", "chua thuc hien", "cho phan bo", "phai tra dai han khac",
            "vay", "trai phieu", "co phieu uu dai", "thue", "du phong", "quy phat trien",
        ),
    ),
    VASLineSpec(
        code="331",
        standard_label="Phải trả người bán dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="332",
        standard_label="Người mua trả tiền trước dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="333",
        standard_label="Chi phí phải trả dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="334",
        standard_label="Phải trả nội bộ về vốn kinh doanh",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
    ),
    VASLineSpec(
        code="335",
        standard_label="Phải trả nội bộ dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="336",
        standard_label="Doanh thu chưa thực hiện dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        aliases=("doanh thu cho phan bo dai han",),
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="337",
        standard_label="Phải trả dài hạn khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="338",
        standard_label="Vay và nợ thuê tài chính dài hạn",
        statement="balance_sheet",
        canonical_key="long_term_borrowings",
        parent_code="330",
        aliases=("vay dai han", "vay va no dai han"),
        antipatterns=("ngan han", "du phong"),
    ),
    VASLineSpec(
        code="339",
        standard_label="Trái phiếu chuyển đổi",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
    ),
    VASLineSpec(
        code="340",
        standard_label="Cổ phiếu ưu đãi",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
    ),
    VASLineSpec(
        code="341",
        standard_label="Thuế thu nhập hoãn lại phải trả",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("tai san",),
    ),
    VASLineSpec(
        code="342",
        standard_label="Dự phòng phải trả dài hạn",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
        antipatterns=("ngan han",),
    ),
    VASLineSpec(
        code="343",
        standard_label="Quỹ phát triển khoa học và công nghệ",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="330",
    ),

    # --- D. VỐN CHỦ SỞ HỮU (400) ---
    VASLineSpec(
        code="400",
        standard_label="Vốn chủ sở hữu",
        statement="balance_sheet",
        canonical_key="equity",
        is_summary=True,
        aliases=("vcsh", "d von chu so huu", "von chu so hu", "vn ch s hu", "von chu"),
        antipatterns=(
            "no phai tra", "nguon von", "von gop", "thang du", "co phieu",
            "von khac", "chenh lech", "quy dau tu", "quy khac", "loi nhuan",
            "loi ich co dong", "kinh phi",
        ),
    ),
    VASLineSpec(
        code="410",
        standard_label="Vốn chủ sở hữu",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="400",
        is_summary=False,
        aliases=("i von chu so huu",),
        antipatterns=(
            "no phai tra", "nguon von", "von gop", "thang du", "co phieu",
            "von khac", "chenh lech", "quy dau tu", "quy khac", "loi nhuan",
            "loi ich co dong", "kinh phi",
        ),
    ),
    VASLineSpec(
        code="411",
        standard_label="Vốn góp của chủ sở hữu",
        statement="balance_sheet",
        canonical_key="owners_capital",
        parent_code="410",
        aliases=("von dieu le", "von dau tu cua chu so huu", "von co phan"),
        antipatterns=("co phieu pho thong", "co phieu uu dai", "von khac", "thang du"),
    ),
    VASLineSpec(
        code="411a",
        standard_label="Cổ phiếu phổ thông có quyền biểu quyết",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="411",
        aliases=("co phieu pho thong",),
    ),
    VASLineSpec(
        code="411b",
        standard_label="Cổ phiếu ưu đãi",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="411",
    ),
    VASLineSpec(
        code="412",
        standard_label="Thặng dư vốn cổ phần",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="413",
        standard_label="Quyền chọn chuyển đổi trái phiếu",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="414",
        standard_label="Vốn khác của chủ sở hữu",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="415",
        standard_label="Cổ phiếu quỹ",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
        aliases=("co phieu mua lai cua chinh minh",),
    ),
    VASLineSpec(
        code="416",
        standard_label="Chênh lệch đánh giá lại tài sản",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="417",
        standard_label="Chênh lệch tỷ giá hối đoái",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="418",
        standard_label="Quỹ đầu tư phát triển",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="419",
        standard_label="Quỹ hỗ trợ sắp xếp doanh nghiệp",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="420",
        standard_label="Quỹ khác thuộc vốn chủ sở hữu",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
        antipatterns=("loi nhuan",),
    ),
    VASLineSpec(
        code="421",
        standard_label="Lợi nhuận sau thuế chưa phân phối",
        statement="balance_sheet",
        canonical_key="retained_earnings",
        parent_code="410",
        aliases=("loi nhuan chua phan phoi", "lnst chua phan phoi"),
        antipatterns=("nam nay", "nam truoc", "ky nay", "ky truoc", "luy ke"),
    ),
    VASLineSpec(
        code="421a",
        standard_label="Lợi nhuận sau thuế chưa phân phối lũy kế đến cuối kỳ trước",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="421",
        aliases=("lnst chua phan phoi luy ke den cuoi ky truoc", "lnst chua phan phoi luy ke den cuoi nam truoc"),
    ),
    VASLineSpec(
        code="421b",
        standard_label="Lợi nhuận sau thuế chưa phân phối kỳ này",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="421",
        aliases=("lnst chua phan phoi ky nay", "lnst chua phan phoi nam nay"),
    ),
    VASLineSpec(
        code="422",
        standard_label="Nguồn vốn đầu tư xây dựng cơ bản",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
    ),
    VASLineSpec(
        code="429",
        standard_label="Lợi ích cổ đông không kiểm soát",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="410",
        aliases=("loi ich cua co dong khong kiem soat",),
    ),
    VASLineSpec(
        code="430",
        standard_label="Nguồn kinh phí và quỹ khác",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="400",
    ),
    VASLineSpec(
        code="431",
        standard_label="Nguồn kinh phí",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="430",
    ),
    VASLineSpec(
        code="432",
        standard_label="Nguồn kinh phí đã hình thành tài sản cố định",
        statement="balance_sheet",
        canonical_key=None,
        parent_code="430",
    ),
    VASLineSpec(
        code="440",
        standard_label="Tổng cộng nguồn vốn",
        statement="balance_sheet",
        canonical_key="total_equity_and_liabilities",
        is_summary=True,
        aliases=("tong nguon von", "tong cong nguon von 440"),
        antipatterns=("tai san", "von chu so huu", "no phai tra"),
    ),
)

# ==============================================================================
# 2. BÁO CÁO KẾT QUẢ HOẠT ĐỘNG KINH DOANH — CHUẨN TT200/2014 (B02-DN)
# ==============================================================================
_TT200_IS_SPECS: Tuple[VASLineSpec, ...] = (
    VASLineSpec(
        code="01",
        standard_label="Doanh thu bán hàng và cung cấp dịch vụ",
        statement="income_statement",
        canonical_key="gross_revenue",
        aliases=("doanh thu ban hang", "tong doanh thu ban hang"),
        antipatterns=("thuan", "tai chinh", "giam tru", "chua thuc hien"),
    ),
    VASLineSpec(
        code="02",
        standard_label="Các khoản giảm trừ doanh thu",
        statement="income_statement",
        canonical_key="revenue_deductions",
        aliases=("giam tru doanh thu",),
        antipatterns=("ban hang", "thuan"),
    ),
    VASLineSpec(
        code="10",
        standard_label="Doanh thu thuần về bán hàng và cung cấp dịch vụ",
        statement="income_statement",
        canonical_key="net_revenue",
        is_summary=True,
        aliases=("doanh thu thuan", "doanh thu thuan ve ban hang", "doanh thu thun v ban hang va cung cp dch v"),
        antipatterns=("chua giam tru", "tai chinh", "loi nhuan"),
    ),
    VASLineSpec(
        code="11",
        standard_label="Giá vốn hàng bán",
        statement="income_statement",
        canonical_key="cost_of_goods_sold",
        aliases=("gia von", "gia von hang ban va dich vu cung cap", "gia vn hang ban va dch v cung cp"),
        antipatterns=("doanh thu", "loi nhuan"),
    ),
    VASLineSpec(
        code="20",
        standard_label="Lợi nhuận gộp về bán hàng và cung cấp dịch vụ",
        statement="income_statement",
        canonical_key="gross_profit",
        is_summary=True,
        aliases=("loi nhuan gop", "loi nhuan gop ve ban hang", "lai gop", "li nhun gp v ban hang va cung cp dch v"),
        antipatterns=("thuan", "truoc thue", "sau thue", "khac"),
    ),
    VASLineSpec(
        code="21",
        standard_label="Doanh thu hoạt động tài chính",
        statement="income_statement",
        canonical_key="financial_income",
        alt_codes=("22",),
        aliases=("doanh thu tai chinh", "doanh thu hot dng tai chinh"),
        antipatterns=("chi phi", "ban hang"),
    ),
    VASLineSpec(
        code="22",
        standard_label="Chi phí tài chính",
        statement="income_statement",
        canonical_key="financial_expenses",
        alt_codes=("23",),
        aliases=("chi phi hoat dong tai chinh",),
        antipatterns=("lai vay", "doanh thu", "di vay", "ban hang", "quan ly"),
    ),
    VASLineSpec(
        code="23",
        standard_label="Chi phí lãi vay",
        statement="income_statement",
        canonical_key="interest_expenses",
        alt_codes=("24",),
        aliases=("trong do chi phi lai vay", "lai vay", "trong do chi phi di vay", "chi phi di vay"),
        antipatterns=("doanh thu", "ban hang", "quan ly"),
    ),
    VASLineSpec(
        code="24",
        standard_label="Phần lãi hoặc lỗ trong công ty liên doanh, liên kết",
        statement="income_statement",
        canonical_key=None,
        aliases=("phan lai lo trong cong ty lien doanh lien ket", "lai lo tu cong ty lien doanh lien ket"),
        antipatterns=("lai vay", "di vay"),
    ),
    VASLineSpec(
        code="25",
        standard_label="Chi phí bán hàng",
        statement="income_statement",
        canonical_key="selling_expenses",
        antipatterns=("quan ly", "tai chinh", "thue"),
    ),
    VASLineSpec(
        code="26",
        standard_label="Chi phí quản lý doanh nghiệp",
        statement="income_statement",
        canonical_key="administrative_expenses",
        aliases=("chi phi quan ly", "cp qldn"),
        antipatterns=("ban hang", "tai chinh", "thue"),
    ),
    VASLineSpec(
        code="30",
        standard_label="Lợi nhuận thuần từ hoạt động kinh doanh",
        statement="income_statement",
        canonical_key="operating_profit",
        is_summary=True,
        aliases=(
            "loi nhuan thuan hdkd",
            "loi nhuan tu hoat dong kinh doanh",
            "li nhun thun t hot dng kinh doanh",
            "li nhun thun tu hoat dong kinh doanh",
        ),
        antipatterns=("gop", "truoc thue", "sau thue", "khac"),
    ),
    VASLineSpec(
        code="31",
        standard_label="Thu nhập khác",
        statement="income_statement",
        canonical_key="other_income",
        antipatterns=("chi phi", "loi nhuan"),
    ),
    VASLineSpec(
        code="32",
        standard_label="Chi phí khác",
        statement="income_statement",
        canonical_key="other_expenses",
        antipatterns=("thu nhap", "loi nhuan"),
    ),
    VASLineSpec(
        code="40",
        standard_label="Lợi nhuận khác",
        statement="income_statement",
        canonical_key="net_other_profit",
        is_summary=True,
        aliases=("ket qua tu hoat dong khac", "kt qu t hot dng khac", "loi nhuan tu hoat dong khac"),
        antipatterns=("thu nhap", "chi phi", "truoc thue", "sau thue"),
    ),
    VASLineSpec(
        code="50",
        standard_label="Tổng lợi nhuận kế toán trước thuế",
        statement="income_statement",
        canonical_key="net_profit_before_tax",
        is_summary=True,
        aliases=("loi nhuan truoc thue", "tong loi nhuan truoc thue", "li nhun k toan trưc thu", "li nhun ke toan truoc thue"),
        antipatterns=("sau thue", "gop", "chi phi thue"),
    ),
    VASLineSpec(
        code="51",
        standard_label="Chi phí thuế thu nhập doanh nghiệp hiện hành",
        statement="income_statement",
        canonical_key="income_tax_expense",
        aliases=("chi phi thue tndn hien hanh", "chi phi thue tndn", "thue thu nhap doanh nghiep"),
        antipatterns=("hoan lai", "loi nhuan"),
    ),
    VASLineSpec(
        code="52",
        standard_label="Chi phí thuế thu nhập doanh nghiệp hoãn lại",
        statement="income_statement",
        canonical_key="deferred_tax_expense",
        aliases=(
            "chi phi thue tndn hoan lai",
            "loi ich thue tndn hoan lai",
            "loi ich thue thu nhap doanh nghiep hoan lai",
        ),
        antipatterns=("hien hanh", "loi nhuan"),
    ),
    VASLineSpec(
        code="60",
        standard_label="Lợi nhuận sau thuế thu nhập doanh nghiệp",
        statement="income_statement",
        canonical_key="net_profit_after_tax",
        is_summary=True,
        aliases=(
            "loi nhuan sau thue",
            "lai sau thue",
            "loi nhuan thuan sau thue",
            "li nhun sau thu tndn",
            "li nhun sau thu",
        ),
        antipatterns=("truoc thue", "gop", "cong ty me", "khong kiem soat", "chua phan phoi"),
    ),
    VASLineSpec(
        code="61",
        standard_label="Lợi nhuận sau thuế của công ty mẹ",
        statement="income_statement",
        canonical_key=None,
        aliases=("loi nhuan sau thue cua co dong cong ty me",),
    ),
    VASLineSpec(
        code="62",
        standard_label="Lợi nhuận sau thuế của cổ đông không kiểm soát",
        statement="income_statement",
        canonical_key=None,
    ),
    VASLineSpec(
        code="70",
        standard_label="Lãi cơ bản trên cổ phiếu",
        statement="income_statement",
        canonical_key=None,
        aliases=("eps co ban",),
    ),
    VASLineSpec(
        code="71",
        standard_label="Lãi suy giảm trên cổ phiếu",
        statement="income_statement",
        canonical_key=None,
        aliases=("eps suy giam",),
    ),
)


def _build_cf_specs() -> Tuple[VASLineSpec, ...]:
    """Chuyển đổi CASH_FLOW_CANONICAL thành danh sách VASLineSpec đầy đủ cho B03."""
    summary_codes = {"20", "30", "40", "50", "60", "70"}
    specs: List[VASLineSpec] = []
    for c_key, meta in CASH_FLOW_CANONICAL.items():
        code = meta["code"]
        specs.append(
            VASLineSpec(
                code=code,
                standard_label=meta["standard_label"],
                statement="cash_flow",
                canonical_key=c_key,
                is_summary=code in summary_codes,
                aliases=tuple(meta.get("synonyms", ())),
                antipatterns=tuple(meta.get("disambiguation_antipatterns", ())),
            )
        )
    return tuple(specs)


_CF_SPECS: Tuple[VASLineSpec, ...] = _build_cf_specs()


def _apply_tt99_bs_overrides(base: Tuple[VASLineSpec, ...]) -> Tuple[VASLineSpec, ...]:
    """Điều chỉnh bảng mã B01 theo Thông tư 99/2025/TT-BTC."""
    updated: List[VASLineSpec] = []
    for spec in base:
        if spec.code == "150":
            updated.append(
                VASLineSpec(
                    code="150",
                    standard_label="Tài sản sinh học ngắn hạn",
                    statement="balance_sheet",
                    canonical_key=None,
                    parent_code="100",
                    is_summary=True,
                )
            )
        elif spec.code == "250":
            updated.append(
                VASLineSpec(
                    code="250",
                    standard_label="Tài sản sinh học dài hạn",
                    statement="balance_sheet",
                    canonical_key=None,
                    parent_code="200",
                    is_summary=True,
                )
            )
        elif spec.code == "260":
            updated.append(
                VASLineSpec(
                    code="260",
                    standard_label="Đầu tư tài chính dài hạn",
                    statement="balance_sheet",
                    canonical_key="long_term_investments",
                    parent_code="200",
                    is_summary=True,
                    aliases=("dau tu dai han", "cac khoan dau tu tai chinh dai han"),
                    antipatterns=("ngan han", "cong ty con", "lien doanh", "lien ket", "gop von", "du phong", "dao han"),
                )
            )
        elif spec.code == "270":
            updated.append(
                VASLineSpec(
                    code="270",
                    standard_label="Tài sản dài hạn khác",
                    statement="balance_sheet",
                    canonical_key=None,
                    parent_code="200",
                    is_summary=True,
                    aliases=("tsdh khac",),
                    antipatterns=("ngan han", "tong cong", "tong tai san"),
                )
            )
        elif spec.code == "320":
            updated.append(
                VASLineSpec(
                    code="320",
                    standard_label="Dự phòng phải trả ngắn hạn",
                    statement="balance_sheet",
                    canonical_key=None,
                    parent_code="310",
                    antipatterns=("dai han", "vay"),
                )
            )
        elif spec.code == "321":
            updated.append(
                VASLineSpec(
                    code="321",
                    standard_label="Vay và nợ thuê tài chính ngắn hạn",
                    statement="balance_sheet",
                    canonical_key="short_term_borrowings",
                    parent_code="310",
                    aliases=("vay ngan han", "vay va no ngan han"),
                    antipatterns=("dai han", "du phong"),
                )
            )
        elif spec.code == "420":
            updated.append(
                VASLineSpec(
                    code="420",
                    standard_label="Lợi nhuận sau thuế chưa phân phối",
                    statement="balance_sheet",
                    canonical_key="retained_earnings",
                    parent_code="410",
                    alt_codes=("421",),
                    aliases=("loi nhuan chua phan phoi", "lnst chua phan phoi"),
                    antipatterns=("nam nay", "nam truoc", "ky nay", "ky truoc", "luy ke"),
                )
            )
        else:
            updated.append(spec)

    # Thêm các mã mới đặc trưng TT99: 160 (Tài sản ngắn hạn khác) và 280 (Tổng cộng tài sản)
    updated.append(
        VASLineSpec(
            code="160",
            standard_label="Tài sản ngắn hạn khác",
            statement="balance_sheet",
            canonical_key="other_current_assets",
            parent_code="100",
            is_summary=True,
            aliases=("tsnh khac",),
            antipatterns=("dai han", "chi phi cho phan bo", "chi phi tra truoc", "thue gtgt"),
        )
    )
    updated.append(
        VASLineSpec(
            code="280",
            standard_label="Tổng cộng tài sản",
            statement="balance_sheet",
            canonical_key="total_assets",
            is_summary=True,
            aliases=("tong tai san", "tong cong tai san 280", "tong tai san 280"),
            antipatterns=("nguon von", "ngan han", "dai han", "khac"),
        )
    )
    return tuple(updated)


def _apply_tt99_is_overrides(base: Tuple[VASLineSpec, ...]) -> Tuple[VASLineSpec, ...]:
    """Điều chỉnh bảng mã B02 theo Thông tư 99/2025/TT-BTC."""
    updated: List[VASLineSpec] = []
    for spec in base:
        if spec.code == "21":
            continue  # TT99 dịch 21 -> 22
        elif spec.code == "22":
            updated.append(
                VASLineSpec(
                    code="22",
                    standard_label="Doanh thu hoạt động tài chính",
                    statement="income_statement",
                    canonical_key="financial_income",
                    aliases=("doanh thu tai chinh", "doanh thu hot dng tai chinh"),
                    antipatterns=("chi phi", "ban hang"),
                )
            )
        elif spec.code == "23":
            updated.append(
                VASLineSpec(
                    code="23",
                    standard_label="Chi phí tài chính",
                    statement="income_statement",
                    canonical_key="financial_expenses",
                    aliases=("chi phi hoat dong tai chinh",),
                    antipatterns=("lai vay", "doanh thu", "di vay", "ban hang", "quan ly"),
                )
            )
        elif spec.code == "24":
            updated.append(
                VASLineSpec(
                    code="24",
                    standard_label="Chi phí đi vay",
                    statement="income_statement",
                    canonical_key="interest_expenses",
                    aliases=("trong do chi phi di vay", "chi phi lai vay", "trong do chi phi lai vay", "lai vay"),
                    antipatterns=("doanh thu", "ban hang", "quan ly"),
                )
            )
        else:
            updated.append(spec)
    return tuple(updated)


def _apply_tt133_bs_overrides(base: Tuple[VASLineSpec, ...]) -> Tuple[VASLineSpec, ...]:
    """Điều chỉnh bảng mã B01 theo Thông tư 133/2016/TT-BTC (B01a-DNN / B01b-DNN)."""
    updated: List[VASLineSpec] = []
    for spec in base:
        if spec.code == "120":
            updated.append(
                VASLineSpec(
                    code="120",
                    standard_label="Đầu tư tài chính ngắn hạn",
                    statement="balance_sheet",
                    canonical_key="short_term_investments",
                    parent_code="100",
                    is_summary=True,
                    aliases=("cac khoan dau tu tai chinh ngan han", "dau tu ngan han"),
                    antipatterns=("dai han", "chung khoan", "du phong", "dao han", "phai thu"),
                )
            )
            # Ở B01b-DNN một số doanh nghiệp dùng 120 cho Phải thu khách hàng theo standards.py
            updated.append(
                VASLineSpec(
                    code="120",
                    standard_label="Phải thu của khách hàng",
                    statement="balance_sheet",
                    canonical_key="trade_receivables",
                    parent_code="100",
                    aliases=("phai thu ngan han cua khach hang", "phai thu khach hang"),
                    antipatterns=("dai han", "dau tu", "du phong"),
                )
            )
        elif spec.code == "130":
            updated.append(
                VASLineSpec(
                    code="130",
                    standard_label="Hàng tồn kho",
                    statement="balance_sheet",
                    canonical_key="inventory",
                    parent_code="100",
                    is_summary=True,
                    aliases=("htk", "ton kho"),
                    antipatterns=("du phong", "giam gia", "phai thu"),
                )
            )
            updated.append(
                VASLineSpec(
                    code="130",
                    standard_label="Các khoản phải thu ngắn hạn",
                    statement="balance_sheet",
                    canonical_key="short_term_receivables",
                    parent_code="100",
                    is_summary=True,
                    aliases=("phai thu ngan han",),
                    antipatterns=("dai han", "hang ton kho", "ton kho", "khach hang", "tra truoc", "du phong"),
                )
            )
        elif spec.code == "140":
            updated.append(
                VASLineSpec(
                    code="140",
                    standard_label="Hàng tồn kho",
                    statement="balance_sheet",
                    canonical_key=None,
                    parent_code="100",
                    aliases=("ton kho",),
                    antipatterns=("du phong", "giam gia"),
                )
            )
        else:
            updated.append(spec)
    return tuple(updated)


_STOPWORDS = frozenset({"va", "cac", "khoan", "ve", "cua", "tu", "trong", "do", "cho", "tai", "o"})


@lru_cache(maxsize=32)
def get_registry(statement: str, standard: AccountingStandard) -> Tuple[VASLineSpec, ...]:
    """Trả về toàn bộ danh mục VASLineSpec cho (loại báo cáo, chuẩn mực kế toán)."""
    if statement == "cash_flow":
        return _CF_SPECS
    if statement == "income_statement":
        if standard == AccountingStandard.TT99_2025:
            return _apply_tt99_is_overrides(_TT200_IS_SPECS)
        return _TT200_IS_SPECS
    if statement == "balance_sheet":
        if standard == AccountingStandard.TT99_2025:
            return _apply_tt99_bs_overrides(_TT200_BS_SPECS)
        if standard == AccountingStandard.TT133_2016:
            return _apply_tt133_bs_overrides(_TT200_BS_SPECS)
        return _TT200_BS_SPECS
    # Ngữ cảnh unknown: gộp BS + IS theo chuẩn mực
    return get_registry("balance_sheet", standard) + get_registry("income_statement", standard)


@lru_cache(maxsize=64)
def _code_index(statement: str, standard: AccountingStandard) -> Dict[str, Tuple[VASLineSpec, ...]]:
    idx: Dict[str, List[VASLineSpec]] = {}
    for spec in get_registry(statement, standard):
        for code in spec.all_codes:
            c_low = code.strip().lower()
            idx.setdefault(c_low, []).append(spec)
            if c_low.isdigit():
                idx.setdefault(c_low.zfill(2), []).append(spec)
                idx.setdefault(c_low.lstrip("0") or "0", []).append(spec)
    return {k: tuple(dict.fromkeys(v)) for k, v in idx.items()}


def get_entries_by_code(
    code: str,
    statement: str,
    standard: AccountingStandard = AccountingStandard.UNKNOWN,
) -> Tuple[VASLineSpec, ...]:
    """Tra cứu các VASLineSpec ứng với mã số chỉ tiêu trong báo cáo."""
    if not code:
        return ()
    c_low = code.strip().lower()
    idx = _code_index(statement, standard)
    hits = idx.get(c_low)
    if hits:
        return hits
    if c_low.isdigit():
        return idx.get(c_low.zfill(2), ()) or idx.get(c_low.lstrip("0") or "0", ())
    return ()


def _normalize_for_match(text: str) -> str:
    cleaned = AccountingNumberNormalizer.clean_label(text)
    return AccountingNumberNormalizer.strip_accents(cleaned)


def _token_f1(a: str, b: str) -> float:
    toks_a = [t for t in a.split() if t]
    toks_b = [t for t in b.split() if t]
    if not toks_a or not toks_b:
        return 0.0
    set_a = set(toks_a)
    set_b = set(toks_b)
    common = len(set_a & set_b)
    if common == 0:
        return 0.0
    return (2.0 * common) / (len(set_a) + len(set_b))


def _content_token_f1(a: str, b: str) -> float:
    set_a = {t for t in a.split() if t and t not in _STOPWORDS}
    set_b = {t for t in b.split() if t and t not in _STOPWORDS}
    if not set_a or not set_b:
        return _token_f1(a, b)
    common = len(set_a & set_b)
    if common == 0:
        return 0.0
    return (2.0 * common) / (len(set_a) + len(set_b))


def label_compatibility_score(raw_label: str, spec: VASLineSpec) -> float:
    """Chấm điểm tương thích dương tính [0.0 .. 1.0] giữa nhãn thô và một VASLineSpec.

    Trả về 0.0 ngay lập tức nếu nhãn vi phạm bất kỳ antipattern nào của spec.
    """
    restored_label = VietnameseOCRDictionary.restore(raw_label, is_line_label=True)
    u_lbl = _normalize_for_match(restored_label)
    if not u_lbl or len(u_lbl) < 2:
        return 0.0

    # Kiểm tra antipattern bắt buộc theo ranh giới từ (tránh 'khac' khớp nhầm vào 'khach hang')
    for anti in spec.antipatterns:
        if anti and re.search(rf"(?<!\w){re.escape(anti)}(?!\w)", u_lbl):
            return 0.0

    candidates = [spec.standard_label] + list(spec.aliases)
    best = 0.0
    for idx, cand in enumerate(candidates):
        u_cand = _normalize_for_match(cand)
        if not u_cand:
            continue
        if u_lbl == u_cand:
            return 1.0 if idx == 0 else 0.98

        seq_ratio = difflib.SequenceMatcher(None, u_lbl, u_cand).ratio()
        tok_f1 = _token_f1(u_lbl, u_cand)
        content_f1 = _content_token_f1(u_lbl, u_cand)

        # Trường hợp một bên chứa trọn bên kia (VD: nhãn có thêm ghi chú ngắn hoặc rút gọn chuẩn)
        sub_score = 0.0
        if len(u_cand) >= 8 and u_cand in u_lbl:
            # Nếu cụm chuẩn nằm gọn trong nhãn dài hơn, kiểm tra tỷ lệ độ dài để tránh dòng con dài hơn hẳn cướp dòng tổng
            len_ratio = len(u_cand) / max(1, len(u_lbl))
            sub_score = 0.72 + 0.23 * len_ratio
        elif len(u_lbl) >= 8 and u_lbl in u_cand:
            len_ratio = len(u_lbl) / max(1, len(u_cand))
            sub_score = 0.65 + 0.25 * len_ratio

        # Kết hợp sequence ratio (mạnh khi OCR mất dấu/mất chữ cái) với token F1 (mạnh khi đúng từ)
        blended = max(
            seq_ratio,
            0.55 * seq_ratio + 0.45 * max(tok_f1, content_f1),
            sub_score,
        )
        # Nhấn mạnh khớp gần chính xác cho aliases viết tắt ngắn (như 'htk', 'tsnh'),
        # nhưng KHÔNG ép trần 0.40 cho tên chuẩn chính thức (idx == 0, VD: 'Tiền' vs OCR 'Tin')
        if idx > 0 and len(u_cand) <= 5 and u_lbl != u_cand:
            blended = min(blended, 0.40)

        if blended > best:
            best = blended

    return round(min(1.0, best), 4)


def find_best_label_matches(
    raw_label: str,
    statement: str,
    standard: AccountingStandard = AccountingStandard.UNKNOWN,
    top_k: int = 3,
) -> List[Tuple[VASLineSpec, float]]:
    """Tìm top-K dòng chuẩn trong Full VAS Registry khớp nhất với nhãn."""
    restored_label = VietnameseOCRDictionary.restore(raw_label, is_line_label=True)
    u_lbl = _normalize_for_match(restored_label)
    if not u_lbl or len(u_lbl) < 2:
        return []

    scored: List[Tuple[VASLineSpec, float]] = []
    for spec in get_registry(statement, standard):
        sc = label_compatibility_score(restored_label, spec)
        if sc > 0.0:
            scored.append((spec, sc))

    # Ưu tiên điểm cao hơn; nếu bằng điểm ưu tiên dòng summary hoặc mã ngắn hơn
    scored.sort(key=lambda pair: (-pair[1], not pair[0].is_summary, pair[0].code))
    return scored[:top_k]


def verify_code_label_agreement(
    raw_label: str,
    item_code: str,
    statement: str,
    standard: AccountingStandard = AccountingStandard.UNKNOWN,
) -> CodeLabelVerdict:
    """Đối chiếu đồng thuận 2 chiều giữa Mã số và Nhãn theo chính sách Precision-first.

    Quy tắc:
    1. Nếu `item_code` không thuộc Full Registry -> CODE_UNKNOWN.
    2. Tìm spec tốt nhất khớp với `item_code` (`best_code_spec`, `code_compat`).
    3. Tìm spec khớp nhãn tốt nhất trên toàn bộ Full Registry (`best_label_spec`, `label_score`).
    4. Kiểm tra xung đột:
       - Nếu có 1 spec KHÁC (`best_label_spec`) có nhãn khác hẳn `best_code_spec` (không trùng tên chuẩn
         như cặp 140/141 hay 400/410) mà đạt điểm rất cao (`label_score >= 0.85` và `label_score - code_compat >= 0.18`):
         -> XUNG ĐỘT! Khôi phục theo `best_label_spec` (`CONFLICT_RECOVERED`).
       - Nếu `code_compat < 0.42` (nhãn hoàn toàn không ăn khớp với mã số hoặc dính antipattern):
         - Nếu `best_label_spec` đạt `>= 0.85` và duy nhất -> `CONFLICT_RECOVERED`.
         - Ngược lại -> `CONFLICT_REJECTED` (từ chối gắn vào chỉ tiêu cốt lõi!).
    5. Ngược lại -> `AGREED`.
    """
    code_specs = get_entries_by_code(item_code, statement, standard)
    if not code_specs:
        return CodeLabelVerdict(
            status=AgreementStatus.CODE_UNKNOWN,
            reason=f"Mã số '{item_code}' không tồn tại trong danh mục {statement} ({standard.value})",
        )

    # Nếu nhãn rỗng hoặc quá ngắn không thể kiểm chứng dương tính -> không cho phép AGREED mù quáng
    restored_label = VietnameseOCRDictionary.restore(raw_label, is_line_label=True)
    u_lbl = _normalize_for_match(restored_label)
    if len(u_lbl) < 2:
        return CodeLabelVerdict(
            status=AgreementStatus.CONFLICT_REJECTED,
            code_spec=code_specs[0],
            code_compatibility=0.0,
            reason=f"Nhãn chỉ tiêu trống/quá ngắn ('{raw_label}'); không thể xác thực dương tính với mã '{item_code}'",
        )

    # Chấm điểm từng spec cùng mã số (hỗ trợ trường hợp TT99/TT133 hoặc alt_codes trùng nhau)
    best_code_spec = code_specs[0]
    best_code_compat = -1.0
    for sp in code_specs:
        sc = label_compatibility_score(restored_label, sp)
        if sc > best_code_compat:
            best_code_compat = sc
            best_code_spec = sp

    # Tìm ứng viên khớp nhãn tốt nhất trên toàn bộ Full VAS Registry
    top_label_matches = find_best_label_matches(restored_label, statement, standard, top_k=5)
    best_label_spec: Optional[VASLineSpec] = None
    best_label_score: float = 0.0
    if top_label_matches:
        best_label_spec, best_label_score = top_label_matches[0]

    # Kiểm tra xem best_label_spec có thực sự là chỉ tiêu KHÁC với best_code_spec không
    # (Lưu ý: cặp 140/141 đều tên "Hàng tồn kho" và 400/410 đều tên "Vốn chủ sở hữu" -> KHÔNG coi là mâu thuẫn nhãn!)
    is_different_item = False
    if best_label_spec is not None:
        same_code = best_label_spec.code == best_code_spec.code
        same_canonical = (
            best_label_spec.canonical_key is not None
            and best_label_spec.canonical_key == best_code_spec.canonical_key
        )
        same_std_label = _normalize_for_match(best_label_spec.standard_label) == _normalize_for_match(
            best_code_spec.standard_label
        )
        is_different_item = not (same_code or same_canonical or same_std_label)

    # Kiểm tra có mâu thuẫn mạnh hay không
    other_strongly_wins = (
        is_different_item
        and best_label_spec is not None
        and (
            (best_label_score >= 0.85 and (best_label_score - best_code_compat) >= 0.18)
            or (best_label_score >= 0.95 and best_code_compat < 0.90)
            or (best_label_score >= 0.98 and best_code_compat < 0.96)
        )
    )

    if other_strongly_wins or best_code_compat < 0.42:
        # Xung đột! Kiểm tra xem có thể khôi phục chắc chắn theo Nhãn hay không
        # Đảm bảo không có 2 chỉ tiêu khác tên đều cùng đạt điểm cao sát nhau (mơ hồ)
        distinct_high = []
        if best_label_spec is not None and best_label_score >= 0.85:
            seen_labels = set()
            for sp, sc in top_label_matches:
                if sc >= best_label_score - 0.05:
                    nl = _normalize_for_match(sp.standard_label)
                    if nl not in seen_labels:
                        seen_labels.add(nl)
                        distinct_high.append((sp, sc))

        if is_different_item and best_label_spec is not None and best_label_score >= 0.85 and len(distinct_high) == 1:
            return CodeLabelVerdict(
                status=AgreementStatus.CONFLICT_RECOVERED,
                matched_spec=best_label_spec,
                code_spec=best_code_spec,
                label_spec=best_label_spec,
                code_compatibility=best_code_compat,
                label_score=best_label_score,
                reason=(
                    f"Mâu thuẫn dòng: Mã số {item_code} ({best_code_spec.standard_label}) xung đột với nhãn "
                    f"'{raw_label}' (khớp '{best_label_spec.standard_label}' - mã {best_label_spec.code})"
                ),
            )

        return CodeLabelVerdict(
            status=AgreementStatus.CONFLICT_REJECTED,
            matched_spec=None,
            code_spec=best_code_spec,
            label_spec=best_label_spec,
            code_compatibility=best_code_compat,
            label_score=best_label_score,
            reason=(
                f"Mâu thuẫn dòng: Mã số {item_code} ({best_code_spec.standard_label}) xung đột với tên chỉ tiêu "
                f"'{raw_label}' (độ tương thích {best_code_compat:.2f})"
            ),
        )

    return CodeLabelVerdict(
        status=AgreementStatus.AGREED,
        matched_spec=best_code_spec,
        code_spec=best_code_spec,
        label_spec=best_label_spec,
        code_compatibility=best_code_compat,
        label_score=best_label_score,
        reason="Mã số và nhãn chỉ tiêu đồng thuận",
    )
