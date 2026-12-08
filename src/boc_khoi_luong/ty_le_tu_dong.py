"""Tự đọc tỷ lệ một trang bản vẽ PDF (xuất từ CAD) từ hai tín hiệu độc lập.

Tín hiệu 1, chữ ghi tỷ lệ: "TỶ LỆ 1:100", "TL 1/100", "SCALE 1:50"... Chữ "NHƯ HÌNH", "KHÔNG THEO TỶ LỆ",
"NTS", "AS NOTED" nghĩa là tỷ lệ không rõ. Trang ghi nhiều tỷ lệ khác nhau (nhiều hình) cũng là không rõ.

Tín hiệu 2, kích thước ghi: số mm (7000, 3.600, 1200) đặt sát một đường kích thước. Đo chiều dài
đường đó trên nét vẽ (giữa hai đường gióng nếu có), suy ra mét trên pixel và tỷ lệ tương đương theo DPI.
Các kích thước cùng tỷ lệ (lệch dưới 2%) được gom thành một cụm.

Chỉ kết luận "ap_dung" khi có căn cứ rõ, không mâu thuẫn; ngược lại "hoi" kèm các lựa chọn và vị trí.
Không gọi AI, không nhìn ảnh: chỉ hình học trên nét vẽ vector.
"""

from __future__ import annotations

import re
from typing import Any

import numpy as np

from .do_luong import mau_so_tuong_duong, ty_le_tu_ban_ve
from .net_ve import TrangNetVe, khong_dau

SAI_SO_GOM = 0.02           # hai tỷ lệ lệch dưới 2% coi là một
TY_LE_CHUAN = (1, 2, 2.5, 5, 10, 15, 20, 25, 30, 40, 50, 75, 100, 125, 150, 200, 250, 300, 400, 500,
               750, 1000, 1250, 1500, 2000, 2500, 5000, 10000)
KT_MIN_MM, KT_MAX_MM = 100, 500_000
SO_LUA_CHON_TOI_DA = 10     # giới hạn kích thước kết quả trả về
SO_KICH_THUOC_TOI_DA = 50

_NHAN = r"\b(?:ty\s*le|t\.?\s?l|scale)\b"
_RX_NHAN = re.compile(_NHAN)
_RX_NHAN_SO = re.compile(_NHAN + r"\.?\s*[:=]?\s*1\s*[:/]\s*(\d+(?:[.,]\d+)?)(?![\d/])")
_RX_TRAN = re.compile(r"(?<![\w.,/:=])1\s*[:/]\s*(\d{1,5}(?:[.,]5)?)(?![\d/]|[.,]\d)")
_RX_CHI_SO = re.compile(r"^\s*1\s*[:/]\s*(\d+(?:[.,]\d+)?)\s*$")
_RX_DOC = re.compile(r"(?:\bi|doc)\s*=?\s*$")     # "i = 1:10", "độ dốc 1:2": độ dốc, không phải tỷ lệ
_RX_KHONG_RO = re.compile(r"nhu\s*hinh|khong\s*theo\s*ty\s*le|khong\s*ty\s*le|\bn\.?\s?t\.?\s?s\b|as\s*noted"
                          r"|as\s*shown|not\s*to\s*scale|\bvarious\b")
_RX_SO_KT = re.compile(r"^(\d{1,3}(?:[.,]\d{3})+|\d{2,6})$")


# ---------------------------------------------------------------- tiện ích

def ten_ty_le(mau_so: float) -> str:
    """100.0 -> '1:100'; 2.5 -> '1:2.5'."""
    return f"1:{mau_so:g}" if abs(mau_so - round(mau_so)) > 1e-9 else f"1:{int(round(mau_so))}"


def _gan_chuan(mau_so: float) -> float | None:
    """Tỷ lệ chuẩn gần nhất nếu lệch dưới 2%, ngược lại None."""
    for c in TY_LE_CHUAN:
        if abs(mau_so / c - 1) <= SAI_SO_GOM:
            return float(c)
    return None


def _khop(a: float, b: float) -> bool:
    return abs(a / b - 1) <= SAI_SO_GOM


def _khung(r: dict[str, Any]) -> list[float]:
    return [round(float(r[k]), 1) for k in ("x0", "y0", "x1", "y1")]


# ---------------------------------------------------------------- tín hiệu 1: chữ

