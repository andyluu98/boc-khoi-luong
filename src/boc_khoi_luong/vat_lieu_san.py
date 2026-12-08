"""Vật liệu sàn theo mẫu gạch chéo: đọc chú thích vật liệu, gán mã vật liệu cho từng phòng.

Cách làm (tự viết):
1. Chú thích: dòng tiêu đề có chữ "VẬT LIỆU"; bên dưới, mỗi dòng chữ có ô chữ nhật chứa gạch chéo ngay
   bên trái là một vật liệu (mã và mô tả tách bởi " - " hoặc ":").
2. Đặc trưng gạch chéo (lấy nhóm nét cùng độ dày, cùng màu dài nhất trong vùng): tỷ trọng hướng nét
   theo chiều dài (8 hướng, 22,5 độ một ô), khoảng cách giữa các đường song song của hướng chính
   (cần ít nhất 2 đường), mật độ (tổng chiều dài trên diện tích, chỉ dùng khi thiếu khoảng cách).
   Đo trên pixel giấy nên không cần tỷ lệ.
3. Phòng chỉ được gán khi đặc trưng gần một mẫu và xa hẳn các mẫu khác; không thì None, không đoán.
"""

from __future__ import annotations

import math
import re
from typing import Any

import numpy as np

from .net_ve import khong_dau
from .phong import nguong_tuong, trong_da_giac

SO_HUONG = 8
NGUONG_KHOP = 0.35        # khoảng cách đặc trưng tối đa để coi là khớp
CACH_BIET = 0.3           # mẫu thứ hai phải xa hơn mẫu gần nhất ít nhất chừng này


def dac_trung(doan: np.ndarray, dien_tich_px2: float) -> dict[str, Any] | None:
    """Đặc trưng của tập đoạn gạch chéo (N, 4) trên vùng có diện tích dien_tich_px2."""
    if len(doan) == 0 or dien_tich_px2 <= 0:
        return None
    v = doan[:, 2:4] - doan[:, 0:2]
    L = np.hypot(*v.T)
    ok = L > 1e-6
    doan, v, L = doan[ok], v[ok], L[ok]
    if not len(L):
        return None
    goc = np.degrees(np.arctan2(v[:, 1], v[:, 0])) % 180
    o = np.round(goc / (180 / SO_HUONG)).astype(int) % SO_HUONG
    hist = np.bincount(o, weights=L, minlength=SO_HUONG)
    hist = hist / hist.sum()
    chinh = int(np.argmax(hist))
    # khoảng cách giữa các đường song song của hướng chính
    chon = o == chinh
    t = math.radians(chinh * 180 / SO_HUONG)
    n = np.array([-math.sin(t), math.cos(t)])
    tam = (doan[chon, 0:2] + doan[chon, 2:4]) / 2
    lech = np.sort(tam @ n)
    lech = lech[np.concatenate([[True], np.diff(lech) > 0.75])]      # gộp các mảnh cùng một đường
    buoc = float(np.median(np.diff(lech))) if len(lech) >= 2 else None
    return {"huong": [round(float(h), 4) for h in hist], "huong_chinh_do": chinh * 180 / SO_HUONG,
            "mat_do": float(L.sum() / dien_tich_px2), "khoang_cach_px": round(buoc, 3) if buoc else None,
            "so_net": int(len(L))}


