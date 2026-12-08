"""Đọc bản vẽ PDF bằng pypdfium2: số trang, khổ giấy, chữ theo trang, xuất ảnh PNG trang.

Tọa độ trả về theo pixel của ảnh trang ở DPI cho trước (gốc góc trên trái, y hướng xuống),
cùng hệ với tọa độ phép đo trong du-an.json.
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium

from .do_luong import tim_ty_le_trong_chu

PT_MM = 25.4 / 72
KHO_GIAY = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297)}
GIOI_HAN_PIXEL = 12000 * 12000
_khoa = threading.Lock()  # pdfium không an toàn khi gọi song song nhiều luồng


def kho_giay(rong_pt: float, cao_pt: float) -> str:
    """Tên khổ giấy gần đúng (sai lệch tối đa 3 mm), kèm hướng ngang/dọc."""
    w, h = rong_pt * PT_MM, cao_pt * PT_MM
    ngan, dai = sorted((w, h))
    huong = "ngang" if w > h else "dọc"
    for ten, (a, b) in KHO_GIAY.items():
        if abs(ngan - a) <= 3 and abs(dai - b) <= 3:
            return f"{ten} {huong}"
    return f"khổ riêng {w:.0f}x{h:.0f} mm"


def _mo(path: str | os.PathLike) -> pdfium.PdfDocument:
    try:
        return pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError as exc:
        raise ValueError(f"Không mở được PDF (hỏng hoặc có mật khẩu): {Path(path).name}") from exc


def thong_tin(path: str | os.PathLike) -> dict[str, Any]:
    with _khoa:
        doc = _mo(path)
        try:
            trang = []
            for i in range(len(doc)):
                page = doc[i]
                w, h = page.get_size()
                trang.append({"trang": i + 1, "rong_pt": round(w, 3), "cao_pt": round(h, 3),
                              "rong_mm": round(w * PT_MM, 1), "cao_mm": round(h * PT_MM, 1),
                              "kho_giay": kho_giay(w, h), "xoay": page.get_rotation()})
                page.close()
            return {"so_trang": len(doc), "trang": trang}
        finally:
            doc.close()


def doc_chu(path: str | os.PathLike, trang: int, dpi: int = 150, tu_khoa: str | None = None,
            toi_da_ky_tu: int = 20000) -> dict[str, Any]:
    """Chữ của một trang (trang đầu là 1). Có tu_khoa thì trả vị trí từng lần xuất hiện (pixel)."""
    with _khoa:
        doc = _mo(path)
        try:
            if not (1 <= trang <= len(doc)):
                raise ValueError(f"PDF có {len(doc)} trang; trang {trang} không có.")
            page = doc[trang - 1]
            _, h = page.get_size()
            tp = page.get_textpage()
            text = tp.get_text_range()
            ket_qua: dict[str, Any] = {
                "trang": trang,
                "so_ky_tu": len(text),
                "chu": text[:toi_da_ky_tu],
                "bi_cat_bot": len(text) > toi_da_ky_tu,
                "goi_y_ty_le": [f"1:{n}" for n in tim_ty_le_trong_chu(text)],
            }
            if not text.strip():
                ket_qua["ghi_chu"] = "Trang không có lớp chữ (có thể là bản scan). Đọc bằng ảnh trang."
            if tu_khoa:
                k = dpi / 72
                vi_tri = []
                searcher = tp.search(tu_khoa, match_case=False)
                while len(vi_tri) < 200:
                    found = searcher.get_next()
                    if not found:
                        break
                    index, count = found
                    xs, ys = [], []
                    for c in range(index, index + count):
                        left, bottom, right, top = tp.get_charbox(c)
                        xs += [left, right]
                        ys += [bottom, top]
                    vi_tri.append({"x": round(min(xs) * k, 1), "y": round((h - max(ys)) * k, 1),
                                   "rong": round((max(xs) - min(xs)) * k, 1), "cao": round((max(ys) - min(ys)) * k, 1),
                                   "chu": tp.get_text_range(index, count)})
                searcher.close()
                ket_qua["tu_khoa"] = tu_khoa
                ket_qua["vi_tri"] = vi_tri
                ket_qua["dpi_toa_do"] = dpi
            tp.close()
            page.close()
            return ket_qua
        finally:
            doc.close()


def xuat_anh(path: str | os.PathLike, trang: int, dpi: int, dest: str | os.PathLike) -> Path:
    """Xuất trang ra PNG ở DPI cho trước. Ghi tệp tạm rồi đổi tên."""
    dest = Path(dest)
    with _khoa:
        doc = _mo(path)
        try:
            if not (1 <= trang <= len(doc)):
                raise ValueError(f"PDF có {len(doc)} trang; trang {trang} không có.")
            page = doc[trang - 1]
            w, h = page.get_size()
            if (w * dpi / 72) * (h * dpi / 72) > GIOI_HAN_PIXEL:
                raise ValueError("Ảnh trang quá lớn ở DPI này. Giảm DPI khi thêm bản vẽ (ví dụ 100).")
            bitmap = page.render(scale=dpi / 72, may_draw_forms=True)
            image = bitmap.to_pil()
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(f".{os.getpid()}.tmp")
            image.save(tmp, format="PNG", optimize=False)
            os.replace(tmp, dest)
            bitmap.close()
            page.close()
            return dest
        finally:
            doc.close()


def anh_trang(thu_muc: Path, bv: dict[str, Any], trang: int, tep_pdf: Path) -> Path:
    """Ảnh PNG của trang trong thư mục .anh-trang của dự án (tạo khi chưa có)."""
    dest = thu_muc / ".anh-trang" / f"{bv['id']}-{bv['bam_sha256'][:10]}-t{trang}-{bv['dpi']}dpi.png"
    if not dest.exists():
        xuat_anh(tep_pdf, trang, bv["dpi"], dest)
    return dest
