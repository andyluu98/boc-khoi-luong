import numpy as np
import pytest

from boc_khoi_luong import net_ve
from boc_khoi_luong.net_ve import TrangNetVe
from boc_khoi_luong.ty_le_tu_dong import (doc_chu_ty_le, gia_tri_kich_thuoc, gom_kich_thuoc, quyet_dinh_ty_le,
                                          tim_kich_thuoc)


def _m_moi_px(mau, dpi=150):
    return 0.0254 / dpi * mau


def _tnv(doan, chu, dpi=150):
    d = np.asarray(doan, dtype=float).reshape(-1, 4)
    n = len(d)
    return TrangNetVe(trang=1, dpi=dpi, rong_px=2480, cao_px=1754, doan=d, rong_net=np.full(n, 0.5),
                      mau=np.zeros(n, np.int32), bang_mau=["0"], nhom=np.arange(n), tu_cong=np.zeros(n, bool), chu=chu)


def _tu(text, x0, y0, x1, y1, dung=True):
    return {"text": text, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "co": min(x1 - x0, y1 - y0), "dung": dung}


def _kt_ngang(x0, x1, y, text, cat_quanh_chu=False):
    """Đường kích thước ngang có hai đường gióng; chữ ở trên (hoặc giữa đường, đường bị cắt quanh chữ)."""
    cx = (x0 + x1) / 2
    gion = [(x0, y - 8, x0, y + 16), (x1, y - 8, x1, y + 16)]
    if cat_quanh_chu:
        return [(x0, y, cx - 25, y), (cx + 25, y, x1, y)] + gion, _tu(text, cx - 16, y - 6, cx + 16, y + 6)
    return [(x0, y, x1, y)] + gion, _tu(text, cx - 16, y - 14, cx + 16, y - 2)


# ---------------------------------------------------------------- bản vẽ mẫu có đáp án