def doc_chu_ty_le(text: str) -> list[dict[str, Any]]:
    """Các tỷ lệ ghi trong một dòng chữ.

    Mỗi phần tử: {"mau_so": float | None, "khong_ro": bool, "co_nhan": bool, "khop": str}.
    "TỶ LỆ: 1:100" -> mau_so 100, co_nhan True; "TỶ LỆ: NHƯ HÌNH" -> khong_ro True.
    Số "1:N" đứng một mình chỉ nhận khi N là tỷ lệ thông dụng (từ 1:5), không đứng sau "i =" (độ dốc).
    """
    kd = khong_dau(text)
    out: list[dict[str, Any]] = []
    da_lay: list[tuple[int, int]] = []
    for m in _RX_NHAN_SO.finditer(kd):
        mau = float(m.group(1).replace(",", "."))
        if 0 < mau <= 100000:
            out.append({"mau_so": mau, "khong_ro": False, "co_nhan": True, "khop": m.group(0)})
            da_lay.append(m.span())
    for m in _RX_TRAN.finditer(kd):
        if any(a <= m.start() < b for a, b in da_lay) or _RX_DOC.search(kd[:m.start()]):
            continue
        mau = float(m.group(1).replace(",", "."))
        if mau >= 5 and mau in TY_LE_CHUAN:
            out.append({"mau_so": mau, "khong_ro": False, "co_nhan": False, "khop": m.group(0)})
    co_nhan = bool(_RX_NHAN.search(kd))
    for m in _RX_KHONG_RO.finditer(kd):
        con_lai = re.sub(r"[\s:.\-()]+", "", kd.replace(m.group(0), ""))
        if co_nhan or len(con_lai) <= 2:
            out.append({"mau_so": None, "khong_ro": True, "co_nhan": co_nhan, "khop": m.group(0)})
    return out


def _tin_hieu_chu(tnv: TrangNetVe) -> list[dict[str, Any]]:
    dong = tnv.dong_chu()
    tin: list[dict[str, Any]] = []
    dung_roi: set[int] = set()

    def them(i: int, r: dict[str, Any]) -> None:
        line = dong[i]
        base = {"text": line["text"], "khung": _khung(line)}
        if r["khong_ro"]:
            tin.append({"loai": "chu_khong_ro", **base})
        else:
            tin.append({"loai": "chu", **base, "mau_so": r["mau_so"], "ty_le": ten_ty_le(r["mau_so"]),
                        "co_nhan": r["co_nhan"]})
        dung_roi.add(i)

    for i, line in enumerate(dong):
        if i in dung_roi:
            continue
        kq = doc_chu_ty_le(line["text"])
        for r in kq:
            them(i, r)
        if kq or not _RX_NHAN.search(khong_dau(line["text"])):
            continue
        # nhãn "TỶ LỆ" đứng riêng một ô: giá trị ở ô bên phải (cùng hàng) hoặc ngay dưới
        h = max(line["y1"] - line["y0"], 1.0)
        ung_vien = []
        for j, o in enumerate(dong):
            if j == i or j in dung_roi:
                continue
            chong_doc = min(o["y1"], line["y1"]) - max(o["y0"], line["y0"])
            chong_ngang = min(o["x1"], line["x1"]) - max(o["x0"], line["x0"])
            if chong_doc > 0.5 * h and 0 <= o["x0"] - line["x1"] <= 20 * h:
                ung_vien.append((o["x0"] - line["x1"], j))
            elif chong_ngang > 0 and 0 <= o["y0"] - line["y1"] <= 3 * h:
                ung_vien.append((o["y0"] - line["y1"], j))
        for _, j in sorted(ung_vien)[:1]:
            m = _RX_CHI_SO.match(khong_dau(dong[j]["text"]))
            if m:
                them(j, {"mau_so": float(m.group(1).replace(",", ".")), "khong_ro": False, "co_nhan": True})
            else:
                for r in doc_chu_ty_le(line["text"] + " " + dong[j]["text"]):
                    if r["khong_ro"]:
                        them(j, r)
    return tin


# ---------------------------------------------------------------- tín hiệu 2: kích thước

