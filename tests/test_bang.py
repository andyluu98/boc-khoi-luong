import time

import numpy as np
import pytest

import ban_ve_mau
from boc_khoi_luong import bang, net_ve


def test_doc_bang_thong_ke_cua(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    t0 = time.perf_counter()
    ds = bang.tim_bang(t)
    assert time.perf_counter() - t0 < 2
    assert len(ds) == 1                      # tường nhà, ô mẫu vật liệu, khung tên không bị nhận nhầm là bảng
    b = ds[0]
    assert b["tieu_de"] == "BẢNG THỐNG KÊ CỬA"
    assert b["hang"] == ban_ve_mau.BANG_CUA == dap_an["bang_cua"]
    assert (b["so_hang"], b["so_cot"]) == (4, 3) and b["o_gop"] == []
    x0, y0 = ban_ve_mau.px(*ban_ve_mau.BANG_CUA_GOC)
    assert b["khung"][0] == pytest.approx(x0, abs=1) and b["khung"][1] == pytest.approx(y0, abs=1)
    assert [bang.so_trong_o(h[2]) for h in b["hang"][1:]] == [1, 1, 1]
    assert bang.so_trong_o(b["hang"][1][1]) == "900x2200"


def test_loc_theo_tu_khoa(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    assert len(bang.tim_bang(t, "thống kê cửa")) == 1
    assert len(bang.tim_bang(t, "D3")) == 1
    assert bang.tim_bang(t, "thép") == []


def test_trang_khong_co_bang(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    for trang in (2, 4):
        assert bang.tim_bang(net_ve.doc_trang(path, trang, 150)) == []


def _tu(text, x0, y0, co=10.0):
    return {"text": text, "x0": x0, "y0": y0, "x1": x0 + 0.6 * co * len(text), "y1": y0 + co, "co": co, "dung": True}


def test_o_gop_va_net_ke_dut_khuc():
    """Bảng 4 hàng x 3 cột, hàng tiêu đề gộp 2 cột; đường kẻ ngoài vẽ thành nhiều đoạn nối nhau."""
    seg = []
    xs, ys = [100, 160, 240, 300], [100, 120, 140, 160, 180]
    for y in ys:                                                    # đường ngang, tách 2 đoạn nối nhau
        seg += [(100, y, 200, y), (200, y, 300, y)]
    for x in xs:
        if x == 160:
            seg.append((x, 100, x, 180))
        elif x == 240:
            seg.append((x, 120, x, 180))                            # không cắt qua ô gộp phía trên
        else:
            seg += [(x, 100, x, 140), (x, 140, x, 180)]
    seg.append((5, 400, 6, 400))
    doan = np.array(seg, dtype=float)
    n = len(doan)
    chu = [_tu("BẢNG THỐNG KÊ THÉP", 100, 85), _tu("STT", 105, 105), _tu("KHỐI LƯỢNG", 165, 105),
           _tu("1", 105, 125), _tu("1.234,5", 165, 125), _tu("kg", 245, 125),
           _tu("2", 105, 145), _tu("23,8", 165, 145), _tu("kg", 245, 145)]
    t = net_ve.TrangNetVe(trang=1, dpi=150, rong_px=500, cao_px=500, doan=doan, rong_net=np.full(n, 0.5),
                          mau=np.zeros(n, dtype=np.int32), bang_mau=["0"], nhom=np.arange(n),
                          tu_cong=np.zeros(n, dtype=bool), chu=chu)
    ds = bang.tim_bang(t)
    assert len(ds) == 1
    b = ds[0]
    assert b["tieu_de"] == "BẢNG THỐNG KÊ THÉP"
    assert b["hang"][0] == ["STT", "KHỐI LƯỢNG", ""]
    assert b["o_gop"] == [{"hang": 0, "cot": 1, "so_hang": 1, "so_cot": 2}]
    assert b["hang"][1] == ["1", "1.234,5", "kg"] and b["hang"][3] == ["", "", ""]
    assert bang.so_trong_o(b["hang"][1][1]) == 1234.5


@pytest.mark.parametrize("text, so", [
    ("1.234,5", 1234.5), ("3.600", 3600.0), ("23,38", 23.38), ("2.5", 2.5), ("0.750", 0.75),
    ("1,234,567", 1234567.0), ("12.345.678", 12345678.0), ("1 234,5", 1234.5), ("-12", -12.0), (" 7 ", 7.0),
])
def test_so_trong_o(text, so):
    assert bang.so_trong_o(text) == pytest.approx(so)


@pytest.mark.parametrize("text", ["900x2200", "D1", "", "Φ12a200", "1,2,3", "23,38 m2"])
def test_so_trong_o_giu_chu(text):
    assert bang.so_trong_o(text) == text.strip()
