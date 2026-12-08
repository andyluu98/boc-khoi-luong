"""Đọc bảng kẻ ô trên bản vẽ PDF (bảng thống kê cửa, thép, vật liệu...) từ nét vẽ vector.

Cách làm: lấy các đoạn nằm ngang, nằm dọc; gộp các đoạn thẳng hàng nối nhau thành đường kẻ;
gom đường kẻ chạm nhau thành từng cụm; cụm nào có khung bao kín, đa số đường kẻ chạy suốt và các ô
(kể cả ô gộp) đều là hình chữ nhật thì là bảng. Chữ được ghép vào ô theo tâm của từ.

Tường nhà trên mặt bằng cũng là đường ngang dọc chạm nhau, nhưng bị loại vì vùng giữa các tường
không phải hình chữ nhật đều, phần lớn đường kẻ không chạy suốt và gần như không có chữ trong ô.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any

import numpy as np
from scipy import ndimage

from .net_ve import TrangNetVe, khong_dau, ve_doan_len_luoi

SAI_SO_THANG = 0.6      # px: đoạn lệch ít hơn thế coi là nằm ngang (dọc)
SAI_SO_GOP = 2.0        # px: hai đường kẻ cách nhau ít hơn thế coi là một
DAI_TOI_THIEU = 3.0     # px: bỏ đoạn ngang dọc ngắn hơn (đầu mũi tên, gạch xiên kích thước)
PHU_KHUNG = 0.9         # khung bao phải kín ít nhất 90% mỗi cạnh
PHU_RANH_GIOI = 0.5     # ranh giới giữa hai ô coi là có khi đường kẻ phủ ít nhất nửa cạnh ô
TY_LE_DUONG_SUOT = 0.6  # ít nhất 60% đường kẻ trong bảng phải chạy quá nửa bề rộng (cao) bảng
TY_LE_O_CO_CHU = 0.3    # ít nhất 30% ô có chữ


def _gop_duong(L: np.ndarray) -> np.ndarray:
    """Gộp các đoạn thẳng hàng chồng hoặc nối nhau. L (n, 3): tọa độ cố định, đầu, cuối (đầu <= cuối)."""
    if not len(L):
        return L.reshape(0, 3)
    L = L[np.argsort(L[:, 0], kind="stable")]
    nhom = np.concatenate([[0], np.cumsum(np.diff(L[:, 0]) > SAI_SO_GOP)])
    o = np.lexsort((L[:, 1], nhom))
    L, nhom = L[o], nhom[o]
    lech = nhom * 1e7
    chay = np.maximum.accumulate(L[:, 2] + lech) - lech          # mút cuối lớn nhất từ đầu nhóm tới đây
    moi = np.ones(len(L), dtype=bool)
    moi[1:] = (nhom[1:] != nhom[:-1]) | (L[1:, 1] > chay[:-1] + SAI_SO_GOP)
    dau = np.flatnonzero(moi)
    ma = np.cumsum(moi) - 1
    so = np.bincount(ma)
    toa_do = np.bincount(ma, weights=L[:, 0]) / so
    return np.column_stack([toa_do, L[dau, 1], np.maximum.reduceat(L[:, 2], dau)])


def duong_ke(tnv: TrangNetVe) -> tuple[np.ndarray, np.ndarray]:
    """Các đường kẻ ngang (y, x_dau, x_cuoi) và dọc (x, y_dau, y_cuoi) đã gộp, đơn vị px."""
    d = tnv.doan
    if not len(d):
        return np.zeros((0, 3)), np.zeros((0, 3))
    dx, dy = d[:, 2] - d[:, 0], d[:, 3] - d[:, 1]
    ng = (np.abs(dy) <= SAI_SO_THANG) & (np.abs(dx) >= DAI_TOI_THIEU)
    dc = (np.abs(dx) <= SAI_SO_THANG) & (np.abs(dy) >= DAI_TOI_THIEU)
    H = np.column_stack([(d[ng, 1] + d[ng, 3]) / 2, np.minimum(d[ng, 0], d[ng, 2]), np.maximum(d[ng, 0], d[ng, 2])])
    V = np.column_stack([(d[dc, 0] + d[dc, 2]) / 2, np.minimum(d[dc, 1], d[dc, 3]), np.maximum(d[dc, 1], d[dc, 3])])
    return _gop_duong(H), _gop_duong(V)


def _phu(L: np.ndarray, c: float, a: float, b: float) -> float:
    """Tỷ lệ đoạn [a, b] trên đường tọa độ c được các đường kẻ trong L phủ (lấy hợp, không cộng trùng)."""
    if b - a <= 1e-9 or not len(L):
        return 0.0
    sel = L[(np.abs(L[:, 0] - c) <= SAI_SO_GOP) & (L[:, 2] > a) & (L[:, 1] < b)]
    if not len(sel):
        return 0.0
    iv = np.clip(sel[:, 1:3], a, b)
    iv = iv[np.argsort(iv[:, 0])]
    tong, dau, cuoi = 0.0, iv[0, 0], iv[0, 1]
    for s, e in iv[1:]:
        if s > cuoi:
            tong += cuoi - dau
            dau, cuoi = s, e
        else:
            cuoi = max(cuoi, e)
    tong += cuoi - dau
    return tong / (b - a)


def _cac_muc(vals: np.ndarray) -> np.ndarray:
    """Các mức tọa độ phân biệt (gom các giá trị cách nhau dưới SAI_SO_GOP)."""
    v = np.sort(vals)
    if not len(v):
        return v
    nhom = np.concatenate([[0], np.cumsum(np.diff(v) > SAI_SO_GOP)])
    return np.bincount(nhom, weights=v) / np.bincount(nhom)


def _ghep_chu(tu: list[dict[str, Any]]) -> str:
    """Ghép các từ trong một ô thành chuỗi: theo dòng từ trên xuống, trong dòng từ trái sang."""
    if not tu:
        return ""
    tu = sorted(tu, key=lambda w: ((w["y0"] + w["y1"]) / 2, w["x0"]))
    dong: list[list[dict[str, Any]]] = []
    for w in tu:
        cy = (w["y0"] + w["y1"]) / 2
        if dong:
            ref = dong[-1][0]
            if abs(cy - (ref["y0"] + ref["y1"]) / 2) <= max(ref["y1"] - ref["y0"], 1.0) * 0.5:
                dong[-1].append(w)
                continue
        dong.append([w])
    text = " ".join(" ".join(w["text"] for w in sorted(d, key=lambda w: w["x0"])) for d in dong)
    return unicodedata.normalize("NFC", text.strip())


def _doc_mot_bang(H: np.ndarray, V: np.ndarray, tu: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Thử đọc một cụm đường kẻ thành bảng. Không phải bảng thì trả None."""
    ys_all, xs_all = _cac_muc(H[:, 0]), _cac_muc(V[:, 0])
    if len(ys_all) < 3 or len(xs_all) < 3:
        return None
    x0, x1, y0, y1 = xs_all[0], xs_all[-1], ys_all[0], ys_all[-1]
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    # khung bao kín
    if min(_phu(H, y0, x0, x1), _phu(H, y1, x0, x1), _phu(V, x0, y0, y1), _phu(V, x1, y0, y1)) < PHU_KHUNG:
        return None
    phu_y = np.array([_phu(H, y, x0, x1) for y in ys_all])
    phu_x = np.array([_phu(V, x, y0, y1) for x in xs_all])
    ys, xs = ys_all[phu_y >= 0.15], xs_all[phu_x >= 0.15]        # bỏ vạch lặt vặt
    if len(ys) < 3 or len(xs) < 3:
        return None
    if np.mean(phu_y[phu_y >= 0.15] >= 0.5) < TY_LE_DUONG_SUOT or np.mean(phu_x[phu_x >= 0.15] >= 0.5) < TY_LE_DUONG_SUOT:
        return None
    nr, nc = len(ys) - 1, len(xs) - 1
    if nr * nc > 20000:
        return None

    # gộp ô khi thiếu ranh giới (ô gộp), bằng hợp nhất tập hợp
    cha = np.arange(nr * nc)

    def goc(i: int) -> int:
        while cha[i] != i:
            cha[i] = cha[cha[i]]
            i = cha[i]
        return int(i)

    def noi(a: int, b: int) -> None:
        ra, rb = goc(a), goc(b)
        if ra != rb:
            cha[max(ra, rb)] = min(ra, rb)

    for i in range(nr):
        for j in range(1, nc):
            if _phu(V, xs[j], ys[i], ys[i + 1]) < PHU_RANH_GIOI:
                noi(i * nc + j - 1, i * nc + j)
    for i in range(1, nr):
        for j in range(nc):
            if _phu(H, ys[i], xs[j], xs[j + 1]) < PHU_RANH_GIOI:
                noi((i - 1) * nc + j, i * nc + j)
    nhan = np.array([goc(k) for k in range(nr * nc)]).reshape(nr, nc)
    vung = {}
    for r in np.unique(nhan):
        ii, jj = np.nonzero(nhan == r)
        if len(ii) != (ii.max() - ii.min() + 1) * (jj.max() - jj.min() + 1):
            return None                                           # ô không phải hình chữ nhật: không phải bảng
        vung[int(r)] = (int(ii.min()), int(jj.min()), int(ii.max() - ii.min() + 1), int(jj.max() - jj.min() + 1))

    # ghép chữ vào ô theo tâm từ
    theo_vung: dict[int, list[dict[str, Any]]] = {r: [] for r in vung}
    so_tu = 0
    for w in tu:
        cx, cy = (w["x0"] + w["x1"]) / 2, (w["y0"] + w["y1"]) / 2
        if not (x0 < cx < x1 and y0 < cy < y1):
            continue
        i = int(np.searchsorted(ys, cy) - 1)
        j = int(np.searchsorted(xs, cx) - 1)
        if 0 <= i < nr and 0 <= j < nc:
            theo_vung[int(nhan[i, j])].append(w)
            so_tu += 1
    co_chu = sum(1 for v in theo_vung.values() if v)
    if so_tu < 2 or co_chu < TY_LE_O_CO_CHU * len(vung):
        return None

    hang = [["" for _ in range(nc)] for _ in range(nr)]
    o_gop = []
    for r, (i, j, sh, sc) in vung.items():
        hang[i][j] = _ghep_chu(theo_vung[r])
        if sh > 1 or sc > 1:
            o_gop.append({"hang": i, "cot": j, "so_hang": sh, "so_cot": sc})
    o_gop.sort(key=lambda o: (o["hang"], o["cot"]))
    return {"khung": [round(float(v), 1) for v in (x0, y0, x1, y1)], "hang": hang, "so_hang": nr, "so_cot": nc,
            "o_gop": o_gop, "duong_ngang": [round(float(v), 1) for v in ys], "duong_doc": [round(float(v), 1) for v in xs]}


