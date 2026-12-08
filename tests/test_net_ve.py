import math

import numpy as np
import pytest

import ban_ve_mau
from boc_khoi_luong import du_an, net_ve


def test_doc_net_ve_trang_1(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    assert not t.la_ban_scan
    assert t.so_doan > 500
    assert len(t.cung) >= 4 * 2          # mỗi cung cửa một phần tư vòng: ít nhất 2 đoạn Bezier
    assert t.rong_px == pytest.approx(420 / 25.4 * 150, rel=1e-3)
    # tường ngoài phía trên: một đoạn ngang dài 12,22 m ở mặt ngoài
    dai_m = t.do_dai() * dap_an["m_moi_px_trang_1"]
    assert np.any(np.isclose(dai_m, 12.22, atol=0.01))


def test_chu_va_dong_chu(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    dong = [d["text"] for d in t.dong_chu()]
    assert "TỶ LỆ: 1:100" in dong
    assert "KÝ HIỆU BẢN VẼ: KT-01" in dong
    assert any(d.startswith("VL2 - GẠCH GRANITE") for d in dong)
    kq = t.tim_chu(r"ty\s*le\s*:?\s*1\s*[:/]\s*(\d+)")
    assert len(kq) == 1 and kq[0]["khop"].endswith("1:100")
    # chữ dọc (kích thước 9000) vẫn được đọc
    assert any(w["text"] == "9000" for w in t.chu)


def test_toa_do_khop_dap_an(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    x, y = dap_an["phong"]["P. NGỦ"]["tam_px"]
    tu = [w for w in t.chu if w["text"] == "NGỦ"]
    assert tu and abs((tu[0]["x0"] + tu[0]["x1"]) / 2 - x) < 60


def test_ban_scan(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 3, 100)
    assert t.la_ban_scan


def test_luoi_raster(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    x0, y0, x1, y1 = dap_an["phong"]["P. NGỦ"]["khung_px"]
    grid, goc, o = t.luoi((x0 - 20, y0 - 20, x1 + 20, y1 + 20), o_px=2.0)
    assert grid.any()
    assert goc == (pytest.approx(x0 - 20), pytest.approx(y0 - 20))
    with pytest.raises(net_ve.LoiNetVe):
        t.luoi((0, 0, 1e6, 1e6), o_px=0.1)


def test_bo_nho_dem(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    assert net_ve.doc_trang(path, 1, 150) is net_ve.doc_trang(path, 1, 150)


def test_doc_trang_du_an_bao_ban_scan(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    t, bv = net_ve.doc_trang_du_an(thu_muc, "bv1", 1)
    assert bv["id"] == "bv1" and t.dpi == 150
    with pytest.raises(net_ve.LoiNetVe, match="bản scan"):
        net_ve.doc_trang_du_an(thu_muc, "bv1", 3)


def test_khong_dau():
    assert net_ve.khong_dau("TỶ LỆ Đường") == "ty le duong"


# ---------------------------------------------------------------- đề xuất chờ duyệt

def test_de_xuat_duyet_va_bo(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    du_an.hieu_chinh_ty_le(thu_muc, "bv1", 1, "ty_le", ty_le="1:100")
    du_an.them_hang_muc(thu_muc, "Đèn ốp trần", "cái")
    diem = [list(p) for p in dap_an["vi_tri_ky_hieu_px"]["ĐÈN ỐP TRẦN"]]
    kq = du_an.them_de_xuat(thu_muc, [
        {"ban_ve": "bv1", "trang": 1, "loai": "dem", "diem": diem, "ten": "Đèn ốp trần",
         "do_tin_cay": 0.95, "ly_do": "khớp ký hiệu chú thích", "diem_nghi_ngo": [list(dap_an["moi_nhu_px"][0])]},
        {"ban_ve": "bv1", "trang": 1, "loai": "dien_tich", "ten": "P. NGỦ",
         "diem": [[100, 100], [200, 100], [200, 200], [100, 200]]},
    ], cong_cu="dem_ky_hieu", mo_ta="thử")
    assert kq["lan"] == "lan1"
    assert [d["id"] for d in kq["de_xuat"]] == ["dx1", "dx2"]
    assert kq["de_xuat"][0]["khoi_luong"] == 6 and kq["de_xuat"][0]["trang_thai"] == "cho_duyet"
    data = du_an.doc(thu_muc)
    assert len(data["de_xuat"]) == 2 and data["phep_do"] == []

    from boc_khoi_luong import tong_hop

    assert tong_hop.tinh(data)["theo_hang_muc"][0]["so_phep_do"] == 0   # đề xuất chưa tính

    d = du_an.duyet_de_xuat(thu_muc, ma=["dx1"], hang_muc="hm1")
    assert d["so_da_duyet"] == 1
    pd = d["phep_do"][0]
    assert pd["tu_de_xuat"] == "dx1" and pd["hang_muc"] == "hm1" and pd["khoi_luong"] == 6
    assert "diem_nghi_ngo" not in pd
    b = du_an.bo_de_xuat(thu_muc, lan="lan1")
    assert b["so_da_bo"] == 1
    data = du_an.doc(thu_muc)
    assert data["de_xuat"] == [] and len(data["phep_do"]) == 1
    assert {x["ket_qua"] for x in data["de_xuat_da_xu_ly"]} == {"duyet", "bo"}
    # mã đề xuất không dùng lại
    kq2 = du_an.them_de_xuat(thu_muc, [{"ban_ve": "bv1", "trang": 1, "loai": "dem", "diem": [[10, 10]]}], "x")
    assert kq2["de_xuat"][0]["id"] == "dx3" and kq2["lan"] == "lan2"


def test_de_xuat_sai(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    with pytest.raises(du_an.LoiDuAn):
        du_an.them_de_xuat(thu_muc, [], "x")
    with pytest.raises(du_an.LoiDuAn):
        du_an.them_de_xuat(thu_muc, [{"ban_ve": "bv1", "trang": 9, "loai": "dem", "diem": [[1, 1]]}], "x")
    with pytest.raises(du_an.LoiDuAn):
        du_an.duyet_de_xuat(thu_muc)


def test_dap_an_mau_hop_ly():
    da = ban_ve_mau.dap_an(150)
    assert da["phong"]["P. KHÁCH"]["dien_tich_m2"] == pytest.approx(6.835 * 8.78)
    assert math.isclose(da["m_moi_px_trang_1"], 0.0254 / 150 * 100)
