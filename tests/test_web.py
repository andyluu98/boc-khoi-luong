import json
import threading
import urllib.error
import urllib.request

import pytest

from boc_khoi_luong import du_an, giao_dien, vi_du


@pytest.fixture
def may(du_an_mau):
    m = giao_dien.MayChu(du_an.Path(du_an_mau["thu_muc"]))
    t = threading.Thread(target=m.serve_forever, daemon=True)
    t.start()
    yield m
    m.shutdown()
    m.server_close()


def _goi(may, method, path, body=None, khoa=True, host=None):
    headers = {}
    if khoa:
        headers["X-Khoa"] = may.khoa
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body).encode()
    if host:
        headers["Host"] = host
    req = urllib.request.Request(f"http://127.0.0.1:{may.cong}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def test_trang_tinh_va_bao_mat(may):
    st, body, h = _goi(may, "GET", "/", khoa=False)
    assert st == 200 and "Bóc khối lượng".encode() in body
    assert "script-src 'self'" in h["Content-Security-Policy"]
    assert _goi(may, "GET", "/app.js", khoa=False)[0] == 200
    assert _goi(may, "GET", "/api/du-an", khoa=False)[0] == 403
    assert _goi(may, "GET", "/api/du-an", host="evil.example:80")[0] == 403
    assert _goi(may, "GET", "/../du-an.json", khoa=False)[0] == 404
    assert may.server_address[0] == "127.0.0.1"


def test_api_doc_va_anh(may):
    st, body, _ = _goi(may, "GET", "/api/du-an")
    data = json.loads(body)
    assert st == 200 and len(data["tong_hop"]) == 4
    st, body, h = _goi(may, "GET", f"/api/anh?ban_ve=bv1&trang=1&k={may.khoa}", khoa=False)
    assert st == 200 and h["Content-Type"] == "image/png" and body[:4] == b"\x89PNG"


def test_api_them_sua_xoa_phep_do(may):
    ban_sua = json.loads(_goi(may, "GET", "/api/du-an")[1])["du_an"]["ban_sua"]
    body = {"ban_ve": "bv1", "trang": 1, "loai": "dai", "diem": [vi_du.px(0, 0), vi_du.px(4.5, 0)],
            "hang_muc": None, "ban_sua": ban_sua}
    st, raw, _ = _goi(may, "POST", "/api/phep-do", body)
    kq = json.loads(raw)
    assert st == 200 and kq["ket_qua"]["khoi_luong"] == pytest.approx(4.5)
    pid = kq["ket_qua"]["id"]
    # ghi với ban_sua cũ -> 409
    st, raw, _ = _goi(may, "PUT", f"/api/phep-do/{pid}", {"he_so": 2, "ban_sua": ban_sua})
    assert st == 409
    ban_sua = kq["trang_thai"]["du_an"]["ban_sua"]
    st, raw, _ = _goi(may, "PUT", f"/api/phep-do/{pid}", {"he_so": 2, "ban_sua": ban_sua})
    assert st == 200 and json.loads(raw)["ket_qua"]["khoi_luong"] == pytest.approx(9.0)
    st, raw, _ = _goi(may, "DELETE", f"/api/phep-do/{pid}")
    assert st == 200
    assert all(p["id"] != pid for p in json.loads(raw)["trang_thai"]["phep_do"])


def test_api_hang_muc_ty_le_va_loi(may):
    st, raw, _ = _goi(may, "POST", "/api/hang-muc", {"ten": "Sơn tường", "don_vi": "m2"})
    assert st == 200
    st, raw, _ = _goi(may, "POST", "/api/ty-le", {"ban_ve": "bv1", "trang": 1, "cach": "ty_le", "ty_le": "1:50"})
    assert st == 200 and json.loads(raw)["ket_qua"]["ty_le"]["tuong_duong"] == "1:50.0"
    st, raw, _ = _goi(may, "POST", "/api/phep-do", {"ban_ve": "bv1", "trang": 1, "loai": "dien_tich", "diem": [[0, 0]]})
    assert st == 400 and "ít nhất" in json.loads(raw)["loi"]
    st, raw, _ = _goi(may, "POST", "/api/tinh-thu", {"ban_ve": "bv1", "trang": 1, "loai": "dai",
                                                     "diem": [vi_du.px(0, 0), vi_du.px(10, 0)]})
    assert st == 200 and json.loads(raw)["gia_tri"] == pytest.approx(10.0)
    assert _goi(may, "GET", "/api/kiem-tra")[0] == 200


# ---------------------------------------------------------------- bóc tự động, đề xuất chờ duyệt

def _them_hai_luot(thu_muc):
    """Lượt 1: đếm 2 đèn (có 1 điểm nghi ngờ) + 1 diện tích phòng. Lượt 2: đếm 3 ổ cắm."""
    l1 = du_an.them_de_xuat(thu_muc, [
        {"ban_ve": "bv1", "trang": 1, "loai": "dem", "ten": "Đèn", "diem": [vi_du.px(1, 1), vi_du.px(2, 1)],
         "do_tin_cay": 0.92, "ly_do": "Khớp mẫu chú thích", "diem_nghi_ngo": [vi_du.px(3, 1)]},
        {"ban_ve": "bv1", "trang": 1, "loai": "dien_tich", "ten": "P. KHÁCH",
         "diem": [vi_du.px(0, 0), vi_du.px(4, 0), vi_du.px(4, 3), vi_du.px(0, 3)], "do_tin_cay": 0.8},
    ], "dem_ky_hieu", "thử")
    l2 = du_an.them_de_xuat(thu_muc, [
        {"ban_ve": "bv1", "trang": 1, "loai": "dem", "ten": "Ổ cắm",
         "diem": [vi_du.px(1, 2), vi_du.px(2, 2), vi_du.px(3, 2)]},
    ], "dem_giong_mau")
    return l1, l2


def test_trang_thai_co_de_xuat(may, du_an_mau):
    _them_hai_luot(du_an_mau["thu_muc"])
    data = json.loads(_goi(may, "GET", "/api/du-an")[1])
    ds = data["de_xuat"]
    assert [d["id"] for d in ds] == ["dx1", "dx2", "dx3"]
    assert {d["lan"] for d in ds} == {"lan1", "lan2"}
    assert all(d["trang_thai"] == "cho_duyet" for d in ds)
    assert ds[0]["diem_nghi_ngo"] and ds[0]["do_tin_cay"] == pytest.approx(0.92)
    assert ds[1]["khoi_luong"] == pytest.approx(12.0)  # 4 m x 3 m, tính thử
    assert len(data["phep_do"]) == 4  # đề xuất chưa vào bảng khối lượng


def test_api_duyet_va_bo_de_xuat(may, du_an_mau):
    _them_hai_luot(du_an_mau["thu_muc"])
    ban_sua = json.loads(_goi(may, "GET", "/api/du-an")[1])["du_an"]["ban_sua"]
    hm = du_an_mau["hang_muc"]["lat"]
    # duyệt một đề xuất, gắn hạng mục
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/duyet", {"ma": ["dx2"], "hang_muc": hm, "ban_sua": ban_sua})
    kq = json.loads(raw)
    assert st == 200 and kq["ket_qua"]["so_da_duyet"] == 1
    pd = kq["ket_qua"]["phep_do"][0]
    assert pd["tu_de_xuat"] == "dx2" and pd["hang_muc"] == hm and pd["khoi_luong"] == pytest.approx(12.0)
    assert [d["id"] for d in kq["trang_thai"]["de_xuat"]] == ["dx1", "dx3"]
    # ban_sua cũ -> 409, không đổi gì
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/bo", {"lan": "lan2", "ban_sua": ban_sua})
    assert st == 409
    ban_sua = kq["trang_thai"]["du_an"]["ban_sua"]
    # bỏ cả lượt 2
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/bo", {"lan": "lan2", "ban_sua": ban_sua})
    kq = json.loads(raw)
    assert st == 200 and kq["ket_qua"]["so_da_bo"] == 1
    assert [d["id"] for d in kq["trang_thai"]["de_xuat"]] == ["dx1"]
    # duyệt cả lượt 1 (phần còn lại), giữ hạng mục của đề xuất
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/duyet", {"lan": "lan1", "hang_muc": None})
    kq = json.loads(raw)
    assert st == 200 and kq["ket_qua"]["so_da_duyet"] == 1 and kq["trang_thai"]["de_xuat"] == []
    assert kq["ket_qua"]["phep_do"][0]["khoi_luong"] == 2  # điểm nghi ngờ không đếm
    assert len(kq["trang_thai"]["phep_do"]) == 6


def test_api_de_xuat_loi(may, du_an_mau):
    _them_hai_luot(du_an_mau["thu_muc"])
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/duyet", {})
    assert st == 400 and "mã đề xuất" in json.loads(raw)["loi"]
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/duyet", {"ma": "dx1"})
    assert st == 400 and "danh sách" in json.loads(raw)["loi"]
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/bo", {"ma": ["dx99"]})
    assert st == 400
    st, raw, _ = _goi(may, "POST", "/api/de-xuat/duyet", {"ma": ["dx1"], "hang_muc": "hm99"})
    assert st == 400
    assert _goi(may, "POST", "/api/de-xuat/bo", {"ma": ["dx1"]}, khoa=False)[0] == 403
    assert _goi(may, "POST", "/api/de-xuat/bo", {"ma": ["dx1"]}, host="evil.example:80")[0] == 403
    assert len(json.loads(_goi(may, "GET", "/api/du-an")[1])["de_xuat"]) == 3


def test_api_tu_dong_chi_chuyen_tham_so_co_trong_chu_ky(may, du_an_mau, monkeypatch):
    goi = {}

    def gia_dem_giong_mau(thu_muc, ban_ve, trang, khung_mau, ten="", hang_muc=None, nguon="mcp"):
        goi.update(thu_muc=thu_muc, ban_ve=ban_ve, trang=trang, khung_mau=khung_mau, ten=ten,
                   hang_muc=hang_muc, nguon=nguon)
        kq = du_an.them_de_xuat(thu_muc, [{"ban_ve": ban_ve, "trang": trang, "loai": "dem", "ten": ten,
                                           "diem": [vi_du.px(1, 1)], "do_tin_cay": 0.9}], "dem_giong_mau")
        return {**kq, "tom_tat": "1 ký hiệu giống mẫu", "canh_bao": []}

    monkeypatch.setattr(giao_dien.tu_dong, "dem_giong_mau", gia_dem_giong_mau)
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {
        "viec": "dem_giong_mau", "ban_ve": "bv1", "trang": "1", "khung_mau": [10, 10, 40, 40], "ten": "Đèn",
        "thu_muc": "C:/thu-muc-khac", "nguon": "gia-mao", "la": 1, "ban_sua": 0})
    kq = json.loads(raw)
    assert st == 200, kq
    assert goi["thu_muc"] == str(may.thu_muc) and goi["nguon"] == "web"
    assert goi["trang"] == 1 and goi["khung_mau"] == [10, 10, 40, 40] and goi["ten"] == "Đèn"
    assert "la" not in goi
    assert kq["ket_qua"]["lan"] == "lan1" and kq["ket_qua"]["viec"] == "dem_giong_mau"
    assert [d["cong_cu"] for d in kq["trang_thai"]["de_xuat"]] == ["dem_giong_mau"]


