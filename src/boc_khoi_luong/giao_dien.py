"""Giao diện đo chạy trên máy: http.server của thư viện chuẩn, chỉ nghe 127.0.0.1.

Bảo vệ:
- chỉ nghe 127.0.0.1, cổng ngẫu nhiên do hệ điều hành cấp (hoặc cổng chỉ định);
- mỗi lần chạy sinh một khóa ngẫu nhiên; mọi API phải gửi khóa trong header X-Khoa
  (trang web khác mở trên máy không đọc, không ghi được dự án);
- kiểm header Host (chống DNS rebinding), giới hạn kích thước yêu cầu;
- chỉ phục vụ tệp tĩnh trong thư mục web/ của gói và ảnh trang của dự án đang mở.
"""

from __future__ import annotations

import inspect
import json
import mimetypes
import secrets
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__, do_luong, du_an, pdf, tong_hop, tu_dong

GIOI_HAN_YEU_CAU = 2 * 1024 * 1024
TEP_TINH = {"index.html", "app.js", "style.css"}

# Việc bóc tự động giao diện được gọi: tên việc -> tên hàm trong tu_dong.py.
# Tra hàm lúc gọi (getattr) để test thay hàm bằng monkeypatch được.
VIEC_TU_DONG = {
    "tu_doc_ty_le": "tu_doc_ty_le",
    "dem_ky_hieu": "dem_ky_hieu",
    "dem_giong_mau": "dem_giong_mau",
    "tim_phong": "tim_phong",
    "dem_cua": "dem_cua",
    "vat_lieu_san": "vat_lieu_san",
    "doc_bang": "doc_bang",
}
# Tham số do máy chủ đặt, người gọi không ghi đè được.
THAM_SO_MAY_CHU = {"thu_muc", "nguon"}


def _ma_de_xuat(gia_tri: Any) -> list[str] | None:
    if gia_tri in (None, "", []):
        return None
    if not isinstance(gia_tri, list) or not all(isinstance(m, str) and m for m in gia_tri):
        raise _Loi(HTTPStatus.BAD_REQUEST, "ma phải là danh sách mã đề xuất, ví dụ [\"dx1\", \"dx2\"].")
    return gia_tri


def _chuoi_hoac_none(gia_tri: Any, ten: str) -> str | None:
    if gia_tri in (None, ""):
        return None
    if not isinstance(gia_tri, str):
        raise _Loi(HTTPStatus.BAD_REQUEST, f"{ten} phải là chuỗi.")
    return gia_tri


def _json_mac_dinh(o: Any) -> Any:
    """Đổi kiểu numpy, Path, tập hợp sang kiểu JSON (kết quả hàm tự động có thể chứa)."""
    if hasattr(o, "tolist"):
        return o.tolist()
    if hasattr(o, "item"):
        return o.item()
    if isinstance(o, (set, frozenset)):
        return list(o)
    return str(o)


def thu_muc_web() -> Path:
    return Path(str(resources.files("boc_khoi_luong") / "web"))


class _Loi(Exception):
    def __init__(self, status: int, thong_bao: str):
        super().__init__(thong_bao)
        self.status = status
        self.thong_bao = thong_bao


class MayChu(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, thu_muc: Path, cong: int = 0):
        self.thu_muc = du_an.kiem_thu_muc(thu_muc)
        self.khoa = secrets.token_urlsafe(24)
        super().__init__(("127.0.0.1", cong), _XuLy)

    @property
    def cong(self) -> int:
        return self.server_address[1]

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.cong}/#k={self.khoa}"


