"""Lớp 4: Bộ Trọng tài Cấp Báo cáo (Statement-Level Arbitrator & Verifier).

Thay vì ghi đè `statement.items[key]` ngay lập tức từng dòng độc lập, module này thu thập
toàn bộ ứng viên của báo cáo kèm thứ tự dòng (`row_order`) rồi thực hiện 3 bước hậu kiểm nhẹ:
1. Kiểm tra tính đơn điệu của chuỗi mã số trên bảng (Monotonic Code Sequence).
2. Phân giải cặp dòng trùng tên kinh điển của VAS (140 vs 141, 400 vs 410).
3. Trọng tài bằng đẳng thức kế toán cơ bản (chỉ để chọn đúng ứng viên tranh chấp hoặc
   gắn cảnh báo NEEDS_REVIEW cho ứng viên nghi ngờ — tuyệt đối KHÔNG tự tính/điền số mới).
"""
from dataclasses import dataclass, field
from decimal import Decimal
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from src.domain.models.line_item import AccountingStandard, LineItem, MappingMethod, MappingStatus


def _parse_code_int(code: Optional[str]) -> Optional[int]:
    """Trích phần số nguyên từ mã chỉ tiêu (VD: '140' -> 140, '421a' -> 421, '01' -> 1)."""
    if not code:
        return None
    m = re.match(r"^\s*0*(\d+)", str(code))
    if not m:
        return None
    try:
        return int(m.group(1))
    except ValueError:
        return None


def _within_tolerance(actual: Decimal, expected: Decimal) -> bool:
    """Kiểm tra hai giá trị số bằng nhau trong dung sai làm tròn nhỏ (<= max(2, 0.01%))."""
    tol = max(Decimal("2"), abs(expected) * Decimal("0.0001"))
    return abs(actual - expected) <= tol


@dataclass
class CandidateEntry:
    """Một dòng đã phân tích lưu kèm thứ tự dòng toàn cục để đối chiếu cấp báo cáo."""

    item: LineItem
    row_order: int
    statement: str
    code_num: Optional[int] = None
    sequence_violation: bool = False

    def __post_init__(self) -> None:
        if self.code_num is None:
            self.code_num = _parse_code_int(self.item.item_code)


@dataclass
class StatementCandidatePool:
    """Tập ứng viên đầy đủ cho một báo cáo tài chính (B01 / B02 / B03)."""

    statement: str
    all_entries: List[CandidateEntry] = field(default_factory=list)
    by_key: Dict[str, List[CandidateEntry]] = field(default_factory=dict)
    unmapped: List[CandidateEntry] = field(default_factory=list)

    def add(self, item: LineItem, row_order: int) -> None:
        entry = CandidateEntry(item=item, row_order=row_order, statement=self.statement)
        self.all_entries.append(entry)
        if item.canonical_key:
            self.by_key.setdefault(item.canonical_key, []).append(entry)
        else:
            self.unmapped.append(entry)


