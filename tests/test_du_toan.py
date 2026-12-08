"""Kiểm đọc bảng đơn giá, sheet "Dự toán" và cảnh báo đề xuất chưa duyệt.

MỌI ĐƠN GIÁ TRONG TỆP NÀY LÀ SỐ GIẢ LẬP để kiểm công thức, không phải đơn giá thật của địa phương hay đơn vị nào.
"""

import re

import openpyxl
import pytest
from openpyxl import Workbook

from boc_khoi_luong import du_an, du_toan, excel, tong_hop

GHI_CHU_GIA_LAP = "SỐ GIẢ LẬP ĐỂ KIỂM THỬ, KHÔNG PHẢI ĐƠN GIÁ THẬT"

TEN_SAN = "Bê tông sàn tầng 2, dày 120, đá 1x2, mác 250 (mẫu)"
TEN_TUONG = "Xây tường gạch đặc dày 220, vữa mác 75 (mẫu)"
TEN_LAT = "Lát nền phòng khách gạch 600x600 (mẫu)"
TEN_COT = "Cột BTCT 220x220, đếm để đối chiếu (mẫu)"


# ---------------------------------------------------------------- tính công thức (đủ cho các dạng excel.py sinh)

def _gia_tri(wb, sheet, coord, sau=0):
    assert sau < 50, "công thức lặp vòng"
    v = wb[sheet][coord].value
    if not (isinstance(v, str) and v.startswith("=")):
        return v
    f = v[1:]
    m = re.fullmatch(r"'([^']+)'!([A-Z]+\d+)", f)
    if m:
        x = _gia_tri(wb, m.group(1), m.group(2), sau + 1)
        return 0 if x is None else x
    m = re.fullmatch(r"SUM\(([A-Z]+)(\d+):([A-Z]+)(\d+)\)", f)
    if m:
        from openpyxl.utils import column_index_from_string, get_column_letter
        c1, c2 = column_index_from_string(m.group(1)), column_index_from_string(m.group(3))
        tong = 0.0
        for r in range(int(m.group(2)), int(m.group(4)) + 1):
            for c in range(c1, c2 + 1):
                x = _gia_tri(wb, sheet, f"{get_column_letter(c)}{r}", sau + 1)
                if isinstance(x, (int, float)) and not isinstance(x, bool):
                    tong += x
        return tong
    m = re.fullmatch(r"([A-Z]+\d+)\*([A-Z]+\d+)", f)
    if m:
        a, b = (_gia_tri(wb, sheet, m.group(i), sau + 1) for i in (1, 2))
        return (a or 0) * (b or 0)
    m = re.fullmatch(r'IF\(ISNUMBER\(([^)]+)\),(.+),"(.*)"\)', f)
    if m:
        ref = m.group(1)
        if "!" in ref:
            s, c = ref.split("!")
            x = _gia_tri(wb, s.strip("'"), c, sau + 1)
        else:
            x = _gia_tri(wb, sheet, ref, sau + 1)
        if not isinstance(x, (int, float)):
            return m.group(3)
        wb[sheet]["ZZ1"].value = "=" + m.group(2)
        try:
            return _gia_tri(wb, sheet, "ZZ1", sau + 1)
        finally:
            wb[sheet]["ZZ1"].value = None
    raise AssertionError(f"Không tính được công thức {v}")


# ---------------------------------------------------------------- tệp đơn giá giả lập

def _bang_xlsx(path, hai_tang=True):
    wb = Workbook()
    ws = wb.active
    ws.title = "DonGia"
    ws.append(["BẢNG ĐƠN GIÁ MẪU", None, None, None, GHI_CHU_GIA_LAP])
    if hai_tang:
        ws.append(["Mã hiệu", "Tên công tác", "Đơn vị", "Đơn giá (đồng)", None, None])
        ws.append([None, None, None, "Vật liệu", "Nhân công", "Máy"])
        ws.merge_cells("D2:F2")
    else:
        ws.append(["MA HIEU", "TEN CONG TAC", "DVT", "VL", "NC", "M"])
    ws.append(["(1)", "(2)", "(3)", "(4)", "(5)", "(6)"])
    ws.append(["PHẦN BÊ TÔNG", None, None, None, None, None])                 # dòng nhóm, bỏ qua
    ws.append(["GL.0001", "Bê tông sàn giả lập", "m3", 1000, 200, 50])         # ghép theo mã hiệu
    ws.append(["GL.0002", TEN_TUONG, "m3", "1.500", "300,5", None])            # ghép theo tên, chữ số kiểu VN
    ws.append(["GL.0003", TEN_LAT, "100m2", 90000, 10000, 0])                  # lệch đơn vị với m2
    ws.append(["GL.0004", "Công tác thiếu giá", "m2", None, None, None])       # lỗi: có đơn vị, thiếu giá
    ws.append(["GL.0005", "Công tác giá sai", "m2", "abc", 1, 1])              # lỗi: không phải số
    wb.save(path)
    return path


