"""Công cụ tiện ích cắt trang PDF phục vụ trích xuất BCTC nhanh chóng.

Cách dùng:
    python scripts/slice_pdf.py <duong_dan_file_pdf> <cac_trang> [file_dau_ra]

Ví dụ:
    python scripts/slice_pdf.py C:/Users/admin/Desktop/Test2.pdf 3-6
    python scripts/slice_pdf.py C:/Users/admin/Desktop/Test2.pdf 3,4,5,6 C:/Users/admin/Desktop/Test2_BCTC.pdf
"""
import sys
from pathlib import Path
import pymupdf


def parse_page_spec(spec: str, max_pages: int) -> list[int]:
    """Phân tích chuỗi đặc tả trang (ví dụ: '3-6', '3,4,5', '1,3-5') thành danh sách 0-indexed."""
    pages = set()
    parts = spec.replace(" ", "").split(",")
    for part in parts:
        if "-" in part:
            start_str, end_str = part.split("-", 1)
            start = int(start_str)
            end = int(end_str)
            for p in range(start, end + 1):
                if 1 <= p <= max_pages:
                    pages.add(p - 1)
        else:
            p = int(part)
            if 1 <= p <= max_pages:
                pages.add(p - 1)
    return sorted(list(pages))


def slice_pdf(input_path: str, page_spec: str, output_path: str | None = None) -> str:
    inp = Path(input_path)
    if not inp.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp: {input_path}")

    doc = pymupdf.open(str(inp))
    total = len(doc)
    selected_indices = parse_page_spec(page_spec, total)

    if not selected_indices:
        raise ValueError(f"Không có trang hợp lệ nào được chọn từ chuỗi '{page_spec}' (Tổng số trang: {total})")

    doc.select(selected_indices)

    if not output_path:
        out_name = f"{inp.stem}_p{page_spec.replace(',', '_')}{inp.suffix}"
        out_file = inp.parent / out_name
    else:
        out_file = Path(output_path)

    doc.save(str(out_file))
    doc.close()
    return str(out_file)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Cách dùng: python scripts/slice_pdf.py <file_pdf> <trang: vd 3-6> [file_dau_ra]")
        sys.exit(1)

    in_file = sys.argv[1]
    spec = sys.argv[2]
    out_file = sys.argv[3] if len(sys.argv) > 3 else None

    result = slice_pdf(in_file, spec, out_file)
    print(f"Đã cắt thành công {spec} -> {result}")

