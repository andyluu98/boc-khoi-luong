"""Tìm phòng và diện tích phòng bằng tô loang trên lưới raster của nét tường (PDF xuất từ CAD).

Cách làm (tự viết):
1. Chọn nét tường theo độ dày: bỏ nét mảnh (gạch chéo vật liệu, ký hiệu, kích thước). Ngưỡng tự
   chọn là nhóm độ dày dày nhất có tổng chiều dài đáng kể; người dùng ép được bằng `day_toi_thieu_px`.
2. Đóng khe cửa: đoạn từ bản lề tới điểm đóng của từng cánh (mặt tường phía mở), và một đoạn song
   song ở mặt tường bên kia nếu thấy nét má cửa vuông góc tại bản lề.
3. Vẽ các nét lên lưới, nong 1 ô để bịt khe hở nhỏ, gán nhãn vùng trống (liên thông 4 hướng).
4. Vùng chứa điểm bấm: chạm mép lưới hoặc quá lớn thì là phòng hở (`ro_ri`), không trả số.
5. Dò biên vùng (đã nong về tới tim nét tường), đơn giản hóa Douglas-Peucker, rồi bám từng cạnh vào
   nét tường song song gần nhất để diện tích khớp hình học thật thay vì bậc thang của lưới.
"""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
from scipy import ndimage

from . import cua as _cua
from .net_ve import khong_dau

TY_LE_DAI_TUONG = 0.03         # nhóm nét tường phải chiếm ít nhất 3% tổng chiều dài nét
DIEN_TICH_MIN_M2 = 1.0
DIEN_TICH_MAX_M2 = 500.0
SO_O_TOI_DA = 20_000_000       # số ô lưới tối đa cho cả trang

_CHU_THU_THUAT = re.compile(
    r"cong trinh|ten ban ve|ky hieu|ty le|chu thich|bang|ghi chu|ngay|nguoi|kiem tra|chu tri|thiet ke|"
    r"mat bang|mat cat|mat dung|chi tiet|legend|scale|title")
_CHU_DIEN_TICH = re.compile(r"(?:^|\b)(?:s|dt|dien tich)\s*[=:]?\s*(\d+(?:[.,]\d+)*)\s*m\s*(?:2|²)?", re.I)


# ---------------------------------------------------------------- chọn nét tường

def nguong_tuong(tnv) -> float:
    """Độ dày nét (px) tối thiểu của nét tường, tự chọn theo phân bố độ dày nhân chiều dài."""
    if tnv.so_doan == 0:
        return 0.0
    w = np.round(tnv.rong_net, 3)
    dai = tnv.do_dai()
    tong = float(dai.sum()) or 1.0
    for u in np.unique(w)[::-1]:
        if dai[w == u].sum() >= TY_LE_DAI_TUONG * tong:
            return float(u)
    return float(w.min())


def _doan_dong_cua(tnv, ds_cua: list[dict[str, Any]], mask_tuong: np.ndarray) -> np.ndarray:
    """Các đoạn đóng khe cửa (N, 4) px."""
    tuong = tnv.doan[mask_tuong]
    out = []
    for c in _cua.cac_canh(ds_cua):
        h, dd, mo = (np.asarray(c[k], dtype=float) for k in ("ban_le", "dau_dong", "dau_mo"))
        out.append([*h, *dd])
        u = dd - h
        r = float(np.hypot(*u)) or 1.0
        u /= r
        # nét má cửa: đoạn tường có một đầu tại bản lề, vuông góc khe, hướng ngược phía lá cửa mở
        tol = max(1.5, 0.03 * r)
        tot = None
        for p, q in ((tuong[:, 0:2], tuong[:, 2:4]), (tuong[:, 2:4], tuong[:, 0:2])):
            gan = np.hypot(*(p - h).T) <= tol
            for k in np.nonzero(gan)[0]:
                v = q[k] - h
                L = float(np.hypot(*v))
                if L < 0.02 * r or L > r or abs(v @ u) > 0.1 * L or v @ (mo - h) >= 0:
                    continue
                if tot is None or L < float(np.hypot(*tot)):
                    tot = v
        if tot is not None:
            out.append([*(h + tot), *(dd + tot)])
    return np.asarray(out, dtype=float).reshape(-1, 4)


