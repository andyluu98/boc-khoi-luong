"""Đọc nét vẽ (vector) của một trang PDF xuất từ CAD: đoạn thẳng, đường cong, vùng tô, chữ.

PDF xuất thẳng từ AutoCAD, Revit giữ nguyên từng nét vẽ. Đọc nét vẽ thì đo, đếm chính xác
và không tốn tiền gọi AI: AI chọn việc, thư viện này cung cấp hình học.

Mọi tọa độ trả về là pixel của ảnh trang ở DPI của bản vẽ (gốc trên trái, y hướng xuống),
cùng hệ với tọa độ phép đo trong du-an.json. Trang bị xoay (/Rotate) đã được pdfplumber
quy về đúng hướng hiển thị.

Bản scan (chỉ có ảnh, không có nét) thì không đọc được: `la_ban_scan` báo True.
"""

from __future__ import annotations

import math
import os
import re
import threading
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import numpy as np

SO_DOAN_MOI_CUNG = 8           # số đoạn thẳng thay cho một đường cong Bezier khi làm phẳng
GIOI_HAN_O_LUOI = 40_000_000   # số ô tối đa của lưới raster (tránh tràn bộ nhớ)
_khoa = threading.Lock()       # pdfminer không an toàn khi đọc song song


class LoiNetVe(ValueError):
    """Không đọc được nét vẽ (thông báo tiếng Việt)."""


def khong_dau(text: str) -> str:
    """'TỶ LỆ' -> 'ty le': bỏ dấu, chữ thường, để so khớp chữ trên bản vẽ."""
    text = unicodedata.normalize("NFD", str(text)).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in text if unicodedata.category(c) != "Mn").lower()


def _mau(value: Any) -> str:
    """Màu nét thành chuỗi khóa ổn định ('0', '1,0,0', ...); None khi không có."""
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        return f"{float(value):g}"
    try:
        return ",".join(f"{float(v):g}" for v in value)
    except TypeError:
        return str(value)


def _bezier(p0, p1, p2, p3, n: int = SO_DOAN_MOI_CUNG) -> list[tuple[float, float]]:
    """Các điểm trên đường cong Bezier bậc ba (gồm cả hai đầu)."""
    pts = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        pts.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return pts