def gia_tri_kich_thuoc(text: str) -> int | None:
    """Chữ kích thước (mm) -> số nguyên: '7000' -> 7000, '3.600' -> 3600; không phải kích thước -> None."""
    t = str(text).strip()
    if not _RX_SO_KT.match(t):
        return None
    v = int(re.sub(r"[.,]", "", t))
    return v if KT_MIN_MM <= v <= KT_MAX_MM else None


def _chuan_bi_net(tnv: TrangNetVe) -> dict[str, np.ndarray]:
    """Tách đoạn gần ngang, gần đứng (bỏ đoạn làm phẳng từ đường cong), sắp theo tọa độ để tìm nhanh."""
    d = tnv.doan
    if d.size == 0:
        z = np.zeros((0, 3))
        return {"ngang": z, "dung": z}
    dx, dy = d[:, 2] - d[:, 0], d[:, 3] - d[:, 1]
    thang = ~tnv.tu_cong if tnv.tu_cong.shape[0] == d.shape[0] else np.ones(len(d), bool)
    ngang = thang & (np.abs(dy) <= np.maximum(0.5, 0.02 * np.abs(dx))) & (np.abs(dx) > 0)
    dung = thang & (np.abs(dx) <= np.maximum(0.5, 0.02 * np.abs(dy))) & (np.abs(dy) > 0)
    # mỗi hàng: [tọa độ đường (vuông góc), đầu nhỏ, đầu lớn] theo trục dọc đường
    h = d[ngang]
    h = np.column_stack([(h[:, 1] + h[:, 3]) / 2, np.minimum(h[:, 0], h[:, 2]), np.maximum(h[:, 0], h[:, 2])])
    v = d[dung]
    v = np.column_stack([(v[:, 0] + v[:, 2]) / 2, np.minimum(v[:, 1], v[:, 3]), np.maximum(v[:, 1], v[:, 3])])
    return {"ngang": h[np.argsort(h[:, 0], kind="stable")], "dung": v[np.argsort(v[:, 0], kind="stable")]}


def _cua_so(arr: np.ndarray, lo: float, hi: float) -> np.ndarray:
    """Các hàng có cột 0 trong [lo, hi] (arr đã sắp theo cột 0)."""
    return arr[np.searchsorted(arr[:, 0], lo, side="left"):np.searchsorted(arr[:, 0], hi, side="right")]


def _do_doan_kich_thuoc(doc0: float, doc1: float, ngang0: float, ngang1: float,
                        song_song: np.ndarray, vuong_goc: np.ndarray) -> tuple[float, float, float, str] | None:
    """Đo một kích thước trong hệ trục riêng: chữ nằm theo trục 'dọc đường' [doc0, doc1], bề dày [ngang0, ngang1].

    song_song: [c, a, b] các đoạn song song chữ; vuong_goc: [p, lo, hi] các đoạn vuông góc.
    Trả (đầu, cuối, tọa độ đường, cách đo) hoặc None.
    """
    h = max(ngang1 - ngang0, 1.0)
    tam = (doc0 + doc1) / 2
    ung = _cua_so(song_song, ngang0 - 0.6 * h, ngang1 + 1.0 * h)
    ung = ung[(ung[:, 2] >= doc0 - 1.5 * h) & (ung[:, 1] <= doc1 + 1.5 * h) & (ung[:, 2] - ung[:, 1] >= 0.5 * h)]
    if not len(ung):
        return None
    kc = np.where((ung[:, 0] >= ngang0) & (ung[:, 0] <= ngang1), 0.0,
                  np.minimum(np.abs(ung[:, 0] - ngang0), np.abs(ung[:, 0] - ngang1)))
    phu_tam = (ung[:, 1] <= tam) & (ung[:, 2] >= tam)
    c = float(ung[np.lexsort((kc, ~phu_tam))[0], 0])
    tol = max(1.0, 0.15 * h)
    tren_duong = _cua_so(song_song, c - tol, c + tol)
    tren_duong = tren_duong[(tren_duong[:, 2] >= doc0 - 50 * h) & (tren_duong[:, 1] <= doc1 + 50 * h)]
    # đường gióng: đoạn vuông góc cắt qua đường kích thước
    lo, hi = float(tren_duong[:, 1].min()), float(tren_duong[:, 2].max())
    vg = _cua_so(vuong_goc, lo - tol, hi + tol)
    p = np.unique(np.round(vg[(vg[:, 1] <= c + tol) & (vg[:, 2] >= c - tol), 0], 1))
    trai, phai = p[p < tam - 0.25 * h], p[p > tam + 0.25 * h]
    if len(trai) and len(phai):
        xl, xr = float(trai.max()), float(phai.min())
        # độ phủ của đường kích thước trên [xl, xr] (cho phép đường bị ngắt quanh chữ)
        doan = np.clip(tren_duong[:, 1:3], xl, xr)
        doan = doan[np.argsort(doan[:, 0])]
        phu, cuoi = 0.0, xl
        for a, b in doan:
            if b > cuoi:
                phu += b - max(a, cuoi)
                cuoi = b
        if phu >= 0.5 * (xr - xl):
            return xl, xr, c, "duong_giong"
    phu_tam = tren_duong[(tren_duong[:, 1] <= tam) & (tren_duong[:, 2] >= tam)]
    if len(phu_tam):
        a, b = phu_tam[np.argmin(phu_tam[:, 2] - phu_tam[:, 1])][1:3]
        return float(a), float(b), c, "doan"
    return None