class _MatBang:
    """Lưới nhãn vùng trống của cả trang (tính một lần, dùng cho nhiều điểm bấm)."""

    def __init__(self, tnv, cua: list[dict[str, Any]] | None, day_toi_thieu_px: float | None, m_moi_px: float | None):
        self.tnv = tnv
        self.nguong = float(day_toi_thieu_px) if day_toi_thieu_px is not None else nguong_tuong(tnv)
        mask = tnv.rong_net >= self.nguong - 1e-6
        if cua is None:
            cua = _cua.tim_cua(tnv, m_moi_px)
        self.cua = cua
        dong = _doan_dong_cua(tnv, cua, mask)
        self.so_doan_dong = len(dong)
        self.doan = np.vstack([tnv.doan[mask], dong]) if len(dong) else tnv.doan[mask]
        self.o = max(0.5, math.sqrt(tnv.rong_px * tnv.cao_px / SO_O_TOI_DA))
        self.goc = (0.0, 0.0)
        rows, cols = int(math.ceil(tnv.cao_px / self.o)), int(math.ceil(tnv.rong_px / self.o))
        from .net_ve import ve_doan_len_luoi

        tuong = np.zeros((rows, cols), dtype=bool)
        if len(self.doan):
            ve_doan_len_luoi(tuong, self.doan, self.goc, self.o)
        tuong = ndimage.binary_dilation(tuong)          # bịt khe hở nhỏ giữa các nét
        self.tuong = tuong
        self.nhan, _ = ndimage.label(~tuong)
        vien = np.concatenate([self.nhan[0], self.nhan[-1], self.nhan[:, 0], self.nhan[:, -1]])
        self.cham_mep = set(np.unique(vien[vien > 0]).tolist())
        self.vung = ndimage.find_objects(self.nhan)

    def nhan_tai(self, x: float, y: float, ban_kinh_o: int = 6) -> int:
        """Nhãn vùng trống tại điểm (px); điểm rơi trên nét thì lấy ô trống gần nhất."""
        r, c = int(y // self.o), int(x // self.o)
        rows, cols = self.nhan.shape
        if not (0 <= r < rows and 0 <= c < cols):
            return 0
        if self.nhan[r, c]:
            return int(self.nhan[r, c])
        r0, r1, c0, c1 = max(0, r - ban_kinh_o), min(rows, r + ban_kinh_o + 1), max(0, c - ban_kinh_o), min(cols, c + ban_kinh_o + 1)
        o = self.nhan[r0:r1, c0:c1]
        rr, cc = np.nonzero(o)
        if not len(rr):
            return 0
        k = int(np.argmin((rr + r0 - r) ** 2 + (cc + c0 - c) ** 2))
        return int(o[rr[k], cc[k]])

    def phong(self, nhan: int, m_moi_px: float | None, dien_tich_max_m2: float) -> dict[str, Any]:
        if nhan <= 0:
            return _loi("Điểm bấm nằm ngoài trang hoặc giữa vùng toàn nét vẽ.")
        if nhan in self.cham_mep:
            return _loi("Vùng tô tràn ra mép trang: phòng hở (khe cửa chưa đóng hoặc tường không kín). "
                        "Hãy đo tay hoặc kiểm tra cửa, độ dày nét tường.", ro_ri=True)
        sl = self.vung[nhan - 1]
        m = 4
        r0, c0 = max(0, sl[0].start - m), max(0, sl[1].start - m)
        r1, c1 = min(self.nhan.shape[0], sl[0].stop + m), min(self.nhan.shape[1], sl[1].stop + m)
        R = self.nhan[r0:r1, c0:c1] == nhan
        o = self.o
        so_o = int(R.sum())
        if m_moi_px and so_o * (o * m_moi_px) ** 2 > dien_tich_max_m2:
            return _loi(f"Vùng tô quá lớn (trên {dien_tich_max_m2:g} m2): phòng hở hoặc đang tô ra ngoài nhà.", ro_ri=True)
        if not m_moi_px and so_o * o * o > 0.4 * self.tnv.rong_px * self.tnv.cao_px:
            return _loi("Vùng tô chiếm gần hết trang: phòng hở.", ro_ri=True)
        # nong 2 ô: biên vùng về tới tim nét tường
        D = ndimage.binary_dilation(R, structure=np.ones((3, 3), bool), iterations=2)
        Df = ndimage.binary_fill_holes(D)
        lo = int((Df & ~D).sum())
        bien = _do_bien(Df)
        pts = np.column_stack([c0 + bien[:, 1] + 0.5, r0 + bien[:, 0] + 0.5]) * o
        pts = _douglas_peucker_kin(pts, 1.5 * o)
        pts = _bam_canh(pts, self.doan, o)
        dt_px2 = max(0.0, _dien_tich(pts) - lo * o * o)
        cv_px = float(np.hypot(*np.diff(np.vstack([pts, pts[:1]]), axis=0).T).sum())
        kq = {"da_giac": [[round(float(x), 2), round(float(y), 2)] for x, y in pts],
              "dien_tich_px2": round(dt_px2, 1), "chu_vi_px": round(cv_px, 2),
              "dien_tich_m2": round(dt_px2 * m_moi_px ** 2, 3) if m_moi_px else None,
              "chu_vi_m": round(cv_px * m_moi_px, 3) if m_moi_px else None,
              "ro_ri": False, "nhan": nhan, "nguong_day_px": self.nguong, "so_doan_dong_cua": self.so_doan_dong}
        if lo:
            kq["dien_tich_lo_px2"] = round(lo * o * o, 1)
        if m_moi_px and dt_px2 * m_moi_px ** 2 < DIEN_TICH_MIN_M2:
            kq["canh_bao"] = ("Vùng rất nhỏ: có thể đang bấm vào ô giữa các nét gạch chéo (nét mảnh bị tính là tường). "
                              "Thử đặt day_toi_thieu_px lớn hơn.")
        return kq


def _loi(ly_do: str, ro_ri: bool = False) -> dict[str, Any]:
    return {"da_giac": None, "dien_tich_px2": None, "dien_tich_m2": None, "chu_vi_m": None, "ro_ri": ro_ri, "loi": ly_do}


# ---------------------------------------------------------------- hình học

def _do_bien(mask: np.ndarray) -> np.ndarray:
    """Dò biên ngoài (Moore, 8 láng giềng, theo chiều kim đồng hồ). Trả (K, 2) [hàng, cột]."""
    m = np.pad(mask, 1)
    rr, cc = np.nonzero(m)
    if not len(rr):
        return np.zeros((0, 2))
    k = int(np.lexsort((cc, rr))[0])
    bat_dau = (int(rr[k]), int(cc[k]))
    huong = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]   # B, ĐB, Đ, ĐN, N, TN, T, TB
    cur, lui = bat_dau, 6
    out = [cur]
    buoc_dau = None
    for _ in range(4 * m.size):
        for i in range(8):
            d = (lui + 1 + i) % 8
            nx = (cur[0] + huong[d][0], cur[1] + huong[d][1])
            if m[nx]:
                break
        else:
            break                                  # một ô đơn lẻ
        if cur == bat_dau and buoc_dau is not None and nx == buoc_dau:
            break
        if buoc_dau is None:
            buoc_dau = nx
        lui = (d + 6) % 8 if d % 2 == 0 else (d + 5) % 8
        cur = nx
        out.append(cur)
    if len(out) > 1 and out[-1] == bat_dau:
        out.pop()
    return np.asarray(out, dtype=float) - 1