def _tieu_de(bang: dict[str, Any], dong: list[dict[str, Any]], cac_khung: list[list[float]]) -> str | None:
    """Dòng chữ ngay trên bảng (gần nhất, chồng theo phương ngang với bảng)."""
    x0, y0, x1, _ = bang["khung"]
    tot, y_tot = None, -math.inf
    for d in dong:
        cao = max(d["y1"] - d["y0"], 1.0)
        if not (y0 - 3 * cao <= d["y1"] <= y0 + 1 and d["x0"] < x1 and d["x1"] > x0):
            continue
        cx, cy = (d["x0"] + d["x1"]) / 2, (d["y0"] + d["y1"]) / 2
        if any(k[0] < cx < k[2] and k[1] < cy < k[3] for k in cac_khung):
            continue                                                  # chữ trong một bảng khác
        if d["y1"] > y_tot:
            tot, y_tot = d, d["y1"]
    return unicodedata.normalize("NFC", tot["text"]) if tot else None


def tim_bang(tnv: TrangNetVe, tu_khoa: str | None = None) -> list[dict[str, Any]]:
    """Tìm các bảng kẻ ô trên trang: [{"tieu_de", "khung", "hang": [[ô...]], "so_hang", "so_cot", "o_gop"}].

    `hang` là danh sách hàng, mỗi hàng là danh sách chữ trong ô (ô trống là ""). Ô gộp: chữ nằm ở ô trên
    trái của vùng gộp, các ô còn lại để "" và vùng gộp được liệt kê trong `o_gop`. `tu_khoa` (không phân biệt
    dấu, hoa thường) lọc bảng có tiêu đề hoặc ô chứa từ khóa. Đọc số trong ô bằng `so_trong_o`.
    """
    H, V = duong_ke(tnv)
    if len(H) < 3 or len(V) < 3:
        return []
    # gom đường kẻ chạm nhau thành cụm (vẽ lên lưới thô rồi gán nhãn vùng liên thông)
    o = max(1.0, math.sqrt(tnv.rong_px * tnv.cao_px / 8e6))
    rows, cols = int(math.ceil(tnv.cao_px / o)) + 2, int(math.ceil(tnv.rong_px / o)) + 2
    grid = np.zeros((rows, cols), dtype=bool)
    seg_h = np.column_stack([H[:, 1], H[:, 0], H[:, 2], H[:, 0]])
    seg_v = np.column_stack([V[:, 0], V[:, 1], V[:, 0], V[:, 2]])
    ve_doan_len_luoi(grid, np.vstack([seg_h, seg_v]), (-o, -o), o)
    nhan, _ = ndimage.label(ndimage.binary_dilation(grid), structure=np.ones((3, 3), dtype=bool))

    def nhan_cua(seg: np.ndarray) -> np.ndarray:
        cx = np.clip(((seg[:, 0] + seg[:, 2]) / 2 + o) / o, 0, cols - 1).astype(int)
        cy = np.clip(((seg[:, 1] + seg[:, 3]) / 2 + o) / o, 0, rows - 1).astype(int)
        return nhan[cy, cx]

    nh, nv = nhan_cua(seg_h), nhan_cua(seg_v)
    dem_h = np.bincount(nh, minlength=nhan.max() + 1)
    dem_v = np.bincount(nv, minlength=nhan.max() + 1)
    ung_vien = np.flatnonzero((dem_h >= 3) & (dem_v >= 3))
    ket_qua = []
    for lb in ung_vien:
        if lb == 0:
            continue
        b = _doc_mot_bang(H[nh == lb], V[nv == lb], tnv.chu)
        if b:
            ket_qua.append(b)
    if not ket_qua:
        return []
    dong = tnv.dong_chu()
    cac_khung = [b["khung"] for b in ket_qua]
    for b in ket_qua:
        b["tieu_de"] = _tieu_de(b, dong, cac_khung)
    ket_qua.sort(key=lambda b: (b["khung"][1], b["khung"][0]))
    if tu_khoa:
        k = khong_dau(tu_khoa).strip()
        ket_qua = [b for b in ket_qua if k in khong_dau(b["tieu_de"] or "")
                   or any(k in khong_dau(o) for h in b["hang"] for o in h)]
    return [{"tieu_de": b.pop("tieu_de"), **b} for b in ket_qua]