@pytest.mark.parametrize("viec", list(giao_dien.VIEC_TU_DONG))
def test_api_tu_dong_moi_viec_trong_danh_sach(may, monkeypatch, viec):
    goi = {}

    def gia(thu_muc, ban_ve, trang, **kw):
        goi.update(kw, ban_ve=ban_ve, trang=trang)
        return {"lan": None, "de_xuat": [], "tom_tat": "xong", "canh_bao": [], "so": giao_dien.Path("a")}

    monkeypatch.setattr(giao_dien.tu_dong, viec, gia)
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": viec, "ban_ve": "bv1", "trang": 1, "tat_ca": True})
    assert st == 200 and json.loads(raw)["ket_qua"]["tom_tat"] == "xong"
    assert goi == {"ban_ve": "bv1", "trang": 1}  # **kw không nhận tham số lạ


def test_api_tu_dong_loi(may, monkeypatch):
    # việc ngoài danh sách cho phép
    for viec in ("muc_luc", "_chua_co", "__init__", None):
        st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": viec, "ban_ve": "bv1", "trang": 1})
        assert st == 400 and "không hợp lệ" in json.loads(raw)["loi"]
    # thiếu tham số bắt buộc
    monkeypatch.setattr(giao_dien.tu_dong, "dem_giong_mau",
                        lambda thu_muc, ban_ve, trang, khung_mau, nguon="mcp": {"de_xuat": []})
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": "dem_giong_mau", "ban_ve": "bv1", "trang": 1})
    assert st == 400 and "khung_mau" in json.loads(raw)["loi"]
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": "dem_giong_mau", "ban_ve": "bv1", "trang": "x"})
    assert st == 400 and "trang" in json.loads(raw)["loi"]

    # hàm chưa viết xong
    def chua_viet(*_a, **_k):
        raise NotImplementedError("Chức năng đang được viết.")

    monkeypatch.setattr(giao_dien.tu_dong, "tim_phong", chua_viet)
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": "tim_phong", "ban_ve": "bv1", "trang": 1, "diem": [5, 5]})
    assert st == 501 and "chưa sẵn sàng" in json.loads(raw)["loi"]

    # lỗi dữ liệu (hỏi người dùng) và lỗi bất ngờ: trả thông báo tiếng Việt, máy chủ vẫn chạy
    def phong_ho(thu_muc, ban_ve, trang, nguon="mcp"):
        raise du_an.LoiDuAn("Phòng hở: vùng tô tràn ra mép khung.")

    def vo(thu_muc, ban_ve, trang, nguon="mcp"):
        raise ZeroDivisionError("chia cho 0")

    monkeypatch.setattr(giao_dien.tu_dong, "dem_cua", phong_ho)
    monkeypatch.setattr(giao_dien.tu_dong, "vat_lieu_san", vo)
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": "dem_cua", "ban_ve": "bv1", "trang": 1})
    assert st == 400 and "Phòng hở" in json.loads(raw)["loi"]
    st, raw, _ = _goi(may, "POST", "/api/tu-dong", {"viec": "vat_lieu_san", "ban_ve": "bv1", "trang": 1})
    assert st == 500 and "Lỗi máy chủ" in json.loads(raw)["loi"]
    assert _goi(may, "GET", "/api/du-an")[0] == 200
    # khóa phiên, host
    assert _goi(may, "POST", "/api/tu-dong", {"viec": "dem_cua", "ban_ve": "bv1", "trang": 1}, khoa=False)[0] == 403
    assert _goi(may, "POST", "/api/tu-dong", {"viec": "dem_cua"}, host="evil.example:80")[0] == 403


def test_giao_dien_co_nut_tu_dong(may):
    html = _goi(may, "GET", "/", khoa=False)[1].decode("utf-8")
    for chu in ("Tự đọc tỷ lệ", "Đếm giống mẫu", "Bấm tìm phòng", "Bóc tự động cả trang", "Đọc bảng", "Đề xuất"):
        assert chu in html
    js = _goi(may, "GET", "/app.js", khoa=False)[1].decode("utf-8")
    for chu in ("/api/de-xuat/duyet", "/api/de-xuat/bo", "/api/tu-dong", "diem_nghi_ngo", "khung_mau"):
        assert chu in js
    for ten in ("index.html", "app.js", "style.css"):
        text = _goi(may, "GET", "/" + ten, khoa=False)[1].decode("utf-8")
        assert "\u2014" not in text and "\u2013" not in text