class _XuLy(BaseHTTPRequestHandler):
    server: MayChu
    server_version = f"boc-khoi-luong/{__version__}"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass  # không in ra stdout (stdout của MCP là kênh giao tiếp)

    # ------------------------------------------------------------ tiện ích
    def _gui(self, status: int, body: bytes, kieu: str, them: dict[str, str] | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kieu)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' blob: data:; style-src 'self'; script-src 'self'; "
                         "connect-src 'self'; frame-ancestors 'none'")
        for k, v in (them or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status: int, data: Any) -> None:
        self._gui(status, json.dumps(data, ensure_ascii=False, default=_json_mac_dinh).encode("utf-8"),
                  "application/json; charset=utf-8")

    def _kiem_host(self) -> None:
        host = (self.headers.get("Host") or "").lower()
        hop_le = {f"127.0.0.1:{self.server.cong}", f"localhost:{self.server.cong}"}
        if host not in hop_le:
            raise _Loi(HTTPStatus.FORBIDDEN, "Host không hợp lệ.")

    def _kiem_khoa(self, query: dict[str, list[str]] | None = None) -> None:
        khoa = self.headers.get("X-Khoa") or ((query or {}).get("k") or [""])[0]
        if not secrets.compare_digest(khoa.encode(), self.server.khoa.encode()):
            raise _Loi(HTTPStatus.FORBIDDEN, "Thiếu hoặc sai khóa phiên. Mở lại đường dẫn đầy đủ có #k=...")

    def _doc_body(self) -> dict[str, Any]:
        n = int(self.headers.get("Content-Length") or 0)
        if n > GIOI_HAN_YEU_CAU:
            raise _Loi(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "Yêu cầu quá lớn.")
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            raise _Loi(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, "Chỉ nhận JSON.")
        try:
            data = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError as exc:
            raise _Loi(HTTPStatus.BAD_REQUEST, "JSON không hợp lệ.") from exc
        if not isinstance(data, dict):
            raise _Loi(HTTPStatus.BAD_REQUEST, "JSON phải là một đối tượng.")
        return data

    def _xu_ly(self, ham) -> None:
        try:
            self._kiem_host()
            ham()
        except _Loi as exc:
            self._json(exc.status, {"loi": exc.thong_bao})
        except du_an.XungDot as exc:
            self._json(HTTPStatus.CONFLICT, {"loi": str(exc)})
        except (du_an.LoiDuAn, do_luong.LoiDoLuong, ValueError) as exc:
            self._json(HTTPStatus.BAD_REQUEST, {"loi": str(exc)})
        except NotImplementedError as exc:
            self._json(HTTPStatus.NOT_IMPLEMENTED,
                       {"loi": f"Chức năng tự động này chưa sẵn sàng ({exc or 'đang được viết'}). Tạm thời đo tay."})
        except Exception as exc:  # noqa: BLE001
            self._json(HTTPStatus.INTERNAL_SERVER_ERROR, {"loi": f"Lỗi máy chủ: {type(exc).__name__}: {exc}"})

    # ------------------------------------------------------------ dữ liệu
    def _trang_thai(self) -> dict[str, Any]:
        data = du_an.doc(self.server.thu_muc)
        kq = tong_hop.tinh(data)
        return {
            "phien_ban": __version__,
            "thu_muc": str(self.server.thu_muc),
            "du_an": {k: data[k] for k in ("ten", "ban_sua", "cap_nhat_luc", "ban_ve", "hang_muc")},
            "phep_do": kq["phep_do"],
            # đề xuất chờ duyệt (bóc tự động): kèm khối lượng tính thử, chưa vào tổng hợp
            "de_xuat": [du_an.ket_qua_de_xuat(data, d) for d in data.get("de_xuat", [])],
            "tong_hop": [{k: g[k] for k in ("id", "ma_hieu", "ten", "don_vi", "so_phep_do", "khoi_luong", "hien_thi",
                                            "phep_do_khong_cong_duoc")} for g in kq["theo_hang_muc"]],
        }

    # ------------------------------------------------------------ GET
    def do_GET(self) -> None:  # noqa: N802
        self._xu_ly(self._get)

    do_HEAD = do_GET

    def _get(self) -> None:
        url = urlparse(self.path)
        q = parse_qs(url.query)
        duong = url.path
        if duong in ("/", "/index.html"):
            duong = "/index.html"
        ten = duong.lstrip("/")
        if ten in TEP_TINH:
            body = (thu_muc_web() / ten).read_bytes()
            kieu = mimetypes.guess_type(ten)[0] or "application/octet-stream"
            if kieu.startswith("text/") or kieu.endswith("javascript"):
                kieu += "; charset=utf-8"
            self._gui(HTTPStatus.OK, body, kieu)
            return
        if duong == "/api/du-an":
            self._kiem_khoa()
            self._json(HTTPStatus.OK, self._trang_thai())
            return
        if duong == "/api/kiem-tra":
            self._kiem_khoa()
            data = du_an.doc(self.server.thu_muc)
            self._json(HTTPStatus.OK, tong_hop.kiem_tra(data, self.server.thu_muc))
            return
        if duong == "/api/anh":
            self._kiem_khoa(q)  # thẻ <img> không gửi header được: khóa đi trong query
            ma = (q.get("ban_ve") or [""])[0]
            try:
                trang = int((q.get("trang") or ["0"])[0])
            except ValueError as exc:
                raise _Loi(HTTPStatus.BAD_REQUEST, "Số trang không hợp lệ.") from exc
            data = du_an.doc(self.server.thu_muc)
            bv = du_an.tim_ban_ve(data, ma)
            du_an.thong_tin_trang(bv, trang)
            tep = du_an.duong_dan_ban_ve(self.server.thu_muc, bv)
            anh = pdf.anh_trang(self.server.thu_muc, bv, trang, tep)
            self._gui(HTTPStatus.OK, anh.read_bytes(), "image/png")
            return
        raise _Loi(HTTPStatus.NOT_FOUND, "Không có trang này.")

    # ------------------------------------------------------------ ghi
    def do_POST(self) -> None:  # noqa: N802
        self._xu_ly(lambda: self._ghi("POST"))

    def do_PUT(self) -> None:  # noqa: N802
        self._xu_ly(lambda: self._ghi("PUT"))

    def do_DELETE(self) -> None:  # noqa: N802
        self._xu_ly(lambda: self._ghi("DELETE"))

    def _ghi(self, method: str) -> None:
        self._kiem_khoa()
        url = urlparse(self.path)
        phan = [p for p in url.path.split("/") if p]
        body = self._doc_body() if method in ("POST", "PUT") else {}
        ban_sua = body.pop("ban_sua", None)
        if ban_sua is None:
            ban_sua = (parse_qs(url.query).get("ban_sua") or [None])[0]
        tm = self.server.thu_muc
        if phan[:2] == ["api", "phep-do"]:
            if method == "POST" and len(phan) == 2:
                kq = du_an.them_phep_do(tm, body, "web", ban_sua)
            elif method == "PUT" and len(phan) == 3:
                kq = du_an.sua_phep_do(tm, phan[2], body, "web", ban_sua)
            elif method == "DELETE" and len(phan) == 3:
                kq = du_an.xoa_phep_do(tm, phan[2], "web", ban_sua)
            else:
                raise _Loi(HTTPStatus.METHOD_NOT_ALLOWED, "Không hỗ trợ.")
        elif phan[:2] == ["api", "hang-muc"]:
            if method == "POST" and len(phan) == 2:
                kq = du_an.them_hang_muc(tm, body.get("ten"), body.get("don_vi"), body.get("ma_hieu", ""),
                                         body.get("ghi_chu", ""), body.get("nhom", ""), "web")
            elif method == "PUT" and len(phan) == 3:
                kq = du_an.sua_hang_muc(tm, phan[2], body, "web", ban_sua)
            elif method == "DELETE" and len(phan) == 3:
                kq = du_an.xoa_hang_muc(tm, phan[2], "web", ban_sua)
            else:
                raise _Loi(HTTPStatus.METHOD_NOT_ALLOWED, "Không hỗ trợ.")
        elif phan == ["api", "ty-le"] and method == "POST":
            kq = du_an.hieu_chinh_ty_le(tm, body.get("ban_ve"), body.get("trang"), body.get("cach"),
                                        body.get("diem_1"), body.get("diem_2"), body.get("khoang_cach_m"),
                                        body.get("ty_le"), bool(body.get("ap_dung_moi_trang")), "web")
        elif phan == ["api", "tinh-thu"] and method == "POST":
            data = du_an.doc(tm)
            bv = du_an.tim_ban_ve(data, body.get("ban_ve"))
            kq = do_luong.tinh_phep_do(body, du_an.m_moi_px(bv, int(body.get("trang") or 0)))
            self._json(HTTPStatus.OK, kq)
            return
        elif phan == ["api", "de-xuat", "duyet"] and method == "POST":
            kq = du_an.duyet_de_xuat(tm, _ma_de_xuat(body.get("ma")), _chuoi_hoac_none(body.get("lan"), "lan"),
                                     _chuoi_hoac_none(body.get("hang_muc"), "hang_muc"), "web", ban_sua)
        elif phan == ["api", "de-xuat", "bo"] and method == "POST":
            kq = du_an.bo_de_xuat(tm, _ma_de_xuat(body.get("ma")), _chuoi_hoac_none(body.get("lan"), "lan"),
                                  "web", ban_sua)
        elif phan == ["api", "tu-dong"] and method == "POST":
            kq = self._tu_dong(body)
        else:
            raise _Loi(HTTPStatus.NOT_FOUND, "Không có API này.")
        self._json(HTTPStatus.OK, {"ket_qua": kq, "trang_thai": self._trang_thai()})

    def _tu_dong(self, body: dict[str, Any]) -> Any:
        """Gọi một hàm bóc tự động trong tu_dong.py theo danh sách cho phép.

        Chỉ chuyển các tham số có tên trong chữ ký hàm; thu_muc và nguon do máy chủ đặt.
        Hàm tự động chỉ lưu đề xuất chờ duyệt, không ghi thẳng bảng khối lượng.
        """
        viec = body.pop("viec", None)
        if viec not in VIEC_TU_DONG:
            raise _Loi(HTTPStatus.BAD_REQUEST,
                       f"Việc tự động không hợp lệ: {viec!r}. Chọn một trong: {', '.join(VIEC_TU_DONG)}.")
        ham = getattr(tu_dong, VIEC_TU_DONG[viec])
        if "trang" in body:
            try:
                body["trang"] = int(body["trang"])
            except (TypeError, ValueError) as exc:
                raise _Loi(HTTPStatus.BAD_REQUEST, "Số trang không hợp lệ.") from exc
        tham_so_ham = inspect.signature(ham).parameters
        doi_so: dict[str, Any] = {k: v for k, v in body.items()
                                  if k in tham_so_ham and k not in THAM_SO_MAY_CHU
                                  and tham_so_ham[k].kind in (inspect.Parameter.POSITIONAL_OR_KEYWORD,
                                                              inspect.Parameter.KEYWORD_ONLY)}
        doi_so["thu_muc"] = str(self.server.thu_muc)
        if "nguon" in tham_so_ham:
            doi_so["nguon"] = "web"
        try:
            inspect.signature(ham).bind(**doi_so)
        except TypeError as exc:
            thieu = [k for k, p in tham_so_ham.items() if p.default is inspect.Parameter.empty
                     and p.kind not in (inspect.Parameter.VAR_POSITIONAL, inspect.Parameter.VAR_KEYWORD)
                     and k not in doi_so]
            raise _Loi(HTTPStatus.BAD_REQUEST,
                       f"Thiếu tham số cho {viec}: {', '.join(thieu) or str(exc)}.") from exc
        kq = ham(**doi_so)
        if isinstance(kq, dict):
            kq = dict(kq)
            kq.setdefault("viec", viec)
        return kq