def _dp(pts: np.ndarray, eps: float) -> np.ndarray:
    """Douglas-Peucker cho đường hở (giữ hai đầu), không đệ quy."""
    n = len(pts)
    if n < 3:
        return pts
    giu = np.zeros(n, bool)
    giu[0] = giu[-1] = True
    ngan = [(0, n - 1)]
    while ngan:
        a, b = ngan.pop()
        if b - a < 2:
            continue
        p, q = pts[a], pts[b]
        v = q - p
        L = math.hypot(*v)
        s = pts[a + 1:b] - p
        d = np.abs(s[:, 0] * v[1] - s[:, 1] * v[0]) / L if L > 1e-12 else np.hypot(*s.T)
        k = int(np.argmax(d))
        if d[k] > eps:
            giu[a + 1 + k] = True
            ngan += [(a, a + 1 + k), (a + 1 + k, b)]
    return pts[giu]


def _douglas_peucker_kin(pts: np.ndarray, eps: float) -> np.ndarray:
    """Douglas-Peucker cho đa giác kín: cắt ở hai điểm xa nhau rồi đơn giản từng nửa."""
    if len(pts) < 4:
        return pts
    i = int(np.argmax(np.hypot(*(pts - pts[0]).T)))
    a = _dp(pts[: i + 1], eps)
    b = _dp(np.vstack([pts[i:], pts[:1]]), eps)
    out = np.vstack([a[:-1], b[:-1]])
    # bỏ đỉnh gần thẳng hàng ở chỗ nối
    keep = []
    for k in range(len(out)):
        p, q, r = out[k - 1], out[k], out[(k + 1) % len(out)]
        v = r - p
        L = math.hypot(*v)
        if L > 1e-9 and abs((q - p)[0] * v[1] - (q - p)[1] * v[0]) / L <= eps * 0.5:
            continue
        keep.append(k)
    return out[keep] if len(keep) >= 3 else out