@dataclass
class TrangNetVe:
    """Nét vẽ của một trang. Mảng numpy để lọc, đo nhanh trên trang có hàng trăm nghìn nét."""

    trang: int
    dpi: int
    rong_px: float
    cao_px: float
    doan: np.ndarray                 # (N, 4) x0, y0, x1, y1 (px)
    rong_net: np.ndarray             # (N,) độ dày nét (px)
    mau: np.ndarray                  # (N,) chỉ số vào bang_mau
    bang_mau: list[str]              # màu nét dạng chuỗi
    nhom: np.ndarray                 # (N,) mã đối tượng PDF gốc (các đoạn của một đường gấp khúc cùng mã)
    tu_cong: np.ndarray              # (N,) True nếu đoạn do làm phẳng đường cong
    cung: list[dict[str, Any]] = field(default_factory=list)     # Bezier gốc: {"diem": [p0,p1,p2,p3], "rong", "mau", "nhom"}
    vung_to: list[dict[str, Any]] = field(default_factory=list)  # vùng tô kín: {"da_giac": [...], "mau", "nhom"}
    chu: list[dict[str, Any]] = field(default_factory=list)      # từ: {"text", "x0","y0","x1","y1", "co", "dung"}
    so_anh: int = 0

    # ------------------------------------------------------------ thông tin chung

    @property
    def so_doan(self) -> int:
        return int(self.doan.shape[0])

    @property
    def la_ban_scan(self) -> bool:
        """Trang chỉ có ảnh, (gần như) không có nét: không đọc nét vẽ được."""
        return self.so_doan < 20 and self.so_anh > 0

    def tom_tat(self) -> dict[str, Any]:
        return {"trang": self.trang, "dpi": self.dpi, "kich_thuoc_px": [round(self.rong_px), round(self.cao_px)],
                "so_doan": self.so_doan, "so_duong_cong": len(self.cung), "so_vung_to": len(self.vung_to),
                "so_tu": len(self.chu), "so_anh": self.so_anh, "la_ban_scan": self.la_ban_scan}

    def do_dai(self) -> np.ndarray:
        d = self.doan
        return np.hypot(d[:, 2] - d[:, 0], d[:, 3] - d[:, 1])

    # ------------------------------------------------------------ lọc theo vùng

    def trong_khung(self, khung: Iterable[float], ca_doan: bool = False) -> np.ndarray:
        """Mặt nạ các đoạn trong khung [x0, y0, x1, y1] (px). ca_doan=True: cả đoạn phải nằm trong;
        False: chỉ cần một đầu mút nằm trong."""
        x0, y0, x1, y1 = _chuan_khung(khung)
        d = self.doan
        a = (d[:, 0] >= x0) & (d[:, 0] <= x1) & (d[:, 1] >= y0) & (d[:, 1] <= y1)
        b = (d[:, 2] >= x0) & (d[:, 2] <= x1) & (d[:, 3] >= y0) & (d[:, 3] <= y1)
        return (a & b) if ca_doan else (a | b)

    def chu_trong_khung(self, khung: Iterable[float]) -> list[dict[str, Any]]:
        x0, y0, x1, y1 = _chuan_khung(khung)
        return [w for w in self.chu if w["x0"] >= x0 and w["x1"] <= x1 and w["y0"] >= y0 and w["y1"] <= y1]

    # ------------------------------------------------------------ chữ

    def dong_chu(self, sai_so_px: float | None = None) -> list[dict[str, Any]]:
        """Gom các từ nằm ngang cùng hàng thành dòng: {"text", "x0","y0","x1","y1", "tu": [...]}.

        Hai từ cùng dòng khi tâm theo phương đứng lệch ít hơn nửa cỡ chữ và khoảng hở ngang
        không quá 1,5 lần cỡ chữ.
        """
        ngang = sorted((w for w in self.chu if w.get("dung", True)), key=lambda w: ((w["y0"] + w["y1"]) / 2, w["x0"]))
        dong: list[list[dict[str, Any]]] = []
        for w in ngang:
            co = max(w["y1"] - w["y0"], 1.0)
            tol = sai_so_px if sai_so_px is not None else co * 0.5
            cy = (w["y0"] + w["y1"]) / 2
            dat = False
            for d in reversed(dong[-30:]):
                last = d[-1]
                lcy = (last["y0"] + last["y1"]) / 2
                if abs(lcy - cy) <= tol and 0 <= w["x0"] - last["x1"] <= co * 1.5 + 1:
                    d.append(w)
                    dat = True
                    break
            if not dat:
                dong.append([w])
        ket_qua = []
        for d in dong:
            d.sort(key=lambda w: w["x0"])
            ket_qua.append({"text": " ".join(w["text"] for w in d),
                            "x0": min(w["x0"] for w in d), "y0": min(w["y0"] for w in d),
                            "x1": max(w["x1"] for w in d), "y1": max(w["y1"] for w in d), "tu": d})
        ket_qua.sort(key=lambda r: (r["y0"], r["x0"]))
        return ket_qua

    def tim_chu(self, mau: str | re.Pattern[str], theo_dong: bool = True) -> list[dict[str, Any]]:
        """Tìm dòng (hoặc từ) khớp biểu thức chính quy, so trên chữ đã bỏ dấu, không phân biệt hoa thường.

        Mẫu nên viết không dấu: r"ty\\s*le" khớp cả 'TỶ LỆ', 'Tỷ lệ'.
        """
        rx = re.compile(mau, re.I) if isinstance(mau, str) else mau
        nguon = self.dong_chu() if theo_dong else self.chu
        out = []
        for r in nguon:
            m = rx.search(khong_dau(r["text"]))
            if m:
                out.append({**{k: v for k, v in r.items() if k != "tu"}, "khop": m.group(0)})
        return out

    # ------------------------------------------------------------ raster

    def luoi(self, khung: Iterable[float] | None = None, o_px: float = 1.0,
             chon: np.ndarray | None = None, day_toi_thieu: int = 1) -> tuple[np.ndarray, tuple[float, float], float]:
        """Vẽ các nét (đã chọn) lên lưới ô vuông kích thước o_px. Trả (luoi_bool[hang, cot], (x0, y0), o_px).

        Ô (r, c) ứng với điểm pixel trang (x0 + (c + 0.5) * o_px, y0 + (r + 0.5) * o_px).
        Dùng cho tô loang tìm phòng và so khớp ký hiệu. Nét đọc từ vector, không từ ảnh chụp,
        nên chữ không che nét.
        """
        if o_px <= 0:
            raise LoiNetVe("Kích thước ô lưới phải lớn hơn 0.")
        x0, y0, x1, y1 = _chuan_khung(khung) if khung is not None else (0.0, 0.0, self.rong_px, self.cao_px)
        cols = max(1, int(math.ceil((x1 - x0) / o_px)))
        rows = max(1, int(math.ceil((y1 - y0) / o_px)))
        if rows * cols > GIOI_HAN_O_LUOI:
            raise LoiNetVe(f"Lưới quá lớn ({rows} x {cols} ô). Thu nhỏ vùng hoặc tăng kích thước ô.")
        grid = np.zeros((rows, cols), dtype=bool)
        mask = self.trong_khung((x0, y0, x1, y1)) if chon is None else (chon & self.trong_khung((x0, y0, x1, y1)))
        # nét cắt ngang qua khung mà hai đầu nằm ngoài vẫn phải vẽ: thêm các đoạn có hộp bao giao khung
        d = self.doan
        giao = (np.minimum(d[:, 0], d[:, 2]) <= x1) & (np.maximum(d[:, 0], d[:, 2]) >= x0) & \
               (np.minimum(d[:, 1], d[:, 3]) <= y1) & (np.maximum(d[:, 1], d[:, 3]) >= y0)
        mask = mask | (giao if chon is None else (giao & chon))
        seg = d[mask]
        if seg.size:
            ve_doan_len_luoi(grid, seg, (x0, y0), o_px)
        if day_toi_thieu > 1:
            from scipy import ndimage

            grid = ndimage.binary_dilation(grid, iterations=day_toi_thieu - 1)
        return grid, (x0, y0), o_px