@pytest.fixture
def bang_gia(tmp_path):
    return _bang_xlsx(tmp_path / "don-gia-gia-lap.xlsx")


@pytest.fixture
def du_an_co_ma(du_an_mau):
    tm = du_an_mau["thu_muc"]
    du_an.sua_hang_muc(tm, du_an_mau["hang_muc"]["san"], {"ma_hieu": "gl.0001"})
    return du_an_mau


# ---------------------------------------------------------------- đọc bảng

def test_doc_bang_hai_tang_va_dong_loi(bang_gia):
    b = du_toan.doc_bang_don_gia(str(bang_gia))
    assert b["sheet"] == "DonGia" and b["dong_tieu_de"] == 2
    assert set(b["cot"]) == {"ma_hieu", "ten", "don_vi", "vat_lieu", "nhan_cong", "may"}
    ma = {d["ma_hieu"]: d for d in b["dong"]}
    assert set(ma) == {"GL.0001", "GL.0002", "GL.0003"}
    assert ma["GL.0001"]["don_gia"] == pytest.approx(1250)
    assert ma["GL.0002"]["vat_lieu"] == 1500 and ma["GL.0002"]["nhan_cong"] == pytest.approx(300.5)
    assert ma["GL.0002"]["may"] is None and ma["GL.0002"]["don_gia"] == pytest.approx(1800.5)
    assert ma["GL.0001"]["dong"] == 6
    dong_loi = sorted(x["dong"] for x in b["loi"])
    assert dong_loi == [9, 10]
    assert all("Dòng" in x["noi_dung"] for x in b["loi"])


def test_doc_bang_mot_tang_khong_dau(tmp_path):
    b = du_toan.doc_bang_don_gia(str(_bang_xlsx(tmp_path / "a.xlsx", hai_tang=False)))
    assert b["dong_tieu_de"] == 2 and len(b["dong"]) == 3


def test_doc_csv_cham_phay_va_don_gia_tong(tmp_path):
    p = tmp_path / "gia.csv"
    p.write_text(
        f"# {GHI_CHU_GIA_LAP}\n"
        "Mã hiệu;Tên công tác;Đơn vị tính;Đơn giá tổng hợp\n"
        "GL.1;Việc A;m2;1.234.567\n"
        "GL.2;Việc B;cái;12 500 đ\n"
        "GL.3;Việc C;m3;-5\n",
        encoding="utf-8-sig")
    b = du_toan.doc_bang_don_gia(str(p))
    assert [d["don_gia"] for d in b["dong"]] == [1234567, 12500]
    assert not b["dong"][0]["co_thanh_phan"]
    assert b["loi"][0]["dong"] == 5 and "âm" in b["loi"][0]["noi_dung"]


def test_doc_bang_canh_bao_don_gia_lech_tong(tmp_path):
    p = tmp_path / "gia.csv"
    p.write_text("ma hieu,ten cong tac,don vi,vat lieu,nhan cong,may,don gia\n"
                 "GL.1,Viec A,m2,100,20,0,999\n", encoding="utf-8")
    b = du_toan.doc_bang_don_gia(str(p))
    assert b["dong"][0]["don_gia"] == 120
    assert b["canh_bao"] and "khác tổng" in b["canh_bao"][0]


@pytest.mark.parametrize("ten, mong", [
    ("Mã hiệu", "ma_hieu"), ("MA HIEU DON GIA", "ma_hieu"), ("Tên công tác", "ten"), ("ĐVT", "don_vi"),
    ("Đơn giá vật liệu", "vat_lieu"), ("NC", "nhan_cong"), ("Máy thi công", "may"), ("Đơn giá (VNĐ)", "don_gia"),
    ("Thành tiền", None), ("Tên công trình: Nhà A", None),
])
def test_nhan_dien_cot(ten, mong):
    assert du_toan.nhan_dien_cot(ten) == mong


@pytest.mark.parametrize("vao, ra", [
    (1500, 1500.0), ("1.500", 1500.0), ("1.234,5", 1234.5), ("1,234,567.5", 1234567.5), ("2,5", 2.5),
    ("12 500 đ", 12500.0), ("", None), (None, None),
])
def test_doc_so(vao, ra):
    assert du_toan.doc_so(vao) == ra


