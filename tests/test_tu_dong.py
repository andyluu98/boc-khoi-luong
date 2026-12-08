"""Kiểm nối bóc tự động với dự án (tu_dong.py) và qua MCP, trên bản vẽ mẫu có đáp án."""

import pytest

from boc_khoi_luong import du_an, tu_dong

from conftest import goi_cong_cu as call


def test_muc_luc(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    kq = tu_dong.muc_luc(str(thu_muc))
    trang = {t["trang"]: t for t in kq["ban_ve"][0]["trang"]}
    assert trang[1]["ky_hieu"] == "KT-01" and trang[1]["ten"] == "MẶT BẰNG TẦNG 1"
    assert trang[1]["ty_le_ghi"] == "1:100"
    assert trang[3]["la_ban_scan"] is True
    assert trang[4]["ky_hieu"] == "KT-03"


def test_tu_doc_ty_le_ap_dung_va_doc_lai(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    kq = tu_dong.tu_doc_ty_le(str(thu_muc), "bv1", 1)
    assert kq["quyet_dinh"] == "ap_dung" and kq["ty_le"] == "1:100" and kq["da_ap_dung"] is False
    assert du_an.doc(thu_muc)["ban_ve"][0]["trang"]["1"]["ty_le"] is None      # mặc định chỉ đọc
    kq = tu_dong.tu_doc_ty_le(str(thu_muc), "bv1", 1, ap_dung=True)
    assert kq["da_ap_dung"] is True
    tl = du_an.doc(thu_muc)["ban_ve"][0]["trang"]["1"]["ty_le"]
    assert tl["m_moi_px"] == pytest.approx(dap_an["m_moi_px_trang_1"])


def test_tu_doc_ty_le_hoi_khong_ghi(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    for trang in (2, 3, 4):
        kq = tu_dong.tu_doc_ty_le(str(thu_muc), "bv1", trang, ap_dung=True)
        assert kq["quyet_dinh"] == "hoi" and kq["da_ap_dung"] is False
        assert du_an.doc(thu_muc)["ban_ve"][0]["trang"][str(trang)]["ty_le"] is None


def test_tu_doc_ty_le_giu_ty_le_nguoi_dung(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    du_an.hieu_chinh_ty_le(thu_muc, "bv1", 1, "ty_le", ty_le="1:50")
    kq = tu_dong.tu_doc_ty_le(str(thu_muc), "bv1", 1, ap_dung=True)
    assert kq["da_ap_dung"] is False and "giữ nguyên" in kq["ghi_chu"]
    assert du_an.doc(thu_muc)["ban_ve"][0]["trang"]["1"]["ty_le"]["ty_le"] == "1:50"


def test_qua_mcp(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    kq = call("tu_doc_ty_le", thu_muc=str(thu_muc), ban_ve="bv1", trang=1, ap_dung=True)
    assert kq["da_ap_dung"] is True
    ml = call("muc_luc_ban_ve", thu_muc=str(thu_muc))
    assert ml["so_trang"] == 4


def _co_ty_le(thu_muc):
    du_an.hieu_chinh_ty_le(thu_muc, "bv1", 1, "ty_le", ty_le="1:100")


def test_tim_phong_tat_ca_va_bam(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    with pytest.raises(du_an.LoiDuAn, match="chưa có tỷ lệ"):
        tu_dong.tim_phong(str(thu_muc), "bv1", 1, tat_ca=True)
    _co_ty_le(thu_muc)
    kq = tu_dong.tim_phong(str(thu_muc), "bv1", 1, tat_ca=True)
    theo_ten = {d["ten"]: d for d in kq["de_xuat"]}
    for ten, p in dap_an["phong"].items():
        assert theo_ten[ten]["khoi_luong"] == pytest.approx(p["dien_tich_m2"], rel=0.01)
        assert theo_ten[ten]["do_tin_cay"] >= 0.9
    assert du_an.doc(thu_muc)["phep_do"] == []             # chỉ là đề xuất
    kq = tu_dong.tim_phong(str(thu_muc), "bv1", 1, diem=list(dap_an["phong"]["BẾP"]["tam_px"]))
    assert kq["de_xuat"][0]["khoi_luong"] == pytest.approx(dap_an["phong"]["BẾP"]["dien_tich_m2"], rel=0.01)
    with pytest.raises(du_an.LoiDuAn):
        tu_dong.tim_phong(str(thu_muc), "bv1", 1, diem=[5, 5])     # ngoài nhà: phòng hở


def test_dem_cua(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    _co_ty_le(thu_muc)
    kq = tu_dong.dem_cua(str(thu_muc), "bv1", 1)
    assert kq["so_bo_cua"] == 3 and kq["so_canh"] == 4
    nhom = {d["ten"]: d["khoi_luong"] for d in kq["de_xuat"]}
    assert nhom == {"Cửa đơn rộng 0,90 m": 1, "Cửa đơn rộng 0,80 m": 1, "Cửa đôi rộng 1,40 m": 1}


def test_vat_lieu_san(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    _co_ty_le(thu_muc)
    kq = tu_dong.vat_lieu_san(str(thu_muc), "bv1", 1)
    assert {g["ma"] for g in kq["theo_vat_lieu"]} == {"VL1", "VL2", "VL3"}
    assert kq["canh_bao"] == []
    for d in kq["de_xuat"]:
        ten_phong = d["ten"].split(": ")[-1]
        assert d["ten"].startswith(dap_an["phong"][ten_phong]["vat_lieu"])


def test_dem_ky_hieu_theo_chu_thich(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    kq = tu_dong.dem_ky_hieu(str(thu_muc), "bv1", 1)
    so = {d["ten"]: d["khoi_luong"] for d in kq["de_xuat"]}
    assert so == dap_an["ky_hieu"]
    den = next(d for d in kq["de_xuat"] if d["ten"] == "ĐÈN ỐP TRẦN")
    assert den["so_nghi_ngo"] >= 1                      # vòng tròn trơn vào nghi ngờ, không đếm
    kq2 = tu_dong.dem_ky_hieu(str(thu_muc), "bv1", 1, ten_chu_thich=["den op tran"])
    assert [d["ten"] for d in kq2["de_xuat"]] == ["ĐÈN ỐP TRẦN"]


def test_dem_giong_mau_va_duyet(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    x, y = dap_an["vi_tri_ky_hieu_px"]["ĐÈN ỐP TRẦN"][0]
    du_an.them_hang_muc(thu_muc, "Lắp đèn ốp trần", "cái")
    kq = tu_dong.dem_giong_mau(str(thu_muc), "bv1", 1, [x - 15, y - 15, x + 15, y + 15], ten="Đèn", hang_muc="hm1")
    assert kq["so_luong"] == 6
    d = call("duyet_de_xuat", thu_muc=str(thu_muc), lan=kq["lan"])
    assert d["che_do"] == "xem_truoc" and du_an.doc(thu_muc)["phep_do"] == []
    d = call("duyet_de_xuat", thu_muc=str(thu_muc), lan=kq["lan"], xac_nhan=True)
    assert d["so_da_duyet"] == 1
    th = call("tong_hop_khoi_luong", thu_muc=str(thu_muc))
    assert th["theo_hang_muc"][0]["khoi_luong"] == 6


def test_doc_bang(du_an_tu_dong):
    thu_muc, dap_an = du_an_tu_dong
    kq = tu_dong.doc_bang(str(thu_muc), "bv1", 1, "thong ke cua")
    assert kq["so_bang"] == 1 and kq["bang"][0]["hang"] == dap_an["bang_cua"]


def test_ban_scan_bao_ro(du_an_tu_dong):
    thu_muc, _ = du_an_tu_dong
    kq = call("dem_ky_hieu", thu_muc=str(thu_muc), ban_ve="bv1", trang=3)
    assert kq["loi"] == "dau_vao_khong_hop_le" and "bản scan" in kq["thong_bao"]