def _chuan_khung(khung: Iterable[float]) -> tuple[float, float, float, float]:
    vals = [float(v) for v in khung]
    if len(vals) != 4 or not all(math.isfinite(v) for v in vals):
        raise LoiNetVe("Khung phải có dạng [x0, y0, x1, y1] (pixel).")
    x0, y0, x1, y1 = vals
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def ve_doan_len_luoi(grid: np.ndarray, seg: np.ndarray, goc: tuple[float, float], o_px: float) -> None:
    """Đánh dấu các ô mà đoạn thẳng đi qua (lấy mẫu mỗi nửa ô)."""
    rows, cols = grid.shape
    gx0, gy0 = goc
    ax, ay = (seg[:, 0] - gx0) / o_px, (seg[:, 1] - gy0) / o_px
    bx, by = (seg[:, 2] - gx0) / o_px, (seg[:, 3] - gy0) / o_px
    n = np.maximum(np.ceil(np.hypot(bx - ax, by - ay) * 2).astype(np.int64), 1)
    tong = int(n.sum() + len(n))
    if tong > 200_000_000:
        raise LoiNetVe("Quá nhiều nét để vẽ lên lưới. Thu nhỏ vùng.")
    idx = np.repeat(np.arange(len(n)), n + 1)
    start = np.repeat(np.cumsum(n + 1) - (n + 1), n + 1)
    t = (np.arange(tong) - start) / np.repeat(n, n + 1)
    xs = ax[idx] + (bx[idx] - ax[idx]) * t
    ys = ay[idx] + (by[idx] - ay[idx]) * t
    c = np.floor(xs).astype(np.int64)
    r = np.floor(ys).astype(np.int64)
    ok = (c >= 0) & (c < cols) & (r >= 0) & (r < rows)
    grid[r[ok], c[ok]] = True