def _bam_canh(pts: np.ndarray, doan: np.ndarray, o: float) -> np.ndarray:
    """Bám từng cạnh đa giác vào nét tường song song gần nhất (trong vài ô), rồi lấy giao các cạnh liên tiếp."""
    n = len(pts)
    if n < 3 or not len(doan):
        return pts
    lo, hi = pts.min(0) - 6 * o - 2, pts.max(0) + 6 * o + 2
    d = doan[(np.maximum(doan[:, 0], doan[:, 2]) >= lo[0]) & (np.minimum(doan[:, 0], doan[:, 2]) <= hi[0]) &
             (np.maximum(doan[:, 1], doan[:, 3]) >= lo[1]) & (np.minimum(doan[:, 1], doan[:, 3]) <= hi[1])]
    if not len(d):
        return pts
    a, b = d[:, 0:2], d[:, 2:4]
    v = b - a
    Lv = np.hypot(*v.T)
    ok = Lv > 1e-9
    a, v, Lv = a[ok], v[ok] / Lv[ok, None], Lv[ok]
    nguong = 2.5 * o + 1.0
    duong = []                                     # mỗi cạnh: (điểm, hướng đơn vị, đã bám, độ dài)
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        u = q - p
        L = math.hypot(*u)
        if L < 1e-9:
            duong.append((p, np.array([1.0, 0.0]), False, 0.0))
            continue
        u = u / L
        if L < 3 * o:
            duong.append((p, u, False, L))
            continue
        song_song = np.abs(u[0] * v[:, 1] - u[1] * v[:, 0]) < math.sin(math.radians(3))
        mid = (p + q) / 2
        w = mid - a
        kc = np.abs(w[:, 0] * v[:, 1] - w[:, 1] * v[:, 0])
        # đoạn tường phải phủ phần lớn cạnh khi chiếu lên phương cạnh
        t0 = (a - p) @ u
        t1 = (a + v * Lv[:, None] - p) @ u
        phu = np.minimum(np.maximum(t0, t1), L) - np.maximum(np.minimum(t0, t1), 0)
        chon = song_song & (kc <= nguong) & (phu >= 0.3 * L)
        if chon.any():
            k = np.nonzero(chon)[0][int(np.argmin(kc[chon]))]
            duong.append((a[k], v[k], True, L))
        else:
            duong.append((p, u, False, L))
    # cạnh ngắn không bám được nằm giữa hai cạnh đã bám (góc nhọn bị lưới cắt vát): bỏ
    ngan = 6 * o + 4
    giu = [not (not duong[i][2] and duong[i][3] < ngan and duong[i - 1][2] and duong[(i + 1) % n][2]
                and _giao(duong[i - 1], duong[(i + 1) % n]) is not None) for i in range(n)]
    if sum(giu) < 3:
        giu = [True] * n
    ds = [i for i in range(n) if giu[i]]
    out = []
    for j, i in enumerate(ds):
        truoc = ds[j - 1]
        x = _giao(duong[truoc], duong[i])
        han = 3 * o + 2 if truoc == (i - 1) % n else ngan + 3 * o + 2
        out.append(x if x is not None and math.hypot(*(x - pts[i])) <= han else pts[i])
    return np.asarray(out)