def khoang_cach(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Khoảng cách giữa hai đặc trưng (0 là giống hệt)."""
    d = 0.5 * float(np.abs(np.asarray(a["huong"]) - np.asarray(b["huong"])).sum())
    if a.get("khoang_cach_px") and b.get("khoang_cach_px"):
        # khoảng cách đường ổn định hơn mật độ trên ô mẫu nhỏ (ít đường, lệch do mép ô)
        return d + abs(math.log(a["khoang_cach_px"] / b["khoang_cach_px"]))
    return d + abs(math.log(a["mat_do"] / b["mat_do"]))


def _net_gach(tnv, chon: np.ndarray) -> np.ndarray:
    """Nhóm nét (cùng độ dày, cùng màu) dài nhất trong các đoạn được chọn: nét gạch chéo."""
    if not chon.any():
        return np.zeros((0, 4))
    idx = np.nonzero(chon)[0]
    w = np.round(tnv.rong_net[idx], 3)
    m = tnv.mau[idx]
    L = tnv.do_dai()[idx]
    khoa = {}
    for k, (wi, mi) in enumerate(zip(w.tolist(), m.tolist())):
        khoa.setdefault((wi, mi), []).append(k)
    tot = max(khoa.values(), key=lambda ks: L[ks].sum())
    return tnv.doan[idx[tot]]


def _o_mau(tnv, dong: dict[str, Any], h: float) -> tuple[float, float, float, float] | None:
    """Ô chữ nhật ngay bên trái dòng chữ (khung các nét thẳng đứng và nằm ngang khép kín)."""
    d = tnv.doan
    cy = (dong["y0"] + dong["y1"]) / 2
    x_max = dong["x0"] + 0.5 * h
    x_min = dong["x0"] - 25 * h
    trong = (np.minimum(d[:, 0], d[:, 2]) >= x_min) & (np.maximum(d[:, 0], d[:, 2]) <= x_max) & \
            (np.minimum(d[:, 1], d[:, 3]) >= cy - 10 * h) & (np.maximum(d[:, 1], d[:, 3]) <= cy + 10 * h)
    tol = 1.5
    dung = trong & (np.abs(d[:, 0] - d[:, 2]) < 0.5) & (np.minimum(d[:, 1], d[:, 3]) <= cy) & (np.maximum(d[:, 1], d[:, 3]) >= cy)
    if not dung.any():
        return None
    v = d[dung]
    k = int(np.argmax(v[:, 0]))
    xr, yt, yb = v[k, 0], min(v[k, 1], v[k, 3]), max(v[k, 1], v[k, 3])
    cung = (np.abs(np.minimum(v[:, 1], v[:, 3]) - yt) <= tol) & (np.abs(np.maximum(v[:, 1], v[:, 3]) - yb) <= tol)
    xl = float(v[cung, 0].min())
    if xr - xl < 2 * h or yb - yt < 2 * h:
        return None
    ngang = trong & (np.abs(d[:, 1] - d[:, 3]) < 0.5)
    hz = d[ngang]
    def co_canh(y: float) -> bool:
        return bool(np.any((np.abs(hz[:, 1] - y) <= tol) & (np.minimum(hz[:, 0], hz[:, 2]) <= xl + tol) &
                           (np.maximum(hz[:, 0], hz[:, 2]) >= xr - tol)))
    if not (co_canh(yt) and co_canh(yb)):
        return None
    return float(xl), float(yt), float(xr), float(yb)


def doc_chu_thich_vat_lieu(tnv) -> list[dict[str, Any]]:
    """Đọc chú thích vật liệu sàn. Trả [{"ma", "mo_ta", "ten", "khung" [x0,y0,x1,y1] (ô mẫu, px), "dac_trung"}]."""
    dong = tnv.dong_chu()
    tieu_de = [d for d in dong if "vat lieu" in khong_dau(d["text"])]
    if not tieu_de:
        return []
    ket_qua: list[dict[str, Any]] = []
    da_dung: list[tuple[float, float, float, float]] = []
    for td in tieu_de:
        h = max(td["y1"] - td["y0"], 1.0)
        for d in dong:
            if d is td or d["y0"] < td["y1"] - 0.5 or d["y0"] > td["y1"] + 60 * h:
                continue
            if not (td["x0"] - 5 * h <= d["x0"] <= td["x0"] + 40 * h):
                continue
            hd = max(d["y1"] - d["y0"], 1.0)
            o = _o_mau(tnv, d, hd)
            if o is None or o in da_dung:
                continue
            x0, y0, x1, y1 = o
            e = 1.0
            doan = tnv.doan
            mid = (doan[:, 0:2] + doan[:, 2:4]) / 2
            trong = (mid[:, 0] > x0 + e) & (mid[:, 0] < x1 - e) & (mid[:, 1] > y0 + e) & (mid[:, 1] < y1 - e) & \
                    (np.minimum(doan[:, 0], doan[:, 2]) >= x0 - e) & (np.maximum(doan[:, 0], doan[:, 2]) <= x1 + e) & \
                    (np.minimum(doan[:, 1], doan[:, 3]) >= y0 - e) & (np.maximum(doan[:, 1], doan[:, 3]) <= y1 + e) & \
                    ~tnv.tu_cong
            dt = dac_trung(_net_gach(tnv, trong), (x1 - x0) * (y1 - y0))
            if dt is None:
                continue
            da_dung.append(o)
            text = d["text"].strip()
            m = re.match(r"\s*(\S+?)\s*(?:-|:|\u2013)\s*(.+)$", text)
            ma, mo_ta = (m.group(1), m.group(2).strip()) if m else (text.split()[0], " ".join(text.split()[1:]))
            ket_qua.append({"ma": ma, "mo_ta": mo_ta, "ten": text, "khung": [round(v, 2) for v in o], "dac_trung": dt})
    return ket_qua


def gan_vat_lieu(tnv, phong_ds: list[dict[str, Any]], chu_thich: list[dict[str, Any]] | None = None,
                 day_toi_thieu_px: float | None = None) -> list[dict[str, Any]]:
    """Gán mã vật liệu cho từng phòng (có "da_giac") theo gạch chéo bên trong phòng.

    Trả bản sao từng phòng thêm {"vat_lieu": mã | None, "vat_lieu_mo_ta", "khoang_cach_mau": {mã: số},
    "ly_do_vat_lieu"}. Không khớp rõ một mẫu thì vat_lieu None, không đoán.
    """
    if chu_thich is None:
        chu_thich = doc_chu_thich_vat_lieu(tnv)
    nguong = float(day_toi_thieu_px) if day_toi_thieu_px is not None else nguong_tuong(tnv)
    mid = (tnv.doan[:, 0:2] + tnv.doan[:, 2:4]) / 2
    mong = (tnv.rong_net < nguong - 1e-6) & ~tnv.tu_cong
    out = []
    for p in phong_ds:
        p = dict(p)
        p.update({"vat_lieu": None, "vat_lieu_mo_ta": None})
        g = p.get("da_giac")
        if not g or not chu_thich:
            p["ly_do_vat_lieu"] = "Không có chú thích vật liệu trên trang." if not chu_thich else "Phòng không có đa giác (phòng hở)."
            out.append(p)
            continue
        g = np.asarray(g, dtype=float)
        lo, hi = g.min(0), g.max(0)
        hop = mong & (mid[:, 0] >= lo[0]) & (mid[:, 0] <= hi[0]) & (mid[:, 1] >= lo[1]) & (mid[:, 1] <= hi[1])
        chon = np.zeros(len(mid), bool)
        if hop.any():
            chon[np.nonzero(hop)[0][trong_da_giac(mid[hop], g)]] = True
        dt = dac_trung(_net_gach(tnv, chon), float(p.get("dien_tich_px2") or 0))
        if dt is None:
            p["ly_do_vat_lieu"] = "Trong phòng không có nét gạch chéo."
            out.append(p)
            continue
        kc = {c["ma"]: round(khoang_cach(dt, c["dac_trung"]), 3) for c in chu_thich}
        xep = sorted(kc.items(), key=lambda kv: kv[1])
        p["khoang_cach_mau"] = kc
        tot, d1 = xep[0]
        d2 = xep[1][1] if len(xep) > 1 else math.inf
        if d1 <= NGUONG_KHOP and d2 - d1 >= CACH_BIET:
            p["vat_lieu"] = tot
            p["vat_lieu_mo_ta"] = next(c["mo_ta"] for c in chu_thich if c["ma"] == tot)
            p["ly_do_vat_lieu"] = f"Gạch chéo khớp mẫu {tot} (khoảng cách {d1:.2f}; mẫu kế tiếp {d2:.2f})."
        else:
            p["ly_do_vat_lieu"] = (f"Gạch chéo không khớp rõ mẫu nào (gần nhất {tot}: {d1:.2f}; "
                                   f"cần dưới {NGUONG_KHOP} và cách mẫu kế tiếp {CACH_BIET}). Hỏi người dùng.")
        out.append(p)
    return out
