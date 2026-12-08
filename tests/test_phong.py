import math
import time

import numpy as np
import pytest

from boc_khoi_luong import net_ve, phong


def _trang(doan, rong):
    doan = np.asarray(doan, dtype=float).reshape(-1, 4)
    n = len(doan)
    return net_ve.TrangNetVe(trang=1, dpi=150, rong_px=1200, cao_px=900, doan=doan,
                             rong_net=np.asarray(rong, dtype=float), mau=np.zeros(n, np.int32), bang_mau=["0"],
                             nhom=np.arange(n), tu_cong=np.zeros(n, bool))


def _da_giac(pts):
    return [[*pts[i], *pts[(i + 1) % len(pts)]] for i in range(len(pts))]


def _dien_tich(pts):
    x, y = np.asarray(pts, float).T
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def test_tim_phong_theo_nhan_dap_an(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    bat_dau = time.perf_counter()
    bo_qua = []
    ds = phong.tim_phong_theo_nhan(t, dap_an["m_moi_px_trang_1"], bo_qua=bo_qua)
    assert time.perf_counter() - bat_dau < 5
    assert sorted(p["ten"] for p in ds) == sorted(dap_an["phong"])
    for p in ds:
        dung = dap_an["phong"][p["ten"]]["dien_tich_m2"]
        assert p["dien_tich_m2"] == pytest.approx(dung, rel=0.01)
        assert abs(p["chenh_lech_phan_tram"]) < 1
        assert p["dien_tich_ghi_m2"] == pytest.approx(round(dung, 2))
        assert not p["ro_ri"] and "canh_bao" not in p
    # chữ chú thích, bảng, khung tên nằm ngoài nhà: bị bỏ, không thành phòng
    assert bo_qua and all(b["ly_do"] for b in bo_qua)


def test_bam_diem_trong_phong(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    m = dap_an["m_moi_px_trang_1"]
    for ten, p in dap_an["phong"].items():
        kq = phong.tim_phong(t, p["tam_px"], m)
        assert kq["dien_tich_m2"] == pytest.approx(p["dien_tich_m2"], rel=0.01), ten
        x0, y0, x1, y1 = p["khung_px"]
        assert len(kq["da_giac"]) == 4                       # phòng chữ nhật: 4 đỉnh sau khi đơn giản
        for x, y in kq["da_giac"]:
            assert min(abs(x - x0), abs(x - x1)) < 1 and min(abs(y - y0), abs(y - y1)) < 1
        assert kq["chu_vi_m"] == pytest.approx(2 * ((x1 - x0) + (y1 - y0)) * m, rel=0.01)


def test_phong_ho_khong_tra_so(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    m = dap_an["m_moi_px_trang_1"]
    ngoai = phong.tim_phong(t, (40, 40), m)
    assert ngoai["ro_ri"] and ngoai["dien_tich_m2"] is None and "hở" in ngoai["loi"]
    # không đóng khe cửa: P. NGỦ thông sang P. KHÁCH rồi ra ngoài qua cửa đôi
    kq = phong.tim_phong(t, dap_an["phong"]["P. NGỦ"]["tam_px"], m, cua=[])
    assert kq["ro_ri"] and kq["da_giac"] is None


def test_tuong_xien():
    # phòng hình thang có tường xiên, mỗi tường vẽ một nét dày; gạch chéo mảnh bên trong
    pts = [(200, 200), (700, 150), (800, 600), (250, 650)]
    hatch = [[220 + 20 * i, 300, 240 + 20 * i, 500] for i in range(20)]
    t = _trang(_da_giac(pts) + hatch, [1.5] * 4 + [0.3] * 20)
    kq = phong.tim_phong(t, (450, 400), 0.02)
    assert not kq["ro_ri"]
    assert kq["dien_tich_px2"] == pytest.approx(_dien_tich(pts), rel=0.002)
    assert kq["dien_tich_m2"] == pytest.approx(_dien_tich(pts) * 0.0004, rel=0.002)
    assert len(kq["da_giac"]) == 4


def test_phong_tron():
    # tường cong (đa giác 72 cạnh): không bám cạnh được, vẫn đúng dưới 1%
    c, r = (600, 450), 300
    pts = [(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 72, endpoint=False)]
    t = _trang(_da_giac(pts), [1.5] * len(pts))
    kq = phong.tim_phong(t, c, 0.02)
    assert kq["dien_tich_px2"] == pytest.approx(_dien_tich(pts), rel=0.01)


def test_tuong_khong_kin_la_phong_ho():
    pts = [(200, 200), (700, 200), (700, 600), (200, 600)]
    canh = _da_giac(pts)
    canh[0] = [200, 200, 400, 200]          # tường trên hở một khúc 400..700
    t = _trang(canh, [1.5] * 4)
    kq = phong.tim_phong(t, (450, 400), 0.02)
    assert kq["ro_ri"] and kq["dien_tich_m2"] is None


def test_ep_do_day_net_tuong():
    pts = [(200, 200), (700, 200), (700, 600), (200, 600)]
    hatch = [[200, 220 + 20 * i, 700, 220 + 20 * i] for i in range(19)]
    t = _trang(_da_giac(pts) + hatch, [1.5] * 4 + [0.3] * 19)
    assert phong.nguong_tuong(t) == pytest.approx(1.5)
    assert phong.tim_phong(t, (450, 410), 0.02)["dien_tich_px2"] == pytest.approx(500 * 400, rel=0.002)
    # ép độ dày tối thiểu quá thấp: gạch chéo thành tường, vùng rất nhỏ, có cảnh báo
    nho = phong.tim_phong(t, (450, 410), 0.005, day_toi_thieu_px=0.2)
    assert nho["dien_tich_px2"] < 500 * 25 and "canh_bao" in nho


def test_doc_so_dien_tich():
    assert phong.doc_so_dien_tich("S = 23,38 m2") == pytest.approx(23.38)
    assert phong.doc_so_dien_tich("DT: 23.4m²") == pytest.approx(23.4)
    assert phong.doc_so_dien_tich("Diện tích 1.234,5 m2") == pytest.approx(1234.5)
    assert phong.doc_so_dien_tich("P. KHÁCH") is None


def test_ban_scan(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 3, 100)
    kq = phong.tim_phong(t, (100, 100), 0.01)
    assert kq["dien_tich_m2"] is None and "scan" in kq["loi"]
    assert phong.tim_phong_theo_nhan(t, 0.01) == []
