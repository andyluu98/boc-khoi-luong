"""Hình học đo bóc: chiều dài, diện tích, đếm, quy đổi pixel sang mét, đơn vị.

Mọi tọa độ là pixel của ảnh trang đã xuất ở DPI cố định của bản vẽ (gốc góc trên trái,
trục y hướng xuống). Mọi phép tính giữ đủ chữ số; chỉ làm tròn ở bước hiển thị.
"""

from __future__ import annotations

import math
import re
import unicodedata
from typing import Any, Iterable, Sequence

Diem = Sequence[float]

LOAI_PHEP_DO = {
    "dai": "Đo dài (đường gấp khúc)",
    "dien_tich": "Đo diện tích (đa giác)",
    "the_tich": "Thể tích (diện tích đa giác x chiều cao)",
    "dem": "Đếm (mỗi điểm một cái)",
    "tep": "Số liệu tính từ tệp DXF, IFC",
}

INCH_M = 0.0254
GIOI_HAN_DIEM = 5000


class LoiDoLuong(ValueError):
    """Dữ liệu phép đo không hợp lệ (thông báo tiếng Việt)."""


# ---------------------------------------------------------------- điểm, đa giác

def kiem_diem(diem: Any, toi_thieu: int = 1, ten: str = "diem") -> list[tuple[float, float]]:
    """Chuẩn hóa danh sách điểm [[x, y], ...]; báo lỗi rõ khi sai."""
    if not isinstance(diem, (list, tuple)):
        raise LoiDoLuong(f"'{ten}' phải là danh sách điểm dạng [[x, y], ...].")
    if len(diem) > GIOI_HAN_DIEM:
        raise LoiDoLuong(f"'{ten}' có quá {GIOI_HAN_DIEM} điểm.")
    ket_qua = []
    for i, p in enumerate(diem):
        if not isinstance(p, (list, tuple)) or len(p) != 2:
            raise LoiDoLuong(f"Điểm thứ {i + 1} trong '{ten}' phải có dạng [x, y].")
        try:
            x, y = float(p[0]), float(p[1])
        except (TypeError, ValueError) as exc:
            raise LoiDoLuong(f"Điểm thứ {i + 1} trong '{ten}' không phải số.") from exc
        if not (math.isfinite(x) and math.isfinite(y)):
            raise LoiDoLuong(f"Điểm thứ {i + 1} trong '{ten}' không hữu hạn.")
        ket_qua.append((x, y))
    if len(ket_qua) < toi_thieu:
        raise LoiDoLuong(f"'{ten}' cần ít nhất {toi_thieu} điểm, mới có {len(ket_qua)}.")
    return ket_qua


