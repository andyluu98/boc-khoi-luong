import json

import pytest

from boc_khoi_luong import du_an, vi_du


def test_tao_va_doc_du_an(tmp_path):
    kq = du_an.tao(tmp_path / "a", "Nhà phố")
    data = du_an.doc(kq["thu_muc"])
    assert data["phien_ban_schema"] == du_an.SCHEMA
    assert data["ten"] == "Nhà phố"
    assert (tmp_path / "a" / "ma-cong-tac-mau.csv").is_file()
    with pytest.raises(du_an.LoiDuAn):
        du_an.tao(tmp_path / "a")  # không ghi đè dự án đã có


def test_duong_dan_phai_tuyet_doi_va_khong_mang(tmp_path):
    with pytest.raises(du_an.LoiDuAn):
        du_an.tao("tuong-doi")
    with pytest.raises(du_an.LoiDuAn):
        du_an.tao("\\\\may-khac\\chia-se\\du-an")
    with pytest.raises(du_an.LoiDuAn):
        du_an.tao(tmp_path / "khong-co" / "con")


def test_schema_moi_hon_va_json_hong(tmp_path):
    du_an.tao(tmp_path / "b")
    f = tmp_path / "b" / du_an.TEN_TEP
    data = json.loads(f.read_text(encoding="utf-8"))
    data["phien_ban_schema"] = 99
    f.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(du_an.LoiDuAn, match="phiên bản mới hơn"):
        du_an.doc(tmp_path / "b")
    f.write_text("{hong", encoding="utf-8")
    with pytest.raises(du_an.LoiDuAn, match="bị hỏng"):
        du_an.doc(tmp_path / "b")


def test_luu_an_toan_sao_luu_va_lich_su(du_an_mau):
    tm = du_an_mau["thu_muc"]
    data = du_an.doc(tm)
    assert data["ban_sua"] >= 9
    assert len(data["lich_su"]) >= 9
    backups = list((du_an.Path(tm) / "_backup").glob("du-an_*.json"))
    assert backups, "phải có bản sao lưu"
    assert not list(du_an.Path(tm).glob(".du-an.json.*.tmp")), "không để lại tệp tạm"
    assert not (du_an.Path(tm) / ".du-an.khoa").exists()


def test_id_tang_dan_va_hang_muc(du_an_mau):
    tm = du_an_mau["thu_muc"]
    hm = du_an.them_hang_muc(tm, "Trát tường trong", "m2", "", "", "Hoàn thiện")
    assert hm["id"] == "hm5"
    with pytest.raises(du_an.LoiDuAn):
        du_an.them_hang_muc(tm, "", "m2")
    sua = du_an.sua_hang_muc(tm, "hm5", {"ma_hieu": "MA-DO-NGUOI-DUNG-NHAP"})
    assert sua["ma_hieu"] == "MA-DO-NGUOI-DUNG-NHAP"
    assert du_an.tim_hang_muc(du_an.doc(tm), "MA-DO-NGUOI-DUNG-NHAP")["id"] == "hm5"
    with pytest.raises(du_an.LoiDuAn, match="còn"):
        du_an.xoa_hang_muc(tm, "hm1")  # còn phép đo
    du_an.xoa_hang_muc(tm, "hm5")


def test_phep_do_kiem_dau_vao(du_an_mau):
    tm, bv = du_an_mau["thu_muc"], du_an_mau["ban_ve"]
    with pytest.raises(du_an.LoiDuAn, match="ngoài trang"):
        du_an.them_phep_do(tm, {"ban_ve": bv, "trang": 1, "loai": "dai", "diem": [[0, 0], [99999, 0]]})
    with pytest.raises(du_an.LoiDuAn):
        du_an.them_phep_do(tm, {"ban_ve": bv, "trang": 2, "loai": "dem", "diem": [[1, 1]]})
    with pytest.raises(du_an.LoiDuAn, match="chieu_cao"):
        du_an.them_phep_do(tm, {"ban_ve": bv, "trang": 1, "loai": "the_tich", "diem": [[0, 0], [10, 0], [10, 10]]})
    with pytest.raises(du_an.LoiDuAn):
        du_an.them_phep_do(tm, {"ban_ve": bv, "trang": 1, "loai": "hinh_tron", "diem": [[0, 0]]})


def test_sua_va_xoa_phep_do_giu_ban_da_xoa(du_an_mau):
    tm = du_an_mau["thu_muc"]
    kq = du_an.sua_phep_do(tm, "pd1", {"chieu_cao": 0.15})
    assert kq["khoi_luong"] == pytest.approx(60 * 0.15)
    assert kq["truoc_khi_sua"]["chieu_cao"] == 0.12
    with pytest.raises(du_an.LoiDuAn):
        du_an.sua_phep_do(tm, "pd1", {"ban_ve": "bv9"})
    du_an.xoa_phep_do(tm, "pd4")
    data = du_an.doc(tm)
    assert all(p["id"] != "pd4" for p in data["phep_do"])
    assert data["da_xoa"][0]["phep_do"]["id"] == "pd4"
    # mã mới không dùng lại mã của phép đo đã xóa
    moi = du_an.them_phep_do(tm, {"ban_ve": "bv1", "trang": 1, "loai": "dem", "diem": [[5, 5]]})
    assert moi["id"] == "pd5"


def test_xung_dot_ban_sua(du_an_mau):
    tm = du_an_mau["thu_muc"]
    cu = du_an.doc(tm)["ban_sua"]
    du_an.them_hang_muc(tm, "Hạng mục khác", "m2")
    with pytest.raises(du_an.XungDot):
        du_an.sua_hang_muc(tm, "hm1", {"ghi_chu": "x"}, ban_sua=cu)


def test_them_ban_ve_trung_bao_loi(du_an_mau, pdf_mau):
    tm = du_an_mau["thu_muc"]
    with pytest.raises(du_an.LoiDuAn, match="đã có"):
        du_an.them_ban_ve(tm, str(du_an.Path(tm) / "ban-ve" / "01_mat-bang-mau-tu-tao.pdf"))


def test_ty_le_hai_diem_cua_vi_du(du_an_mau):
    data = du_an.doc(du_an_mau["thu_muc"])
    t = data["ban_ve"][0]["trang"]["1"]["ty_le"]
    assert t["cach"] == "hai_diem"
    assert t["tuong_duong"] == "1:50.0"
    assert t["m_moi_px"] == pytest.approx(0.0254 / vi_du.DPI * 50)
