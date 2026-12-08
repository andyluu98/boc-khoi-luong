import json
import urllib.request

import ezdxf
import pytest

from boc_khoi_luong import du_an, vi_du
from boc_khoi_luong.server import mcp

from conftest import goi_cong_cu as call

EXPECTED_TOOLS = {
    "kiem_tra_moi_truong", "tao_du_an", "mo_du_an", "them_ban_ve", "thong_tin_ban_ve", "doc_chu_trang", "xem_trang",
    "hieu_chinh_ty_le", "them_hang_muc", "sua_hang_muc", "them_phep_do", "sua_phep_do", "xoa_phep_do",
    "liet_ke_phep_do", "tong_hop_khoi_luong", "kiem_tra_du_an", "boc_dxf", "boc_ifc", "gan_khoi_luong_tu_tep",
    "xuat_excel", "mo_giao_dien_do",
    # bóc tự động
    "muc_luc_ban_ve", "tu_doc_ty_le", "dem_ky_hieu", "dem_giong_mau", "tim_phong", "dem_cua", "vat_lieu_san",
    "doc_bang", "xem_de_xuat", "duyet_de_xuat", "bo_de_xuat",
}


def test_danh_sach_cong_cu_va_nhan():
    import asyncio

    tools = {t.name: t for t in asyncio.run(mcp.list_tools())}
    assert set(tools) == EXPECTED_TOOLS
    assert tools["xoa_phep_do"].annotations.destructive_hint is True
    assert tools["tong_hop_khoi_luong"].annotations.read_only_hint is True
    assert tools["xuat_excel"].annotations.read_only_hint is False
    for t in tools.values():
        assert t.description


def test_quy_trinh_day_du(tmp_path, pdf_mau):
    tm = str(tmp_path / "du-an")
    assert call("kiem_tra_moi_truong")["san_sang"]["pdf"] is True
    assert call("tao_du_an", thu_muc=tm, ten="Nhà thử")["ten"] == "Nhà thử"
    bv = call("them_ban_ve", thu_muc=tm, tep=str(pdf_mau), ten="MB-01")
    assert bv["id"] == "bv1" and bv["trang"]["1"]["kho_giay"] == "A3 ngang"
    info = call("thong_tin_ban_ve", thu_muc=tm, ban_ve="MB-01")
    assert info["trang"]["1"]["ty_le_ghi_trong_chu"] == ["1:50"]
    hm = call("them_hang_muc", thu_muc=tm, ten="Lát nền", don_vi="m2")
    vuong = [vi_du.px(0, 0), vi_du.px(4, 0), vi_du.px(4, 5), vi_du.px(0, 5)]
    pd = call("them_phep_do", thu_muc=tm, ban_ve="bv1", trang=1, loai="dien_tich", diem=vuong, hang_muc=hm["id"])
    assert pd["khoi_luong"] is None and "goi_y" in pd  # chưa có tỷ lệ
    assert call("kiem_tra_du_an", thu_muc=tm)["loi"][0]["ma"] == "chua_hieu_chinh_ty_le"
    tl = call("hieu_chinh_ty_le", thu_muc=tm, ban_ve="bv1", trang=1, cach="ty_le", ty_le="1:50")
    assert tl["tuong_duong"] == "1:50.0"
    th = call("tong_hop_khoi_luong", thu_muc=tm)
    assert th["theo_hang_muc"][0]["khoi_luong"] == pytest.approx(20.0)
    assert th["theo_hang_muc"][0]["hien_thi"] == "20,000 m2"
    sua = call("sua_phep_do", thu_muc=tm, phep_do=pd["id"], he_so=2)
    assert sua["khoi_luong"] == pytest.approx(40.0) and sua["truoc_khi_sua"]["khoi_luong"] == pytest.approx(20.0)
    xem = call("xoa_phep_do", thu_muc=tm, phep_do=pd["id"])
    assert xem["che_do"] == "xem_truoc"
    assert len(du_an.doc(tm)["phep_do"]) == 1
    xoa = call("xoa_phep_do", thu_muc=tm, phep_do=pd["id"], xac_nhan=True)
    assert xoa["kiem_lai"] == "đã xóa"
    ds = call("liet_ke_phep_do", thu_muc=tm)
    assert ds["so_phep_do"] == 0


def test_loi_dau_vao_tra_thong_bao(tmp_path):
    kq = call("mo_du_an", thu_muc=str(tmp_path / "khong-co"))
    assert kq["loi"] == "dau_vao_khong_hop_le" and "du-an.json" in kq["thong_bao"]
    kq = call("boc_dxf", tep="tuong-doi.dxf")
    assert kq["loi"] == "dau_vao_khong_hop_le"


def test_doc_chu_va_xem_trang(du_an_mau):
    import asyncio

    tm = du_an_mau["thu_muc"]
    kq = call("doc_chu_trang", thu_muc=tm, ban_ve="bv1", trang=1, tu_khoa="PHONG KHACH")
    assert kq["vi_tri"][0]["chu"] == "PHONG KHACH"
    result = asyncio.run(mcp.call_tool("xem_trang", {"thu_muc": tm, "ban_ve": "bv1", "trang": 1,
                                                     "vung": [300, 300, 800, 600], "co_toi_da": 400}))
    kinds = [c.type for c in result.content]
    assert "image" in kinds and "text" in kinds


def test_gan_khoi_luong_tu_dxf_va_phat_hien_tep_doi(du_an_mau, tmp_path):
    tm = du_an_mau["thu_muc"]
    f = tmp_path / "mb.dxf"
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = 4
    doc.modelspace().add_lwpolyline([(0, 0), (5000, 0), (5000, 4000), (0, 4000)], close=True, dxfattribs={"layer": "SAN"})
    doc.saveas(f)
    hm = call("them_hang_muc", thu_muc=tm, ten="Lát nền từ DXF", don_vi="m2")
    kq = call("gan_khoi_luong_tu_tep", thu_muc=tm, tep=str(f), chi_so="dien_tich", layer="SAN", hang_muc=hm["id"])
    assert kq["khoi_luong"] == pytest.approx(20.0)
    assert "layer SAN" in kq["nguon_so_lieu"]
    doc.modelspace().add_line((0, 0), (1, 1), dxfattribs={"layer": "SAN"})
    doc.saveas(f)
    loi = call("kiem_tra_du_an", thu_muc=tm)["loi"]
    assert any(x["ma"] == "tep_nguon_da_doi" for x in loi)


def test_xuat_excel_va_giao_dien(du_an_mau):
    tm = du_an_mau["thu_muc"]
    kq = call("xuat_excel", thu_muc=tm)
    assert kq["kiem_lai_tep"]["sheet"] == ["BangKhoiLuong", "TongHop", "Nguon"]
    gd = call("mo_giao_dien_do", thu_muc=tm)
    assert gd["url"].startswith("http://127.0.0.1:")
    khoa = gd["url"].split("#k=")[1]
    req = urllib.request.Request(f"http://127.0.0.1:{gd['cong']}/api/du-an", headers={"X-Khoa": khoa})
    with urllib.request.urlopen(req, timeout=10) as r:
        data = json.loads(r.read())
    assert len(data["phep_do"]) == 4
    # gọi lại dùng lại máy chủ cũ
    assert call("mo_giao_dien_do", thu_muc=tm)["cong"] == gd["cong"]
    from boc_khoi_luong import giao_dien

    giao_dien.dung_tat_ca()
