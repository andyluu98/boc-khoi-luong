"""Đọc khung tên và tìm chữ trên bản vẽ PDF (xuất từ CAD), không cần AI.

- `doc_khung_ten(tnv)`: ký hiệu, tên bản vẽ, tỷ lệ ghi, công trình từ các nhãn trong khung tên
  ("KÝ HIỆU BẢN VẼ", "TÊN BẢN VẼ", "TỶ LỆ", "CÔNG TRÌNH"). Có nhiều chỗ ghi thì ưu tiên góc dưới phải trang.
- `muc_luc_pdf(tep_pdf, dpi)`: khung tên của mọi trang (danh mục bản vẽ).
- `tim_chu_tren_ban_ve(tep_pdf, tu_khoa, dpi, trang)`: vị trí một cụm chữ trên từng trang
  (so không dấu, không phân biệt hoa thường).
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Iterable

from .net_ve import LoiNetVe, TrangNetVe, doc_trang, khong_dau

# nhãn từng trường (viết không dấu, chữ thường); nhãn đầu danh sách chắc chắn hơn
NHAN = {
    "ky_hieu": [r"(?:ky|so)\s*hieu\s*ban\s*ve", r"(?:ma|so)\s*ban\s*ve", r"ban\s*ve\s*so",
                r"drawing\s*(?:no|number)\b\.?", r"dwg\.?\s*no\b\.?", r"sheet\s*no\b\.?"],
    "ten": [r"ten\s*ban\s*ve", r"drawing\s*title", r"sheet\s*title"],
    "ty_le_ghi": [r"ty\s*le", r"\bscale\b"],
    "cong_trinh": [r"(?<!hang muc )cong\s*trinh", r"\bdu\s*an\b", r"\bproject\b"],
}
# "KÝ HIỆU" trơn hay gặp ở bảng thống kê, chú thích: chỉ nhận khi nằm ở góc dưới phải trang
NHAN_YEU = {"ky_hieu": r"\bky\s*hieu\b"}


def _khong_dau_kem_vi_tri(text: str) -> tuple[str, list[int]]:
    """Chữ không dấu và chỉ số ký tự gốc ứng với từng ký tự không dấu (để cắt lại chữ gốc có dấu)."""
    kd, vi_tri = [], []
    for i, ch in enumerate(text):
        for c in khong_dau(ch):
            kd.append(c)
            vi_tri.append(i)
    return "".join(kd), vi_tri


def _sau_nhan(text: str, m: re.Match[str], vi_tri: list[int]) -> str:
    """Phần chữ gốc sau nhãn, bỏ dấu hai chấm, gạch nối ở đầu."""
    goc = vi_tri[m.end() - 1] + 1 if m.end() > 0 else 0
    return re.sub(r"^[\s:.\-=]+", "", text[goc:]).strip()


def _o_ben_canh(dong: list[dict[str, Any]], i: int) -> dict[str, Any] | None:
    """Dòng chữ ở ô bên phải (cùng hàng) hoặc ngay dưới nhãn i, gần nhất."""
    nhan = dong[i]
    h = max(nhan["y1"] - nhan["y0"], 1.0)
    ung = []
    for j, o in enumerate(dong):
        if j == i:
            continue
        chong_doc = min(o["y1"], nhan["y1"]) - max(o["y0"], nhan["y0"])
        chong_ngang = min(o["x1"], nhan["x1"]) - max(o["x0"], nhan["x0"])
        if chong_doc > 0.5 * h and 0 <= o["x0"] - nhan["x1"] <= 20 * h:
            ung.append((o["x0"] - nhan["x1"], j))
        elif chong_ngang > 0 and 0 <= o["y0"] - nhan["y1"] <= 3 * h:
            ung.append((o["y0"] - nhan["y1"], j))
    return dong[min(ung)[1]] if ung else None


def _la_nhan(text: str) -> bool:
    kd = khong_dau(text)
    return any(re.search(p, kd) for ds in NHAN.values() for p in ds)


def doc_khung_ten(tnv: TrangNetVe) -> dict[str, Any]:
    """Đọc khung tên của trang.

    Trả {"ky_hieu", "ten", "ty_le_ghi", "cong_trinh"} (chữ gốc có dấu, thiếu thì None),
    "vi_tri": khung bao các ô đọc được [x0, y0, x1, y1] (px) hoặc None, "chi_tiet": vị trí từng trường.
    Nhãn và giá trị có thể cùng dòng ("TỶ LỆ: 1:100") hoặc ở ô bên phải, ô ngay dưới.
    """
    dong = tnv.dong_chu()
    W, H = max(tnv.rong_px, 1.0), max(tnv.cao_px, 1.0)
    ung: dict[str, list[tuple[tuple[int, float], str, list[float]]]] = {k: [] for k in NHAN}
    for i, d in enumerate(dong):
        kd, vt = _khong_dau_kem_vi_tri(d["text"])
        cx, cy = (d["x0"] + d["x1"]) / 2 / W, (d["y0"] + d["y1"]) / 2 / H
        goc = cx + cy                                    # lớn = gần góc dưới phải
        for truong, ds in NHAN.items():
            mau = list(enumerate(ds))
            if truong in NHAN_YEU and cx > 0.5 and cy > 0.5:
                mau.append((len(ds), NHAN_YEU[truong]))
            for hang, p in mau:
                m = re.search(p, kd)
                if not m:
                    continue
                gia_tri, khung = _sau_nhan(d["text"], m, vt), [d["x0"], d["y0"], d["x1"], d["y1"]]
                if not gia_tri:
                    o = _o_ben_canh(dong, i)
                    if o is None or _la_nhan(o["text"]):
                        break
                    gia_tri = o["text"].strip()
                    khung = [min(khung[0], o["x0"]), min(khung[1], o["y0"]), max(khung[2], o["x1"]), max(khung[3], o["y1"])]
                # nhãn chắc chắn trước, rồi gần góc dưới phải
                ung[truong].append(((hang, -goc), gia_tri, khung))
                break
    kq: dict[str, Any] = {}
    chi_tiet: dict[str, Any] = {}
    for truong, ds in ung.items():
        if ds:
            _, gia_tri, khung = min(ds, key=lambda t: t[0])
            kq[truong] = gia_tri
            chi_tiet[truong] = [round(v, 1) for v in khung]
        else:
            kq[truong] = None
    hop = list(chi_tiet.values())
    kq["vi_tri"] = [min(k[0] for k in hop), min(k[1] for k in hop), max(k[2] for k in hop), max(k[3] for k in hop)] if hop else None
    kq["chi_tiet"] = chi_tiet
    return kq


def _so_trang(tep_pdf: str | os.PathLike) -> int:
    import pypdfium2 as pdfium

    p = Path(tep_pdf)
    if not p.is_file():
        raise LoiNetVe(f"Không thấy tệp PDF: {p}")
    try:
        doc = pdfium.PdfDocument(str(p))
    except Exception as exc:  # noqa: BLE001
        raise LoiNetVe(f"Không mở được PDF: {p.name} ({exc})") from exc
    try:
        return len(doc)
    finally:
        doc.close()


def _ds_trang(tep_pdf: str | os.PathLike, trang: int | Iterable[int] | None) -> list[int]:
    n = _so_trang(tep_pdf)
    if trang is None:
        return list(range(1, n + 1))
    ds = [int(trang)] if isinstance(trang, (int, float, str)) else [int(t) for t in trang]
    sai = [t for t in ds if not 1 <= t <= n]
    if sai:
        raise LoiNetVe(f"PDF có {n} trang; trang {', '.join(map(str, sai))} không có.")
    return ds


def muc_luc_pdf(tep_pdf: str | os.PathLike, dpi: int = 150, trang: int | Iterable[int] | None = None) -> list[dict[str, Any]]:
    """Khung tên của từng trang: [{"trang", "la_ban_scan", "ky_hieu", "ten", "ty_le_ghi", "cong_trinh", "vi_tri"}]."""
    out = []
    for t in _ds_trang(tep_pdf, trang):
        tnv = doc_trang(tep_pdf, t, dpi)
        kt = doc_khung_ten(tnv)
        kt.pop("chi_tiet", None)
        out.append({"trang": t, "la_ban_scan": tnv.la_ban_scan, **kt})
    return out


def _mau_tim(tu_khoa: str) -> re.Pattern[str]:
    tu = khong_dau(tu_khoa).split()
    if not tu:
        raise LoiNetVe("Từ khóa tìm kiếm đang trống.")
    return re.compile(r"\s*".join(re.escape(t) for t in tu), re.I)


def tim_chu_tren_ban_ve(tep_pdf: str | os.PathLike, tu_khoa: str, dpi: int = 150,
                        trang: int | Iterable[int] | None = None) -> dict[str, Any]:
    """Tìm một cụm chữ trên các trang (mặc định mọi trang), so không dấu, không phân biệt hoa thường.

    Trả {"tu_khoa", "tong", "so_trang_co", "trang": [{"trang", "so_ket_qua", "vi_tri": [{"text", "khung"}]}],
    "trang_scan": [các trang là bản scan, không tìm được]}. Chỉ liệt kê trang có kết quả.
    Chữ nằm ngang tìm theo dòng (cụm nhiều từ được); chữ xoay dọc tìm theo từng từ.
    """
    rx = _mau_tim(tu_khoa)
    trang_ds, scan = [], []
    for t in _ds_trang(tep_pdf, trang):
        tnv = doc_trang(tep_pdf, t, dpi)
        if tnv.la_ban_scan:
            scan.append(t)
            continue
        nguon = tnv.dong_chu() + [w for w in tnv.chu if not w.get("dung", True)]
        vi_tri = [{"text": r["text"], "khung": [round(float(r[k]), 1) for k in ("x0", "y0", "x1", "y1")]}
                  for r in nguon if rx.search(khong_dau(r["text"]))]
        if vi_tri:
            trang_ds.append({"trang": t, "so_ket_qua": len(vi_tri), "vi_tri": vi_tri})
    return {"tu_khoa": tu_khoa, "tong": sum(t["so_ket_qua"] for t in trang_ds), "so_trang_co": len(trang_ds),
            "trang": trang_ds, "trang_scan": scan}