# ---------------------------------------------------------------- đọc PDF

def _doc_trang_pdf(path: str, trang: int, dpi: int) -> TrangNetVe:
    import pdfplumber

    k = dpi / 72.0
    doan: list[tuple[float, float, float, float]] = []
    rong: list[float] = []
    mau_idx: list[int] = []
    nhom: list[int] = []
    tu_cong: list[bool] = []
    bang_mau: list[str] = []
    ma_mau: dict[str, int] = {}
    cung: list[dict[str, Any]] = []
    vung_to: list[dict[str, Any]] = []

    def chi_so_mau(m: str) -> int:
        if m not in ma_mau:
            ma_mau[m] = len(bang_mau)
            bang_mau.append(m)
        return ma_mau[m]

    try:
        pdf = pdfplumber.open(path)
    except Exception as exc:  # noqa: BLE001
        raise LoiNetVe(f"Không mở được PDF để đọc nét vẽ: {Path(path).name} ({exc})") from exc
    with pdf:
        if not (1 <= trang <= len(pdf.pages)):
            raise LoiNetVe(f"PDF có {len(pdf.pages)} trang; trang {trang} không có.")
        page = pdf.pages[trang - 1]
        rong_px, cao_px = float(page.width) * k, float(page.height) * k

        def them(p, q, w, m, g, cong=False):
            if p == q:
                return
            doan.append((p[0] * k, p[1] * k, q[0] * k, q[1] * k))
            rong.append(w * k)
            mau_idx.append(m)
            nhom.append(g)
            tu_cong.append(cong)

        for g, obj in enumerate(page.objects.get("line", []) + page.objects.get("curve", []), start=1):
            w = float(obj.get("linewidth") or 0)
            m = chi_so_mau(_mau(obj.get("stroking_color")))
            path_ops = obj.get("path")
            stroke = obj.get("stroke", True)
            fill = obj.get("fill", False)
            poly: list[tuple[float, float]] = []
            if path_ops:
                cur = start = None
                for op in path_ops:
                    kind = op[0]
                    if kind == "m":
                        cur = start = op[1]
                        poly.append(cur)
                    elif kind == "l" and cur is not None:
                        if stroke:
                            them(cur, op[1], w, m, g)
                        cur = op[1]
                        poly.append(cur)
                    elif kind == "c" and cur is not None:
                        p0, p1, p2, p3 = cur, op[1], op[2], op[3]
                        pts = _bezier(p0, p1, p2, p3)
                        if stroke:
                            for a, b in zip(pts, pts[1:]):
                                them(a, b, w, m, g, True)
                            cung.append({"diem": [[p[0] * k, p[1] * k] for p in (p0, p1, p2, p3)],
                                         "rong": w * k, "mau": bang_mau[m], "nhom": g})
                        poly.extend(pts[1:])
                        cur = p3
                    elif kind == "h" and cur is not None and start is not None:
                        if stroke and cur != start:
                            them(cur, start, w, m, g)
                        cur = start
            else:
                pts = obj.get("pts") or []
                if stroke:
                    for a, b in zip(pts, pts[1:]):
                        them(a, b, w, m, g)
                poly = list(pts)
            if fill and len(poly) >= 3:
                vung_to.append({"da_giac": [[p[0] * k, p[1] * k] for p in poly],
                                "mau": _mau(obj.get("non_stroking_color")), "nhom": g})

        g0 = len(doan) + 10_000_000
        for i, r in enumerate(page.objects.get("rect", [])):
            x0, y0, x1, y1 = float(r["x0"]), float(r["top"]), float(r["x1"]), float(r["bottom"])
            if (x1 - x0) * (y1 - y0) >= float(page.width) * float(page.height) * 0.98:
                continue  # khung nền cả trang
            w = float(r.get("linewidth") or 0)
            m = chi_so_mau(_mau(r.get("stroking_color")))
            corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
            if r.get("stroke", True):
                for a, b in zip(corners, corners[1:] + corners[:1]):
                    them(a, b, w, m, g0 + i)
            if r.get("fill", False):
                vung_to.append({"da_giac": [[p[0] * k, p[1] * k] for p in corners],
                                "mau": _mau(r.get("non_stroking_color")), "nhom": g0 + i})

        chu = []
        try:
            words = page.extract_words(keep_blank_chars=False, x_tolerance=1.5, y_tolerance=2,
                                       extra_attrs=["size"], use_text_flow=False,
                                       char_dir_rotated="btt")  # chữ kích thước dọc trong CAD đọc từ dưới lên
        except Exception:  # noqa: BLE001  phông lỗi: vẫn trả nét vẽ
            words = []
        for wd in words:
            chu.append({"text": wd["text"], "x0": wd["x0"] * k, "y0": wd["top"] * k, "x1": wd["x1"] * k,
                        "y1": wd["bottom"] * k, "co": float(wd.get("size") or 0) * k, "dung": bool(wd.get("upright", True))})
        so_anh = len(page.images)

    arr = np.asarray(doan, dtype=float).reshape(-1, 4)
    return TrangNetVe(trang=trang, dpi=dpi, rong_px=rong_px, cao_px=cao_px, doan=arr,
                      rong_net=np.asarray(rong, dtype=float), mau=np.asarray(mau_idx, dtype=np.int32),
                      bang_mau=bang_mau, nhom=np.asarray(nhom, dtype=np.int64), tu_cong=np.asarray(tu_cong, dtype=bool),
                      cung=cung, vung_to=vung_to, chu=chu, so_anh=so_anh)


