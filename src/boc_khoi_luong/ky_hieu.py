"""Đếm ký hiệu trên bản vẽ PDF bằng so khớp nét vẽ vector với ký hiệu mẫu (thường lấy từ bảng chú thích).

Cách làm (tự viết, chạy trên máy, không gọi AI):

1. Mẫu là các nét nằm trọn trong khung mẫu. Lấy điểm mẫu đều dọc các nét.
2. Ứng viên: gom các nét ngắn (bỏ tường, gạch chéo, dây dài) chạm nhau thành cụm; chỉ thử cụm có hộp bao
   gần cỡ mẫu theo một trong 8 hướng (4 góc xoay 90 độ x lật gương). Cụm to hơn mẫu (ký hiệu dính dây
   ngắn) thì dò trong cụm bằng tương quan trên lưới thô. Không quét cả trang.
3. Chấm bằng hai số: độ phủ (phần chiều dài nét mẫu có nét bản vẽ ngay cạnh) và nét thừa (chiều dài
   nét ngắn của bản vẽ nằm trong đường bao mẫu mà không sát nét mẫu, chia cho chiều dài mẫu). Nét dài đi
   qua (tường, gạch chéo vật liệu) không tính là nét thừa.
4. Đạt cả hai ngưỡng thì đếm; gần đạt thì vào `nghi_ngo` (không đếm, để người xem); nằm trong khối chú
   thích hoặc bảng thì vào `loai_tru`.

Tọa độ: pixel ảnh trang ở DPI bản vẽ (như net_ve).
"""

from __future__ import annotations

import math
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Iterable

import numpy as np
from scipy import ndimage, signal
from scipy.spatial import Delaunay, QhullError, cKDTree

from . import bang
from .net_ve import LoiNetVe, TrangNetVe, khong_dau

NGUONG_DEM_PHU = 0.92      # độ phủ tối thiểu để đếm
NGUONG_DEM_THUA = 0.2      # nét thừa tối đa để đếm
NGUONG_NGHI_PHU = 0.6      # dưới mức này thì bỏ hẳn, không đưa vào nghi ngờ
NGUONG_NGHI_THUA = 0.6
SAI_SO_CO = 0.15           # sai số cỡ hộp bao (tỷ lệ) khi chọn ứng viên
SAI_SO_CO_PX = 1.5         # cộng thêm sai số tuyệt đối (độ dày nét)
TY_LE_CO = (0.85, 1.18)    # ký hiệu trên bản vẽ được to nhỏ hơn mẫu trong khoảng này
CUM_TOI_DA = 6.0           # cụm to hơn mẫu quá số lần này thì bỏ (ký hiệu dính cung cửa, dây ngắn vẫn dưới mức này)

# 8 hướng: xoay k x 90 độ, có hoặc không lật gương (lật trục x trước khi xoay)
_XOAY = np.array([[0, -1], [1, 0]], dtype=float)
HUONG = [(90 * k, lat, np.linalg.matrix_power(_XOAY, k) @ (np.diag([-1.0, 1.0]) if lat else np.eye(2)))
         for lat in (False, True) for k in range(4)]


class LoiKyHieu(LoiNetVe):
    """Không đếm được ký hiệu (thông báo tiếng Việt)."""


def _khung(k: Iterable[float]) -> tuple[float, float, float, float]:
    v = [float(a) for a in k]
    if len(v) != 4 or not all(math.isfinite(a) for a in v):
        raise LoiKyHieu("Khung phải có dạng [x0, y0, x1, y1] (pixel).")
    return min(v[0], v[2]), min(v[1], v[3]), max(v[0], v[2]), max(v[1], v[3])


def _trong(p: Iterable[float], k: Iterable[float]) -> bool:
    x, y = p
    x0, y0, x1, y1 = k
    return x0 <= x <= x1 and y0 <= y <= y1