def test_doc_bang_loi_ro(tmp_path):
    with pytest.raises(du_toan.LoiDuToan, match="tuyệt đối"):
        du_toan.doc_bang_don_gia("gia.xlsx")
    with pytest.raises(du_toan.LoiDuToan, match="Không thấy"):
        du_toan.doc_bang_don_gia(str(tmp_path / "khong-co.xlsx"))
    p = tmp_path / "gia.txt"
    p.write_text("x", encoding="utf-8")
    with pytest.raises(du_toan.LoiDuToan, match=".xlsx hoặc .csv"):
        du_toan.doc_bang_don_gia(str(p))
    q = tmp_path / "rong.csv"
    q.write_text("a,b,c\n1,2,3\n", encoding="utf-8")
    with pytest.raises(du_toan.LoiDuToan, match="tiêu đề"):
        du_toan.doc_bang_don_gia(str(q))


def test_ma_hieu_trung_khac_gia_khong_dung(tmp_path):
    p = tmp_path / "gia.csv"
    p.write_text("ma hieu,ten cong tac,don vi,don gia\nGL.1,A,m2,100\nGL.1,A,m2,200\n", encoding="utf-8")
    b = du_toan.doc_bang_don_gia(str(p))
    assert any("GL.1" in x["noi_dung"] for x in b["loi"])
    g = du_toan.ghep_don_gia([{"id": "hm1", "ma_hieu": "GL.1", "ten": "A", "don_vi": "m2"}], b)
    assert g[0]["gia"] is None and "giá khác nhau" in g[0]["ly_do"]


# ---------------------------------------------------------------- sheet Dự toán

def test_xuat_du_toan_cong_thuc_va_tong(du_an_co_ma, bang_gia):
    tm = du_an_co_ma["thu_muc"]
    kq = excel.xuat(tm, bang_don_gia=str(bang_gia))
    wb = openpyxl.load_workbook(kq["tep"])
    assert wb.sheetnames == ["BangKhoiLuong", "TongHop", excel.SHEET_DU_TOAN, "Nguon"]
    ws = wb[excel.SHEET_DU_TOAN]
    assert [ws.cell(4, c).value for c in range(1, 15)] == excel.COT_DU_TOAN
    assert ws["A6"].font.name == "Times New Roman"

    th = wb["TongHop"]
    hang = {ws.cell(r, 3).value: r for r in range(6, 10)}
    assert set(hang) == {TEN_SAN, TEN_TUONG, TEN_LAT, TEN_COT}
    for ten, r in hang.items():
        # khối lượng trỏ đúng dòng TongHop của cùng hạng mục
        ref = ws.cell(r, 5).value
        m = re.fullmatch(r"='TongHop'!E(\d+)", ref)
        assert m and th.cell(int(m.group(1)), 3).value == ten

    r = hang[TEN_SAN]  # ghép theo mã hiệu
    assert ws.cell(r, 2).value == "gl.0001"
    assert [ws.cell(r, c).value for c in (6, 7, 8)] == [1000, 200, 50]
    assert ws.cell(r, 9).value == f"=SUM(F{r}:H{r})"
    assert ws.cell(r, 10).value == f"=E{r}*F{r}" and ws.cell(r, 13).value == f"=E{r}*I{r}"
    assert "dòng 6" in ws.cell(r, 14).value and "mã hiệu" in ws.cell(r, 14).value

    r2 = hang[TEN_TUONG]  # ghép theo tên, mã hiệu lấy từ bảng
    assert ws.cell(r2, 2).value == "GL.0002" and "tên công tác" in ws.cell(r2, 14).value

    for ten in (TEN_LAT, TEN_COT):  # lệch đơn vị, không có trong bảng
        rr = hang[ten]
        assert ws.cell(rr, 9).value == excel.CHO_BO_SUNG
        assert ws.cell(rr, 13).value.startswith("=IF(ISNUMBER(I")
        assert _gia_tri(wb, excel.SHEET_DU_TOAN, f"M{rr}") == excel.CHO_BO_SUNG
    assert "Đơn vị lệch" in ws.cell(hang[TEN_LAT], 14).value

    # tổng: công thức SUM, tính lại khớp khối lượng x đơn giá trên số đầy đủ
    r_tong = kq["du_toan"]["dong_tong"]
    assert ws.cell(r_tong, 13).value == f"=SUM(M6:M{r_tong - 1})"
    kl = {g["ten"]: g["khoi_luong"] for g in tong_hop.tinh(du_an.doc(tm))["theo_hang_muc"]}
    mong = kl[TEN_SAN] * 1250 + kl[TEN_TUONG] * 1800.5
    assert _gia_tri(wb, excel.SHEET_DU_TOAN, f"M{r_tong}") == pytest.approx(mong)
    assert kq["du_toan"]["tong_tinh_lai"] == pytest.approx(mong)
    assert _gia_tri(wb, excel.SHEET_DU_TOAN, f"J{r_tong}") == pytest.approx(kl[TEN_SAN] * 1000 + kl[TEN_TUONG] * 1500)
    assert _gia_tri(wb, excel.SHEET_DU_TOAN, f"L{r_tong}") == pytest.approx(kl[TEN_SAN] * 50)

    # bảng chính: đơn giá trỏ sang Dự toán, thành tiền TongHop ra cùng tổng
    bkl = wb["BangKhoiLuong"]
    r_bkl = next(x for x in range(6, bkl.max_row + 1) if bkl.cell(x, 3).value == TEN_SAN)
    assert bkl.cell(r_bkl, 7).value == f"='{excel.SHEET_DU_TOAN}'!I{r}"
    r_lat = next(x for x in range(6, bkl.max_row + 1) if bkl.cell(x, 3).value == TEN_LAT)
    assert bkl.cell(r_lat, 7).value == excel.CHO_BO_SUNG
    assert _gia_tri(wb, "TongHop", f"G{th.max_row}") == pytest.approx(mong)

    # cuối sheet: không thuế, phí; liệt kê hạng mục thiếu giá và dòng lỗi của bảng
    chu = " ".join(str(ws.cell(x, c).value or "") for x in range(r_tong, ws.max_row + 1) for c in (3, 14))
    assert "Chưa gồm thuế" in chu and "CHƯA CÓ ĐƠN GIÁ (2" in chu and "Dòng 9" in chu
    assert {t["ten"] for t in kq["du_toan"]["thieu_gia"]} == {TEN_LAT, TEN_COT}
    assert kq["du_toan"]["so_hang_muc_co_gia"] == 2
    # không có dòng thuế, chi phí chung, hao hụt nào được tự thêm vào phần tính tiền
    assert ws.cell(r_tong - 1, 1).value == 4 and ws.cell(r_tong + 1, 13).value is None
    assert any("Bảng đơn giá" == wb["Nguon"].cell(x, 1).value for x in range(1, wb["Nguon"].max_row + 1))


