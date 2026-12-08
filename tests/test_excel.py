import openpyxl
import pytest

from boc_khoi_luong import du_an, excel


def _doc(path):
    return openpyxl.load_workbook(path)


def test_xuat_excel_cong_thuc_va_dinh_dang(du_an_mau):
    tm = du_an_mau["thu_muc"]
    kq = excel.xuat(tm)
    assert kq["tep"].endswith("01_bang-khoi-luong-nha-mau-1-tang-ban-ve-mau-tu-tao.xlsx")
    wb = _doc(kq["tep"])
    assert wb.sheetnames == ["BangKhoiLuong", "TongHop", "Nguon"]
    ws = wb["BangKhoiLuong"]
    assert [ws.cell(4, c).value for c in range(1, 10)] == excel.COT
    # hạng mục 1 ở dòng 6: khối lượng là công thức SUM các dòng chi tiết
    assert ws["A6"].value == 1
    assert ws["B6"].value == excel.CHO_BO_SUNG
    assert ws["F6"].value == "=SUM(F7:F7)"
    assert ws["F7"].value == pytest.approx(7.2)
    assert ws["G6"].value == excel.CHO_BO_SUNG
    assert ws["H6"].value.startswith("=IF(ISNUMBER(G6)")
    assert ws["A6"].font.name == "Times New Roman"
    assert "trang 1" in ws["I7"].value
    # tường: (32 x 3,3 - 6,96) x 0,22
    tuong = [r for r in range(6, ws.max_row + 1) if ws.cell(r, 3).value and "tường" in ws.cell(r, 3).value]
    assert ws.cell(tuong[0] + 1, 6).value == pytest.approx((32 * 3.3 - 6.96) * 0.22)
    th = wb["TongHop"]
    assert th["E4"].value == "='BangKhoiLuong'!F6"
    assert th.cell(th.max_row, 7).value.startswith("=SUM(G4:")


def test_khong_ghi_de_va_danh_so_tiep(du_an_mau):
    tm = du_an_mau["thu_muc"]
    a = excel.xuat(tm)["tep"]
    b = excel.xuat(tm)["tep"]
    assert a != b and "02_" in b


def test_chu_nguoi_dung_khong_thanh_cong_thuc(du_an_mau):
    tm = du_an_mau["thu_muc"]
    du_an.them_hang_muc(tm, "=HYPERLINK(\"http://x\")", "m2")
    wb = _doc(excel.xuat(tm)["tep"])
    ws = wb["BangKhoiLuong"]
    o = next(ws.cell(r, 3) for r in range(6, ws.max_row + 1) if str(ws.cell(r, 3).value).startswith("=HYPER"))
    assert o.data_type == "s"


def test_doi_don_vi_100m2_va_chua_gan(du_an_mau):
    tm = du_an_mau["thu_muc"]
    hm = du_an.them_hang_muc(tm, "Ván khuôn sàn (mẫu)", "100m2")
    du_an.them_phep_do(tm, {"ban_ve": "bv1", "trang": 1, "loai": "dien_tich", "hang_muc": hm["id"],
                            "diem": [[0, 0], [1000, 0], [1000, 1000], [0, 1000]]})
    du_an.them_phep_do(tm, {"ban_ve": "bv1", "trang": 1, "loai": "dem", "diem": [[10, 10]]})
    wb = _doc(excel.xuat(tm)["tep"])
    ws = wb["BangKhoiLuong"]
    r = next(r for r in range(6, ws.max_row + 1) if ws.cell(r, 3).value == "Ván khuôn sàn (mẫu)")
    m = 0.0254 / 150 * 50
    assert ws.cell(r + 1, 6).value == pytest.approx(1000 * 1000 * m * m / 100)
    assert "chia 100" in ws.cell(r + 1, 5).value
    assert any("CHƯA GẮN" in str(ws.cell(x, 3).value) for x in range(6, ws.max_row + 1))


def test_thu_muc_xuat_khong_hop_le(du_an_mau, tmp_path):
    with pytest.raises(ValueError):
        excel.xuat(du_an_mau["thu_muc"], "tuong-doi")
    kq = excel.xuat(du_an_mau["thu_muc"], str(tmp_path / "ra"))
    assert kq["tep"].startswith(str(tmp_path / "ra"))