def test_trang_1_ap_dung_hai_tin_hieu(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    kq = quyet_dinh_ty_le(net_ve.doc_trang(path, 1, 150))
    assert kq["quyet_dinh"] == "ap_dung"
    assert kq["ty_le"] == dap_an["ty_le"][1] == "1:100"
    assert kq["mau_so"] == 100
    assert kq["m_moi_px"] == pytest.approx(dap_an["m_moi_px_trang_1"], rel=1e-9)
    assert kq["so_tin_hieu"] == 2 and "Hai tín hiệu" in kq["ly_do"]
    kt = {t["text"]: t for t in kq["tin_hieu"] if t["loai"] == "kich_thuoc"}
    assert set(kt) == {"7000", "5000", "12000", "9000"}       # cả kích thước chữ dọc 9000
    for t in kt.values():
        assert t["mau_so"] == pytest.approx(100, rel=0.005)
    # kích thước nối tiếp chung một đường: mỗi số đo đúng đoạn của nó giữa hai đường gióng
    assert kt["7000"]["dai_px"] == pytest.approx(7 / dap_an["m_moi_px_trang_1"], rel=0.005)
    assert kt["5000"]["dai_px"] == pytest.approx(5 / dap_an["m_moi_px_trang_1"], rel=0.005)
    assert kt["7000"]["cach"] == "duong_giong"
    assert any(t["loai"] == "chu" and t["ty_le"] == "1:100" for t in kq["tin_hieu"])


def test_trang_2_hai_ty_le_phai_hoi(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    kq = quyet_dinh_ty_le(net_ve.doc_trang(path, 2, 150))
    assert kq["quyet_dinh"] == "hoi"
    assert kq["ty_le"] is None and kq["m_moi_px"] is None
    lc = {o["ty_le"]: o for o in kq["lua_chon"]}
    assert set(lc) == {"1:20", "1:50"}
    for o in lc.values():                    # mỗi tỷ lệ có cả chữ ghi lẫn kích thước đo xác nhận
        assert set(o["nguon"]) == {"chu", "kich_thuoc"} and o["so_kich_thuoc"] == 1
        assert o["vi_tri_chu"] and o["vi_tri_kich_thuoc"]
    assert lc["1:20"]["vi_tri_kich_thuoc"][0]["text"] == "1200"
    assert lc["1:50"]["vi_tri_kich_thuoc"][0]["text"] == "4000"
    assert any(t["loai"] == "chu_khong_ro" for t in kq["tin_hieu"])
    assert "NHƯ HÌNH" in kq["ly_do"]


def test_trang_3_ban_scan(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    kq = quyet_dinh_ty_le(net_ve.doc_trang(path, 3, 150))
    assert kq["la_ban_scan"] and kq["quyet_dinh"] == "hoi" and kq["ty_le"] is None
    assert "scan" in kq["ly_do"]


def test_trang_4_lech_chu_va_kich_thuoc(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    kq = quyet_dinh_ty_le(net_ve.doc_trang(path, 4, 150))
    assert kq["quyet_dinh"] == "hoi" and kq["ty_le"] is None
    assert "thu nhỏ" in kq["ly_do"]
    de_xuat = kq["de_xuat"]
    assert de_xuat["ty_le"] == "1:100" and de_xuat["nguon"] == ["kich_thuoc"] and de_xuat["de_xuat"]
    assert de_xuat["m_moi_px_do"] == pytest.approx(_m_moi_px(100), rel=0.005)
    chu = [o for o in kq["lua_chon"] if "chu" in o["nguon"]]
    assert [o["ty_le"] for o in chu] == ["1:50"] and not chu[0]["de_xuat"]


# ---------------------------------------------------------------- chữ ghi tỷ lệ

@pytest.mark.parametrize("text, mau", [
    ("TỶ LỆ 1:100", 100), ("TL 1/100", 100), ("TL: 1:50", 50), ("SCALE 1:100", 100), ("Tỷ lệ: 1 : 25", 25),
    ("MẶT BẰNG TẦNG 2 1:100", 100), ("T.L 1/20", 20),
])
def test_doc_chu_ty_le(text, mau):
    kq = [r for r in doc_chu_ty_le(text) if not r["khong_ro"]]
    assert [r["mau_so"] for r in kq] == [mau]


@pytest.mark.parametrize("text", ["TỶ LỆ: NHƯ HÌNH", "KHÔNG THEO TỶ LỆ", "NTS", "SCALE: AS NOTED", "N.T.S"])
def test_ty_le_khong_ro(text):
    kq = doc_chu_ty_le(text)
    assert kq and all(r["khong_ro"] for r in kq)


@pytest.mark.parametrize("text", ["i = 1:10", "ĐỘ DỐC 1:2", "NGÀY 1/12/2026", "1:3", "ghi chú như hình vẽ bên"])
def test_khong_phai_ty_le(text):
    assert doc_chu_ty_le(text) == []


@pytest.mark.parametrize("text, gia_tri", [("7000", 7000), ("3.600", 3600), ("3,600", 3600), ("1200", 1200),
                                           ("23,38", None), ("1", None), ("900x2200", None), ("50", None), ("+3600", None)])
def test_gia_tri_kich_thuoc(text, gia_tri):
    assert gia_tri_kich_thuoc(text) == gia_tri


# ---------------------------------------------------------------- trang dựng tay

def test_chi_chu_ghi_la_mot_tin_hieu():
    tnv = _tnv([(100, 100, 300, 100)], [_tu("TỶ", 2000, 1660, 2020, 1675), _tu("LỆ", 2025, 1660, 2045, 1675),
                                       _tu("1:200", 2050, 1660, 2100, 1675)])
    kq = quyet_dinh_ty_le(tnv)
    assert kq["quyet_dinh"] == "ap_dung" and kq["ty_le"] == "1:200" and kq["so_tin_hieu"] == 1
    assert "Một tín hiệu" in kq["ly_do"]
    assert kq["m_moi_px"] == pytest.approx(_m_moi_px(200))


def test_nhan_ty_le_o_rieng_mot_o():
    """Nhãn "TỶ LỆ" một ô, giá trị 1:30 (không thông dụng) ở ô bên phải vẫn đọc được."""
    tnv = _tnv([(100, 100, 300, 100)], [_tu("TỶ", 1900, 1660, 1920, 1675), _tu("LỆ", 1925, 1660, 1945, 1675),
                                       _tu("1:30", 2050, 1660, 2090, 1675)])
    kq = quyet_dinh_ty_le(tnv)
    assert kq["quyet_dinh"] == "ap_dung" and kq["ty_le"] == "1:30"


def test_chi_kich_thuoc_hai_cai_cung_ty_le():
    s = 1 / _m_moi_px(50) / 1000                        # px trên 1 mm thật ở 1:50
    d1, w1 = _kt_ngang(200, 200 + 3000 * s, 300, "3000")
    d2, w2 = _kt_ngang(200, 200 + 4500 * s, 500, "4.500", cat_quanh_chu=True)
    kq = quyet_dinh_ty_le(_tnv(d1 + d2, [w1, w2]))
    assert kq["quyet_dinh"] == "ap_dung" and kq["ty_le"] == "1:50" and kq["so_tin_hieu"] == 1
    assert kq["m_moi_px"] == pytest.approx(_m_moi_px(50), rel=0.005)
    kt = [t for t in kq["tin_hieu"] if t["loai"] == "kich_thuoc"]
    assert {t["cach"] for t in kt} == {"duong_giong"}     # đường bị cắt quanh chữ vẫn đo giữa hai đường gióng


def test_mot_kich_thuoc_chua_du_can_cu():
    s = 1 / _m_moi_px(50) / 1000
    d1, w1 = _kt_ngang(200, 200 + 3000 * s, 300, "3000")
    kq = quyet_dinh_ty_le(_tnv(d1, [w1]))
    assert kq["quyet_dinh"] == "hoi" and kq["de_xuat"]["ty_le"] == "1:50"


def test_kich_thuoc_chu_doc():
    s = 1 / _m_moi_px(100) / 1000
    y0, y1, x = 300, 300 + 6000 * s, 400
    doan = [(x, y0, x, y1), (x - 8, y0, x + 16, y0), (x - 8, y1, x + 16, y1)]
    cy = (y0 + y1) / 2
    kt = tim_kich_thuoc(_tnv(doan, [_tu("6000", x - 13, cy - 16, x - 1, cy + 16, dung=False)]))
    assert len(kt) == 1 and kt[0]["cach"] == "duong_giong"
    assert kt[0]["mau_so"] == pytest.approx(100, rel=0.002)


def test_chu_va_kich_thuoc_nhieu_ty_le_thi_hoi():
    s50, s20 = 1 / _m_moi_px(50) / 1000, 1 / _m_moi_px(20) / 1000
    d1, w1 = _kt_ngang(200, 200 + 3000 * s50, 300, "3000")
    d2, w2 = _kt_ngang(200, 200 + 1000 * s20, 700, "1000")
    tnv = _tnv(d1 + d2, [w1, w2, _tu("TỶ", 2000, 1660, 2020, 1675), _tu("LỆ:", 2025, 1660, 2050, 1675),
                         _tu("1:50", 2055, 1660, 2095, 1675)])
    kq = quyet_dinh_ty_le(tnv)
    assert kq["quyet_dinh"] == "hoi"
    assert {o["ty_le"] for o in kq["lua_chon"]} == {"1:50", "1:20"}
    assert kq["de_xuat"]["ty_le"] == "1:50"


def test_khong_co_gi():
    kq = quyet_dinh_ty_le(_tnv([(0, 0, 100, 0)] * 25, []))
    assert kq["quyet_dinh"] == "hoi" and kq["lua_chon"] == [] and "hai điểm" in kq["ly_do"]


def test_gom_kich_thuoc():
    ds = [{"mau_so": m, "m_moi_px": _m_moi_px(m)} for m in (99.5, 100.4, 100.9, 49.8)]
    cum = gom_kich_thuoc(ds)
    assert [(c["ty_le"], c["so_kich_thuoc"]) for c in cum] == [("1:100", 3), ("1:50", 1)]
    assert gom_kich_thuoc([{"mau_so": 87.0, "m_moi_px": _m_moi_px(87)}])[0]["chuan"] is False
