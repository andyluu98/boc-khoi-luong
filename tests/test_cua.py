import math

import numpy as np
import pytest

from boc_khoi_luong import cua, net_ve


def _trang(doan, rong, cung=()):
    """Trang nét vẽ dựng tay (không cần PDF) để thử ca riêng."""
    doan = np.asarray(doan, dtype=float).reshape(-1, 4)
    n = len(doan)
    return net_ve.TrangNetVe(trang=1, dpi=150, rong_px=1000, cao_px=1000, doan=doan,
                             rong_net=np.asarray(rong, dtype=float), mau=np.zeros(n, np.int32), bang_mau=["0"],
                             nhom=np.arange(n), tu_cong=np.zeros(n, bool), cung=list(cung))


def _phan_tu_cung(c, r, goc0):
    """Cung 90 độ tâm c bán kính r bắt đầu ở góc goc0 (độ), chia 2 mảnh Bezier."""
    out = []
    for i in range(2):
        a, b = math.radians(goc0 + 45 * i), math.radians(goc0 + 45 * (i + 1))
        k = 4 / 3 * math.tan((b - a) / 4) * r
        p0 = (c[0] + r * math.cos(a), c[1] + r * math.sin(a))
        p3 = (c[0] + r * math.cos(b), c[1] + r * math.sin(b))
        p1 = (p0[0] - k * math.sin(a), p0[1] + k * math.cos(a))
        p2 = (p3[0] + k * math.sin(b), p3[1] - k * math.cos(b))
        out.append({"diem": [list(p0), list(p1), list(p2), list(p3)], "rong": 0.5, "mau": "0", "nhom": 1})
    return out


def test_tim_cua_ban_ve_mau(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    ds = cua.tim_cua(t, dap_an["m_moi_px_trang_1"])
    that = [c for c in ds if not c.get("nghi_ngo")]
    assert len(that) == dap_an["cua"]["so_bo"] == 3
    assert len(cua.cac_canh(ds)) == dap_an["cua"]["so_canh"]
    don = sorted((c for c in that if not c["doi"]), key=lambda c: -c["rong_m"])
    assert [c["rong_m"] for c in don] == [pytest.approx(0.9, abs=0.01), pytest.approx(0.8, abs=0.01)]
    doi = [c for c in that if c["doi"]]
    assert len(doi) == 1 and doi[0]["rong_m"] == pytest.approx(1.4, abs=0.01)
    # bản lề và điểm đóng trùng đáp án (sai số dưới 1 px)
    dung = {c["ma"]: c for c in dap_an["cua"]["ds"]}
    for c, ma in zip(don, ("D1", "D2")):
        assert np.allclose(c["ban_le"], dung[ma]["ban_le_px"], atol=1) and np.allclose(c["dau_dong"], dung[ma]["dau_dong_px"], atol=1)
    assert np.allclose(doi[0]["dau_dong"], dung["D3a"]["dau_dong_px"], atol=1)
    assert all(c["do_tin_cay"] >= 0.9 for c in that)
    # đèn (vòng tròn kín) không bị nhận là cửa
    assert not [c for c in ds if c.get("nghi_ngo")]


def test_nhom_theo_rong(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    nhom = cua.nhom_theo_rong(cua.tim_cua(t, dap_an["m_moi_px_trang_1"]))
    assert [(g["rong_m"], g["doi"], g["so_luong"]) for g in nhom] == [(1.4, True, 1), (0.9, False, 1), (0.8, False, 1)]


def test_chua_biet_ty_le(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    ds = cua.tim_cua(t)
    assert len(ds) == 3 and all(c["rong_m"] is None for c in ds)
    assert cua.nhom_theo_rong(ds)[0]["rong_m"] is None


def test_cung_khong_la_cua_la_nghi_ngo():
    t = _trang([[0, 0, 1, 0]], [0.5], _phan_tu_cung((500, 500), 50, 0))
    ds = cua.tim_cua(t)
    assert len(ds) == 1 and ds[0]["nghi_ngo"]
    assert cua.nhom_theo_rong(ds) == [] and cua.cac_canh(ds) == []


def test_cua_xoay_bat_ky():
    # cửa xoay 30 độ: lá cửa từ tâm tới đầu cung ở góc 120 độ
    c, r = (400.0, 300.0), 60.0
    a = math.radians(120)
    la = [c[0], c[1], c[0] + r * math.cos(a), c[1] + r * math.sin(a)]
    t = _trang([la], [0.5], _phan_tu_cung(c, r, 30))
    ds = cua.tim_cua(t, 0.015)
    assert len(ds) == 1 and not ds[0].get("nghi_ngo")
    assert ds[0]["rong_m"] == pytest.approx(0.9, abs=0.01)
    assert np.allclose(ds[0]["dau_dong"], [c[0] + r * math.cos(math.radians(30)), c[1] + r * math.sin(math.radians(30))], atol=0.5)
