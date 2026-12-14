"""Tầng 1: Dựng lưới bảng theo tọa độ X (Spatial Table Grid Builder) cho BCTC Việt Nam.

Module này chuyển đổi danh sách PositionedToken (từ PyMuPDF hoặc PaddleOCR) thành
ma trận dòng/cột bảo toàn ô trống dựa trên:
1. Gom dòng theo độ chồng lấn dọc Y (độc lập đơn vị pt / px).
2. Nhận diện vùng tiêu đề đa tầng (1-3 dòng) & song ngữ theo giao cắt trục X.
3. Hiệu chỉnh ranh giới cột bằng chiếu khe trắng 1D kết hợp kiểu căn lề kế toán
   (Chỉ tiêu căn trái, Mã số/Thuyết minh căn giữa, Số tiền căn phải).
4. Phát hiện các hộp OCR bị dính qua ranh giới nhiều cột (`spans_cols`) để Tầng 2 tách.
"""
from dataclasses import dataclass, field
import re
from typing import List, Optional, Tuple

import numpy as np

from src.domain.accounting.metadata_extractor import (
    StatementMetadataExtractor,
    TableColumnSchema,
)
from src.domain.accounting.normalizer import AccountingNumberNormalizer
from src.domain.accounting.vietnamese_ocr_dict import VietnameseOCRDictionary
from src.domain.models.ocr import PositionedToken


_FORMATTED_AMOUNT_RE = re.compile(r"\(?-?\d{1,3}(?:[.,]\d{3}){1,}\)?")
_NUM_OR_CODE_TOKEN_RE = re.compile(
    r"^(?:\(?-?\d[\d.,]*\)?|[IVXLCDM]+\.\d+[a-z0-9().\-]*|\d{1,3}[a-z]?|[-—–−]|TM\s*\d+)$",
    re.IGNORECASE,
)
_COL_INDEX_CELL_RE = re.compile(r"^(?:\(\d+\)|\[\d+\]|\d+|[A-Da-d])$")


@dataclass
class CellSpan:
    """Một cụm văn bản liên tiếp trong cùng một ô trên dòng vật lý."""

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    confidence: float = 1.0

    @property
    def width(self) -> float:
        return max(0.0, self.x1 - self.x0)

    @property
    def height(self) -> float:
        return max(1.0, self.y1 - self.y0)

    @property
    def x_center(self) -> float:
        return (self.x0 + self.x1) / 2.0

    @property
    def y_center(self) -> float:
        return (self.y0 + self.y1) / 2.0


@dataclass
class GridCell:
    """Một ô trong ma trận lưới bảng đã ánh xạ theo tọa độ cột X."""

    text: str
    col_idx: int
    x0: Optional[float] = None
    x1: Optional[float] = None
    confidence: float = 1.0
    spans_cols: Tuple[int, ...] = ()


@dataclass
class GridRow:
    """Một dòng trong ma trận lưới bảng với số cột cố định (bảo toàn ô trống)."""

    cells: List[GridCell]
    y0: float
    y1: float
    is_header: bool = False
    is_col_index_row: bool = False
    raw_spans: List[CellSpan] = field(default_factory=list)

    def texts(self) -> List[str]:
        return [c.text for c in self.cells]


@dataclass
class TableGridResult:
    """Kết quả dựng lưới tọa độ X cho một trang tài liệu."""

    rows: List[GridRow] = field(default_factory=list)
    schema: Optional[TableColumnSchema] = None
    is_reliable: bool = False
    warnings: List[str] = field(default_factory=list)