class StatementVerifier:
    """Bộ trọng tài cấp báo cáo: kiểm tra thứ tự mã, phân giải trùng nhãn và đối chiếu đẳng thức."""

    @classmethod
    def resolve(
        cls,
        pool: StatementCandidatePool,
        statement_obj: Any,
        standard: AccountingStandard = AccountingStandard.UNKNOWN,
    ) -> None:
        """Chọn ứng viên tối ưu cho từng `canonical_key` và ghi kết quả vào `statement_obj`."""
        if not pool.all_entries:
            return

        # Bước 1: Kiểm tra tính đơn điệu của chuỗi mã số trên toàn bảng
        cls._flag_monotonic_sequence_violations(pool)

        # Bước 2: Chọn ứng viên mặc định ban đầu cho mỗi key dựa trên chất lượng & thứ tự
        selected: Dict[str, CandidateEntry] = {}
        for key, cands in pool.by_key.items():
            ranked = cls._rank_candidates_for_key(key, cands, pool, standard)
            selected[key] = ranked[0]

        # Bước 3: Trọng tài bằng đẳng thức kế toán nội bộ cho các key có >= 2 ứng viên
        cls._arbitrate_with_accounting_identities(pool, selected)

        # Bước 4: Gắn cảnh báo NEEDS_REVIEW nếu ứng viên duy nhất vi phạm đẳng thức VÀ có tín hiệu rủi ro
        cls._flag_suspicious_identity_mismatches(pool, selected)

        # Bước 5: Đổ kết quả cuối cùng vào statement_obj (items và unmapped_items)
        chosen_ids = {id(entry) for entry in selected.values()}
        for key, entry in selected.items():
            statement_obj.items[key] = entry.item

        # Mọi ứng viên bị loại và các dòng unmapped được lưu lại vào unmapped_items để đối soát
        for entry in pool.all_entries:
            if id(entry) not in chosen_ids:
                statement_obj.unmapped_items.append(entry.item)

    @staticmethod
    def _lnds_length(seq: Sequence[int]) -> int:
        """Tính độ dài dãy con không giảm dài nhất (Longest Non-Decreasing Subsequence)."""
        import bisect
        tails: List[int] = []
        for x in seq:
            pos = bisect.bisect_right(tails, x)
            if pos == len(tails):
                tails.append(x)
            else:
                tails[pos] = x
        return len(tails)

    @classmethod
    def _flag_monotonic_sequence_violations(cls, pool: StatementCandidatePool) -> None:
        """Phát hiện dòng có mã số phá vỡ trật tự tăng dần giữa các dòng neo tin cậy cao."""
        anchors: List[CandidateEntry] = [
            e
            for e in pool.all_entries
            if e.code_num is not None
            and e.item.mapping_status == MappingStatus.MAPPED
            and e.item.mapping_method == MappingMethod.CODE_EXACT
            and e.item.confidence_score >= 0.90
            and (e.item.row_consistency is None or e.item.row_consistency >= 0.90)
        ]
        if len(anchors) < 3:
            return

        # Xác minh bản thân dãy neo chủ yếu tăng dần bằng tỷ lệ LNDS >= 0.75
        # (bảng 1 cột có 1-2 lỗi đọc mã vẫn đạt >= 0.80; bảng 2 nửa trái-phải chỉ đạt ~0.50 nên tự động bỏ qua)
        anchor_codes = [a.code_num for a in anchors if a.code_num is not None]
        if cls._lnds_length(anchor_codes) / max(1, len(anchor_codes)) < 0.75:
            return

        # Chỉ giữ các dòng neo nằm trên dãy không giảm chính để tránh 1 dòng lỗi làm lệch láng giềng
        consistent_anchors: List[CandidateEntry] = []
        for idx, a in enumerate(anchors):
            if a.code_num is None:
                continue
            prev_c = anchors[idx - 1].code_num if idx > 0 else None
            next_c = anchors[idx + 1].code_num if idx + 1 < len(anchors) else None
            # Một dòng neo bị kẹp giữa prev <= next mà lại vượt ra ngoài [prev, next] là ứng viên ngoại lai, không làm neo
            if prev_c is not None and next_c is not None and prev_c <= next_c and not (prev_c <= a.code_num <= next_c):
                continue
            consistent_anchors.append(a)

        if len(consistent_anchors) < 2:
            return

        for key, cands in pool.by_key.items():
            for cand in cands:
                if cand.code_num is None:
                    continue
                # Tìm neo gần nhất ngay trước và ngay sau cand (trên cùng trang hoặc trang liền kề)
                prev_anchor: Optional[CandidateEntry] = None
                next_anchor: Optional[CandidateEntry] = None
                for a in consistent_anchors:
                    if id(a) == id(cand):
                        continue
                    if a.row_order < cand.row_order:
                        prev_anchor = a
                    elif a.row_order > cand.row_order:
                        next_anchor = a
                        break

                # Chỉ kiểm tra nếu neo nằm gần (cách tối đa 1 trang)
                cand_page = cand.item.source_page
                if prev_anchor and cand_page and prev_anchor.item.source_page and abs(cand_page - prev_anchor.item.source_page) > 1:
                    prev_anchor = None
                if next_anchor and cand_page and next_anchor.item.source_page and abs(cand_page - next_anchor.item.source_page) > 1:
                    next_anchor = None

                violates_prev = prev_anchor is not None and prev_anchor.code_num is not None and cand.code_num < prev_anchor.code_num
                violates_next = next_anchor is not None and next_anchor.code_num is not None and cand.code_num > next_anchor.code_num

                # Trường hợp đặc biệt: mã trùng lặp liên tiếp (VD dòng 131 đọc sai thành 130 đứng ngay sau neo 130 và trước neo 132)
                dup_prev_with_other = (
                    len(cands) >= 2
                    and prev_anchor is not None
                    and prev_anchor.code_num == cand.code_num
                    and next_anchor is not None
                    and next_anchor.code_num is not None
                    and next_anchor.code_num > cand.code_num
                )

                if violates_prev or violates_next or dup_prev_with_other:
                    cand.sequence_violation = True
                    p_str = prev_anchor.item.item_code if prev_anchor else "?"
                    n_str = next_anchor.item.item_code if next_anchor else "?"
                    warn_msg = (
                        f"Mã số {cand.item.item_code} phá vỡ thứ tự tăng dần của bảng "
                        f"(nằm giữa mã {p_str} và mã {n_str}); cần đối soát lại"
                    )
                    if warn_msg not in cand.item.warnings:
                        cand.item.warnings.append(warn_msg)
                    if len(cands) == 1:
                        cand.item.confidence_score = round(min(cand.item.confidence_score, 0.72), 4)
                        if cand.item.mapping_status == MappingStatus.MAPPED:
                            cand.item.mapping_status = MappingStatus.NEEDS_REVIEW
                        cand.item.row_consistency = min(cand.item.row_consistency or 1.0, 0.60)

    @classmethod
    def _rank_candidates_for_key(
        cls,
        key: str,
        cands: List[CandidateEntry],
        pool: StatementCandidatePool,
        standard: AccountingStandard,
    ) -> List[CandidateEntry]:
        """Sắp xếp các ứng viên cho 1 canonical_key từ tốt nhất đến kém nhất."""
        if len(cands) == 1:
            return cands

        # Điểm thưởng VAS đặc thù cho cặp trùng nhãn 140/141 và 400/410
        expected_inv_code = "130" if standard == AccountingStandard.TT133_2016 else "140"
        val_141, val_149 = cls._find_inventory_detail_values(pool)

        def _sort_key(e: CandidateEntry) -> Tuple[Any, ...]:
            it = e.item
            vas_bonus = 0
            if key == "inventory":
                if (it.item_code or "").strip() == expected_inv_code:
                    vas_bonus += 2
                if val_141 is not None and val_149 is not None and it.current_period_value is not None:
                    if _within_tolerance(it.current_period_value, val_141 + val_149) or _within_tolerance(
                        it.current_period_value, val_141 - abs(val_149)
                    ):
                        vas_bonus += 3
            elif key == "equity":
                if (it.item_code or "").strip() == "400":
                    vas_bonus += 2

            is_mapped = 1 if it.mapping_status == MappingStatus.MAPPED else 0
            is_code_exact = 1 if it.mapping_method == MappingMethod.CODE_EXACT else 0
            no_seq_viol = 0 if e.sequence_violation else 1
            return (
                -no_seq_viol,
                -vas_bonus,
                -is_mapped,
                -is_code_exact,
                -round(float(it.confidence_score or 0.0), 4),
                -round(float(it.row_consistency if it.row_consistency is not None else 0.5), 4),
                e.row_order,
            )

        return sorted(cands, key=_sort_key)

    @staticmethod
    def _find_inventory_detail_values(pool: StatementCandidatePool) -> Tuple[Optional[Decimal], Optional[Decimal]]:
        """Tìm giá trị dòng chi tiết 141 (Hàng tồn kho) và 149 (Dự phòng giảm giá HTK) nếu có."""
        val_141: Optional[Decimal] = None
        val_149: Optional[Decimal] = None
        for e in pool.all_entries:
            code = (e.item.item_code or "").strip()
            if code == "141" and e.item.current_period_value is not None:
                val_141 = e.item.current_period_value
            elif code == "149" and e.item.current_period_value is not None:
                val_149 = e.item.current_period_value
        return val_141, val_149

    @classmethod
    def _evaluate_equations(
        cls,
        statement: str,
        values: Dict[str, Optional[Decimal]],
    ) -> List[Tuple[str, Tuple[str, ...], bool]]:
        """Đánh giá các đẳng thức kế toán cơ bản trên tập giá trị hiện tại.

        Returns:
            List[(tên đẳng thức, các key tham gia, đạt hay không)] — chỉ trả về các đẳng thức đủ số liệu.
        """
        results: List[Tuple[str, Tuple[str, ...], bool]] = []

        if statement == "balance_sheet":
            ca = values.get("current_assets")
            nca = values.get("non_current_assets")
            ta = values.get("total_assets")
            if ca is not None and nca is not None and ta is not None:
                results.append(("BS_TOTAL_ASSETS", ("current_assets", "non_current_assets", "total_assets"), _within_tolerance(ca + nca, ta)))

            liab = values.get("liabilities")
            eq = values.get("equity")
            tel = values.get("total_equity_and_liabilities")
            if liab is not None and eq is not None and tel is not None:
                results.append(("BS_TOTAL_SOURCES", ("liabilities", "equity", "total_equity_and_liabilities"), _within_tolerance(liab + eq, tel)))

            if ta is not None and tel is not None:
                results.append(("BS_BALANCE", ("total_assets", "total_equity_and_liabilities"), _within_tolerance(ta, tel)))

        elif statement == "income_statement":
            nr = values.get("net_revenue")
            cogs = values.get("cost_of_goods_sold")
            gp = values.get("gross_profit")
            if nr is not None and cogs is not None and gp is not None:
                ok = _within_tolerance(nr - abs(cogs), gp)
                results.append(("IS_GROSS_PROFIT", ("net_revenue", "cost_of_goods_sold", "gross_profit"), ok))

            gr = values.get("gross_revenue")
            ded = values.get("revenue_deductions")
            if gr is not None and ded is not None and nr is not None:
                ok = _within_tolerance(gr - abs(ded), nr)
                results.append(("IS_NET_REVENUE", ("gross_revenue", "revenue_deductions", "net_revenue"), ok))

            pbt = values.get("net_profit_before_tax")
            cit = values.get("income_tax_expense")
            dtx = values.get("deferred_tax_expense")
            pat = values.get("net_profit_after_tax")
            if pbt is not None and cit is not None and pat is not None:
                # Thuế hoãn lại có thể âm (thu nhập thuế) hoặc dương (chi phí thuế) hoặc không phát sinh
                d_val = dtx if dtx is not None else Decimal("0")
                ok = (
                    _within_tolerance(pbt - cit - d_val, pat)
                    or _within_tolerance(pbt - abs(cit) - d_val, pat)
                    or _within_tolerance(pbt + cit + d_val, pat)
                )
                keys = ("net_profit_before_tax", "income_tax_expense", "net_profit_after_tax") + (
                    ("deferred_tax_expense",) if dtx is not None else ()
                )
                results.append(("IS_NET_PROFIT", keys, ok))

        elif statement == "cash_flow":
            op = values.get("net_cash_from_operating")
            inv = values.get("net_cash_from_investing")
            fin = values.get("net_cash_from_financing")
            nc = values.get("net_change_in_cash")
            if op is not None and inv is not None and fin is not None and nc is not None:
                results.append(
                    (
                        "CF_NET_CHANGE",
                        ("net_cash_from_operating", "net_cash_from_investing", "net_cash_from_financing", "net_change_in_cash"),
                        _within_tolerance(op + inv + fin, nc),
                    )
                )

        return results

    @classmethod
    def _arbitrate_with_accounting_identities(
        cls,
        pool: StatementCandidatePool,
        selected: Dict[str, CandidateEntry],
    ) -> None:
        """Khi một chỉ tiêu có >= 2 ứng viên, ưu tiên chọn ứng viên thỏa mãn đẳng thức kế toán."""
        disputed_keys = [k for k, cands in pool.by_key.items() if len(cands) >= 2]
        if not disputed_keys:
            return

        for key in disputed_keys:
            cands = pool.by_key[key]
            best_entry = selected[key]
            best_score = cls._identity_pass_score(pool.statement, key, best_entry, selected)

            for cand in cands:
                if id(cand) == id(best_entry):
                    continue
                sc = cls._identity_pass_score(pool.statement, key, cand, selected)
                if sc > best_score:
                    best_score = sc
                    best_entry = cand

            if id(best_entry) != id(selected[key]):
                selected[key] = best_entry

    @classmethod
    def _identity_pass_score(
        cls,
        statement: str,
        target_key: str,
        candidate: CandidateEntry,
        selected: Dict[str, CandidateEntry],
    ) -> int:
        """Đếm số đẳng thức (cả kỳ hiện tại lẫn kỳ trước) mà `candidate` thỏa mãn."""
        score = 0
        for attr in ("current_period_value", "previous_period_value"):
            vals = {k: getattr(e.item, attr) for k, e in selected.items()}
            vals[target_key] = getattr(candidate.item, attr)
            for _, keys, passed in cls._evaluate_equations(statement, vals):
                if target_key in keys and passed:
                    score += 1
        return score

    @classmethod
    def _flag_suspicious_identity_mismatches(
        cls,
        pool: StatementCandidatePool,
        selected: Dict[str, CandidateEntry],
    ) -> None:
        """Nếu đẳng thức cơ bản bị lệch, chỉ hạ NEEDS_REVIEW các ứng viên bản thân đã có tín hiệu rủi ro."""
        cur_vals = {k: e.item.current_period_value for k, e in selected.items()}
        eq_results = cls._evaluate_equations(pool.statement, cur_vals)
        for eq_name, keys, passed in eq_results:
            if passed:
                continue
            for k in keys:
                entry = selected.get(k)
                if entry is None:
                    continue
                it = entry.item
                has_risk_signal = (
                    entry.sequence_violation
                    or it.mapping_status == MappingStatus.NEEDS_REVIEW
                    or (it.ocr_confidence is not None and it.ocr_confidence < 0.85)
                    or (it.row_consistency is not None and it.row_consistency < 0.80)
                    or len(it.warnings) > 0
                )
                if has_risk_signal:
                    warn_msg = (
                        f"Chỉ tiêu lệch kiểm tra chéo nội bộ ({eq_name}) kèm tín hiệu nghi ngờ OCR/ánh xạ; cần đối soát lại"
                    )
                    if warn_msg not in it.warnings:
                        it.warnings.append(warn_msg)
                    if it.mapping_status == MappingStatus.MAPPED:
                        it.mapping_status = MappingStatus.NEEDS_REVIEW
                    it.confidence_score = round(min(it.confidence_score, 0.75), 4)