def _giao(d1, d2) -> np.ndarray | None:
    """Giao hai đường (điểm, hướng); None khi gần song song (dưới 10 độ)."""
    p1, u1, p2, u2 = d1[0], d1[1], d2[0], d2[1]
    det = u1[0] * (-u2[1]) - u1[1] * (-u2[0])
    if abs(det) < math.sin(math.radians(10)):
        return None
    s = ((p2 - p1)[0] * (-u2[1]) - (p2 - p1)[1] * (-u2[0])) / det
    return p1 + s * u1


def _dien_tich(pts: np.ndarray) -> float:
    x, y = pts[:, 0], pts[:, 1]
    return abs(float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))) / 2


def trong_da_giac(diem: np.ndarray, da_giac) -> np.ndarray:
    """Mặt nạ các điểm (N, 2) nằm trong đa giác (quy tắc tia chẵn lẻ, numpy)."""
    p = np.asarray(diem, dtype=float).reshape(-1, 2)
    g = np.asarray(da_giac, dtype=float)
    x, y = p[:, 0], p[:, 1]
    trong = np.zeros(len(p), bool)
    for (x1, y1), (x2, y2) in zip(g, np.roll(g, -1, axis=0)):
        cat = (y1 > y) != (y2 > y)
        xt = x1 + (y - y1) * (x2 - x1) / ((y2 - y1) if y2 != y1 else 1e-12)
        trong ^= cat & (x < xt)
    return trong


# ---------------------------------------------------------------- API

def tim_phong(tnv, diem, m_moi_px: float | None = None, cua: list[dict[str, Any]] | None = None,
              day_toi_thieu_px: float | None = None, dien_tich_max_m2: float = DIEN_TICH_MAX_M2) -> dict[str, Any]:
    """Bấm một điểm [x, y] (px) trong phòng: đa giác và diện tích phòng.

    Trả {"da_giac": [[x, y]...] (px, đã đơn giản hóa), "dien_tich_px2", "dien_tich_m2", "chu_vi_m",
    "ro_ri": bool, ...}. Phòng hở (tô tràn ra mép trang hoặc quá lớn): ro_ri=True, "loi" ghi lý do,
    không trả số. `cua` None thì tự tìm cửa để đóng khe; `day_toi_thieu_px` ép độ dày nét tường tối thiểu.
    """
    if tnv.la_ban_scan:
        return _loi("Trang là bản scan (chỉ có ảnh): không tô loang được, hãy đo tay.")
    x, y = float(diem[0]), float(diem[1])
    mb = _MatBang(tnv, cua, day_toi_thieu_px, m_moi_px)
    kq = mb.phong(mb.nhan_tai(x, y), m_moi_px, dien_tich_max_m2)
    kq["diem"] = [x, y]
    kq.pop("nhan", None)
    return kq