def tim_kich_thuoc(tnv: TrangNetVe) -> list[dict[str, Any]]:
    """Các kích thước ghi đo được trên trang.

    Mỗi phần tử: {"text", "gia_tri_mm", "khung" (chữ), "duong" (đoạn đo [x0,y0,x1,y1]), "dai_px",
    "cach" ("duong_giong": giữa hai đường gióng; "doan": cả đoạn thẳng dưới chữ), "m_moi_px", "mau_so"}.
    Chỉ xét chữ nằm ngang và chữ xoay 90 độ.
    """
    net = _chuan_bi_net(tnv)
    out: list[dict[str, Any]] = []
    for w in tnv.chu:
        v = gia_tri_kich_thuoc(w["text"])
        if v is None:
            continue
        if w.get("dung", True):
            kq = _do_doan_kich_thuoc(w["x0"], w["x1"], w["y0"], w["y1"], net["ngang"], net["dung"])
            duong = None if kq is None else [kq[0], kq[2], kq[1], kq[2]]
        else:
            kq = _do_doan_kich_thuoc(w["y0"], w["y1"], w["x0"], w["x1"], net["dung"], net["ngang"])
            duong = None if kq is None else [kq[2], kq[0], kq[2], kq[1]]
        if kq is None:
            continue
        dai = kq[1] - kq[0]
        if dai < 5:
            continue
        m = v / 1000 / dai
        mau = mau_so_tuong_duong(m, tnv.dpi)
        if not (0.5 <= mau <= 20000):
            continue
        out.append({"text": w["text"], "gia_tri_mm": v, "khung": _khung(w), "duong": [round(t, 1) for t in duong],
                    "dai_px": round(dai, 2), "cach": kq[3], "m_moi_px": m, "mau_so": round(mau, 3)})
    return out