_SO = re.compile(r"[+-]?\d+(?:[.,]\d+)*")


def so_trong_o(text: Any) -> float | str:
    """Đọc số kiểu Việt Nam trong ô bảng: "1.234,5" -> 1234.5; "3.600" -> 3600.0; "23,38" -> 23.38.

    Quy tắc: có cả dấu chấm và phẩy thì dấu đứng sau là dấu thập phân; chỉ có phẩy thì phẩy là thập phân
    (trừ khi nhiều phẩy chia nhóm 3 chữ số); chỉ có chấm thì chấm là phân cách nghìn khi đi kèm đúng 3 chữ
    số (hoặc nhiều chấm), ngược lại là thập phân ("2.5"). Ô không phải một số (vd "900x2200", "D1", "")
    trả nguyên chữ (đã bỏ khoảng trắng hai đầu).
    """
    goc = "" if text is None else str(text).strip()
    s = goc.replace(" ", " ")
    s = re.sub(r"(?<=\d) (?=\d{3}\b)", "", s)          # "1 234" -> "1234"
    if not _SO.fullmatch(s):
        return goc
    dau = "-" if s.startswith("-") else ""
    s = s.lstrip("+-")
    co_cham, co_phay = "." in s, "," in s
    if co_cham and co_phay:
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif co_phay:
        nhom = s.split(",")
        if len(nhom) > 2 and all(len(g) == 3 for g in nhom[1:]):
            s = s.replace(",", "")
        else:
            s = s.replace(",", ".") if len(nhom) == 2 else s
            if len(nhom) > 2:
                return goc
    elif co_cham:
        nhom = s.split(".")
        if len(nhom) > 2:
            if not all(len(g) == 3 for g in nhom[1:]):
                return goc
            s = s.replace(".", "")
        elif len(nhom[1]) == 3 and nhom[0] not in ("", "0"):
            s = s.replace(".", "")
    try:
        return float(dau + s)
    except ValueError:
        return goc