def doc_so_dien_tich(text: str) -> float | None:
    """'S = 23,38 m2' -> 23.38; 'DT: 23.4m²' -> 23.4. Không có thì None."""
    m = _CHU_DIEN_TICH.search(khong_dau(text))
    if not m:
        return None
    s = m.group(1)
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def tim_phong_theo_nhan(tnv, m_moi_px: float | None, cua: list[dict[str, Any]] | None = None,
                        day_toi_thieu_px: float | None = None,
                        dien_tich_min_m2: float = DIEN_TICH_MIN_M2, dien_tich_max_m2: float = DIEN_TICH_MAX_M2,
                        bo_qua: list | None = None) -> list[dict[str, Any]]:
    """Tìm mọi phòng theo dòng chữ tên phòng. Trả danh sách phòng kín hợp lệ:
    {"ten", "vi_tri_nhan", "da_giac", "dien_tich_m2", ..., "dien_tich_ghi_m2", "chenh_lech_phan_tram"}.

    Mỗi dòng chữ là một điểm bấm; các dòng rơi vào cùng một vùng được gộp. Dòng diện tích ghi
    ("S = 23,38 m2", "DT: 23.4m²") trong phòng dùng để so. Vùng hở, vùng ngoài khoảng
    [dien_tich_min_m2, dien_tich_max_m2] bị bỏ; truyền list vào `bo_qua` để nhận danh sách bị bỏ kèm lý do.
    """
    if tnv.la_ban_scan:
        return []
    mb = _MatBang(tnv, cua, day_toi_thieu_px, m_moi_px)
    ten_theo_nhan: dict[int, list[dict[str, Any]]] = {}
    dt_theo_nhan: dict[int, list[float]] = {}
    for d in tnv.dong_chu():
        text = d["text"].strip()
        kd = khong_dau(text)
        cx, cy = (d["x0"] + d["x1"]) / 2, (d["y0"] + d["y1"]) / 2
        so = doc_so_dien_tich(text)
        if so is not None:
            nh = mb.nhan_tai(cx, cy)
            if nh:
                dt_theo_nhan.setdefault(nh, []).append(so)
            continue
        if len(re.findall(r"[a-z]", kd)) < 2 or len(text) > 40 or _CHU_THU_THUAT.search(kd):
            continue
        nh = mb.nhan_tai(cx, cy)
        if nh:
            ten_theo_nhan.setdefault(nh, []).append({"text": text, "vi_tri": [round(cx, 2), round(cy, 2)]})
    ket_qua = []
    for nh, ds_ten in ten_theo_nhan.items():
        kq = mb.phong(nh, m_moi_px, dien_tich_max_m2)
        ten = ds_ten[0]["text"]
        if kq.get("ro_ri") or kq.get("dien_tich_px2") is None:
            if bo_qua is not None:
                bo_qua.append({"ten": [t["text"] for t in ds_ten], "ly_do": kq.get("loi")})
            continue
        if m_moi_px and kq["dien_tich_m2"] < dien_tich_min_m2:
            if bo_qua is not None:
                bo_qua.append({"ten": [t["text"] for t in ds_ten], "ly_do": f"Vùng nhỏ hơn {dien_tich_min_m2:g} m2."})
            continue
        kq.pop("nhan", None)
        kq = {"ten": ten, "vi_tri_nhan": ds_ten[0]["vi_tri"], **kq}
        if len(ds_ten) > 1:
            kq["cac_ten"] = [t["text"] for t in ds_ten]
            kq["canh_bao"] = ("Vùng có nhiều tên phòng: có thể khe cửa giữa các phòng chưa được đóng "
                              "(không thấy cung mở cửa) hoặc đây là các phòng thông nhau.")
        ghi = dt_theo_nhan.get(nh)
        if ghi:
            kq["dien_tich_ghi_m2"] = ghi[0]
            if m_moi_px and ghi[0] > 0:
                kq["chenh_lech_phan_tram"] = round((kq["dien_tich_m2"] - ghi[0]) / ghi[0] * 100, 2)
        ket_qua.append(kq)
    ket_qua.sort(key=lambda p: (p["vi_tri_nhan"][1], p["vi_tri_nhan"][0]))
    return ket_qua