@lru_cache(maxsize=8)
def _doc_co_dem(path: str, mtime_ns: int, size: int, trang: int, dpi: int) -> TrangNetVe:
    with _khoa:
        return _doc_trang_pdf(path, trang, dpi)


def doc_trang(tep_pdf: str | os.PathLike, trang: int, dpi: int) -> TrangNetVe:
    """Nét vẽ của trang `trang` (trang đầu là 1) theo pixel ở `dpi`. Có bộ nhớ đệm theo tệp và thời gian sửa."""
    p = Path(tep_pdf)
    if not p.is_file():
        raise LoiNetVe(f"Không thấy tệp PDF: {p}")
    if not isinstance(dpi, int) or dpi <= 0:
        raise LoiNetVe("DPI phải là số nguyên dương.")
    st = p.stat()
    return _doc_co_dem(str(p.resolve()), st.st_mtime_ns, st.st_size, int(trang), dpi)


def doc_trang_du_an(thu_muc: str | os.PathLike, ban_ve: str, trang: int) -> tuple[TrangNetVe, dict[str, Any]]:
    """Nét vẽ của một trang bản vẽ trong dự án, ở đúng DPI của bản vẽ đó. Trả (trang_net_ve, ban_ve).

    Báo LoiNetVe rõ ràng khi trang là bản scan.
    """
    from . import du_an

    path = du_an.kiem_thu_muc(thu_muc)
    data = du_an.doc(path)
    bv = du_an.tim_ban_ve(data, ban_ve)
    du_an.thong_tin_trang(bv, trang)
    tnv = doc_trang(du_an.duong_dan_ban_ve(path, bv), trang, bv["dpi"])
    if tnv.la_ban_scan:
        raise LoiNetVe(f"Trang {trang} của {bv['id']} là bản scan (chỉ có ảnh, không có nét vẽ). "
                       "Bóc tự động cần PDF xuất thẳng từ CAD; với bản scan hãy đo tay trên giao diện.")
    return tnv, bv


def m_moi_px_trang(bv: dict[str, Any], trang: int) -> float | None:
    """Số mét thật trên một pixel của trang (None khi chưa hiệu chỉnh tỷ lệ)."""
    ty_le = bv["trang"].get(str(trang), {}).get("ty_le")
    return ty_le.get("m_moi_px") if ty_le else None