class SpatialTableGridBuilder:
    """Bộ dựng lưới cột bảng từ danh sách token có tọa độ hộp bao."""

    NUM_PROJECTION_BINS = 500

    @classmethod
    def build(
        cls,
        tokens: List[PositionedToken],
        context: str,
        page_width: Optional[float] = None,
        inherited_schema: Optional[TableColumnSchema] = None,
    ) -> TableGridResult:
        """Dựng ma trận bảng bảo toàn ô trống từ danh sách token có tọa độ của một trang.

        Args:
            tokens: Danh sách PositionedToken trích xuất từ PyMuPDF hoặc PaddleOCR.
            context: Ngữ cảnh báo cáo ('balance_sheet', 'income_statement', 'cash_flow', ...).
            page_width: Chiều rộng trang theo cùng hệ tọa độ của tokens (tự suy diễn nếu None).
            inherited_schema: Sơ đồ cột (kèm col_bounds tương đối) kế thừa từ trang trước.

        Returns:
            TableGridResult: Lưới bảng kèm sơ đồ cột đã hiệu chỉnh và cờ độ tin cậy `is_reliable`.
        """
        if not tokens:
            return TableGridResult(is_reliable=False, warnings=["Không có token tọa độ để dựng lưới bảng."])

        eff_width = float(page_width) if (page_width and page_width > 0) else max(
            (t.x1 for t in tokens), default=1.0
        )
        if eff_width <= 0:
            eff_width = 1.0

        # Bước 1: Gom token thành các dòng vật lý theo trục Y
        physical_lines = cls._cluster_tokens_into_lines(tokens)
        if not physical_lines:
            return TableGridResult(is_reliable=False, warnings=["Không gom được dòng từ token tọa độ."])

        # Bước 2: Gộp các từ sát nhau trong cùng ô thành CellSpan
        span_lines: List[List[CellSpan]] = [cls._merge_line_into_spans(line) for line in physical_lines]
        span_lines = [sl for sl in span_lines if sl]
        if not span_lines:
            return TableGridResult(is_reliable=False, warnings=["Không có cụm ô hợp lệ."])

        # Bước 3: Nhận diện vùng tiêu đề đa tầng (1-3 dòng) trên trang hiện tại
        header_info = cls._detect_header_block(span_lines, context, eff_width)

        active_schema: Optional[TableColumnSchema] = None
        header_line_indices: set[int] = set()
        data_start_idx = 0

        if header_info is not None:
            active_schema, header_line_indices, header_bounds_abs = header_info
            data_start_idx = max(header_line_indices) + 1
        elif inherited_schema is not None and inherited_schema.col_bounds:
            active_schema = inherited_schema
            header_bounds_abs = [(b0 * eff_width, b1 * eff_width) for b0, b1 in inherited_schema.col_bounds]
            data_start_idx = 0
        else:
            return TableGridResult(
                is_reliable=False,
                warnings=["Không tìm thấy tiêu đề cột hoặc sơ đồ kế thừa có tọa độ X trên trang."],
            )

        num_cols = len(header_bounds_abs)
        if num_cols < 2 or active_schema is None:
            return TableGridResult(is_reliable=False, warnings=["Số cột nhận diện nhỏ hơn 2."])

        # Bước 4: Hiệu chỉnh ranh giới cắt cột X theo phân bố dữ liệu (Alignment-Aware 1D Projection)
        data_lines = span_lines[data_start_idx:]
        refined_intervals, anchors_abs, reliable, refine_warnings = cls._refine_column_intervals(
            header_bounds_abs=header_bounds_abs,
            data_lines=data_lines,
            schema=active_schema,
            page_width=eff_width,
        )

        if not reliable or len(refined_intervals) != num_cols:
            return TableGridResult(
                schema=active_schema,
                is_reliable=False,
                warnings=refine_warnings or ["Phân bố tọa độ X không tách rõ ranh giới cột; hạ cấp về chế độ token."],
            )

        # Cập nhật col_bounds & col_anchors chuẩn hóa [0..1] vào schema để kế thừa liên trang
        norm_bounds = tuple(
            (max(0.0, min(1.0, x0 / eff_width)), max(0.0, min(1.0, x1 / eff_width)))
            for x0, x1 in refined_intervals
        )
        norm_anchors = tuple(max(0.0, min(1.0, a / eff_width)) for a in anchors_abs)
        updated_schema = TableColumnSchema(
            label_col=active_schema.label_col,
            code_col=active_schema.code_col,
            note_col=active_schema.note_col,
            stt_col=active_schema.stt_col,
            current_col=active_schema.current_col,
            previous_col=active_schema.previous_col,
            ignored_numeric_cols=active_schema.ignored_numeric_cols,
            current_num_pos=active_schema.current_num_pos,
            previous_num_pos=active_schema.previous_num_pos,
            total_numeric_cols=active_schema.total_numeric_cols,
            current_header=active_schema.current_header,
            previous_header=active_schema.previous_header,
            num_cols=num_cols,
            col_bounds=norm_bounds,
            col_anchors=norm_anchors,
        )

        # Bước 5: Đổ từng dòng (từ khối tiêu đề trở xuống; bỏ qua các dòng tên công ty/tiêu đề văn bản phía trên bảng)
        grid_rows: List[GridRow] = []
        min_keep_idx = min(header_line_indices) if header_line_indices else 0
        for idx, spans in enumerate(span_lines):
            if idx < min_keep_idx:
                continue
            y0 = min(s.y0 for s in spans)
            y1 = max(s.y1 for s in spans)
            is_hdr = idx in header_line_indices
            cells = cls._assign_spans_to_columns(
                spans=spans,
                intervals=refined_intervals,
                anchors=anchors_abs,
                schema=updated_schema,
                page_width=eff_width,
                is_header=is_hdr,
            )
            is_col_idx = (not is_hdr) and idx <= data_start_idx + 1 and cls._is_column_index_row(cells)
            grid_rows.append(
                GridRow(
                    cells=cells,
                    y0=y0,
                    y1=y1,
                    is_header=is_hdr,
                    is_col_index_row=is_col_idx,
                    raw_spans=spans,
                )
            )

        return TableGridResult(
            rows=grid_rows,
            schema=updated_schema,
            is_reliable=True,
            warnings=refine_warnings,
        )

    @staticmethod
    def _cluster_tokens_into_lines(tokens: List[PositionedToken]) -> List[List[PositionedToken]]:
        """Gom các PositionedToken cùng dòng dựa trên độ chồng lấn dọc (>= 45%) theo đường cơ sở cục bộ.

        Ưu tiên so sánh tọa độ Y với token gần nhất theo trục X trên dòng ứng viên để hạn chế
        trượt dòng ở cột số tiền bên phải khi trang scan hơi nghiêng nhẹ.
        """
        valid = [t for t in tokens if t.text and t.text.strip()]
        if not valid:
            return []

        sorted_tokens = sorted(valid, key=lambda t: ((t.y0 + t.y1) / 2.0, t.x0))
        lines: List[List[PositionedToken]] = []

        for tok in sorted_tokens:
            y_center = (tok.y0 + tok.y1) / 2.0
            h = max(1.0, tok.y1 - tok.y0)

            best_idx = -1
            best_score = -1.0
            for l_idx, line in enumerate(lines):
                line_heights = [max(1.0, b.y1 - b.y0) for b in line]
                med_h = float(np.median(line_heights))
                if h > 2.4 * med_h or med_h > 2.4 * h:
                    continue

                # Chọn token gần nhất theo phương ngang làm đường cơ sở cục bộ (rolling baseline)
                ref_tok = min(line, key=lambda b: min(abs(tok.x0 - b.x1), abs(b.x0 - tok.x1), abs(((tok.x0 + tok.x1) - (b.x0 + b.x1)) / 2.0)))
                ref_h = max(1.0, ref_tok.y1 - ref_tok.y0)
                ref_yc = (ref_tok.y0 + ref_tok.y1) / 2.0

                v_ov_ref = max(0.0, min(tok.y1, ref_tok.y1) - max(tok.y0, ref_tok.y0))
                ov_ratio_ref = v_ov_ref / min(h, ref_h)

                min_l = min(b.y0 for b in line)
                max_l = max(b.y1 for b in line)
                line_yc = sum((b.y0 + b.y1) / 2.0 for b in line) / len(line)
                v_ov_line = max(0.0, min(tok.y1, max_l) - max(tok.y0, min_l))
                ov_ratio_line = v_ov_line / min(h, med_h)

                matches_local = ov_ratio_ref >= 0.45 and abs(y_center - ref_yc) <= min(h, ref_h) * 0.58
                matches_global = ov_ratio_line >= 0.45 and abs(y_center - line_yc) <= min(h, med_h) * 0.60

                if matches_local or matches_global:
                    # Ưu tiên dòng có chồng lấn cục bộ cao hơn và lệch tâm nhỏ hơn
                    eff_ov = ov_ratio_ref if matches_local else ov_ratio_line * 0.9
                    center_dist = abs(y_center - (ref_yc if matches_local else line_yc)) / max(1.0, min(h, med_h))
                    score = eff_ov - 0.25 * center_dist
                    if score > best_score:
                        best_score = score
                        best_idx = l_idx

            if best_idx >= 0:
                lines[best_idx].append(tok)
            else:
                lines.append([tok])

        lines.sort(key=lambda ln: float(np.mean([b.y0 for b in ln])))
        for ln in lines:
            ln.sort(key=lambda b: b.x0)
        return lines

    @staticmethod
    def _is_numeric_like_token(text: str) -> bool:
        t = text.strip()
        return bool(_NUM_OR_CODE_TOKEN_RE.match(t))

    @classmethod
    def _merge_line_into_spans(cls, line: List[PositionedToken]) -> List[CellSpan]:
        """Gộp các từ nằm liền kề trong cùng một ô thành CellSpan, tách tại khe cột."""
        if not line:
            return []

        heights = [max(1.0, t.y1 - t.y0) for t in line]
        med_h = float(np.median(heights)) if heights else 10.0
        word_gap = max(2.0, med_h * 0.72)

        spans: List[CellSpan] = []
        cur_tokens: List[PositionedToken] = [line[0]]

        for tok in line[1:]:
            prev = cur_tokens[-1]
            gap = tok.x0 - prev.x1
            prev_is_num = cls._is_numeric_like_token(prev.text)
            cur_is_num = cls._is_numeric_like_token(tok.text)

            should_split = False
            prev_u = AccountingNumberNormalizer.strip_accents(prev.text.strip()).lower()
            cur_u = AccountingNumberNormalizer.strip_accents(tok.text.strip()).lower()
            if prev_u == "ma" and (cur_u.startswith("thuy") or cur_u in ("tm", "t.m", "note", "notes")):
                should_split = True
            elif prev_is_num and cur_is_num and gap >= max(1.5, med_h * 0.25):
                # Hai số / mã số / thuyết minh đứng cạnh nhau có khe hở -> khác ô
                should_split = True
            elif (prev_is_num or cur_is_num) and gap >= max(3.0, med_h * 0.45):
                # Chuyển tiếp giữa chữ và số có khe cột rõ
                should_split = True
            elif gap >= word_gap:
                should_split = True

            if should_split:
                spans.append(cls._tokens_to_span(cur_tokens))
                cur_tokens = [tok]
            else:
                cur_tokens.append(tok)

        spans.append(cls._tokens_to_span(cur_tokens))
        return spans

    @staticmethod
    def _tokens_to_span(tokens: List[PositionedToken]) -> CellSpan:
        text = " ".join(t.text.strip() for t in tokens if t.text.strip())
        return CellSpan(
            text=text,
            x0=min(t.x0 for t in tokens),
            y0=min(t.y0 for t in tokens),
            x1=max(t.x1 for t in tokens),
            y1=max(t.y1 for t in tokens),
            confidence=round(float(np.mean([t.confidence for t in tokens])), 4),
        )

    @staticmethod
    def _has_formatted_amount(spans: List[CellSpan]) -> bool:
        return any(bool(_FORMATTED_AMOUNT_RE.search(s.text)) for s in spans)

    @staticmethod
    def _is_document_title_or_metadata_line(spans: List[CellSpan]) -> bool:
        """Nhận diện dòng tiêu đề văn bản / siêu dữ liệu hành chính (KHÔNG phải tiêu đề cột bảng)."""
        if not spans:
            return True
        joined = AccountingNumberNormalizer.strip_accents(
            VietnameseOCRDictionary.restore(" ".join(s.text for s in spans)).lower()
        )
        # Dòng hành chính / tiêu đề báo cáo / ngày lập / đơn vị tính
        doc_markers = (
            "bao cao ", "bang can doi", "mau so", "mau b", "ban hanh", "thong tu",
            "bo tai chinh", "cong ty", "don vi tinh", "cho nam tai chinh",
            "ket thuc ngay", "ket thuc vao ngay", "tai ngay",
        )
        if any(m in joined for m in doc_markers):
            # Ngoại lệ: dòng tiêu đề bảng thực sự chứa đồng thời cấu trúc cột (VD: 'Chỉ tiêu | Mã số | Tại ngày 31/12/2025')
            has_col_kw = any(k in joined for k in ("chi tieu", "ma so", "thuyet minh"))
            if not (has_col_kw and len(spans) >= 2):
                return True
        # Dòng dạng 'ngày DD tháng MM năm YYYY' nằm độc lập trên 1 span
        if len(spans) == 1 and re.search(r"ngay\s+\d{1,2}\s+thang\s+\d{1,2}\s+nam\s+\d{4}", joined):
            return True
        return False

    @staticmethod
    def _looks_like_header_candidate(spans: List[CellSpan]) -> bool:
        """Kiểm tra nhanh dòng có chứa tín hiệu tiêu đề cột bảng BCTC không."""
        if not spans or SpatialTableGridBuilder._has_formatted_amount(spans):
            return False
        if SpatialTableGridBuilder._is_document_title_or_metadata_line(spans):
            return False
        joined = AccountingNumberNormalizer.strip_accents(
            VietnameseOCRDictionary.restore(" ".join(s.text for s in spans)).lower()
        )
        # Dòng đề mục nhóm B01 độc lập trên 1 span (VD: 'Tài sản ngắn hạn', 'Tài sản dài hạn', 'TÀI SẢN', 'NGUỒN VỐN')
        # KHÔNG bao giờ là tầng con của header cột bảng!
        if len(spans) == 1 and any(
            k in joined for k in ("tai san ngan han", "tai san dai han", "no phai tra", "von chu so huu")
        ):
            return False
        header_signals = (
            "chi tieu", "ma so", "ma s", "ma thuy", "thuyet minh", "thuyt minh",
            "so cuoi", "so dau", "cuoi nam", "dau nam", "cuoi ky", "dau ky",
            "nam nay", "nam truoc", "ky nay", "ky truoc",
            "items", "code", "note", "closing", "opening", "ending", "beginning",
        )
        if any(k in joined for k in header_signals):
            return True
        if len(spans) >= 2 and ("tai san" in joined or "nguon von" in joined):
            return True
        if re.search(r"\b\d{1,2}[/.-]\d{1,2}[/.-](?:19|20)\d{2}\b", joined):
            return True
        if re.search(r"\b(?:quy|nam)\s+(?:\d{1,4}|[ivx]+)\b", joined):
            return True
        if len(re.findall(r"\b(?:19|20)\d{2}\b", joined)) >= 2:
            return True
        return False

    @classmethod
    def _detect_header_block(
        cls,
        span_lines: List[List[CellSpan]],
        context: str,
        page_width: float,
    ) -> Optional[Tuple[TableColumnSchema, set[int], List[Tuple[float, float]]]]:
        """Nhận diện tiêu đề bảng 1–3 tầng và trả về (schema, tập chỉ số dòng header, tọa độ X từng cột)."""
        best_result: Optional[Tuple[TableColumnSchema, set[int], List[Tuple[float, float]]]] = None

        for i, line_spans in enumerate(span_lines):
            if len(line_spans) < 2 or not cls._looks_like_header_candidate(line_spans):
                continue

            # Gom tối đa 2 dòng kề ngay bên dưới nếu thuộc cùng khối header đa tầng / song ngữ
            block_indices = [i]
            block_lines = [line_spans]
            med_h = float(np.median([s.height for s in line_spans])) if line_spans else 10.0

            for offset in (1, 2):
                j = i + offset
                if j >= len(span_lines):
                    break
                next_spans = span_lines[j]
                if cls._has_formatted_amount(next_spans) or cls._is_document_title_or_metadata_line(next_spans):
                    break
                prev_y1 = max(s.y1 for s in block_lines[-1])
                next_y0 = min(s.y0 for s in next_spans)
                if next_y0 - prev_y1 > max(20.0, med_h * 3.0):
                    break
                # Nếu dòng kế tiếp là dòng đánh số cột (1) (2) (3)... thì dừng khối header ở đây
                if all(_COL_INDEX_CELL_RE.fullmatch(s.text.strip()) for s in next_spans):
                    break
                # Dòng tiếp theo là tầng con của header nếu có tín hiệu tiêu đề hoặc ngắn/song ngữ
                if cls._looks_like_header_candidate(next_spans) or cls._is_bilingual_or_sub_header(next_spans):
                    block_indices.append(j)
                    block_lines.append(next_spans)
                else:
                    break

            # Hợp nhất các dòng trong khối header thành các cột lá (leaf columns) theo trục X
            merged_cols = cls._merge_multirow_header_spans(block_lines)
            if len(merged_cols) < 2:
                continue

            col_texts = [text for text, _, _ in merged_cols]
            schema = StatementMetadataExtractor.detect_column_schema(col_texts, context)

            # Nếu gộp 3 dòng bị nhiễu, thử thu gọn về 2 dòng hoặc 1 dòng
            if (schema is None or not schema.has_period_columns()) and len(block_lines) > 1:
                for trim in range(len(block_lines) - 1, 0, -1):
                    sub_cols = cls._merge_multirow_header_spans(block_lines[:trim])
                    sub_schema = StatementMetadataExtractor.detect_column_schema(
                        [t for t, _, _ in sub_cols], context
                    )
                    if sub_schema is not None and (
                        sub_schema.has_period_columns()
                        or (schema is None and sub_schema.label_col is not None)
                    ):
                        merged_cols = sub_cols
                        schema = sub_schema
                        block_indices = block_indices[:trim]
                        break

            if schema is None:
                continue

            bounds_abs = [(x0, x1) for _, x0, x1 in merged_cols]
            if schema.has_period_columns():
                # BCTC thực tế (VD mẫu KPMG/PwC) thường bỏ trống tiêu đề cột 0 ('Chỉ tiêu'),
                # chỉ in 'Mã số | Thuyết minh | 31/12/2025 | 1/1/2025' bắt đầu từ giữa trang (~40% width).
                # Tự động bổ sung cột nhãn ẩn bên trái (label_col=0) để lưới tọa độ X bảo toàn ô trống!
                if schema.label_col is None and bounds_abs and bounds_abs[0][0] >= page_width * 0.22:
                    implicit_label_right = max(1.0, bounds_abs[0][0] - 8.0)
                    bounds_abs = [(0.0, implicit_label_right)] + bounds_abs
                    schema = TableColumnSchema(
                        label_col=0,
                        code_col=schema.code_col + 1 if schema.code_col is not None else None,
                        note_col=schema.note_col + 1 if schema.note_col is not None else None,
                        stt_col=schema.stt_col + 1 if schema.stt_col is not None else None,
                        current_col=schema.current_col + 1 if schema.current_col is not None else None,
                        previous_col=schema.previous_col + 1 if schema.previous_col is not None else None,
                        ignored_numeric_cols=tuple(c + 1 for c in schema.ignored_numeric_cols),
                        current_num_pos=schema.current_num_pos,
                        previous_num_pos=schema.previous_num_pos,
                        total_numeric_cols=schema.total_numeric_cols,
                        current_header=schema.current_header,
                        previous_header=schema.previous_header,
                        num_cols=schema.num_cols + 1,
                    )
                # Tìm thấy header đầy đủ có cột kỳ -> chọn ngay (ưu tiên khối header đầu bảng)
                return schema, set(block_indices), bounds_abs

            # Lưu dự phòng header chỉ có cột cấu trúc (Chỉ tiêu | Mã số | Thuyết minh)
            if best_result is None and schema.label_col is not None:
                best_result = (schema, set(block_indices), bounds_abs)

        return best_result

    @staticmethod
    def _is_bilingual_or_sub_header(spans: List[CellSpan]) -> bool:
        """Kiểm tra dòng ngắn có phải phụ đề song ngữ (VD: 'VND', 'As at', '31/12/2025') hoặc nửa từ xuống dòng."""
        if not spans or SpatialTableGridBuilder._has_formatted_amount(spans):
            return False
        joined = AccountingNumberNormalizer.strip_accents(
            VietnameseOCRDictionary.restore(" ".join(s.text for s in spans)).lower()
        )
        sub_keywords = (
            "vnd", "usd", "dong", "trieu", "ty", "nghin",
            "as at", "ending", "opening", "closing", "beginning",
            "current", "previous", "prior", "note", "code", "items",
            "minh", "so", "tieu", "nam", "ky", "quy", "ngay", "luy ke",
            "tai ngay", "so du", "balance", "year", "period",
        )
        return any(k in joined for k in sub_keywords) and len(joined) <= 120

    @staticmethod
    def _merge_multirow_header_spans(
        block_lines: List[List[CellSpan]],
    ) -> List[Tuple[str, float, float]]:
        """Hợp nhất 1–3 dòng tiêu đề thành các cột lá (text, x0, x1) sắp xếp từ trái sang phải.

        Xử lý chuẩn trường hợp header cha vắt ngang nhiều cột con (VD: 'Tại ngày' phủ lên
        '31/12/2025' và '01/01/2025'): giữ các cột con làm cột lá và nối chữ cha vào từng con.
        """
        if len(block_lines) == 1:
            return [(s.text, s.x0, s.x1) for s in sorted(block_lines[0], key=lambda s: s.x0)]

        # Xác định các span cha vắt ngang >= 2 span con ở bất kỳ dòng nào bên dưới
        all_spans_by_row = [sorted(row, key=lambda s: s.x0) for row in block_lines]
        parent_spans: List[Tuple[int, CellSpan, List[CellSpan]]] = []
        parent_ids: set[int] = set()

        for r_idx, row in enumerate(all_spans_by_row):
            for s in row:
                children: List[CellSpan] = []
                for sub_r in range(r_idx + 1, len(all_spans_by_row)):
                    row_children = [
                        cs
                        for cs in all_spans_by_row[sub_r]
                        if (min(s.x1, cs.x1) - max(s.x0, cs.x0)) >= min(cs.width, s.width) * 0.30
                        or (s.x0 - 4.0 <= cs.x_center <= s.x1 + 4.0)
                    ]
                    if len(row_children) >= 2:
                        children = row_children
                        break
                if len(children) >= 2:
                    parent_spans.append((r_idx, s, children))
                    parent_ids.add(id(s))

        # Gom tất cả các span KHÔNG phải group-header cha vào các cột theo giao cắt X
        leaf_spans: List[Tuple[int, CellSpan]] = [
            (r_idx, s)
            for r_idx, row in enumerate(all_spans_by_row)
            for s in row
            if id(s) not in parent_ids
        ]

        # Gom cụm các leaf_spans chồng lấn theo X thành từng cột
        # Sắp theo x_center để gom ổn định
        leaf_spans.sort(key=lambda pair: (pair[1].x0, pair[0]))
        col_clusters: List[List[Tuple[int, CellSpan]]] = []

        for r_idx, s in leaf_spans:
            placed = False
            best_c = -1
            best_ov = 0.0
            for c_idx, cluster in enumerate(col_clusters):
                cx0 = min(item[1].x0 for item in cluster)
                cx1 = max(item[1].x1 for item in cluster)
                # Không gộp 2 span nằm trên CÙNG một hàng vào 1 cột lá!
                if any(item[0] == r_idx for item in cluster):
                    continue
                ov = min(cx1, s.x1) - max(cx0, s.x0)
                min_w = max(1.0, min(cx1 - cx0, s.width))
                center_in = (cx0 - 3.0 <= s.x_center <= cx1 + 3.0) or (s.x0 - 3.0 <= (cx0 + cx1) / 2.0 <= s.x1 + 3.0)
                if (ov > 0 and ov / min_w >= 0.20) or center_in:
                    score = ov if ov > 0 else 1.0
                    if score > best_ov:
                        best_ov = score
                        best_c = c_idx
            if best_c >= 0:
                col_clusters[best_c].append((r_idx, s))
                placed = True
            if not placed:
                col_clusters.append([(r_idx, s)])

        # Sắp xếp các cột từ trái sang phải theo x0
        col_clusters.sort(key=lambda cl: min(item[1].x0 for item in cl))

        # Gắn thêm chữ từ parent group-header nếu cột nằm trong phạm vi X của parent
        merged: List[Tuple[str, float, float]] = []
        for cluster in col_clusters:
            cluster.sort(key=lambda item: (item[0], item[1].x0))
            cx0 = min(item[1].x0 for item in cluster)
            cx1 = max(item[1].x1 for item in cluster)
            c_mid = (cx0 + cx1) / 2.0

            parts: List[str] = []
            for _, ps, children in parent_spans:
                if ps.x0 - 4.0 <= c_mid <= ps.x1 + 4.0:
                    ps_txt = ps.text.strip()
                    ps_u = AccountingNumberNormalizer.strip_accents(ps_txt).lower()
                    # Nếu hộp OCR cha bị gộp 2 tiêu đề riêng biệt 'Mã Thuyết' phủ lên 2 cột con ('số', 'minh')
                    # thì tách riêng 'Mã' cho con trái và 'Thuyết' cho con phải
                    if re.fullmatch(r"ma\s+thuy[a-z]*", ps_u) and len(children) == 2:
                        sorted_ch = sorted(children, key=lambda c: c.x_center)
                        ps_words = ps_txt.split()
                        if len(ps_words) == 2:
                            if abs(c_mid - sorted_ch[0].x_center) <= abs(c_mid - sorted_ch[1].x_center):
                                parts.append(ps_words[0])
                            else:
                                parts.append(ps_words[1])
                            continue
                    parts.append(ps_txt)
            for _, s in cluster:
                if s.text.strip():
                    parts.append(s.text.strip())

            merged.append((" ".join(parts).strip(), cx0, cx1))

        return merged

    @classmethod
    def _refine_column_intervals(
        cls,
        header_bounds_abs: List[Tuple[float, float]],
        data_lines: List[List[CellSpan]],
        schema: TableColumnSchema,
        page_width: float,
    ) -> Tuple[List[Tuple[float, float]], List[float], bool, List[str]]:
        """Hiệu chỉnh ranh giới cắt cột X bằng chiếu khe trắng 1D kết hợp điểm neo căn lề."""
        num_cols = len(header_bounds_abs)
        warnings: List[str] = []

        # Xác định điểm neo ban đầu từ header theo vai trò cột
        anchors: List[float] = []
        for k, (hx0, hx1) in enumerate(header_bounds_abs):
            role = schema.role_of_col(k)
            if role == "label":
                anchors.append(hx0)
            elif role in ("current", "previous", "ignored"):
                anchors.append(hx1)
            else:
                anchors.append((hx0 + hx1) / 2.0)

        # Kiểm tra thứ tự tâm header phải tăng dần hợp lệ
        centers = [(x0 + x1) / 2.0 for x0, x1 in header_bounds_abs]
        for k in range(num_cols - 1):
            if centers[k] >= centers[k + 1]:
                return [], [], False, ["Thứ tự tọa độ X của tiêu đề cột không tăng dần hợp lệ."]

        # Ranh giới cắt ban đầu là trung điểm giữa các cột header
        init_cuts: List[float] = [
            (header_bounds_abs[k][1] + header_bounds_abs[k + 1][0]) / 2.0
            for k in range(num_cols - 1)
        ]

        # Nếu có đủ dòng dữ liệu, dùng 1D Gap Projection để dịch ranh giới vào khe trắng dọc thật
        if len(data_lines) >= 2:
            num_bins = cls.NUM_PROJECTION_BINS
            occupancy = np.zeros(num_bins, dtype=np.int32)
            # Lưu phân bố x1/x_center các span dữ liệu rơi gần từng cột để hiệu chỉnh neo
            col_right_samples: List[List[float]] = [[] for _ in range(num_cols)]
            col_formatted_right_samples: List[List[float]] = [[] for _ in range(num_cols)]
            col_center_samples: List[List[float]] = [[] for _ in range(num_cols)]
            col_left_samples: List[List[float]] = [[] for _ in range(num_cols)]

            for line in data_lines:
                # Bỏ qua dòng chỉ có 1 span trải rộng > 65% chiều rộng trang (tiêu đề phần / ghi chú chân trang)
                if len(line) == 1 and line[0].width > page_width * 0.65:
                    continue
                for s in line:
                    # Bỏ qua span nghi bị dính ngang qua quá nửa chiều rộng trang (trừ cột nhãn)
                    if s.width > page_width * 0.70:
                        continue
                    b0 = max(0, min(num_bins - 1, int(s.x0 / page_width * num_bins)))
                    b1 = max(0, min(num_bins - 1, int(s.x1 / page_width * num_bins)))
                    occupancy[b0 : b1 + 1] += 1

                    # Xác định cột gần nhất theo trung điểm ban đầu để thu mẫu neo
                    best_k = 0
                    for k, cut in enumerate(init_cuts):
                        if s.x_center >= cut:
                            best_k = k + 1
                    # Không cho nhiễu lề phải (dấu giáp lai nằm xa mép phải header cột cuối) làm lệch tâm/neo cột cuối
                    if (
                        best_k == num_cols - 1
                        and schema.role_of_col(best_k) in ("current", "previous", "ignored")
                        and s.x0 > header_bounds_abs[-1][1] + max(10.0, page_width * 0.03)
                        and not _FORMATTED_AMOUNT_RE.search(s.text)
                    ):
                        continue
                    col_left_samples[best_k].append(s.x0)
                    col_center_samples[best_k].append(s.x_center)
                    col_right_samples[best_k].append(s.x1)
                    if _FORMATTED_AMOUNT_RE.search(s.text):
                        col_formatted_right_samples[best_k].append(s.x1)

            # Cập nhật điểm neo theo trung vị dữ liệu thực tế
            for k in range(num_cols):
                role = schema.role_of_col(k)
                if role == "label" and col_left_samples[k]:
                    anchors[k] = float(np.median(col_left_samples[k]))
                elif role in ("current", "previous", "ignored") and col_right_samples[k]:
                    if len(col_formatted_right_samples[k]) >= 2:
                        anchors[k] = float(np.median(col_formatted_right_samples[k]))
                    else:
                        anchors[k] = float(np.median(col_right_samples[k]))
                elif col_center_samples[k]:
                    anchors[k] = float(np.median(col_center_samples[k]))

            # Tìm khe trắng sâu nhất (valley) cho từng ranh giới cắt giữa cột k và k+1
            refined_cuts: List[float] = []
            for k in range(num_cols - 1):
                left_role = schema.role_of_col(k)
                # Vùng tìm kiếm an toàn giữa cột k và cột k+1
                search_left = header_bounds_abs[k][0] + (header_bounds_abs[k][1] - header_bounds_abs[k][0]) * 0.5
                if left_role == "label" and col_left_samples[k + 1]:
                    # Với cột nhãn ở bên trái, nhãn có thể dài vượt chữ "Chỉ tiêu", nên kéo vùng tìm tới gần mép trái cột k+1
                    next_left = float(np.percentile(col_left_samples[k + 1], 10))
                    search_left = max(search_left, next_left - page_width * 0.08)
                elif col_center_samples[k]:
                    search_left = max(search_left, float(np.median(col_center_samples[k])))

                search_right = centers[k + 1]
                if col_center_samples[k + 1]:
                    search_right = min(
                        max(search_right, float(np.median(col_center_samples[k + 1]))),
                        float(np.median(col_center_samples[k + 1])),
                    )
                if search_right <= search_left + 1.0:
                    refined_cuts.append(init_cuts[k])
                    continue

                b_start = max(0, min(num_bins - 1, int(search_left / page_width * num_bins)))
                b_end = max(b_start, min(num_bins - 1, int(search_right / page_width * num_bins)))
                window = occupancy[b_start : b_end + 1]
                if len(window) == 0:
                    refined_cuts.append(init_cuts[k])
                    continue

                min_occ = int(np.min(window))
                # Chọn tâm của dải khe trắng rộng nhất đạt min_occ
                min_indices = np.where(window == min_occ)[0]
                # Tách thành các đoạn liên tiếp, lấy đoạn dài nhất (gần init_cuts[k] nếu hòa)
                best_seg = cls._pick_widest_valley(min_indices, b_start, init_cuts[k], page_width, num_bins)
                cut_x = ((b_start + best_seg) + 0.5) / num_bins * page_width
                refined_cuts.append(cut_x)
        else:
            refined_cuts = list(init_cuts)

        # Kiểm tra ranh giới cắt tăng nghiêm ngặt
        for k in range(len(refined_cuts) - 1):
            if refined_cuts[k] >= refined_cuts[k + 1] - 1.0:
                warnings.append("Ranh giới cột X sau hiệu chỉnh bị chồng lấn; hạ cấp về chế độ token.")
                return [], [], False, warnings

        # Chuyển cuts thành danh sách khoảng [left_k, right_k] phủ trọn [0, page_width]
        intervals: List[Tuple[float, float]] = []
        prev_cut = 0.0
        for cut in refined_cuts:
            intervals.append((prev_cut, cut))
            prev_cut = cut
        intervals.append((prev_cut, page_width))

        return intervals, anchors, True, warnings

    @staticmethod
    def _pick_widest_valley(
        min_indices: np.ndarray,
        b_start: int,
        init_cut: float,
        page_width: float,
        num_bins: int,
    ) -> float:
        """Chọn tâm của đoạn khe trắng liên tiếp rộng nhất."""
        if len(min_indices) == 0:
            return 0.0
        segments: List[Tuple[int, int]] = []
        seg_start = int(min_indices[0])
        seg_prev = seg_start
        for idx in min_indices[1:]:
            iv = int(idx)
            if iv == seg_prev + 1:
                seg_prev = iv
            else:
                segments.append((seg_start, seg_prev))
                seg_start = iv
                seg_prev = iv
        segments.append((seg_start, seg_prev))

        init_bin = init_cut / page_width * num_bins - b_start
        # Ưu tiên đoạn rộng nhất; nếu bằng nhau chọn đoạn gần init_cut nhất
        segments.sort(
            key=lambda seg: (-(seg[1] - seg[0] + 1), abs((seg[0] + seg[1]) / 2.0 - init_bin))
        )
        best_s, best_e = segments[0]
        return (best_s + best_e) / 2.0

    @classmethod
    def _assign_spans_to_columns(
        cls,
        spans: List[CellSpan],
        intervals: List[Tuple[float, float]],
        anchors: List[float],
        schema: TableColumnSchema,
        page_width: float = 0.0,
        is_header: bool = False,
    ) -> List[GridCell]:
        """Gán từng CellSpan vào cột X tối ưu, bảo toàn ô trống và gắn cờ ô dính cột."""
        num_cols = len(intervals)
        buckets: List[List[CellSpan]] = [[] for _ in range(num_cols)]
        spanning_flags: List[Tuple[int, ...]] = [() for _ in range(num_cols)]

        # Ngưỡng lọc nhiễu lề phải (tỷ lệ theo eff_w để bất biến giữa tọa độ pt và px)
        right_margin_cutoff: Optional[float] = None
        if not is_header and num_cols >= 2 and anchors:
            last_role = schema.role_of_col(num_cols - 1)
            if last_role in ("current", "previous", "ignored"):
                eff_w = page_width if page_width > 0 else intervals[-1][1]
                right_margin_cutoff = anchors[-1] + max(10.0, eff_w * 0.03)

        for span in spans:
            if (
                right_margin_cutoff is not None
                and span.x0 > right_margin_cutoff
                and not _FORMATTED_AMOUNT_RE.search(span.text)
            ):
                continue

            overlaps: List[Tuple[int, float]] = []
            for k, (left, right) in enumerate(intervals):
                ov = max(0.0, min(span.x1, right) - max(span.x0, left))
                if ov > 0:
                    overlaps.append((k, ov))

            if not overlaps:
                # Nếu span nằm ngoài biên [0, page_width], gán vào cột có tâm gần nhất
                best_k = min(
                    range(num_cols),
                    key=lambda k: abs(span.x_center - (intervals[k][0] + intervals[k][1]) / 2.0),
                )
                buckets[best_k].append(span)
                continue

            # Kiểm tra ô bị OCR gộp dính vắt ngang >= 2 cột (có khoảng trắng hoặc 2 số hàng nghìn dính liền)
            multi_cols: List[int] = []
            can_split_span = (
                " " in span.text.strip()
                or len(AccountingNumberNormalizer.split_glued_amounts(span.text.strip())) >= 2
            )
            if can_split_span:
                span_w = max(1.0, span.width)
                for k, ov in overlaps:
                    col_w = max(1.0, intervals[k][1] - intervals[k][0])
                    if ov >= 3.0 and (ov / span_w >= 0.18 or ov / col_w >= 0.25):
                        multi_cols.append(k)

            # Không gắn cờ dính cột nếu toàn bộ chỉ là tên chỉ tiêu dài hơi lấn nhẹ sang cột kế tiếp
            has_non_label_multi = len(multi_cols) >= 2 and any(
                schema.role_of_col(k) != "label" for k in multi_cols
            )
            # Nếu cột nhãn lấn sang cột kế tiếp nhưng phần văn bản thuần chữ không có số/mã/thuyết minh ở cuối -> giữ ở cột nhãn
            if has_non_label_multi and schema.label_col in multi_cols and len(multi_cols) == 2:
                if not re.search(r"(?:\d|[IVXLCDM]+\.\d)", span.text):
                    has_non_label_multi = False

            if has_non_label_multi:
                # Đặt span vào cột có độ phủ lớn nhất (hoặc cột đầu tiên trong multi_cols) và gắn cờ spans_cols
                primary_k = max(overlaps, key=lambda pair: pair[1])[0]
                buckets[primary_k].append(span)
                spanning_flags[primary_k] = tuple(sorted(multi_cols))
            else:
                # Gán vào cột có độ phủ lớn nhất; nếu xấp xỉ nhau thì dùng điểm neo căn lề
                overlaps.sort(key=lambda pair: pair[1], reverse=True)
                best_k = overlaps[0][0]
                if len(overlaps) >= 2 and overlaps[1][1] >= overlaps[0][1] * 0.85:
                    cand_a, cand_b = overlaps[0][0], overlaps[1][0]
                    best_k = min(
                        (cand_a, cand_b),
                        key=lambda k: cls._anchor_distance(span, anchors[k], schema.role_of_col(k)),
                    )
                buckets[best_k].append(span)

        cells: List[GridCell] = []
        for k in range(num_cols):
            col_spans = buckets[k]
            if not col_spans:
                cells.append(GridCell(text="", col_idx=k, confidence=1.0))
            else:
                col_spans.sort(key=lambda s: s.x0)
                joined = " ".join(s.text.strip() for s in col_spans if s.text.strip()).strip()
                avg_conf = round(float(np.mean([s.confidence for s in col_spans])), 4)
                cells.append(
                    GridCell(
                        text=joined,
                        col_idx=k,
                        x0=min(s.x0 for s in col_spans),
                        x1=max(s.x1 for s in col_spans),
                        confidence=avg_conf,
                        spans_cols=spanning_flags[k],
                    )
                )
        return cells

    @staticmethod
    def _anchor_distance(span: CellSpan, anchor: float, role: str) -> float:
        if role == "label":
            return abs(span.x0 - anchor)
        if role in ("current", "previous", "ignored"):
            return abs(span.x1 - anchor)
        return abs(span.x_center - anchor)

    @staticmethod
    def _is_column_index_row(cells: List[GridCell]) -> bool:
        """Nhận diện dòng đánh số thứ tự cột ngay dưới header (VD: '(1) (2) (3) (4) (5)' hoặc 'A B C 1 2')."""
        non_empty = [c.text.strip() for c in cells if c.text.strip()]
        if len(non_empty) < 2:
            return False
        return all(bool(_COL_INDEX_CELL_RE.fullmatch(t)) for t in non_empty)