def _bo_diem_dong(diem: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Bỏ điểm cuối nếu trùng điểm đầu (đa giác vẽ khép kín)."""
    if len(diem) > 3 and diem[0] == diem[-1]:
        return diem[:-1]
    return diem


def chieu_dai(diem: Iterable[Diem]) -> float:
    """Tổng chiều dài đường gấp khúc (đơn vị như tọa độ)."""
    pts = list(diem)
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def dien_tich_da_giac(diem: Iterable[Diem]) -> float:
    """Diện tích đa giác theo công thức shoelace (Gauss), luôn dương."""
    pts = _bo_diem_dong([tuple(map(float, p)) for p in diem])
    n = len(pts)
    if n < 3:
        return 0.0
    tong = 0.0
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        tong += x1 * y2 - x2 * y1
    return abs(tong) / 2.0


def chu_vi_da_giac(diem: Iterable[Diem]) -> float:
    pts = _bo_diem_dong([tuple(map(float, p)) for p in diem])
    if len(pts) < 2:
        return 0.0
    return chieu_dai(pts + [pts[0]])


def _cheo(o: Diem, a: Diem, b: Diem) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _tren_doan(p: Diem, q: Diem, r: Diem) -> bool:
    return min(p[0], r[0]) - 1e-9 <= q[0] <= max(p[0], r[0]) + 1e-9 and \
        min(p[1], r[1]) - 1e-9 <= q[1] <= max(p[1], r[1]) + 1e-9


def _doan_cat_nhau(p1: Diem, p2: Diem, q1: Diem, q2: Diem) -> bool:
    d1, d2 = _cheo(q1, q2, p1), _cheo(q1, q2, p2)
    d3, d4 = _cheo(p1, p2, q1), _cheo(p1, p2, q2)
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        return True
    eps = 1e-9
    return (abs(d1) < eps and _tren_doan(q1, p1, q2)) or (abs(d2) < eps and _tren_doan(q1, p2, q2)) or \
        (abs(d3) < eps and _tren_doan(p1, q1, p2)) or (abs(d4) < eps and _tren_doan(p1, q2, p2))


def da_giac_tu_cat(diem: Iterable[Diem]) -> bool:
    """True nếu hai cạnh không kề nhau của đa giác cắt nhau (hình nơ, vẽ lộn thứ tự điểm)."""
    pts = _bo_diem_dong([tuple(map(float, p)) for p in diem])
    n = len(pts)
    if n < 4:
        return False
    canh = [(pts[i], pts[(i + 1) % n]) for i in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if _doan_cat_nhau(*canh[i], *canh[j]):
                return True
    return False


# ---------------------------------------------------------------- tỷ lệ

def doc_ty_le(text: str | int | float) -> float:
    """'1:100', '1/100', '100' -> 100.0 (mẫu số tỷ lệ bản vẽ)."""
    if isinstance(text, (int, float)):
        mau = float(text)
    else:
        m = re.fullmatch(r"\s*(?:1\s*[:/]\s*)?(\d+(?:[.,]\d+)?)\s*", str(text))
        if not m:
            raise LoiDoLuong("Tỷ lệ phải có dạng 1:100, 1/50 hoặc 100.")
        mau = float(m.group(1).replace(",", "."))
    if not (0 < mau <= 100000):
        raise LoiDoLuong("Mẫu số tỷ lệ phải lớn hơn 0 và không quá 100000.")
    return mau


def ty_le_tu_ban_ve(mau_so: float, dpi: float) -> float:
    """Số mét thật ứng với 1 pixel ảnh trang xuất ở `dpi`, bản vẽ tỷ lệ 1:mau_so in đúng khổ."""
    if dpi <= 0:
        raise LoiDoLuong("DPI phải lớn hơn 0.")
    return INCH_M / dpi * mau_so


def ty_le_tu_hai_diem(p1: Diem, p2: Diem, khoang_cach_m: float) -> float:
    """Số mét thật ứng với 1 pixel, từ hai điểm đã biết khoảng cách thật (m)."""
    if not (isinstance(khoang_cach_m, (int, float)) and math.isfinite(khoang_cach_m) and khoang_cach_m > 0):
        raise LoiDoLuong("Khoảng cách thật phải là số mét lớn hơn 0.")
    px = math.dist(p1, p2)
    if px < 10:
        raise LoiDoLuong("Hai điểm hiệu chỉnh quá gần nhau (dưới 10 pixel). Chọn một kích thước dài trên bản vẽ.")
    return khoang_cach_m / px


def mau_so_tuong_duong(m_moi_px: float, dpi: float) -> float:
    """Ngược lại: tỷ lệ 1:N tương đương với m_moi_px ở DPI cho trước."""
    return m_moi_px * dpi / INCH_M


TY_LE_TRONG_CHU = re.compile(r"(?<![\d.,])1\s*[:/]\s*(\d{1,4})(?!\d|[.,]\d)")


def tim_ty_le_trong_chu(text: str) -> list[int]:
    """Các tỷ lệ dạng 1:100 xuất hiện trong chữ của trang (gợi ý, phải người duyệt)."""
    seen: list[int] = []
    for m in TY_LE_TRONG_CHU.finditer(text or ""):
        value = int(m.group(1))
        if value in (5, 10, 20, 25, 50, 75, 100, 125, 150, 200, 250, 300, 500, 1000, 2000, 5000) and value not in seen:
            seen.append(value)
    return seen


# ---------------------------------------------------------------- đơn vị

def _khong_dau(text: str) -> str:
    text = unicodedata.normalize("NFD", str(text)).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in text if unicodedata.category(c) != "Mn").lower().strip()


_DON_VI_DEM = {"cai", "bo", "chiec", "diem", "cay", "con", "coc", "tam", "ea", "cum", "hop", "thanh", "vi tri"}


def phan_tich_don_vi(don_vi: str) -> tuple[str, float] | None:
    """'m2' -> ('dien_tich', 1); '100m3' -> ('the_tich', 100); 'cái' -> ('dem', 1); không đo được -> None."""
    u = _khong_dau(don_vi).replace(" ", "").replace("²", "2").replace("³", "3")
    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)?(m|m2|m3|md)", u)
    if m:
        he = float(m.group(1).replace(",", ".")) if m.group(1) else 1.0
        kieu = {"m": "dai", "md": "dai", "m2": "dien_tich", "m3": "the_tich"}[m.group(2)]
        return (kieu, he) if he > 0 else None
    if _khong_dau(don_vi) in _DON_VI_DEM:
        return ("dem", 1.0)
    return None


DON_VI_GOC = {"dai": "m", "dien_tich": "m2", "the_tich": "m3", "dem": "cái"}


def quy_doi(gia_tri: float, kieu_do: str, don_vi_hang_muc: str) -> float | None:
    """Đổi giá trị đo (m, m2, m3, cái) sang đơn vị của hạng mục; None nếu không cùng loại."""
    pt = phan_tich_don_vi(don_vi_hang_muc or "")
    if pt is None or pt[0] != kieu_do:
        return None
    return gia_tri / pt[1]


# ---------------------------------------------------------------- hiển thị

def lam_tron(x: float | None, so_le: int = 2) -> float | None:
    """Làm tròn nửa lên (không làm tròn kiểu ngân hàng) để hiển thị."""
    if x is None:
        return None
    q = 10 ** so_le
    return math.floor(abs(x) * q + 0.5) / q * (1 if x >= 0 else -1)


def so_vn(x: float | None, so_le: int = 2) -> str:
    """12345.678 -> '12.345,68' (định dạng số Việt Nam, chỉ để hiển thị)."""
    if x is None:
        return "?"
    s = f"{lam_tron(x, so_le):,.{so_le}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


# ---------------------------------------------------------------- tính một phép đo

def _so_duong(value: Any, ten: str, cho_phep_none: bool = True) -> float | None:
    if value is None:
        if cho_phep_none:
            return None
        raise LoiDoLuong(f"Thiếu '{ten}'.")
    try:
        v = float(value)
    except (TypeError, ValueError) as exc:
        raise LoiDoLuong(f"'{ten}' phải là số.") from exc
    if not math.isfinite(v) or v <= 0:
        raise LoiDoLuong(f"'{ten}' phải lớn hơn 0.")
    return v


def kiem_tru(tru: Any) -> list[dict[str, Any]]:
    """Danh sách trừ theo kích thước: [{"ten": "Cửa D1", "rong": 0.9, "cao": 2.2, "so_luong": 2}] (m)."""
    if tru in (None, []):
        return []
    if not isinstance(tru, list) or len(tru) > 200:
        raise LoiDoLuong("'tru' phải là danh sách tối đa 200 mục {ten, rong, cao, so_luong}.")
    ket_qua = []
    for i, t in enumerate(tru):
        if not isinstance(t, dict):
            raise LoiDoLuong(f"Mục trừ thứ {i + 1} phải có dạng {{ten, rong, cao, so_luong}}.")
        rong = _so_duong(t.get("rong"), "rong", False)
        cao = _so_duong(t.get("cao"), "cao", False)
        so_luong = t.get("so_luong", 1)
        if not isinstance(so_luong, (int, float)) or so_luong <= 0 or so_luong != int(so_luong):
            raise LoiDoLuong("'so_luong' của mục trừ phải là số nguyên dương.")
        ket_qua.append({"ten": str(t.get("ten") or f"Lỗ mở {i + 1}")[:120], "rong": rong, "cao": cao,
                        "so_luong": int(so_luong)})
    return ket_qua


def tinh_phep_do(pd: dict[str, Any], m_moi_px: float | None) -> dict[str, Any]:
    """Tính khối lượng một phép đo. Trả {gia_tri, kieu, don_vi, dien_giai, canh_bao}.

    gia_tri giữ đủ chữ số. kieu là 'dai' | 'dien_tich' | 'the_tich' | 'dem'.
    Phép đo trên bản vẽ chưa hiệu chỉnh tỷ lệ (trừ loại đếm) trả gia_tri None.
    """
    loai = pd.get("loai")
    he_so = float(pd.get("he_so") or 1.0)
    canh_bao: list[str] = []
    phan: list[str] = []

    if loai == "tep":
        gia_tri = float(pd["gia_tri"]) * he_so
        kieu = pd.get("kieu", "dem")
        phan.append(f"{pd.get('nguon_so_lieu', 'tệp')}: {so_vn(float(pd['gia_tri']), 3)} {DON_VI_GOC.get(kieu, '')}")
        if he_so != 1:
            phan.append(f"x hệ số {so_vn(he_so, 3)}")
        return {"gia_tri": gia_tri, "kieu": kieu, "don_vi": DON_VI_GOC.get(kieu, ""),
                "dien_giai": " ".join(phan), "canh_bao": canh_bao}

    diem = kiem_diem(pd.get("diem"), 1)
    if loai == "dem":
        so = len(diem)
        gia_tri = so * he_so
        phan.append(f"{so} điểm đếm")
        if he_so != 1:
            phan.append(f"x hệ số {so_vn(he_so, 3)}")
        return {"gia_tri": gia_tri, "kieu": "dem", "don_vi": "cái", "dien_giai": " ".join(phan), "canh_bao": canh_bao}

    if not m_moi_px:
        return {"gia_tri": None, "kieu": None, "don_vi": None,
                "dien_giai": "Chưa hiệu chỉnh tỷ lệ trang", "canh_bao": ["Trang chưa hiệu chỉnh tỷ lệ: chưa tính được."]}

    chieu_cao = _so_duong(pd.get("chieu_cao"), "chieu_cao")
    tru = kiem_tru(pd.get("tru"))

    if loai == "dai":
        dai = chieu_dai(diem) * m_moi_px
        if len(diem) < 2:
            canh_bao.append("Đường đo cần ít nhất 2 điểm.")
        day = _so_duong(pd.get("day"), "day")
        phan.append(f"L = {so_vn(dai)} m ({max(len(diem) - 1, 0)} đoạn)")
        if chieu_cao is None:
            if day is not None:
                canh_bao.append("Có độ dày nhưng thiếu chiều cao: chỉ tính chiều dài.")
            if tru:
                canh_bao.append("Mục trừ theo kích thước chỉ áp dụng khi có chiều cao: đã bỏ qua.")
            gia_tri, kieu = dai, "dai"
        else:
            dien = dai * chieu_cao
            phan.append(f"x cao {so_vn(chieu_cao)} m")
            tru_dt = sum(t["rong"] * t["cao"] * t["so_luong"] for t in tru)
            if tru:
                mo_ta = "; ".join(f"{t['ten']} {so_vn(t['rong'])}x{so_vn(t['cao'])}" + (f" x{t['so_luong']}" if t["so_luong"] > 1 else "")
                                  for t in tru)
                phan.append(f"trừ {mo_ta} = {so_vn(tru_dt)} m2")
            dien_rong = dien - tru_dt
            if day is None:
                gia_tri, kieu = dien_rong, "dien_tich"
            else:
                gia_tri, kieu = dien_rong * day, "the_tich"
                phan.append(f"x dày {so_vn(day, 3)} m")
    elif loai in ("dien_tich", "the_tich"):
        diem = _bo_diem_dong(diem)
        if len(diem) < 3:
            raise LoiDoLuong("Đa giác cần ít nhất 3 điểm.")
        if da_giac_tu_cat(diem):
            canh_bao.append("Đa giác tự cắt (các cạnh vắt chéo nhau): diện tích có thể sai, kiểm tra thứ tự điểm.")
        dt = dien_tich_da_giac(diem) * m_moi_px ** 2
        phan.append(f"S = {so_vn(dt)} m2")
        lo_mo = pd.get("lo_mo") or []
        if not isinstance(lo_mo, list) or len(lo_mo) > 200:
            raise LoiDoLuong("'lo_mo' phải là danh sách tối đa 200 đa giác.")
        dt_lo = 0.0
        for i, lo in enumerate(lo_mo):
            pts = kiem_diem(lo, 3, f"lo_mo[{i}]")
            if da_giac_tu_cat(pts):
                canh_bao.append(f"Lỗ mở {i + 1} tự cắt.")
            dt_lo += dien_tich_da_giac(pts) * m_moi_px ** 2
        if lo_mo:
            phan.append(f"trừ {len(lo_mo)} lỗ mở vẽ = {so_vn(dt_lo)} m2")
        tru_dt = sum(t["rong"] * t["cao"] * t["so_luong"] for t in tru)
        if tru:
            phan.append(f"trừ theo kích thước = {so_vn(tru_dt)} m2")
        dt_rong = dt - dt_lo - tru_dt
        if loai == "the_tich":
            if chieu_cao is None:
                raise LoiDoLuong("Phép đo thể tích cần 'chieu_cao' (m), ví dụ chiều dày sàn 0,12.")
            gia_tri, kieu = dt_rong * chieu_cao, "the_tich"
            phan.append(f"x cao {so_vn(chieu_cao, 3)} m")
        else:
            gia_tri, kieu = dt_rong, "dien_tich"
    else:
        raise LoiDoLuong(f"Loại phép đo '{loai}' không hợp lệ. Dùng: dai, dien_tich, the_tich, dem.")

    if he_so != 1:
        phan.append(f"x hệ số {so_vn(he_so, 3)}")
    gia_tri *= he_so
    if gia_tri <= 0:
        canh_bao.append("Khối lượng bằng 0 hoặc âm (phần trừ lớn hơn phần đo?).")
    return {"gia_tri": gia_tri, "kieu": kieu, "don_vi": DON_VI_GOC[kieu],
            "dien_giai": " ".join(phan),
            "canh_bao": canh_bao}
