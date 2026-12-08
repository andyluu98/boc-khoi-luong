import pytest

from boc_khoi_luong import net_ve, phong, vat_lieu_san


@pytest.fixture(scope="module")
def trang_1(ban_ve_tu_dong):
    path, dap_an = ban_ve_tu_dong
    t = net_ve.doc_trang(path, 1, 150)
    return t, dap_an, phong.tim_phong_theo_nhan(t, dap_an["m_moi_px_trang_1"])


def test_doc_chu_thich_vat_lieu(trang_1):
    t, dap_an, _ = trang_1
    ct = vat_lieu_san.doc_chu_thich_vat_lieu(t)
    assert {c["ma"]: c["mo_ta"] for c in ct} == dap_an["vat_lieu"]
    for c in ct:
        x0, y0, x1, y1 = c["khung"]
        assert x1 > x0 and y1 > y0 and c["dac_trung"]["so_net"] >= 3


def test_gan_vat_lieu_dap_an(trang_1):
    t, dap_an, ds = trang_1
    kq = vat_lieu_san.gan_vat_lieu(t, ds)
    assert {p["ten"]: p["vat_lieu"] for p in kq} == {ten: p["vat_lieu"] for ten, p in dap_an["phong"].items()}
    assert all(p["vat_lieu_mo_ta"] == dap_an["vat_lieu"][p["vat_lieu"]] for p in kq)
    assert "vat_lieu" not in ds[0]          # không sửa danh sách đầu vào


def test_khong_khop_thi_none(trang_1):
    t, _, ds = trang_1
    ct = vat_lieu_san.doc_chu_thich_vat_lieu(t)
    # bỏ mẫu VL2: P. NGỦ (gạch lưới) không được gán bừa sang mẫu khác
    kq = {p["ten"]: p for p in vat_lieu_san.gan_vat_lieu(t, ds, [c for c in ct if c["ma"] != "VL2"])}
    assert kq["P. NGỦ"]["vat_lieu"] is None and "Hỏi người dùng" in kq["P. NGỦ"]["ly_do_vat_lieu"]
    assert kq["P. KHÁCH"]["vat_lieu"] == "VL1"


def test_hai_mau_giong_nhau_thi_none(trang_1):
    t, _, ds = trang_1
    ct = vat_lieu_san.doc_chu_thich_vat_lieu(t)
    vl1 = next(c for c in ct if c["ma"] == "VL1")
    kq = {p["ten"]: p for p in vat_lieu_san.gan_vat_lieu(t, ds, ct + [{**vl1, "ma": "VL9"}])}
    assert kq["P. KHÁCH"]["vat_lieu"] is None
    assert kq["BẾP"]["vat_lieu"] == "VL3"


def test_phong_ho_va_trang_khong_chu_thich(trang_1, ban_ve_tu_dong):
    t, _, ds = trang_1
    kq = vat_lieu_san.gan_vat_lieu(t, [{"ten": "X", "da_giac": None}])
    assert kq[0]["vat_lieu"] is None and kq[0]["ly_do_vat_lieu"]
    path, _ = ban_ve_tu_dong
    t4 = net_ve.doc_trang(path, 4, 150)
    assert vat_lieu_san.doc_chu_thich_vat_lieu(t4) == []
    assert vat_lieu_san.gan_vat_lieu(t4, ds)[0]["vat_lieu"] is None
