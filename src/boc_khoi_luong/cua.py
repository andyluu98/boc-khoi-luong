"""Tìm cửa đi trên mặt bằng PDF xuất từ CAD: cung mở cửa (một phần tư vòng tròn) cộng lá cửa.

Cách làm (tự viết, hình học thuần trên nét vector của `net_ve`):
1. Mỗi đường cong Bezier gốc (`tnv.cung`) được thử như một cung tròn: tâm là giao hai pháp tuyến
   ở hai đầu, bán kính hai đầu và điểm giữa phải bằng nhau.
2. Các mảnh cung chung đầu mút, chung tâm và bán kính được ghép thành một cung (CAD thường chia
   một phần tư vòng thành 2 đến 4 mảnh Bezier). Giữ cung quét 80 đến 100 độ.
3. Lá cửa: đoạn thẳng từ tâm cung (bản lề) tới một đầu cung, dài bằng bán kính. Đầu cung chạm lá
   cửa là `dau_mo`, đầu còn lại là `dau_dong` (vị trí mép lá cửa khi đóng).
4. Hai cánh chung `dau_dong`, bản lề nằm hai phía: gom thành cửa đôi.

Cung không có lá cửa không được đếm: trả trong danh sách với `nghi_ngo=True`.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

GOC_MIN, GOC_MAX = 80.0, 100.0      # độ quét của cung mở cửa (độ)
RONG_MIN_M, RONG_MAX_M = 0.4, 1.6   # bề rộng một cánh hợp lý (m), chỉ lọc khi biết tỷ lệ
SAI_SO_TRON = 0.03                  # sai lệch bán kính cho phép khi kiểm cung tròn (tỷ lệ)


def _bez(p: np.ndarray, t: float) -> np.ndarray:
    a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
    return a * p[0] + b * p[1] + c * p[2] + d * p[3]


def _manh_cung(p: np.ndarray) -> dict[str, Any] | None:
    """Thử một Bezier như cung tròn. Trả {tam, r, a, b, quet} hoặc None."""
    t0, t1 = p[1] - p[0], p[3] - p[2]
    if np.hypot(*t0) < 1e-9:
        t0 = p[2] - p[0]
    if np.hypot(*t1) < 1e-9:
        t1 = p[3] - p[1]
    n0, n1 = np.array([-t0[1], t0[0]]), np.array([-t1[1], t1[0]])
    m = np.column_stack([n0, -n1])
    if abs(np.linalg.det(m)) < 1e-9 * (np.hypot(*n0) * np.hypot(*n1) + 1e-12):
        return None                          # đường thẳng hoặc suy biến
    s = np.linalg.solve(m, p[3] - p[0])
    tam = p[0] + s[0] * n0
    r0, r1 = np.hypot(*(p[0] - tam)), np.hypot(*(p[3] - tam))
    r = (r0 + r1) / 2
    if r < 1.0 or abs(r0 - r1) > SAI_SO_TRON * r:
        return None
    if abs(np.hypot(*(_bez(p, 0.5) - tam)) - r) > SAI_SO_TRON * r:
        return None
    u, v = p[0] - tam, p[3] - tam
    quet = math.degrees(math.atan2(u[0] * v[1] - u[1] * v[0], u @ v))
    return {"tam": tam, "r": r, "a": p[0], "b": p[3], "quet": quet}


def _ghep_cung(manh: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Ghép các mảnh chung đầu mút, chung tâm, chung bán kính. Trả cung hở: {tam, r, a, b, quet}."""
    cha = list(range(len(manh)))

    def goc(i: int) -> int:
        while cha[i] != i:
            cha[i] = cha[cha[i]]
            i = cha[i]
        return i

    o = 2.0
    luoi: dict[tuple[int, int], list[tuple[int, np.ndarray]]] = {}
    for i, m in enumerate(manh):
        for pt in (m["a"], m["b"]):
            luoi.setdefault((int(pt[0] // o), int(pt[1] // o)), []).append((i, pt))
    for i, m in enumerate(manh):
        tol = max(0.5, 0.01 * m["r"])
        for pt in (m["a"], m["b"]):
            kx, ky = int(pt[0] // o), int(pt[1] // o)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j, q in luoi.get((kx + dx, ky + dy), []):
                        if j <= i or np.hypot(*(q - pt)) > tol:
                            continue
                        n = manh[j]
                        if abs(n["r"] - m["r"]) <= 0.02 * m["r"] and np.hypot(*(n["tam"] - m["tam"])) <= 0.02 * m["r"]:
                            cha[goc(j)] = goc(i)
    nhom: dict[int, list[int]] = {}
    for i in range(len(manh)):
        nhom.setdefault(goc(i), []).append(i)
    ket_qua = []
    for ids in nhom.values():
        dau = [(manh[i]["a"], manh[i]["r"]) for i in ids] + [(manh[i]["b"], manh[i]["r"]) for i in ids]
        le = []                       # đầu mút không trùng đầu mút khác: hai đầu của cung hở
        for k, (pt, r) in enumerate(dau):
            if not any(k != h and np.hypot(*(pt - q)) <= max(0.5, 0.01 * r) for h, (q, _) in enumerate(dau)):
                le.append(pt)
        if len(le) != 2:
            continue                  # vòng tròn kín hoặc ghép lỗi
        tam = np.mean([manh[i]["tam"] for i in ids], axis=0)
        r = float(np.mean([manh[i]["r"] for i in ids]))
        ket_qua.append({"tam": tam, "r": r, "a": le[0], "b": le[1], "quet": sum(abs(manh[i]["quet"]) for i in ids)})
    return ket_qua


def _tim_la_cua(tnv, tam: np.ndarray, r: float, a: np.ndarray, b: np.ndarray, dai: np.ndarray) -> tuple[np.ndarray, float] | None:
    """Đoạn thẳng từ tâm tới a hoặc b dài bằng r. Trả (đầu mở, sai lệch tương đối) hoặc None."""
    d = tnv.doan
    tol = max(1.5, 0.05 * r)
    ung = (~tnv.tu_cong) & (np.abs(dai - r) <= max(1.5, 0.08 * r))
    if not ung.any():
        return None
    s = d[ung]
    tot = None
    for dau in (a, b):
        for p, q in ((s[:, 0:2], s[:, 2:4]), (s[:, 2:4], s[:, 0:2])):
            e = np.hypot(*(p - tam).T) + np.hypot(*(q - dau).T)
            k = int(np.argmin(e))
            if e[k] <= 2 * tol and (tot is None or e[k] < tot[1]):
                tot = (dau, float(e[k]) / r)
    return tot


def tim_cua(tnv, m_moi_px: float | None = None) -> list[dict[str, Any]]:
    """Tìm cửa đi trên trang. Trả danh sách bộ cửa.

    Cửa một cánh: {"doi": False, "ban_le", "dau_mo", "dau_dong", "vi_tri", "ban_kinh_px", "rong_m",
    "do_tin_cay", "ly_do"}. Cửa đôi: {"doi": True, "canh": [cánh, cánh], "dau_dong", "vi_tri",
    "ban_kinh_px": [r1, r2], "rong_m" (tổng), "do_tin_cay", "ly_do"}. Tọa độ là pixel trang.
    Cung không có lá cửa: {"nghi_ngo": True, ...}, không tính là cửa.
    `rong_m` là None khi chưa biết tỷ lệ (m_moi_px None).
    """
    manh = []
    for c in tnv.cung:
        m = _manh_cung(np.asarray(c["diem"], dtype=float))
        if m is not None:
            manh.append(m)
    dai = tnv.do_dai()
    canh: list[dict[str, Any]] = []
    for cg in _ghep_cung(manh):
        if not (GOC_MIN <= cg["quet"] <= GOC_MAX):
            continue
        r = cg["r"]
        rong = r * m_moi_px if m_moi_px else None
        if rong is not None and not (RONG_MIN_M <= rong <= RONG_MAX_M):
            continue
        la = _tim_la_cua(tnv, cg["tam"], r, cg["a"], cg["b"], dai)
        tam = cg["tam"]
        if la is None:
            canh.append({"nghi_ngo": True, "tam_cung": _xy(tam), "dau_cung": [_xy(cg["a"]), _xy(cg["b"])],
                         "ban_kinh_px": round(r, 2), "rong_m": _m(rong),
                         "ly_do": "Có cung một phần tư vòng nhưng không thấy lá cửa từ tâm cung: chưa chắc là cửa."})
            continue
        dau_mo, lech = la
        dau_dong = cg["b"] if dau_mo is cg["a"] else cg["a"]
        do_tin_cay = 0.95 if lech < 0.03 and abs(cg["quet"] - 90) < 4 else 0.8
        canh.append({"doi": False, "ban_le": _xy(tam), "dau_mo": _xy(dau_mo), "dau_dong": _xy(dau_dong),
                     "vi_tri": _xy((tam + dau_dong) / 2), "ban_kinh_px": round(r, 2), "rong_m": _m(rong),
                     "do_tin_cay": do_tin_cay,
                     "ly_do": f"Cung quét {cg['quet']:.0f} độ và lá cửa dài bằng bán kính."})
    return _gom_cua_doi(canh)


def _gom_cua_doi(canh: list[dict[str, Any]]) -> list[dict[str, Any]]:
    that = [c for c in canh if not c.get("nghi_ngo")]
    dung: set[int] = set()
    ket_qua: list[dict[str, Any]] = []
    for i, c in enumerate(that):
        if i in dung:
            continue
        for j in range(i + 1, len(that)):
            d = that[j]
            if j in dung:
                continue
            tol = max(2.0, 0.05 * min(c["ban_kinh_px"], d["ban_kinh_px"]))
            dd, ee = np.array(c["dau_dong"]), np.array(d["dau_dong"])
            if np.hypot(*(dd - ee)) > tol:
                continue
            u, v = np.array(c["ban_le"]) - dd, np.array(d["ban_le"]) - dd
            if u @ v >= 0 or abs(u[0] * v[1] - u[1] * v[0]) > 0.1 * np.hypot(*u) * np.hypot(*v):
                continue              # bản lề phải nằm hai phía, thẳng hàng
            dung.update((i, j))
            rong = None if c["rong_m"] is None or d["rong_m"] is None else round(c["rong_m"] + d["rong_m"], 3)
            ket_qua.append({"doi": True, "canh": [c, d], "dau_dong": _xy((dd + ee) / 2), "vi_tri": _xy((dd + ee) / 2),
                            "ban_kinh_px": [c["ban_kinh_px"], d["ban_kinh_px"]], "rong_m": rong,
                            "do_tin_cay": min(c["do_tin_cay"], d["do_tin_cay"]),
                            "ly_do": "Hai cánh chung điểm đóng, bản lề hai phía: cửa đôi."})
            break
        else:
            ket_qua.append(c)
    return ket_qua + [c for c in canh if c.get("nghi_ngo")]


def cac_canh(ds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Tách danh sách bộ cửa thành từng cánh (bỏ cung nghi ngờ)."""
    out = []
    for c in ds:
        if c.get("nghi_ngo"):
            continue
        out.extend(c["canh"] if c.get("doi") else [c])
    return out


def nhom_theo_rong(ds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Đếm bộ cửa theo bề rộng (làm tròn 5 cm), tách cửa một cánh và cửa đôi. Bỏ cung nghi ngờ.

    Trả [{"rong_m", "doi", "so_luong", "vi_tri": [[x, y]...]}] xếp bề rộng giảm dần
    (rong_m None khi chưa biết tỷ lệ).
    """
    nhom: dict[tuple[Any, bool], dict[str, Any]] = {}
    for c in ds:
        if c.get("nghi_ngo"):
            continue
        rong = None if c.get("rong_m") is None else round(round(c["rong_m"] / 0.05) * 0.05, 2)
        k = (rong, bool(c.get("doi")))
        g = nhom.setdefault(k, {"rong_m": rong, "doi": k[1], "so_luong": 0, "vi_tri": []})
        g["so_luong"] += 1
        g["vi_tri"].append(c["vi_tri"])
    return sorted(nhom.values(), key=lambda g: (-(g["rong_m"] or 0), g["doi"]))


def _xy(p) -> list[float]:
    return [round(float(p[0]), 2), round(float(p[1]), 2)]


def _m(v: float | None) -> float | None:
    return None if v is None else round(float(v), 3)
