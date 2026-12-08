import math

import pytest

from boc_khoi_luong import do_luong as dl


def test_chieu_dai_tam_giac_3_4_5():
    assert dl.chieu_dai([(0, 0), (3, 0), (3, 4)]) == 7
    assert dl.chieu_dai([(0, 0), (3, 4)]) == 5


def test_dien_tich_hinh_chu_nhat_va_chu_L():
    assert dl.dien_tich_da_giac([(0, 0), (100, 0), (100, 50), (0, 50)]) == 5000
    # chữ L: 4x4 bỏ góc 2x2 = 12 (tính tay)
    assert dl.dien_tich_da_giac([(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]) == 12
    # thứ tự ngược chiều kim đồng hồ cho cùng kết quả dương
    assert dl.dien_tich_da_giac([(0, 4), (2, 4), (2, 2), (4, 2), (4, 0), (0, 0)]) == 12
    # điểm cuối trùng điểm đầu (vẽ khép kín) không làm sai
    assert dl.dien_tich_da_giac([(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]) == 100


def test_da_giac_tu_cat():
    assert dl.da_giac_tu_cat([(0, 0), (10, 10), (10, 0), (0, 10)]) is True  # hình nơ
    assert dl.da_giac_tu_cat([(0, 0), (10, 0), (10, 10), (0, 10)]) is False
    assert dl.da_giac_tu_cat([(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]) is False


def test_ty_le_hai_diem_va_ty_le_ban_ve():
    assert dl.ty_le_tu_hai_diem((0, 0), (300, 400), 5.0) == pytest.approx(0.01)
    # 1:100 ở 72 DPI: 1 px = 1/72 inch giấy = 0,0254/72*100 m thật
    assert dl.ty_le_tu_ban_ve(100, 72) == pytest.approx(0.0254 / 72 * 100)
    assert dl.mau_so_tuong_duong(dl.ty_le_tu_ban_ve(50, 150), 150) == pytest.approx(50)
    assert dl.doc_ty_le("1:100") == 100
    assert dl.doc_ty_le("1/50") == 50
    with pytest.raises(dl.LoiDoLuong):
        dl.doc_ty_le("abc")
    with pytest.raises(dl.LoiDoLuong):
        dl.ty_le_tu_hai_diem((0, 0), (3, 0), 1.0)  # quá gần


def test_tim_ty_le_trong_chu():
    assert dl.tim_ty_le_trong_chu("MAT BANG TY LE 1:100, CHI TIET 1/20; ngay 12/2026") == [100, 20]


def test_tinh_the_tich_tru_lo_mo():
    # m_moi_px = 0.01 -> hình 1000x600 px = 10 x 6 m = 60 m2; lỗ 100x100 px = 1 m2; trừ cửa 1 m2; cao 0.1
    pd = {"loai": "the_tich", "diem": [[0, 0], [1000, 0], [1000, 600], [0, 600]], "chieu_cao": 0.1,
          "lo_mo": [[[10, 10], [110, 10], [110, 110], [10, 110]]], "tru": [{"ten": "x", "rong": 1, "cao": 1}]}
    kq = dl.tinh_phep_do(pd, 0.01)
    assert kq["kieu"] == "the_tich" and kq["don_vi"] == "m3"
    assert kq["gia_tri"] == pytest.approx((60 - 1 - 1) * 0.1)


def test_tinh_tuong_dai_x_cao_x_day_tru_cua():
    pd = {"loai": "dai", "diem": [[0, 0], [1000, 0]], "chieu_cao": 3.0, "day": 0.2,
          "tru": [{"ten": "D1", "rong": 0.9, "cao": 2.0, "so_luong": 2}], "he_so": 1}
    kq = dl.tinh_phep_do(pd, 0.01)  # dài 10 m
    assert kq["gia_tri"] == pytest.approx((10 * 3 - 0.9 * 2 * 2) * 0.2)
    assert "D1" in kq["dien_giai"]


def test_dem_khong_can_ty_le_va_chua_ty_le_tra_none():
    assert dl.tinh_phep_do({"loai": "dem", "diem": [[1, 1], [2, 2], [3, 3]]}, None)["gia_tri"] == 3
    assert dl.tinh_phep_do({"loai": "dai", "diem": [[0, 0], [5, 5]]}, None)["gia_tri"] is None


def test_canh_bao_tu_cat_va_gia_tri_am():
    kq = dl.tinh_phep_do({"loai": "dien_tich", "diem": [[0, 0], [100, 100], [100, 0], [0, 100]]}, 0.01)
    assert any("tự cắt" in c for c in kq["canh_bao"])
    kq = dl.tinh_phep_do({"loai": "dien_tich", "diem": [[0, 0], [100, 0], [100, 100], [0, 100]],
                          "tru": [{"rong": 5, "cao": 5}]}, 0.01)
    assert kq["gia_tri"] < 0 and kq["canh_bao"]


def test_quy_doi_don_vi():
    assert dl.quy_doi(250.0, "dien_tich", "100m2") == pytest.approx(2.5)
    assert dl.quy_doi(7.2, "the_tich", "m³") == pytest.approx(7.2)
    assert dl.quy_doi(8, "dem", "cái") == 8
    assert dl.quy_doi(8, "dem", "Bộ") == 8
    assert dl.quy_doi(7.2, "the_tich", "m2") is None
    assert dl.quy_doi(7.2, "the_tich", "tấn") is None


def test_lam_tron_chi_khi_hien_thi():
    # cộng số đủ rồi mới làm tròn khác cộng số đã làm tròn
    ds = [0.335, 0.335, 0.335]
    assert dl.lam_tron(sum(ds), 2) == 1.01
    assert sum(dl.lam_tron(x, 2) for x in ds) == pytest.approx(1.02)
    assert dl.lam_tron(2.5, 0) == 3  # nửa lên, không làm tròn kiểu ngân hàng
    assert dl.so_vn(12345.678) == "12.345,68"


def test_kiem_diem_bao_loi_ro():
    with pytest.raises(dl.LoiDoLuong):
        dl.kiem_diem([[1, 2], [3]])
    with pytest.raises(dl.LoiDoLuong):
        dl.kiem_diem([[1, math.inf]])