# ---------------------------------------------------------------- khởi chạy

_dang_chay: dict[str, MayChu] = {}
_khoa_chay = threading.Lock()


def chay_nen(thu_muc: str | Path, cong: int = 0) -> MayChu:
    """Chạy máy chủ ở luồng nền (dùng trong MCP). Mỗi dự án một máy chủ, gọi lại thì dùng lại."""
    path = du_an.kiem_thu_muc(thu_muc)
    with _khoa_chay:
        cu = _dang_chay.get(str(path))
        if cu is not None:
            return cu
        may = MayChu(path, cong)
        threading.Thread(target=may.serve_forever, name=f"giao-dien-{may.cong}", daemon=True).start()
        _dang_chay[str(path)] = may
        return may


def dung_tat_ca() -> None:
    with _khoa_chay:
        for may in _dang_chay.values():
            may.shutdown()
            may.server_close()
        _dang_chay.clear()


def main(argv: list[str]) -> int:
    import argparse
    import sys

    parser = argparse.ArgumentParser(prog="boc-khoi-luong giao-dien", description="Mở giao diện đo cho một dự án.")
    parser.add_argument("thu_muc", help="Thư mục dự án (có du-an.json)")
    parser.add_argument("--cong", type=int, default=0, help="Cổng (mặc định: hệ điều hành tự chọn)")
    parser.add_argument("--khong-mo", action="store_true", help="Không tự mở trình duyệt")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    try:
        may = MayChu(Path(args.thu_muc).expanduser().resolve(), args.cong)
    except (du_an.LoiDuAn, OSError) as exc:
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1
    print(f"Giao diện đo: {may.url}", flush=True)
    print("Chỉ máy này mở được. Nhấn Ctrl+C để dừng.", flush=True)
    if not args.khong_mo:
        webbrowser.open(may.url)
    try:
        may.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        may.server_close()
    return 0
