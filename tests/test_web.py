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