def _lay_diem(seg: np.ndarray, buoc: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Điểm đều dọc các đoạn (giữa từng khúc dài ~buoc). Trả (điểm (K,2), trọng số = chiều dài khúc, chỉ số đoạn)."""
    if not len(seg):
        return np.zeros((0, 2)), np.zeros(0), np.zeros(0, dtype=np.int64)
    dai = np.hypot(seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1])
    n = np.maximum(np.ceil(dai / buoc).astype(np.int64), 1)
    idx = np.repeat(np.arange(len(seg)), n)
    dau = np.repeat(np.cumsum(n) - n, n)
    t = (np.arange(int(n.sum())) - dau + 0.5) / n[idx]
    s = seg[idx]
    pts = np.column_stack([s[:, 0] + (s[:, 2] - s[:, 0]) * t, s[:, 1] + (s[:, 3] - s[:, 1]) * t])
    return pts, (dai / n)[idx], idx


# ---------------------------------------------------------------- mẫu

@dataclass
class _Mau:
    khung: tuple[float, float, float, float]
    tam: np.ndarray            # tâm hộp bao mẫu trên trang (px)
    rong: float
    cao: float
    so_net: int
    tol: float                 # sai số vị trí (px)
    pts: np.ndarray            # điểm mẫu, gốc tại tâm
    wts: np.ndarray
    dai: float                 # tổng chiều dài nét mẫu (px)
    ban_kinh: float
    cay: Any
    bao: Any                   # Delaunay của bao lồi (None: dùng hộp bao)
    huong: list[int] = field(default_factory=list)   # chỉ số HUONG khác nhau thật (bỏ hướng trùng do đối xứng)

    def trong_bao(self, q: np.ndarray) -> np.ndarray:
        if self.bao is not None:
            return self.bao.find_simplex(q) >= 0
        return (np.abs(q[:, 0]) <= self.rong / 2 + self.tol) & (np.abs(q[:, 1]) <= self.cao / 2 + self.tol)

    def co_theo_huong(self, h: int) -> tuple[float, float]:
        return (self.rong, self.cao) if HUONG[h][0] % 180 == 0 else (self.cao, self.rong)


def _lay_mau(tnv: TrangNetVe, khung_mau: Iterable[float]) -> _Mau:
    k = _khung(khung_mau)
    chon = tnv.trong_khung(k, ca_doan=True)
    seg = tnv.doan[chon]
    if not len(seg):
        raise LoiKyHieu("Không có nét vẽ nào nằm trọn trong khung mẫu. Kéo khung bao trọn một ký hiệu.")
    x0, y0 = seg[:, [0, 2]].min(), seg[:, [1, 3]].min()
    x1, y1 = seg[:, [0, 2]].max(), seg[:, [1, 3]].max()
    rong, cao = x1 - x0, y1 - y0
    if max(rong, cao) < 3:
        raise LoiKyHieu("Ký hiệu mẫu quá nhỏ (dưới 3 pixel). Tăng DPI bản vẽ hoặc chọn lại khung.")
    if len(seg) > 3000:
        raise LoiKyHieu("Khung mẫu chứa quá nhiều nét (trên 3000): khung đang bao cả một vùng, không phải một ký hiệu.")
    tam = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    tol = max(1.0, 0.08 * math.hypot(rong, cao))
    pts, wts, _ = _lay_diem(seg, tol / 2)
    pts = pts - tam
    try:
        bao = Delaunay(pts[np.unique(np.round(pts / (tol / 4)), axis=0, return_index=True)[1]])
    except (QhullError, ValueError):
        bao = None                                     # mẫu thẳng hàng: dùng hộp bao
    m = _Mau(khung=k, tam=tam, rong=float(rong), cao=float(cao), so_net=int(len(seg)), tol=float(tol), pts=pts,
             wts=wts, dai=float(wts.sum()), ban_kinh=float(np.hypot(pts[:, 0], pts[:, 1]).max()),
             cay=cKDTree(pts), bao=bao)
    # bỏ hướng trùng nhau (ký hiệu đối xứng): so ảnh lưới của mẫu sau khi xoay
    da_co = set()
    for h, (_, _, M) in enumerate(HUONG):
        q = np.round(pts @ M.T / (tol / 2)).astype(np.int64)
        khoa = tuple(map(tuple, np.unique(q, axis=0)))
        if khoa not in da_co:
            da_co.add(khoa)
            m.huong.append(h)
    return m


# ---------------------------------------------------------------- chuẩn bị trang

@dataclass
class _ChuanBi:
    pts: np.ndarray            # điểm trên các nét ngắn của trang
    wts: np.ndarray
    cay: Any
    cum: np.ndarray            # (C, 4) hộp bao từng cụm nét ngắn
    dai_ngan: float


def _chuan_bi(tnv: TrangNetVe, maus: list[_Mau]) -> _ChuanBi:
    """Lấy nét ngắn của trang (bỏ tường, gạch chéo, dây dài), lấy điểm và gom cụm một lần cho mọi mẫu."""
    cheo = max(math.hypot(m.rong, m.cao) for m in maus)
    dai_ngan = 1.5 * cheo
    d = tnv.doan
    ngan = tnv.do_dai() <= dai_ngan
    seg = d[ngan]
    buoc = min(m.tol for m in maus) / 2
    pts, wts, _ = _lay_diem(seg, buoc)
    cay = cKDTree(pts) if len(pts) else None
    if not len(seg):
        return _ChuanBi(pts, wts, cay, np.zeros((0, 4)), dai_ngan)
    o = max(0.5, min(min(m.rong, m.cao) for m in maus) / 6, math.sqrt(tnv.rong_px * tnv.cao_px / 2e7))
    grid, goc, o = tnv.luoi(None, o_px=o, chon=ngan)
    nhan, so = ndimage.label(ndimage.binary_dilation(grid), structure=np.ones((3, 3), dtype=bool))
    r = np.clip(((seg[:, 1] + seg[:, 3]) / 2 - goc[1]) / o, 0, grid.shape[0] - 1).astype(np.int64)
    c = np.clip(((seg[:, 0] + seg[:, 2]) / 2 - goc[0]) / o, 0, grid.shape[1] - 1).astype(np.int64)
    lb = nhan[r, c]
    cum = np.full((so + 1, 4), np.nan)
    cum[:, :2], cum[:, 2:] = np.inf, -np.inf
    np.minimum.at(cum[:, 0], lb, np.minimum(seg[:, 0], seg[:, 2]))
    np.minimum.at(cum[:, 1], lb, np.minimum(seg[:, 1], seg[:, 3]))
    np.maximum.at(cum[:, 2], lb, np.maximum(seg[:, 0], seg[:, 2]))
    np.maximum.at(cum[:, 3], lb, np.maximum(seg[:, 1], seg[:, 3]))
    cum = cum[1:][np.isfinite(cum[1:, 0])]
    return _ChuanBi(pts, wts, cay, cum, dai_ngan)


# ---------------------------------------------------------------- chấm điểm

def _cham(m: _Mau, cb: _ChuanBi, h: int, s: float, tam: np.ndarray, tinh_chinh: bool = True) -> dict[str, Any]:
    """Chấm mẫu m đặt tại tâm `tam`, hướng h, cỡ s: tinh chỉnh vị trí rồi tính độ phủ và nét thừa."""
    M = HUONG[h][2]
    tol = m.tol * s
    q = s * (m.pts @ M.T)
    for _ in range(2 if tinh_chinh else 0):                                 # tinh chỉnh vị trí: dời theo trung bình độ lệch điểm gần nhất
        dd, j = cb.cay.query(tam + q, distance_upper_bound=3 * tol)
        ok = np.isfinite(dd)
        if ok.sum() < 3:
            break
        doi = (cb.pts[j[ok]] - (tam + q)[ok]).mean(axis=0)
        if np.hypot(*doi) < 0.05:
            break
        tam = tam + doi
    dd, _ = cb.cay.query(tam + q, distance_upper_bound=tol)
    phu = float(m.wts[np.isfinite(dd)].sum() / m.dai)
    idx = cb.cay.query_ball_point(tam, s * m.ban_kinh + tol) if phu >= NGUONG_NGHI_PHU else []
    thua = 0.0
    if idx:
        idx = np.asarray(idx)
        Q = (cb.pts[idx] - tam) @ M / s                  # về hệ tọa độ mẫu
        dq, _ = m.cay.query(Q, distance_upper_bound=m.tol)
        la = ~np.isfinite(dq) & m.trong_bao(Q)
        thua = float(cb.wts[idx][la].sum() / (m.dai * s))
    return {"tam": tam, "huong": h, "co": s, "do_phu": phu, "net_thua": thua}


def _phu_nhanh(m: _Mau, cb: _ChuanBi, h: np.ndarray, s: np.ndarray, tam: np.ndarray) -> np.ndarray:
    """Độ phủ thô (không tinh chỉnh vị trí) cho nhiều cặp (hướng, cỡ, tâm) bằng một lần tra cây k-d mỗi khối."""
    Q = np.einsum("kj,hij->hki", m.pts, np.array([M for _, _, M in HUONG]))     # (8, K, 2) mẫu theo từng hướng
    ket = np.zeros(len(h))
    khoi = max(1, 400_000 // max(len(m.pts), 1))
    for a in range(0, len(h), khoi):
        sl = slice(a, a + khoi)
        P = tam[sl, None, :] + s[sl, None, None] * Q[h[sl]]
        dd, _ = cb.cay.query(P.reshape(-1, 2), distance_upper_bound=m.tol * TY_LE_CO[1])
        dung = dd.reshape(P.shape[:2]) <= (m.tol * s[sl])[:, None]
        ket[sl] = (dung * m.wts).sum(axis=1) / m.dai
    return ket


def _ung_vien(m: _Mau, cb: _ChuanBi, vung_tim: tuple[float, float, float, float] | None) -> list[dict[str, Any]]:
    """Chấm mẫu tại mọi cụm ứng viên. Trả danh sách kết quả chấm (chưa lọc trùng)."""
    if cb.cay is None or not len(cb.cum):
        return []
    cum = cb.cum
    cw, ch = cum[:, 2] - cum[:, 0], cum[:, 3] - cum[:, 1]
    tam = np.column_stack([(cum[:, 0] + cum[:, 2]) / 2, (cum[:, 1] + cum[:, 3]) / 2])
    chon = np.ones(len(cum), dtype=bool)
    if vung_tim is not None:
        x0, y0, x1, y1 = vung_tim
        chon = (tam[:, 0] >= x0) & (tam[:, 0] <= x1) & (tam[:, 1] >= y0) & (tam[:, 1] <= y1)
    lon, nho = max(m.rong, m.cao), min(m.rong, m.cao)
    # mỗi ứng viên: (mã cụm, hướng, cỡ, tâm x, tâm y)
    uv: list[tuple[int, int, float, float, float]] = []
    vua_co = np.zeros(len(cum), dtype=bool)
    # 1. cụm vừa cỡ mẫu theo một hướng: đặt tâm mẫu vào tâm cụm
    for h in m.huong:
        w, hh = m.co_theo_huong(h)
        ok = chon & (np.abs(cw - w) <= SAI_SO_CO * w + SAI_SO_CO_PX) & (np.abs(ch - hh) <= SAI_SO_CO * hh + SAI_SO_CO_PX)
        vua_co |= ok
        s = (cw + ch) / (w + hh) if w + hh > 0 else np.ones(len(cum))
        s = np.where((s >= TY_LE_CO[0]) & (s <= TY_LE_CO[1]), s, 1.0)
        uv += [(int(i), h, float(s[i]), float(tam[i, 0]), float(tam[i, 1])) for i in np.flatnonzero(ok)]
    # 2. cụm to hơn mẫu (ký hiệu dính nét ngắn khác): dò trong cụm bằng tương quan trên lưới thô
    to = chon & ~vua_co & (np.minimum(cw, ch) >= 0.8 * nho) & (np.maximum(cw, ch) >= 0.8 * lon) & \
        (cw <= CUM_TOI_DA * lon) & (ch <= CUM_TOI_DA * lon)
    so_nhom = len(cum)                                  # mã nhóm của ứng viên dò trong cụm to
    if to.any():
        g = m.tol
        mau_luoi = []
        for h in m.huong:
            q = m.pts @ HUONG[h][2].T
            qmin = q.min(axis=0)
            ij = np.floor((q - qmin) / g).astype(np.int64)
            T = np.zeros((ij[:, 1].max() + 1, ij[:, 0].max() + 1))
            T[ij[:, 1], ij[:, 0]] = 1.0
            mau_luoi.append((h, T, qmin))
        for i in np.flatnonzero(to):
            x0, y0 = cum[i, 0] - 2 * g, cum[i, 1] - 2 * g
            x1, y1 = cum[i, 2] + 2 * g, cum[i, 3] + 2 * g
            idx = cb.cay.query_ball_point([(x0 + x1) / 2, (y0 + y1) / 2], math.hypot(x1 - x0, y1 - y0) / 2)
            if not idx:
                continue
            p = cb.pts[np.asarray(idx)]
            p = p[(p[:, 0] >= x0) & (p[:, 0] < x1) & (p[:, 1] >= y0) & (p[:, 1] < y1)]
            D = np.zeros((int((y1 - y0) / g) + 1, int((x1 - x0) / g) + 1))
            D[((p[:, 1] - y0) / g).astype(np.int64), ((p[:, 0] - x0) / g).astype(np.int64)] = 1.0
            D = ndimage.binary_dilation(D > 0).astype(float)
            for h, T, qmin in mau_luoi:
                if D.shape[0] < T.shape[0] or D.shape[1] < T.shape[1]:
                    continue
                diem = signal.correlate2d(D, T, mode="valid") / T.sum()
                r_nms = max(1, min(T.shape) // 2)
                dinh = (diem >= ndimage.maximum_filter(diem, size=2 * r_nms + 1) - 1e-9) & (diem >= 0.85 * NGUONG_NGHI_PHU)
                rr, cc = np.nonzero(dinh)
                giu: list[tuple[int, int]] = []
                for k in np.argsort(-diem[rr, cc]):            # đỉnh cao trước, bỏ đỉnh sát nhau (vùng phẳng)
                    if len(giu) >= 3:
                        break
                    if all(abs(rr[k] - a) > r_nms or abs(cc[k] - b) > r_nms for a, b in giu):
                        giu.append((int(rr[k]), int(cc[k])))
                for r, c in giu:                               # nửa ô bù phần làm tròn xuống khi vẽ lưới
                    uv.append((so_nhom + int(i), h, 1.0, x0 + (c + 0.5) * g - qmin[0], y0 + (r + 0.5) * g - qmin[1]))
    if not uv:
        return []
    arr = np.array(uv)
    nhom, hh, ss, tt = arr[:, 0].astype(np.int64), arr[:, 1].astype(np.int64), arr[:, 2], arr[:, 3:5]
    phu = _phu_nhanh(m, cb, hh, ss, tt)
    to_cum = nhom >= len(cum)
    if to_cum.any():
        # vị trí dò trên lưới thô lệch tới một ô (đỉnh tương quan là vùng phẳng, lấy ô đầu nên lệch về phía âm):
        # với 6 chỗ tốt nhất mỗi cụm to, thử thêm các chỗ lân cận cách nửa ô
        g = m.tol
        o = np.lexsort((-phu, nhom))
        hang = np.empty(len(o), dtype=np.int64)
        dau = np.r_[True, nhom[o][1:] != nhom[o][:-1]]
        hang[o] = np.arange(len(o)) - np.maximum.accumulate(np.where(dau, np.arange(len(o)), 0))
        mo = np.flatnonzero(to_cum & (hang < 6) & (phu >= 0.3))
        buoc = (-g / 2, 0, g / 2, g)
        lech = np.array([(dx, dy) for dx in buoc for dy in buoc if dx or dy])
        if len(mo):
            n_hh = np.repeat(hh[mo], len(lech))
            n_tt = (tt[mo][:, None, :] + lech[None]).reshape(-1, 2)
            n_phu = _phu_nhanh(m, cb, n_hh, np.ones(len(n_hh)), n_tt)
            nhom, hh = np.r_[nhom, np.repeat(nhom[mo], len(lech))], np.r_[hh, n_hh]
            ss, tt, phu = np.r_[ss, np.ones(len(n_hh))], np.vstack([tt, n_tt]), np.r_[phu, n_phu]
            to_cum = nhom >= len(cum)
    thu = []
    # cụm vừa cỡ: mỗi cụm một ký hiệu, chỉ chấm kỹ hướng có độ phủ thô tốt nhất
    o = np.lexsort((np.arange(len(phu)), -phu, nhom))
    dau = o[np.r_[True, nhom[o][1:] != nhom[o][:-1]]]
    thu += [int(i) for i in dau if not to_cum[i] and phu[i] >= NGUONG_NGHI_PHU - 0.1]
    # cụm to: có thể chứa hơn một ký hiệu; giữ các chỗ tốt nhất không sát nhau (tối đa 3 chỗ mỗi cụm)
    r_trung = 0.5 * nho
    giu: dict[int, list[int]] = {}
    for i in o:
        if not to_cum[i] or phu[i] < NGUONG_NGHI_PHU - 0.15:
            continue
        ds = giu.setdefault(int(nhom[i]), [])
        if len(ds) < 3 and all(np.hypot(*(tt[i] - tt[j])) > r_trung for j in ds):
            ds.append(int(i))
    thu += [i for ds in giu.values() for i in ds]
    return [_cham(m, cb, int(hh[i]), float(ss[i]), tt[i].copy(), tinh_chinh=bool(to_cum[i] or phu[i] < 0.98))
            for i in thu]


def _loc(m: _Mau, ds: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Phân loại đếm / nghi ngờ, rồi bỏ trùng vị trí (giữ kết quả tốt nhất). Trả (đếm, nghi ngờ)."""
    for k in ds:
        k["diem"] = k["do_phu"] - k["net_thua"]
        if k["do_phu"] >= NGUONG_DEM_PHU and k["net_thua"] <= NGUONG_DEM_THUA:
            k["loai"] = 2
        elif k["do_phu"] >= NGUONG_NGHI_PHU and k["net_thua"] <= NGUONG_NGHI_THUA:
            k["loai"] = 1
        else:
            k["loai"] = 0
    ds = sorted((k for k in ds if k["loai"]), key=lambda k: (-k["loai"], -k["diem"], k["huong"]))
    r_trung = 0.5 * min(m.rong, m.cao) + m.tol
    giu: list[dict[str, Any]] = []
    if ds:
        cay = cKDTree(np.array([k["tam"] for k in ds]))
        bi_an = np.zeros(len(ds), dtype=bool)
        for i, k in enumerate(ds):                     # đã xếp tốt trước: giữ, rồi ẩn các kết quả trùng chỗ
            if not bi_an[i]:
                giu.append(k)
                bi_an[cay.query_ball_point(k["tam"], r_trung)] = True
    return [k for k in giu if k["loai"] == 2], [k for k in giu if k["loai"] == 1]


def _xuat(k: dict[str, Any]) -> dict[str, Any]:
    xoay, lat, _ = HUONG[k["huong"]]
    return {"vi_tri": [round(float(k["tam"][0]), 1), round(float(k["tam"][1]), 1)],
            "do_phu": round(k["do_phu"], 3), "net_thua": round(k["net_thua"], 3),
            "xoay": xoay, "lat": lat, "co": round(k["co"], 3)}


def _dem(m: _Mau, cb: _ChuanBi, vung_tim, loai_tru: list[tuple[float, float, float, float]]) -> dict[str, Any]:
    dem, nghi = _loc(m, _ung_vien(m, cb, vung_tim))
    ket = {"vi_tri": [], "do_tin_cay": [], "chi_tiet": [], "nghi_ngo": [], "nghi_ngo_chi_tiet": [], "loai_tru": []}
    for k in dem:
        x = _xuat(k)
        if any(_trong(x["vi_tri"], v) for v in loai_tru):
            ket["loai_tru"].append(x["vi_tri"])
            continue
        ket["vi_tri"].append(x["vi_tri"])
        ket["do_tin_cay"].append(round(max(0.0, min(1.0, k["diem"])), 3))
        ket["chi_tiet"].append(x)
    for k in nghi:
        x = _xuat(k)
        if any(_trong(x["vi_tri"], v) for v in loai_tru):
            continue
        ly_do = []
        if k["do_phu"] < NGUONG_DEM_PHU:
            ly_do.append(f"thiếu nét: chỉ {k['do_phu']:.0%} nét mẫu có trên bản vẽ")
        if k["net_thua"] > NGUONG_DEM_THUA:
            ly_do.append(f"có nét lạ trong ký hiệu ({k['net_thua']:.0%} chiều dài mẫu)")
        x["ly_do"] = "; ".join(ly_do)
        ket["nghi_ngo"].append(x["vi_tri"])
        ket["nghi_ngo_chi_tiet"].append(x)
    ket["so_luong"] = len(ket["vi_tri"])
    ket["mau"] = {"khung": [round(v, 1) for v in m.khung], "so_net": m.so_net,
                  "kich_thuoc_px": [round(m.rong, 1), round(m.cao, 1)], "dai_net_px": round(m.dai, 1),
                  "so_huong_thu": len(m.huong)}
    ket["vung_loai_tru"] = [[round(v, 1) for v in k] for k in loai_tru]
    ket["_dai"] = m.dai
    return ket


def _vung_loai_tru_mac_dinh(tnv: TrangNetVe, chu_thich: list[dict[str, Any]] | None = None) -> list[tuple]:
    """Khối chú thích và các bảng kẻ ô trên trang."""
    if chu_thich is None:
        chu_thich = doc_chu_thich(tnv)
    vung = {tuple(r["khung_khoi"]) for r in chu_thich}
    vung |= {tuple(b["khung"]) for b in bang.tim_bang(tnv)}
    return sorted(vung)


def dem_ky_hieu(tnv: TrangNetVe, khung_mau: Iterable[float], vung_tim: Iterable[float] | None = None,
                loai_tru: list[Iterable[float]] | None = None) -> dict[str, Any]:
    """Đếm mọi ký hiệu giống ký hiệu mẫu nằm trong `khung_mau` [x0, y0, x1, y1] (px), xét cả 8 hướng.

    `vung_tim`: chỉ đếm trong khung này (mặc định cả trang). `loai_tru`: danh sách khung không đếm; None thì tự
    lấy khối chú thích và các bảng trên trang, [] thì không loại gì.
    Trả {"vi_tri": [[x, y]], "do_tin_cay": [...], "nghi_ngo": [[x, y]], "loai_tru": [[x, y]], "so_luong",
    "chi_tiet" (hướng xoay, lật, độ phủ, nét thừa từng chỗ), "nghi_ngo_chi_tiet" (kèm lý do), "mau", "vung_loai_tru"}.
    Vị trí là tâm hộp bao ký hiệu. Chỗ nghi ngờ KHÔNG được đếm.
    """
    m = _lay_mau(tnv, khung_mau)
    vt = _khung(vung_tim) if vung_tim is not None else None
    lt = _vung_loai_tru_mac_dinh(tnv) if loai_tru is None else [_khung(k) for k in loai_tru]
    ket = _dem(m, _chuan_bi(tnv, [m]), vt, lt)
    ket.pop("_dai")
    return ket


# ---------------------------------------------------------------- bảng chú thích

_TIEU_DE = re.compile(r"^(bang\s+)?(chu\s*thich|ky\s*hieu|legend)\b")


def _la_tieu_de(text: str) -> bool:
    t = khong_dau(text).strip()
    return bool(_TIEU_DE.search(t)) and not re.search(r":\s*\S", t) and "ban ve" not in t and len(t.split()) <= 8


def _la_o_vat_lieu(seg: np.ndarray, cao_chu: float) -> bool:
    """Ô mẫu vật liệu (ô lớn chứa gạch chéo): to so với chữ và có từ 4 nét song song trở lên."""
    w = seg[:, [0, 2]].max() - seg[:, [0, 2]].min()
    h = seg[:, [1, 3]].max() - seg[:, [1, 3]].min()
    if not (w > 3 * cao_chu and h > 2 * cao_chu):
        return False
    dx, dy = seg[:, 2] - seg[:, 0], seg[:, 3] - seg[:, 1]
    dai = np.hypot(dx, dy) >= 0.3 * min(w, h)
    if dai.sum() < 4:
        return False
    goc = np.round(np.degrees(np.arctan2(dy[dai], dx[dai])) % 180 / 5).astype(int) % 36
    return np.bincount(goc).max() >= 4


def _nhom_theo_x(seg: np.ndarray, khe: float) -> np.ndarray:
    """Mặt nạ các đoạn thuộc nhóm (theo phương ngang) nằm sát bên phải nhất."""
    a, b = np.minimum(seg[:, 0], seg[:, 2]), np.maximum(seg[:, 0], seg[:, 2])
    o = np.argsort(a)
    chay = np.maximum.accumulate(b[o])
    moi = np.r_[True, a[o][1:] > chay[:-1] + khe]
    ma = np.empty(len(seg), dtype=np.int64)
    ma[o] = np.cumsum(moi) - 1
    return ma == ma.max()


def _doc_dong(tnv: TrangNetVe, dong: list[dict[str, Any]], trai: float, tren: float, duoi: float,
              tieu_de: str | None, khoi: list[float] | None) -> list[dict[str, Any]]:
    """Mỗi dòng chữ chú thích: lấy cụm nét ngay bên trái làm ký hiệu."""
    if not dong:
        return []
    cy = [(d["y0"] + d["y1"]) / 2 for d in dong]
    ket: list[dict[str, Any]] = []
    for i, d in enumerate(dong):
        cao = max(d["y1"] - d["y0"], 1.0)
        nua = (cy[1] - cy[0]) / 2 if len(dong) > 1 else 1.5 * cao
        y_a = (cy[i - 1] + cy[i]) / 2 if i > 0 else max(tren, cy[i] - nua)
        y_b = (cy[i] + cy[i + 1]) / 2 if i + 1 < len(dong) else min(duoi, cy[i] + nua)
        chon = tnv.trong_khung((trai, y_a, d["x0"] - 0.5, y_b), ca_doan=True)
        seg = tnv.doan[chon]
        if not len(seg):
            if ket and d["y0"] - ket[-1]["khung_chu"][3] < 1.5 * cao:      # dòng mô tả viết tiếp
                ket[-1]["ten"] += " " + unicodedata.normalize("NFC", d["text"])
                ket[-1]["khung_chu"][2] = max(ket[-1]["khung_chu"][2], round(d["x1"], 1))
                ket[-1]["khung_chu"][3] = round(d["y1"], 1)
            continue
        seg = seg[_nhom_theo_x(seg, 1.5 * cao)]
        if _la_o_vat_lieu(seg, cao):
            continue                                   # chú thích vật liệu sàn: để công cụ vật liệu xử lý
        x0, x1 = seg[:, [0, 2]].min(), seg[:, [0, 2]].max()
        y0, y1 = seg[:, [1, 3]].min(), seg[:, [1, 3]].max()
        x0, x1, y0, y1 = float(x0), float(x1), float(y0), float(y1)
        dem = max(1.5, 0.1 * max(x1 - x0, y1 - y0))
        ket.append({"ten": unicodedata.normalize("NFC", d["text"]).strip(),
                    "khung_ky_hieu": [round(x0 - dem, 1), round(y0 - dem, 1), round(x1 + dem, 1), round(y1 + dem, 1)],
                    "khung_chu": [round(d["x0"], 1), round(d["y0"], 1), round(d["x1"], 1), round(d["y1"], 1)],
                    "so_net": int(len(seg)), "tieu_de": tieu_de})
    if ket:
        if khoi is None:
            xs = [v for r in ket for v in (r["khung_ky_hieu"][0], r["khung_chu"][2])]
            ys = [v for r in ket for v in (r["khung_ky_hieu"][1], r["khung_ky_hieu"][3], r["khung_chu"][1], r["khung_chu"][3])]
            khoi = [min(xs), min(ys + [tren]), max(xs), max(ys)]
        for r in ket:
            r["khung_khoi"] = [round(v, 1) for v in khoi]
    return ket


def doc_chu_thich(tnv: TrangNetVe, khung: Iterable[float] | None = None) -> list[dict[str, Any]]:
    """Đọc bảng chú thích ký hiệu: [{"ten", "khung_ky_hieu", "khung_chu", "so_net", "tieu_de", "khung_khoi"}].

    Tự tìm khối có tiêu đề "CHÚ THÍCH", "KÝ HIỆU", "BẢNG KÝ HIỆU", "LEGEND" (hoặc dùng `khung` người dùng chỉ);
    mỗi dòng chữ bên dưới là một mục, ký hiệu là cụm nét ngay bên trái chữ. Bỏ qua dòng chú thích vật liệu
    sàn (bên trái là ô gạch chéo lớn) và tiêu đề nằm trong bảng kẻ ô. `khung_khoi` là vùng cả khối (để loại trừ).
    """
    dong = tnv.dong_chu()
    if khung is not None:
        k = _khung(khung)
        trong = [d for d in dong if d["x0"] >= k[0] and d["x1"] <= k[2] and d["y0"] >= k[1] and d["y1"] <= k[3]
                 and not _la_tieu_de(d["text"])]
        return _doc_dong(tnv, trong, k[0], k[1], k[3], None, list(k))

    bang_khung = [b["khung"] for b in bang.tim_bang(tnv)]

    def trong_bang(d: dict[str, Any]) -> bool:
        return any(_trong(((d["x0"] + d["x1"]) / 2, (d["y0"] + d["y1"]) / 2), b) for b in bang_khung)

    ket: list[dict[str, Any]] = []
    for td in dong:
        if not _la_tieu_de(td["text"]) or trong_bang(td):
            continue
        h = max(td["y1"] - td["y0"], 1.0)
        ung = sorted((d for d in dong if d["y0"] >= td["y1"] - 1 and td["x0"] - 2 * h <= d["x0"] <= td["x0"] + 15 * h
                      and d is not td and not trong_bang(d)), key=lambda d: d["y0"])
        cac_dong: list[dict[str, Any]] = []
        day = td["y1"]
        for d in ung:
            cao = max(d["y1"] - d["y0"], 1.0)
            buoc = (cac_dong[-1]["y0"] - cac_dong[-2]["y0"]) if len(cac_dong) >= 2 else 4 * cao
            if d["y0"] - day > max(4 * cao, 1.5 * buoc) or _la_tieu_de(d["text"]):
                break
            cac_dong.append(d)
            day = d["y1"]
        if not cac_dong:
            continue
        x_ref = float(np.median([d["x0"] for d in cac_dong]))
        cac_dong = [d for d in cac_dong if abs(d["x0"] - x_ref) <= 2 * max(d["y1"] - d["y0"], 1.0)]
        trai = min(td["x0"], min(d["x0"] for d in cac_dong)) - 3 * h
        khoi = _doc_dong(tnv, cac_dong, trai, td["y1"], day + 4 * h, unicodedata.normalize("NFC", td["text"]), None)
        if khoi:                                        # vùng khối gồm cả dòng tiêu đề, nới thêm nửa cỡ chữ
            k = khoi[0]["khung_khoi"]
            k = [round(v, 1) for v in (min(k[0], td["x0"]) - h / 2, min(k[1], td["y0"]) - h / 2,
                                       max(k[2], td["x1"]) + h / 2, max(k[3], td["y1"]) + h / 2)]
            for r in khoi:
                r["khung_khoi"] = k
        ket += khoi
    return ket


def dem_theo_chu_thich(tnv: TrangNetVe, khung_chu_thich: Iterable[float] | None = None,
                       vung_tim: Iterable[float] | None = None) -> list[dict[str, Any]]:
    """Đếm ký hiệu cho mọi dòng của bảng chú thích trên trang.

    Mỗi phần tử: {"ten", "so_luong", "vi_tri", "do_tin_cay", "nghi_ngo", "loai_tru", "chi_tiet",
    "nghi_ngo_chi_tiet", "phan_xu", "khung_ky_hieu", "khung_chu", "mau"}. Một chỗ khớp nhiều mẫu (mẫu này
    nằm trong mẫu kia, vd đèn có dấu X và vòng tròn trơn) thì mẫu nhiều nét hơn thắng; `phan_xu` ghi rõ
    chỗ nào, mẫu nào thắng (mẫu nhiều nét hơn chỉ thua khi chính nó thiếu nét ở chỗ đó). Không có bảng chú thích thì trả [] (hãy chỉ khung chú thích hoặc kéo khung mẫu).
    """
    rows = doc_chu_thich(tnv, khung_chu_thich)
    if not rows:
        return []
    vt = _khung(vung_tim) if vung_tim is not None else None
    lt = _vung_loai_tru_mac_dinh(tnv, rows)
    maus = [_lay_mau(tnv, r["khung_ky_hieu"]) for r in rows]
    cb = _chuan_bi(tnv, maus)
    kq = []
    for r, m in zip(rows, maus):
        k = _dem(m, cb, vt, lt)
        kq.append({"ten": r["ten"], "khung_ky_hieu": r["khung_ky_hieu"], "khung_chu": r["khung_chu"], **k,
                   "phan_xu": []})
    # phân xử: một chỗ được nhiều mẫu đếm -> mẫu nhiều nét (dài nét) hơn thắng
    diem = [(i, j, np.array(p), kq[i]["_dai"], kq[i]["chi_tiet"][j]["do_phu"], min(maus[i].rong, maus[i].cao))
            for i in range(len(kq)) for j, p in enumerate(kq[i]["vi_tri"])]
    bo: set[tuple[int, int]] = set()
    cap = []
    if diem:
        r_max = 0.5 * max(d[5] for d in diem)
        cap = sorted(cKDTree(np.array([d[2] for d in diem])).query_pairs(r_max))
    for a, b in cap:
        ia, ja, pa, da, ta, na = diem[a]
        ib, jb, pb, db, tb, nb = diem[b]
        if ia == ib or np.hypot(*(pa - pb)) > 0.5 * min(na, nb):
            continue
        # mẫu nhiều nét hơn thắng, trừ khi nó thiếu nét rõ hơn mẫu kia (chỗ này thật ra là ký hiệu nhỏ)
        a_thang = (da >= db) if abs(ta - tb) <= 0.02 else (ta > tb)
        thang, thua = (diem[a], diem[b]) if a_thang else (diem[b], diem[a])
        bo.add((thua[0], thua[1]))
        nho_hon = kq[thua[0]]["ten"] if thua[3] <= thang[3] else kq[thang[0]]["ten"]
        lon_hon = kq[thang[0]]["ten"] if nho_hon == kq[thua[0]]["ten"] else kq[thua[0]]["ten"]
        ly_do = ("giữ mẫu nhiều nét hơn" if thang[3] >= thua[3] else
                 f"mẫu '{lon_hon}' thiếu nét ở đây (độ phủ {thua[4]:.0%}) nên giữ mẫu '{nho_hon}'")
        ghi = {"vi_tri": kq[thua[0]]["vi_tri"][thua[1]], "thang": kq[thang[0]]["ten"], "thua": kq[thua[0]]["ten"],
               "ly_do": f"Chỗ này khớp cả hai mẫu (mẫu '{nho_hon}' nằm trong mẫu '{lon_hon}'); {ly_do}."}
        kq[thang[0]]["phan_xu"].append(ghi)
        kq[thua[0]]["phan_xu"].append(ghi)
    for i, k in enumerate(kq):
        giu = [j for j in range(len(k["vi_tri"])) if (i, j) not in bo]
        for ten in ("vi_tri", "do_tin_cay", "chi_tiet"):
            k[ten] = [k[ten][j] for j in giu]
        k["so_luong"] = len(k["vi_tri"])
    # chỗ nghi ngờ nằm trong một ký hiệu đã được đếm (của bất kỳ mẫu nào) thì không còn nghi ngờ
    hop = []                                            # (x, y, nửa rộng, nửa cao) từng ký hiệu đã đếm
    for i, k in enumerate(kq):
        for c in k["chi_tiet"]:
            w, h = (maus[i].rong, maus[i].cao) if c["xoay"] % 180 == 0 else (maus[i].cao, maus[i].rong)
            hop.append((*c["vi_tri"], w * c["co"] / 2 + maus[i].tol, h * c["co"] / 2 + maus[i].tol))
    hop_arr = np.array(hop).reshape(-1, 4)
    for i, k in enumerate(kq):
        giu = list(range(len(k["nghi_ngo"])))
        if len(hop_arr) and k["nghi_ngo"]:
            P = np.array(k["nghi_ngo"])
            cay = cKDTree(hop_arr[:, :2])
            r = float(np.hypot(hop_arr[:, 2], hop_arr[:, 3]).max())
            giu = [j for j in giu if not any(abs(P[j, 0] - hop_arr[n, 0]) <= hop_arr[n, 2]
                                             and abs(P[j, 1] - hop_arr[n, 1]) <= hop_arr[n, 3]
                                             for n in cay.query_ball_point(P[j], r))]
        k["nghi_ngo"] = [k["nghi_ngo"][j] for j in giu]
        k["nghi_ngo_chi_tiet"] = [k["nghi_ngo_chi_tiet"][j] for j in giu]
        k.pop("_dai")
    return kq