def gom_kich_thuoc(ds: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gom các kích thước cùng tỷ lệ (lệch dưới 2%). Cụm đông nhất trước.

    Mỗi cụm: {"ty_le", "mau_so", "chuan" (bool: trùng tỷ lệ thông dụng), "m_moi_px", "so_kich_thuoc", "kich_thuoc"}.
    """
    if not ds:
        return []
    ds = sorted(ds, key=lambda k: k["mau_so"])
    cum: list[list[dict[str, Any]]] = [[ds[0]]]
    for k in ds[1:]:
        if k["mau_so"] <= cum[-1][0]["mau_so"] * (1 + SAI_SO_GOM):
            cum[-1].append(k)
        else:
            cum.append([k])
    out = []
    for c in cum:
        mau = float(np.median([k["mau_so"] for k in c]))
        chuan = _gan_chuan(mau)
        out.append({"ty_le": ten_ty_le(chuan) if chuan else f"1:{mau:.1f}", "mau_so": chuan or round(mau, 2),
                    "chuan": chuan is not None, "m_moi_px": float(np.median([k["m_moi_px"] for k in c])),
                    "so_kich_thuoc": len(c), "kich_thuoc": c})
    out.sort(key=lambda c: -c["so_kich_thuoc"])
    return out


# ---------------------------------------------------------------- quyết định

def quyet_dinh_ty_le(tnv: TrangNetVe) -> dict[str, Any]:
    """Quyết định tỷ lệ của trang từ chữ ghi và kích thước đo.

    Trả {"quyet_dinh": "ap_dung" | "hoi", "ty_le": "1:100" | None, "mau_so", "m_moi_px", "so_tin_hieu",
    "tin_hieu": [...], "lua_chon": [...], "de_xuat": lựa chọn nên dùng | None, "ly_do": str, "la_ban_scan"}.
    Khi "hoi", ty_le/mau_so/m_moi_px là None; lựa chọn nên dùng (nếu có) đánh dấu "de_xuat": True.
    """
    kq: dict[str, Any] = {"quyet_dinh": "hoi", "ty_le": None, "mau_so": None, "m_moi_px": None, "so_tin_hieu": 0,
                          "tin_hieu": [], "lua_chon": [], "de_xuat": None, "ly_do": "", "trang": tnv.trang,
                          "dpi": tnv.dpi, "la_ban_scan": tnv.la_ban_scan}
    if tnv.la_ban_scan:
        kq["ly_do"] = ("Trang là bản scan (chỉ có ảnh, không có nét vẽ), không tự đọc tỷ lệ được. "
                       "Hãy hiệu chỉnh tay bằng hai điểm trên một kích thước đã biết.")
        return kq

    chu = _tin_hieu_chu(tnv)
    kt = tim_kich_thuoc(tnv)
    cum = gom_kich_thuoc(kt)
    kq["tin_hieu"] = chu + [{"loai": "kich_thuoc", **d} for d in kt]

    # lựa chọn: gộp tỷ lệ ghi bằng chữ và cụm kích thước cùng tỷ lệ
    lua_chon: list[dict[str, Any]] = []

    def lay(mau: float) -> dict[str, Any]:
        for o in lua_chon:
            if _khop(mau, o["mau_so"]):
                return o
        o = {"ty_le": ten_ty_le(mau), "mau_so": mau, "m_moi_px": ty_le_tu_ban_ve(mau, tnv.dpi), "nguon": [],
             "vi_tri_chu": [], "so_kich_thuoc": 0, "vi_tri_kich_thuoc": [], "m_moi_px_do": None, "de_xuat": False}
        lua_chon.append(o)
        return o

    for t in chu:
        if t["loai"] == "chu":
            o = lay(t["mau_so"])
            if "chu" not in o["nguon"]:
                o["nguon"].append("chu")
            o["vi_tri_chu"].append({"text": t["text"], "khung": t["khung"]})
    for c in cum:
        o = lay(c["mau_so"])
        if "chu" not in o["nguon"] and not c["chuan"]:
            o["ty_le"], o["m_moi_px"] = c["ty_le"], c["m_moi_px"]
        o["nguon"].append("kich_thuoc")
        o["so_kich_thuoc"] += c["so_kich_thuoc"]
        o["m_moi_px_do"] = c["m_moi_px"]
        o["vi_tri_kich_thuoc"] += [{"text": k["text"], "khung": k["khung"], "duong": k["duong"]} for k in c["kich_thuoc"]]
    lua_chon.sort(key=lambda o: (-len(o["nguon"]), -o["so_kich_thuoc"]))
    kq["lua_chon"] = lua_chon[:SO_LUA_CHON_TOI_DA]
    kq["so_kich_thuoc_tim_thay"] = len(kt)
    if len(kt) > SO_KICH_THUOC_TOI_DA:     # trang nhiều chữ số: trả kích thước theo thứ tự cụm đông trước
        kq["tin_hieu"] = chu + [{"loai": "kich_thuoc", **k} for c in cum for k in c["kich_thuoc"]][:SO_KICH_THUOC_TOI_DA]

    ty_le_chu = [o for o in lua_chon if "chu" in o["nguon"]]
    khong_ro = [t for t in chu if t["loai"] == "chu_khong_ro"]
    tong_kt = sum(c["so_kich_thuoc"] for c in cum)
    chinh = cum[0] if cum and (len(cum) == 1 or (cum[0]["so_kich_thuoc"] >= 3
                                                  and cum[0]["so_kich_thuoc"] >= 0.75 * tong_kt)) else None
    o_chinh = lay(chinh["mau_so"]) if chinh else None
    le = tong_kt - (chinh["so_kich_thuoc"] if chinh else 0)
    ghi_le = f" Bỏ qua {le} kích thước lệch cụm chính." if le else ""

    def ap_dung(o: dict[str, Any], so: int, ly_do: str, m: float | None = None) -> dict[str, Any]:
        o["de_xuat"] = True
        kq.update(quyet_dinh="ap_dung", ty_le=o["ty_le"], mau_so=o["mau_so"], m_moi_px=m or o["m_moi_px"],
                  so_tin_hieu=so, de_xuat=o, ly_do=ly_do)
        return kq

    def hoi(ly_do: str, de_xuat: dict[str, Any] | None = None) -> dict[str, Any]:
        if de_xuat is not None:
            de_xuat["de_xuat"] = True
        kq.update(quyet_dinh="hoi", so_tin_hieu=(1 if ty_le_chu or khong_ro else 0) + (1 if cum else 0),
                  de_xuat=de_xuat, ly_do=ly_do)
        return kq

    if len(ty_le_chu) == 1 and not khong_ro:
        t = ty_le_chu[0]
        if not cum:
            return ap_dung(t, 1, f"Một tín hiệu: chữ ghi tỷ lệ {t['ty_le']}; không tìm thấy kích thước ghi để kiểm.")
        if chinh and o_chinh is t:
            return ap_dung(t, 2, f"Hai tín hiệu khớp: chữ ghi {t['ty_le']} và {chinh['so_kich_thuoc']} kích thước "
                                 f"đo ra cùng tỷ lệ.{ghi_le}")
        if chinh:
            nho = chinh["mau_so"] > t["mau_so"]
            return hoi(f"Chữ ghi {t['ty_le']} nhưng {chinh['so_kich_thuoc']} kích thước đo ra {chinh['ty_le']}: "
                       f"bản in có thể bị {'thu nhỏ' if nho else 'phóng to'} so với khổ giấy gốc. "
                       f"Đề xuất dùng tỷ lệ theo kích thước đo ({chinh['ty_le']}), cần người dùng xác nhận.", o_chinh)
        ds = ", ".join(c["ty_le"] for c in cum)
        return hoi(f"Chữ ghi {t['ty_le']} nhưng các kích thước đo ra nhiều tỷ lệ khác nhau ({ds}); "
                   "trang có thể có nhiều hình khác tỷ lệ. Chọn tỷ lệ cho đúng hình cần đo.",
                   t if "kich_thuoc" in t["nguon"] else None)
    if ty_le_chu or khong_ro:
        phan = []
        if khong_ro:
            phan.append("trang ghi tỷ lệ không cố định (" + ", ".join(f"'{t['text']}'" for t in khong_ro) + ")")
        if len(ty_le_chu) > 1:
            phan.append("chữ ghi nhiều tỷ lệ (" + ", ".join(o["ty_le"] for o in ty_le_chu) + ")")
        elif ty_le_chu:
            phan.append(f"chữ ghi {ty_le_chu[0]['ty_le']}")
        kiem = [o["ty_le"] for o in lua_chon if len(o["nguon"]) == 2]
        if kiem:
            phan.append("kích thước đo khớp với " + ", ".join(kiem))
        return hoi("Tỷ lệ không rõ: " + "; ".join(phan) + ". Mỗi hình có thể một tỷ lệ; "
                   "chọn tỷ lệ cho đúng hình cần đo.")
    if chinh and chinh["so_kich_thuoc"] >= 2:
        return ap_dung(o_chinh, 1, f"Một tín hiệu: không có chữ ghi tỷ lệ; {chinh['so_kich_thuoc']} kích thước "
                                   f"đo ra cùng tỷ lệ {chinh['ty_le']}.{ghi_le}", chinh["m_moi_px"])
    if chinh:
        return hoi(f"Chỉ có một kích thước ({chinh['kich_thuoc'][0]['text']}) đo ra {chinh['ty_le']}, "
                   "không có chữ ghi tỷ lệ: chưa đủ căn cứ.", o_chinh)
    if cum:
        return hoi("Không có chữ ghi tỷ lệ; các kích thước đo ra nhiều tỷ lệ khác nhau ("
                   + ", ".join(c["ty_le"] for c in cum) + "). Chọn tỷ lệ cho đúng hình cần đo.")
    return hoi("Không tìm thấy chữ ghi tỷ lệ hay kích thước ghi trên trang. "
               "Hãy hiệu chỉnh bằng hai điểm trên một kích thước đã biết.")