def test_xuat_khong_bang_gia_giu_nguyen(du_an_mau):
    kq = excel.xuat(du_an_mau["thu_muc"])
    assert "du_toan" not in kq
    assert openpyxl.load_workbook(kq["tep"]).sheetnames == ["BangKhoiLuong", "TongHop", "Nguon"]


def test_bang_gia_loi_khong_tao_tep(du_an_mau, tmp_path):
    q = tmp_path / "rong.csv"
    q.write_text("a,b\n", encoding="utf-8")
    ra = tmp_path / "ra"
    with pytest.raises(du_toan.LoiDuToan):
        excel.xuat(du_an_mau["thu_muc"], str(ra), bang_don_gia=str(q))
    assert not list(ra.glob("*.xlsx"))


# ---------------------------------------------------------------- đề xuất chưa duyệt

def test_canh_bao_de_xuat_chua_duyet_va_khong_vao_excel(du_an_mau):
    tm = du_an_mau["thu_muc"]
    bv = du_an_mau["ban_ve"]
    hm = du_an_mau["hang_muc"]["cot"]
    du_an.them_de_xuat(tm, [{"ban_ve": bv, "trang": 1, "loai": "dem", "diem": [[10, 10], [20, 20]], "hang_muc": hm,
                             "do_tin_cay": 0.9},
                            {"ban_ve": bv, "trang": 1, "loai": "dem", "diem": [[30, 30]], "hang_muc": hm}],
                       "dem_ky_hieu", "thử")
    data = du_an.doc(tm)
    kt = tong_hop.kiem_tra(data)
    assert kt["so_de_xuat_chua_duyet"] == 2
    cb = [c for c in kt["canh_bao"] if c["ma"] == "de_xuat_chua_duyet"]
    assert len(cb) == 1 and "Còn 2 đề xuất chưa duyệt" in cb[0]["noi_dung"]
    g = next(x for x in tong_hop.tinh(data)["theo_hang_muc"] if x["id"] == hm)
    assert g["so_phep_do"] == 1  # chỉ phép đo cột gốc, đề xuất không cộng

    kq = excel.xuat(tm)
    assert kq["so_de_xuat_chua_duyet"] == 2 and "Còn 2" in kq["canh_bao_de_xuat"]
    wb = openpyxl.load_workbook(kq["tep"])
    ws = wb["BangKhoiLuong"]
    r = next(x for x in range(6, ws.max_row + 1) if ws.cell(x, 3).value == TEN_COT)
    assert ws.cell(r, 6).value == f"=SUM(F{r + 1}:F{r + 1})"  # một dòng chi tiết
    chu = " ".join(str(c.value) for row in wb["Nguon"].iter_rows() for c in row)
    assert "Còn 2 đề xuất chưa duyệt" in chu

    du_an.bo_de_xuat(tm, lan="lan1")
    kt2 = tong_hop.kiem_tra(du_an.doc(tm))
    assert kt2["so_de_xuat_chua_duyet"] == 0
    assert not [c for c in kt2["canh_bao"] if c["ma"] == "de_xuat_chua_duyet"]
