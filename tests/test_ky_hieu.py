import math
import time

import numpy as np
import pytest

from boc_khoi_luong import ky_hieu, net_ve


def _khop(tim, dap_an, sai_so):
    """Mỗi điểm đáp án có đúng một điểm tìm được cách dưới sai_so (px)."""
    if len(tim) != len(dap_an):
        return False
    con = [list(p) for p in tim]
    for x, y in dap_an:
        d = [math.hypot(px - x, py - y) for px, py in con]
        if not d or min(d) > sai_so:
            return False
        con.pop(int(np.argmin(d)))
    return True


def _khung_quanh(xy, r):
    return [xy[0] - r, xy[1] - r, xy[0] + r, xy[1] + r]


@pytest.fixture
def trang_1(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    return net_ve.doc_trang(path, 1, 150), dap_an


# ---------------------------------------------------------------- bản vẽ mẫu

def test_doc_chu_thich(trang_1):
    t, da = trang_1
    rows = ky_hieu.doc_chu_thich(t)
    assert [r["ten"] for r in rows] == ["ĐÈN ỐP TRẦN", "Ổ CẮM ĐÔI", "CÔNG TẮC ĐƠN"]   # không lẫn vật liệu sàn
    for r in rows:
        x0, y0, x1, y1 = r["khung_ky_hieu"]
        cx, cy = da["chu_thich_px"][r["ten"]]
        assert abs((x0 + x1) / 2 - cx) < 3 and abs((y0 + y1) / 2 - cy) < 4
        assert r["khung_chu"][0] > x1
        assert all(isinstance(v, float) for v in r["khung_ky_hieu"])
    # khối chú thích bao cả tiêu đề và mọi dòng, không lấn sang bảng thống kê cửa
    kk = rows[0]["khung_khoi"]
    assert kk[1] < 150 and kk[3] < 340


def test_doc_chu_thich_theo_khung(trang_1):
    t, da = trang_1
    rows = ky_hieu.doc_chu_thich(t, khung=[940, 140, 1150, 310])
    assert [r["ten"] for r in rows] == ["ĐÈN ỐP TRẦN", "Ổ CẮM ĐÔI", "CÔNG TẮC ĐƠN"]


def test_dem_den_bo_vong_tron_tron(trang_1):
    t, da = trang_1
    khung = ky_hieu.doc_chu_thich(t)[0]["khung_ky_hieu"]
    kq = ky_hieu.dem_ky_hieu(t, khung)
    assert kq["so_luong"] == 6
    assert _khop(kq["vi_tri"], da["vi_tri_ky_hieu_px"]["ĐÈN ỐP TRẦN"], 3)
    assert all(v >= 0.9 for v in kq["do_tin_cay"])
    mx, my = da["moi_nhu_px"][0]
    assert all(math.hypot(x - mx, y - my) > 5 for x, y in kq["vi_tri"])          # vòng tròn trơn không được đếm
    assert any(math.hypot(x - mx, y - my) < 3 for x, y in kq["nghi_ngo"])         # nhưng được báo nghi ngờ
    assert _khop(kq["loai_tru"], [da["chu_thich_px"]["ĐÈN ỐP TRẦN"]], 3)          # ký hiệu trong chú thích


def test_dem_o_cam_xoay_90(trang_1):
    t, da = trang_1
    khung = ky_hieu.doc_chu_thich(t)[1]["khung_ky_hieu"]
    kq = ky_hieu.dem_ky_hieu(t, khung)
    assert kq["so_luong"] == 6
    assert _khop(kq["vi_tri"], da["vi_tri_ky_hieu_px"]["Ổ CẮM ĐÔI"], 3)
    assert sum(c["xoay"] in (90, 270) for c in kq["chi_tiet"]) == 4


def test_dem_cong_tac_xoay_180(trang_1):
    t, da = trang_1
    khung = ky_hieu.doc_chu_thich(t)[2]["khung_ky_hieu"]
    kq = ky_hieu.dem_ky_hieu(t, khung)
    assert kq["so_luong"] == 3
    # vị trí là tâm hộp bao tam giác, lệch trọng tâm (đáp án) khoảng 2 px
    assert _khop(kq["vi_tri"], da["vi_tri_ky_hieu_px"]["CÔNG TẮC ĐƠN"], 4)
    assert sorted(c["xoay"] for c in kq["chi_tiet"]) == [0, 0, 180]


def test_dem_theo_chu_thich(trang_1):
    t, da = trang_1
    t0 = time.perf_counter()
    kq = ky_hieu.dem_theo_chu_thich(t)
    assert time.perf_counter() - t0 < 3
    assert {k["ten"]: k["so_luong"] for k in kq} == da["ky_hieu"]
    for k in kq:
        assert len(k["vi_tri"]) == len(k["do_tin_cay"]) == len(k["chi_tiet"]) == k["so_luong"]
        assert len(k["nghi_ngo"]) == len(k["nghi_ngo_chi_tiet"])
        assert all(c["ly_do"] for c in k["nghi_ngo_chi_tiet"])
        assert len(k["loai_tru"]) == 1
    den = kq[0]
    mx, my = da["moi_nhu_px"][0]
    assert all(math.hypot(x - mx, y - my) > 5 for x, y in den["vi_tri"])


def test_dem_giong_mau_keo_tren_mat_bang(trang_1):
    """Người dùng kéo khung quanh một đèn trên mặt bằng: đếm cả chính đèn đó, loại đèn trong chú thích."""
    t, da = trang_1
    p = da["vi_tri_ky_hieu_px"]["ĐÈN ỐP TRẦN"][0]
    kq = ky_hieu.dem_ky_hieu(t, _khung_quanh(p, 13))
    assert kq["so_luong"] == 6 and len(kq["loai_tru"]) == 1


def test_loai_tru_va_vung_tim(trang_1):
    t, da = trang_1
    khung = ky_hieu.doc_chu_thich(t)[0]["khung_ky_hieu"]
    assert ky_hieu.dem_ky_hieu(t, khung, loai_tru=[])["so_luong"] == 7               # không loại: tính cả chú thích
    kq = ky_hieu.dem_ky_hieu(t, khung, vung_tim=da["phong"]["P. NGỦ"]["khung_px"])
    assert kq["so_luong"] == 1


def test_khung_mau_sai(trang_1):
    t, _ = trang_1
    with pytest.raises(ky_hieu.LoiKyHieu, match="khung mẫu"):
        ky_hieu.dem_ky_hieu(t, [5, 5, 10, 10])
    with pytest.raises(ky_hieu.LoiKyHieu):
        ky_hieu.dem_ky_hieu(t, [1, 2, 3])


def test_trang_khong_co_chu_thich(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 2, 150)
    assert ky_hieu.doc_chu_thich(t) == []
    assert ky_hieu.dem_theo_chu_thich(t) == []


# ---------------------------------------------------------------- trang tự dựng: mẫu lồng nhau, lật gương, nét đi qua

def _vuong(cx, cy, a=20, ve_vach=False):
    x0, y0, x1, y1 = cx - a / 2, cy - a / 2, cx + a / 2, cy + a / 2
    s = [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    if ve_vach:                                  # vạch chéo ngắn ở góc: "đèn báo"
        s.append((x0 + 2, y0 + 2, x0 + 6, y0 + 6))
    return s


def _co(cx, cy, lat=False, xoay=0):
    """Cờ hiệu: cán dọc 20 px, lá cờ tam giác bên phải (không đối xứng)."""
    pts = [((0, -10), (0, 10)), ((0, -10), (10, -6)), ((10, -6), (0, -2))]
    g = math.radians(xoay)
    out = []
    for a, b in pts:
        q = []
        for x, y in (a, b):
            x = -x if lat else x
            q += [cx + x * math.cos(g) - y * math.sin(g), cy + x * math.sin(g) + y * math.cos(g)]
        out.append(tuple(q))
    return out


def _tu(text, x0, cy, co=12.0):
    return {"text": text, "x0": x0, "y0": cy - co / 2, "x1": x0 + 0.6 * co * len(text), "y1": cy + co / 2,
            "co": co, "dung": True}


def _trang_tu_dung():
    seg = []
    seg += _vuong(620, 80) + _vuong(620, 130, ve_vach=True) + _co(620, 180)          # chú thích
    seg += _vuong(100, 100) + _vuong(200, 100) + _vuong(300, 100)                   # tủ điện
    seg += [(20, 103, 480, 103)]                                                     # nét dài đi qua tủ điện thứ ba
    seg += _vuong(100, 200, ve_vach=True) + _vuong(200, 200, ve_vach=True) + _vuong(300, 200, ve_vach=True)
    seg += _vuong(400, 200, ve_vach=True) + [(410, 200, 425, 200)]                   # dây ngắn dính vào ký hiệu
    seg += _co(100, 300) + _co(200, 300, lat=True) + _co(300, 300, xoay=90)
    doan = np.array(seg, dtype=float)
    n = len(doan)
    chu = [_tu("CHÚ THÍCH", 600, 40), _tu("TỦ ĐIỆN", 650, 80), _tu("TỦ ĐIỆN CÓ ĐÈN BÁO", 650, 130),
           _tu("CỜ HIỆU", 650, 180)]
    return net_ve.TrangNetVe(trang=1, dpi=150, rong_px=800, cao_px=500, doan=doan, rong_net=np.full(n, 0.7),
                             mau=np.zeros(n, dtype=np.int32), bang_mau=["0"], nhom=np.arange(n),
                             tu_cong=np.zeros(n, dtype=bool), chu=chu)


def test_mau_long_nhau_lat_guong_net_di_qua():
    t = _trang_tu_dung()
    kq = {k["ten"]: k for k in ky_hieu.dem_theo_chu_thich(t)}
    assert list(kq) == ["TỦ ĐIỆN", "TỦ ĐIỆN CÓ ĐÈN BÁO", "CỜ HIỆU"]
    # tủ điện trơn: gồm cả cái có nét dài đi qua; chỗ có vạch thuộc về mẫu nhiều nét hơn
    assert _khop(kq["TỦ ĐIỆN"]["vi_tri"], [(100, 100), (200, 100), (300, 100)], 2)
    assert _khop(kq["TỦ ĐIỆN CÓ ĐÈN BÁO"]["vi_tri"], [(100, 200), (200, 200), (300, 200), (400, 200)], 2)
    px = kq["TỦ ĐIỆN"]["phan_xu"]
    assert px and all(p["thua"] in kq and p["thang"] in kq and p["ly_do"] for p in px)
    assert any(p["thang"] == "TỦ ĐIỆN CÓ ĐÈN BÁO" for p in px)                     # chỗ có vạch: mẫu nhiều nét thắng
    assert any(p["thang"] == "TỦ ĐIỆN" for p in px)                                 # chỗ không vạch: mẫu kia thiếu nét
    co = kq["CỜ HIỆU"]
    assert _khop(co["vi_tri"], [(105, 300), (195, 300), (300, 305)], 2)          # tâm hộp bao cán + lá cờ
    assert sum(c["lat"] for c in co["chi_tiet"]) == 1
    assert any(c["xoay"] in (90, 270) and not c["lat"] for c in co["chi_tiet"])


def test_ham_dem_khong_dung_vong_lap_tren_trang_lon():
    """Trang nhiều nét (nhân bản trang tự dựng 400 lần): vẫn chạy nhanh."""
    t = _trang_tu_dung()
    lap = []
    for i in range(20):
        for j in range(20):
            lap.append(t.doan[12:] + [i * 900, j * 600 + 400, i * 900, j * 600 + 400])
    doan = np.vstack([t.doan] + lap)
    n = len(doan)
    to = net_ve.TrangNetVe(trang=1, dpi=150, rong_px=18500, cao_px=12500, doan=doan, rong_net=np.full(n, 0.7),
                           mau=np.zeros(n, dtype=np.int32), bang_mau=["0"], nhom=np.arange(n),
                           tu_cong=np.zeros(n, dtype=bool), chu=t.chu)
    t0 = time.perf_counter()
    kq = {k["ten"]: k["so_luong"] for k in ky_hieu.dem_theo_chu_thich(to)}
    # chặn lỗi chậm bất thường (vòng lặp trên từng nét), không phải đo tốc độ: chạy riêng khoảng 10 s,
    # chạy chung cả bộ trên máy bận có thể gấp đôi
    assert time.perf_counter() - t0 < 60
    assert kq == {"TỦ ĐIỆN": 3 * 401, "TỦ ĐIỆN CÓ ĐÈN BÁO": 4 * 401, "CỜ HIỆU": 3 * 401}
