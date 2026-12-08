import numpy as np
import pytest

from boc_khoi_luong import net_ve
from boc_khoi_luong.muc_luc import doc_khung_ten, muc_luc_pdf, tim_chu_tren_ban_ve
from boc_khoi_luong.net_ve import LoiNetVe, TrangNetVe


def _tnv(chu):
    d = np.zeros((0, 4))
    return TrangNetVe(trang=1, dpi=150, rong_px=2480, cao_px=1754, doan=d, rong_net=np.zeros(0),
                      mau=np.zeros(0, np.int32), bang_mau=[], nhom=np.zeros(0, np.int64), tu_cong=np.zeros(0, bool), chu=chu)


def _dong(text, x0, y0, h=15.0, rong_ky_tu=9.0):
    """Các từ của một dòng chữ ngang (mỗi ký tự rộng rong_ky_tu)."""
    out, x = [], x0
    for t in text.split():
        out.append({"text": t, "x0": x, "y0": y0, "x1": x + len(t) * rong_ky_tu, "y1": y0 + h, "co": h, "dung": True})
        x += (len(t) + 1) * rong_ky_tu
    return out


@pytest.mark.parametrize("trang", [1, 2, 4])
def test_khung_ten_ban_ve_mau(ban_ve_tu_dong, trang):
    path, dap_an = ban_ve_tu_dong
    kt = doc_khung_ten(net_ve.doc_trang(path, trang, 150))
    assert kt["ky_hieu"] == dap_an["ky_hieu_ban_ve"][trang]
    assert kt["ten"] == dap_an["ten_ban_ve"][trang]
    assert kt["ty_le_ghi"] == {1: "1:100", 2: "NHƯ HÌNH", 4: "1:50"}[trang]
    assert kt["cong_trinh"] == "NHÀ Ở MẪU"
    x0, y0, x1, y1 = kt["vi_tri"]
    assert x0 > 2480 / 2 and y0 > 1754 / 2              # khung tên ở góc dưới phải


def test_muc_luc_ca_tep(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    ml = muc_luc_pdf(path, 150)
    assert [r["trang"] for r in ml] == [1, 2, 3, 4]
    assert [r["ky_hieu"] for r in ml] == ["KT-01", "KT-02", None, "KT-03"]
    assert ml[2]["la_ban_scan"] and ml[2]["ten"] is None and ml[2]["vi_tri"] is None
    assert [r["trang"] for r in muc_luc_pdf(path, 150, trang=[2, 4])] == [2, 4]


def test_nhan_va_gia_tri_khac_o():
    """Khung tên kẻ ô: nhãn một ô, giá trị ở ô bên phải hoặc ngay dưới."""
    chu = (_dong("TÊN BẢN VẼ", 1800, 1500) + _dong("MẶT BẰNG MÓNG", 2000, 1500)
           + _dong("SỐ HIỆU BẢN VẼ", 1800, 1600) + _dong("KC-05", 1800, 1625)
           + _dong("Tỷ lệ", 2200, 1600) + _dong("1/100", 2300, 1600))
    kt = doc_khung_ten(_tnv(chu))
    assert kt["ten"] == "MẶT BẰNG MÓNG"
    assert kt["ky_hieu"] == "KC-05"
    assert kt["ty_le_ghi"] == "1/100"
    assert kt["cong_trinh"] is None


def test_uu_tien_goc_duoi_phai_va_bo_ky_hieu_bang():
    chu = (_dong("KÝ HIỆU", 300, 300) + _dong("D1", 300, 330)              # cột "KÝ HIỆU" của bảng cửa
           + _dong("TỶ LỆ: 1:20", 300, 200)                                # ghi chú hình chi tiết
           + _dong("TỶ LỆ: 1:100", 2000, 1650) + _dong("KÝ HIỆU: A-101", 2000, 1680))
    kt = doc_khung_ten(_tnv(chu))
    assert kt["ty_le_ghi"] == "1:100"
    assert kt["ky_hieu"] == "A-101"
    kt2 = doc_khung_ten(_tnv(_dong("KÝ HIỆU", 300, 300) + _dong("D1", 300, 330)))
    assert kt2["ky_hieu"] is None


def test_tim_chu(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    kq = tim_chu_tren_ban_ve(path, "phòng p. khach", 150)
    assert kq["tong"] == 0
    kq = tim_chu_tren_ban_ve(path, "p. khách", 150)
    assert kq["so_trang_co"] == 1 and kq["trang"][0]["trang"] == 1
    assert kq["trang"][0]["vi_tri"][0]["text"] == "P. KHÁCH"
    assert kq["trang_scan"] == [3]
    kq = tim_chu_tren_ban_ve(path, "CONG TRINH", 150)
    assert [t["trang"] for t in kq["trang"]] == [1, 2, 4]
    assert tim_chu_tren_ban_ve(path, "tl 1:20", 150)["trang"][0]["trang"] == 2
    kq = tim_chu_tren_ban_ve(path, "9000", 150, trang=1)            # chữ kích thước xoay dọc
    assert kq["tong"] == 1
    x0, y0, x1, y1 = kq["trang"][0]["vi_tri"][0]["khung"]
    assert y1 - y0 > x1 - x0


def test_tim_chu_loi(ban_ve_tu_dong):
    path, _ = ban_ve_tu_dong
    with pytest.raises(LoiNetVe):
        tim_chu_tren_ban_ve(path, "  ", 150)
    with pytest.raises(LoiNetVe):
        tim_chu_tren_ban_ve(path, "KT", 150, trang=9)
