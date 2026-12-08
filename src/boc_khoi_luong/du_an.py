"""Thư mục dự án bóc khối lượng và tệp du-an.json.

Một dự án là một thư mục chứa:

- du-an.json: bản vẽ, trang, tỷ lệ, hạng mục, phép đo, lịch sử (schema có số phiên bản);
- ban-ve/: bản sao các tệp PDF đã thêm (không sửa tệp gốc của người dùng);
- _backup/: bản cũ của du-an.json, tối đa một bản mỗi phút, không bao giờ xóa;
- .anh-trang/: ảnh PNG các trang để giao diện đo hiển thị (tạo lại được);
- xuat-excel/: các bảng khối lượng đã xuất.

Mọi thay đổi đi qua `sua_du_an`: khóa tệp, đọc bản mới nhất trên đĩa, sửa, ghi tệp tạm rồi
đổi tên (không bao giờ để du-an.json ghi dở), tăng số lần sửa `ban_sua`.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import shutil
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from importlib import resources
from pathlib import Path
from typing import Any, Callable, Iterator

from . import do_luong
from .do_luong import LoiDoLuong

TEN_TEP = "du-an.json"
SCHEMA = 1
SCHEMA_URL = "https://github.com/andyluu98/boc-khoi-luong#du-anjson"
GIOI_HAN_LICH_SU = 2000
DPI_MAC_DINH = 150

_khoa_tien_trinh = threading.Lock()


class LoiDuAn(ValueError):
    """Lỗi dự án (thông báo tiếng Việt)."""


class XungDot(LoiDuAn):
    """Dự án đã bị sửa ở nơi khác kể từ lần đọc trước."""


def bay_gio() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------------------------------------------------------------- đường dẫn

def kiem_thu_muc(thu_muc: str | os.PathLike, phai_co: bool = True) -> Path:
    """Thư mục dự án: đường dẫn tuyệt đối trên máy, không phải đường dẫn mạng."""
    if not thu_muc:
        raise LoiDuAn("Thiếu thư mục dự án (đường dẫn tuyệt đối, ví dụ D:\\DuAn\\NhaPho).")
    text = str(thu_muc)
    if text.startswith("\\\\") or text.startswith("//"):
        raise LoiDuAn("Không dùng đường dẫn mạng. Chọn một thư mục trên máy.")
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise LoiDuAn("Thư mục dự án phải là đường dẫn tuyệt đối, ví dụ D:\\DuAn\\NhaPho.")
    path = path.resolve()
    if phai_co:
        if not (path / TEN_TEP).is_file():
            raise LoiDuAn(f"Không thấy {TEN_TEP} trong {path}. Tạo dự án bằng tao_du_an trước.")
    return path


def kiem_tep(tep: str | os.PathLike, duoi: tuple[str, ...]) -> Path:
    if not tep:
        raise LoiDuAn("Thiếu đường dẫn tệp.")
    text = str(tep)
    if text.startswith("\\\\") or text.startswith("//"):
        raise LoiDuAn("Không đọc tệp qua đường dẫn mạng. Chép tệp về máy trước.")
    path = Path(text).expanduser()
    if not path.is_absolute():
        raise LoiDuAn("Đường dẫn tệp phải là đường dẫn tuyệt đối.")
    path = path.resolve()
    if not path.is_file():
        raise LoiDuAn(f"Không thấy tệp: {path}")
    if path.suffix.lower() not in duoi:
        raise LoiDuAn(f"Tệp phải có đuôi {', '.join(duoi)}.")
    return path


def bam_tep(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def duong_dan_ban_ve(thu_muc: Path, bv: dict[str, Any]) -> Path:
    tep = Path(bv["tep"])
    return tep if tep.is_absolute() else (thu_muc / tep)


# ---------------------------------------------------------------- tạo, đọc, kiểm schema

def du_an_trong(ten: str) -> dict[str, Any]:
    now = bay_gio()
    return {
        "$schema": SCHEMA_URL,
        "phien_ban_schema": SCHEMA,
        "ten": ten,
        "tao_luc": now,
        "cap_nhat_luc": now,
        "ban_sua": 0,
        "ban_ve": [],
        "hang_muc": [],
        "phep_do": [],
        "lich_su": [],
    }


def kiem_cau_truc(data: Any) -> dict[str, Any]:
    """Kiểm khung du-an.json; nâng cấp schema cũ nếu có. Lỗi thì báo rõ, không tự sửa."""
    if not isinstance(data, dict):
        raise LoiDuAn(f"{TEN_TEP} không đúng dạng (phải là một đối tượng JSON).")
    version = data.get("phien_ban_schema")
    if not isinstance(version, int):
        raise LoiDuAn(f"{TEN_TEP} thiếu 'phien_ban_schema'.")
    if version > SCHEMA:
        raise LoiDuAn(f"{TEN_TEP} được tạo bởi phiên bản mới hơn (schema {version}). Cập nhật boc-khoi-luong.")
    for key in ("ban_ve", "hang_muc", "phep_do", "lich_su", "de_xuat"):
        if not isinstance(data.get(key, []), list):
            raise LoiDuAn(f"Mục '{key}' trong {TEN_TEP} phải là danh sách.")
        data.setdefault(key, [])
    data.setdefault("ban_sua", 0)
    data.setdefault("ten", "du-an")
    ids = [x.get("id") for key in ("ban_ve", "hang_muc", "phep_do", "de_xuat") for x in data[key]]
    if len(ids) != len(set(ids)) or any(not isinstance(i, str) for i in ids):
        raise LoiDuAn(f"{TEN_TEP} có mã (id) trùng hoặc thiếu. Khôi phục bản trong _backup/.")
    return data


def doc(thu_muc: str | os.PathLike) -> dict[str, Any]:
    path = kiem_thu_muc(thu_muc) / TEN_TEP
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise LoiDuAn(f"{TEN_TEP} bị hỏng (dòng {exc.lineno}). Khôi phục bản gần nhất trong _backup/.") from exc
    return kiem_cau_truc(data)


def _sao_luu(path: Path) -> Path | None:
    """Chép du-an.json hiện có vào _backup/du-an_yymmdd-HHMM.json (một bản mỗi phút)."""
    if not path.exists():
        return None
    backup = path.parent / "_backup"
    backup.mkdir(exist_ok=True)
    dest = backup / f"du-an_{datetime.now().strftime('%y%m%d-%H%M')}.json"
    if dest.exists():
        return dest
    shutil.copy2(path, dest)
    return dest


def ghi(thu_muc: Path, data: dict[str, Any]) -> None:
    """Ghi an toàn: tệp tạm cùng thư mục, fsync, rồi os.replace (nguyên tử trên cùng ổ đĩa)."""
    path = thu_muc / TEN_TEP
    _sao_luu(path)
    tmp = thu_muc / f".{TEN_TEP}.{os.getpid()}.{threading.get_ident()}.tmp"
    text = json.dumps(data, ensure_ascii=False, indent=2)
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    for lan in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows: tệp đang bị đọc ở tiến trình khác
            time.sleep(0.05 * (lan + 1))
    os.replace(tmp, path)


@contextmanager
def _khoa_tep(thu_muc: Path, cho_toi_da: float = 10.0) -> Iterator[None]:
    """Khóa giữa các tiến trình bằng tệp .khoa (MCP và giao diện web có thể cùng ghi)."""
    lock = thu_muc / ".du-an.khoa"
    bat_dau = time.monotonic()
    while True:
        try:
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > 30:
                    lock.unlink(missing_ok=True)  # khóa mồ côi do tiến trình chết giữa chừng
                    continue
            except FileNotFoundError:
                continue
            if time.monotonic() - bat_dau > cho_toi_da:
                raise LoiDuAn("Dự án đang được ghi ở nơi khác quá lâu. Thử lại sau.")
            time.sleep(0.05)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def sua_du_an(thu_muc: str | os.PathLike, ham: Callable[[dict[str, Any]], Any], viec: str,
              nguon: str = "mcp", ban_sua: int | None = None) -> Any:
    """Đọc, sửa bằng `ham(data)`, ghi lại, ghi lịch sử. Trả giá trị `ham` trả về.

    ban_sua: nếu có, phải khớp số lần sửa hiện tại (giao diện web dùng để tránh ghi đè).
    """
    path = kiem_thu_muc(thu_muc)
    with _khoa_tien_trinh, _khoa_tep(path):
        data = doc(path)
        if ban_sua is not None and int(ban_sua) != data["ban_sua"]:
            raise XungDot("Dự án vừa được sửa ở nơi khác (Claude hoặc tab khác). Tải lại trang rồi làm tiếp.")
        ket_qua = ham(data)
        data["ban_sua"] += 1
        data["cap_nhat_luc"] = bay_gio()
        chi_tiet = ket_qua.get("id") if isinstance(ket_qua, dict) else None
        data["lich_su"].append({"luc": data["cap_nhat_luc"], "nguon": nguon, "viec": viec, "doi_tuong": chi_tiet})
        if len(data["lich_su"]) > GIOI_HAN_LICH_SU:
            data["lich_su"] = data["lich_su"][-GIOI_HAN_LICH_SU:]
        ghi(path, data)
        return ket_qua


def tao(thu_muc: str | os.PathLike, ten: str | None = None) -> dict[str, Any]:
    path = kiem_thu_muc(thu_muc, phai_co=False)
    if (path / TEN_TEP).exists():
        raise LoiDuAn(f"Đã có dự án trong {path}. Dùng mo_du_an để mở.")
    if path.exists() and not path.is_dir():
        raise LoiDuAn("Đường dẫn đã có nhưng không phải thư mục.")
    if not path.exists():
        if not path.parent.is_dir():
            raise LoiDuAn("Thư mục cha không tồn tại.")
        path.mkdir()
    ten = (ten or path.name).strip()[:200] or "du-an"
    data = du_an_trong(ten)
    data["lich_su"].append({"luc": data["tao_luc"], "nguon": "mcp", "viec": "tao_du_an", "doi_tuong": None})
    with _khoa_tien_trinh, _khoa_tep(path):
        ghi(path, data)
    mau = chep_mau_ma_cong_tac(path)
    return {"thu_muc": str(path), "ten": ten, "tep_mau_ma_cong_tac": str(mau) if mau else None}


def chep_mau_ma_cong_tac(thu_muc: Path) -> Path | None:
    """Chép tệp mẫu mã công tác vào dự án (không ghi đè)."""
    dest = thu_muc / "ma-cong-tac-mau.csv"
    if dest.exists():
        return dest
    src = Path(str(resources.files("boc_khoi_luong") / "mau" / "ma-cong-tac-mau.csv"))
    if not src.is_file():
        return None
    shutil.copy2(src, dest)
    return dest


# ---------------------------------------------------------------- tra cứu

def _sinh_id(ds: list[dict[str, Any]], tien_to: str) -> str:
    so = [int(m.group(1)) for x in ds if (m := re.fullmatch(rf"{tien_to}(\d+)", str(x.get("id"))))]
    return f"{tien_to}{(max(so) + 1) if so else 1}"


def _ma_phep_do_moi(data: dict[str, Any]) -> str:
    """Mã pdN mới, không dùng lại mã của phép đo đã xóa (lịch sử không bị lẫn)."""
    return _sinh_id(data["phep_do"] + [x["phep_do"] for x in data.get("da_xoa", [])], "pd")


def tim(ds: list[dict[str, Any]], ma: str, ten_loai: str) -> dict[str, Any]:
    for x in ds:
        if x.get("id") == ma:
            return x
    raise LoiDuAn(f"Không có {ten_loai} mã '{ma}'.")


def tim_ban_ve(data: dict[str, Any], ma: str) -> dict[str, Any]:
    """Tìm bản vẽ theo mã (bv1) hoặc theo tên."""
    for bv in data["ban_ve"]:
        if bv["id"] == ma or bv.get("ten") == ma:
            return bv
    raise LoiDuAn(f"Không có bản vẽ '{ma}'. Bản vẽ hiện có: " +
                  (", ".join(f"{b['id']} ({b['ten']})" for b in data["ban_ve"]) or "chưa có"))


def tim_hang_muc(data: dict[str, Any], ma: str) -> dict[str, Any]:
    """Tìm hạng mục theo mã nội bộ (hm1) hoặc mã hiệu người dùng nhập."""
    for hm in data["hang_muc"]:
        if hm["id"] == ma:
            return hm
    trung = [hm for hm in data["hang_muc"] if hm.get("ma_hieu") and hm["ma_hieu"] == ma]
    if len(trung) == 1:
        return trung[0]
    if len(trung) > 1:
        raise LoiDuAn(f"Có {len(trung)} hạng mục cùng mã hiệu '{ma}'. Dùng mã nội bộ hmN.")
    raise LoiDuAn(f"Không có hạng mục '{ma}'. Hạng mục hiện có: " +
                  (", ".join(f"{h['id']} ({h['ten']})" for h in data["hang_muc"]) or "chưa có"))


def thong_tin_trang(bv: dict[str, Any], trang: int) -> dict[str, Any]:
    if not isinstance(trang, int) or isinstance(trang, bool):
        raise LoiDuAn("Số trang phải là số nguyên, trang đầu là 1.")
    if not (1 <= trang <= bv["so_trang"]):
        raise LoiDuAn(f"Bản vẽ {bv['id']} có {bv['so_trang']} trang; trang {trang} không có.")
    return bv["trang"][str(trang)]


def m_moi_px(bv: dict[str, Any], trang: int) -> float | None:
    ty_le = bv["trang"].get(str(trang), {}).get("ty_le")
    return ty_le.get("m_moi_px") if ty_le else None


# ---------------------------------------------------------------- bản vẽ

def them_ban_ve(thu_muc: str | os.PathLike, tep: str, ten: str | None = None, dpi: int = DPI_MAC_DINH,
                chep_vao_du_an: bool = True, nguon: str = "mcp") -> dict[str, Any]:
    from . import pdf

    path = kiem_thu_muc(thu_muc)
    src = kiem_tep(tep, (".pdf",))
    if not isinstance(dpi, int) or not (50 <= dpi <= 400):
        raise LoiDuAn("DPI ảnh trang phải trong khoảng 50 đến 400 (mặc định 150).")
    info = pdf.thong_tin(src)
    bam = bam_tep(src)
    if chep_vao_du_an:
        thu_muc_bv = path / "ban-ve"
        thu_muc_bv.mkdir(exist_ok=True)
        dest = thu_muc_bv / src.name
        if src.parent != thu_muc_bv:
            n = 1
            while dest.exists() and bam_tep(dest) != bam:
                n += 1
                dest = thu_muc_bv / f"{src.stem}_{n}{src.suffix}"
            if not dest.exists():
                shutil.copy2(src, dest)
        tep_luu = dest.relative_to(path).as_posix()
    else:
        tep_luu = str(src)

    def _them(data: dict[str, Any]) -> dict[str, Any]:
        for bv in data["ban_ve"]:
            if bv.get("bam_sha256") == bam:
                raise LoiDuAn(f"Bản vẽ này đã có trong dự án: {bv['id']} ({bv['ten']}).")
        bv = {
            "id": _sinh_id(data["ban_ve"], "bv"),
            "ten": (ten or src.stem).strip()[:200],
            "tep": tep_luu,
            "tep_goc": src.relative_to(path).as_posix() if src.is_relative_to(path) else str(src),
            "loai": "pdf",
            "bam_sha256": bam,
            "so_trang": info["so_trang"],
            "dpi": dpi,
            "trang": {str(t["trang"]): {"rong_pt": t["rong_pt"], "cao_pt": t["cao_pt"], "kho_giay": t["kho_giay"],
                                        "rong_px": round(t["rong_pt"] * dpi / 72), "cao_px": round(t["cao_pt"] * dpi / 72),
                                        "ty_le": None}
                      for t in info["trang"]},
            "them_luc": bay_gio(),
        }
        data["ban_ve"].append(bv)
        return copy.deepcopy(bv)

    return sua_du_an(path, _them, "them_ban_ve", nguon)


def hieu_chinh_ty_le(thu_muc: str | os.PathLike, ban_ve: str, trang: int, cach: str,
                     diem_1: list[float] | None = None, diem_2: list[float] | None = None,
                     khoang_cach_m: float | None = None, ty_le: str | int | None = None,
                     ap_dung_moi_trang: bool = False, nguon: str = "mcp") -> dict[str, Any]:
    def _hc(data: dict[str, Any]) -> dict[str, Any]:
        bv = tim_ban_ve(data, ban_ve)
        thong_tin_trang(bv, trang)
        dpi = bv["dpi"]
        if cach == "hai_diem":
            p1 = do_luong.kiem_diem([diem_1], 1, "diem_1")[0] if diem_1 is not None else None
            p2 = do_luong.kiem_diem([diem_2], 1, "diem_2")[0] if diem_2 is not None else None
            if p1 is None or p2 is None or khoang_cach_m is None:
                raise LoiDuAn("Cách hai_diem cần diem_1, diem_2 (pixel) và khoang_cach_m (mét thật).")
            m = do_luong.ty_le_tu_hai_diem(p1, p2, float(khoang_cach_m))
            moi = {"cach": "hai_diem", "m_moi_px": m, "diem_1": list(p1), "diem_2": list(p2),
                   "khoang_cach_m": float(khoang_cach_m)}
        elif cach == "ty_le":
            if ty_le is None:
                raise LoiDuAn("Cách ty_le cần tham số ty_le, ví dụ '1:100'.")
            mau = do_luong.doc_ty_le(ty_le)
            m = do_luong.ty_le_tu_ban_ve(mau, dpi)
            moi = {"cach": "ty_le", "m_moi_px": m, "ty_le": f"1:{mau:g}"}
        else:
            raise LoiDuAn("cach phải là 'hai_diem' hoặc 'ty_le'.")
        moi["tuong_duong"] = f"1:{do_luong.mau_so_tuong_duong(m, dpi):.1f}"
        moi["luc"] = bay_gio()
        moi["nguon"] = nguon
        trang_ap_dung = [int(k) for k in bv["trang"]] if ap_dung_moi_trang else [trang]
        for t in trang_ap_dung:
            bv["trang"][str(t)]["ty_le"] = dict(moi, ap_dung_tu_trang=trang) if t != trang else dict(moi)
        return {"id": bv["id"], "trang": trang_ap_dung, "ty_le": moi}

    return sua_du_an(thu_muc, _hc, "hieu_chinh_ty_le", nguon)


# ---------------------------------------------------------------- hạng mục

def _kiem_hang_muc(ten: Any, don_vi: Any) -> tuple[str, str]:
    ten = str(ten or "").strip()
    don_vi = str(don_vi or "").strip()
    if not ten:
        raise LoiDuAn("Hạng mục cần tên công tác, ví dụ 'Bê tông sàn mái, đá 1x2, mác 250'.")
    if not don_vi or len(don_vi) > 20:
        raise LoiDuAn("Hạng mục cần đơn vị (m, m2, m3, 100m2, cái, kg, tấn...).")
    return ten[:300], don_vi


def them_hang_muc(thu_muc: str | os.PathLike, ten: str, don_vi: str, ma_hieu: str = "", ghi_chu: str = "",
                  nhom: str = "", nguon: str = "mcp") -> dict[str, Any]:
    ten, don_vi = _kiem_hang_muc(ten, don_vi)

    def _them(data: dict[str, Any]) -> dict[str, Any]:
        hm = {"id": _sinh_id(data["hang_muc"], "hm"), "ma_hieu": str(ma_hieu or "").strip()[:50], "ten": ten,
              "don_vi": don_vi, "nhom": str(nhom or "").strip()[:100], "ghi_chu": str(ghi_chu or "")[:500]}
        data["hang_muc"].append(hm)
        return dict(hm)

    return sua_du_an(thu_muc, _them, "them_hang_muc", nguon)


def sua_hang_muc(thu_muc: str | os.PathLike, ma: str, thay_doi: dict[str, Any], nguon: str = "mcp",
                 ban_sua: int | None = None) -> dict[str, Any]:
    def _sua(data: dict[str, Any]) -> dict[str, Any]:
        hm = tim_hang_muc(data, ma)
        moi = dict(hm)
        for key in ("ma_hieu", "ten", "don_vi", "nhom", "ghi_chu"):
            if key in thay_doi and thay_doi[key] is not None:
                moi[key] = str(thay_doi[key]).strip()
        moi["ten"], moi["don_vi"] = _kiem_hang_muc(moi["ten"], moi["don_vi"])
        hm.update(moi)
        return dict(hm)

    return sua_du_an(thu_muc, _sua, "sua_hang_muc", nguon, ban_sua)


def xoa_hang_muc(thu_muc: str | os.PathLike, ma: str, nguon: str = "web", ban_sua: int | None = None) -> dict[str, Any]:
    def _xoa(data: dict[str, Any]) -> dict[str, Any]:
        hm = tim_hang_muc(data, ma)
        dang_dung = [p["id"] for p in data["phep_do"] if p.get("hang_muc") == hm["id"]]
        if dang_dung:
            raise LoiDuAn(f"Hạng mục {hm['id']} còn {len(dang_dung)} phép đo. Gỡ hoặc chuyển phép đo trước.")
        data["hang_muc"].remove(hm)
        return {"id": hm["id"], "da_xoa": hm}

    return sua_du_an(thu_muc, _xoa, "xoa_hang_muc", nguon, ban_sua)


# ---------------------------------------------------------------- phép đo

TRUONG_SUA_DUOC = ("ten", "diem", "lo_mo", "tru", "chieu_cao", "day", "he_so", "hang_muc", "ghi_chu", "loai")


def _chuan_hoa_phep_do(data: dict[str, Any], pd: dict[str, Any]) -> dict[str, Any]:
    """Kiểm và chuẩn hóa một phép đo (không gồm loại 'tep'). Trả phép đo sạch."""
    loai = pd.get("loai")
    if loai not in ("dai", "dien_tich", "the_tich", "dem"):
        raise LoiDuAn("loai phải là dai, dien_tich, the_tich hoặc dem.")
    bv = tim_ban_ve(data, pd.get("ban_ve"))
    trang = pd.get("trang")
    tt = thong_tin_trang(bv, trang)
    toi_thieu = {"dai": 2, "dien_tich": 3, "the_tich": 3, "dem": 1}[loai]
    diem = do_luong.kiem_diem(pd.get("diem"), toi_thieu)
    for x, y in diem:
        if not (-1 <= x <= tt["rong_px"] + 1 and -1 <= y <= tt["cao_px"] + 1):
            raise LoiDuAn(f"Điểm ({x:g}, {y:g}) nằm ngoài trang ({tt['rong_px']} x {tt['cao_px']} pixel ở {bv['dpi']} DPI).")
    sach: dict[str, Any] = {
        "id": pd.get("id"),
        "ban_ve": bv["id"],
        "trang": trang,
        "loai": loai,
        "ten": str(pd.get("ten") or "").strip()[:200],
        "diem": [list(p) for p in diem],
        "he_so": 1.0,
        "hang_muc": None,
        "ghi_chu": str(pd.get("ghi_chu") or "")[:1000],
    }
    he_so = pd.get("he_so", 1)
    try:
        he_so = float(1 if he_so is None else he_so)
    except (TypeError, ValueError) as exc:
        raise LoiDuAn("he_so phải là số.") from exc
    if not (0 < he_so <= 10000):
        raise LoiDuAn("he_so phải lớn hơn 0 (ví dụ 2 cho trát hai mặt, số tầng giống nhau).")
    sach["he_so"] = he_so
    if pd.get("hang_muc"):
        sach["hang_muc"] = tim_hang_muc(data, pd["hang_muc"])["id"]
    for key in ("chieu_cao", "day"):
        if pd.get(key) not in (None, "", 0):
            sach[key] = do_luong._so_duong(pd[key], key)
    if pd.get("lo_mo"):
        if loai not in ("dien_tich", "the_tich"):
            raise LoiDuAn("lo_mo (đa giác trừ) chỉ dùng cho dien_tich, the_tich.")
        sach["lo_mo"] = [[list(p) for p in do_luong.kiem_diem(lo, 3, "lo_mo")] for lo in pd["lo_mo"]]
    if pd.get("tru"):
        sach["tru"] = do_luong.kiem_tru(pd["tru"])
    if loai == "the_tich" and "chieu_cao" not in sach:
        raise LoiDuAn("Phép đo thể tích cần chieu_cao (m), ví dụ chiều dày sàn 0.12.")
    for key in ("tao_luc", "nguon"):
        if pd.get(key):
            sach[key] = pd[key]
    do_luong.tinh_phep_do(sach, m_moi_px(bv, trang))  # bắt lỗi hình học ngay khi thêm
    return sach


def ket_qua_phep_do(data: dict[str, Any], pd: dict[str, Any]) -> dict[str, Any]:
    """Phép đo kèm khối lượng do code tính (gia_tri đủ chữ số, hien_thi đã làm tròn)."""
    if pd.get("loai") == "tep":
        kq = do_luong.tinh_phep_do(pd, None)
    else:
        bv = next((b for b in data["ban_ve"] if b["id"] == pd.get("ban_ve")), None)
        if bv is None:
            kq = {"gia_tri": None, "kieu": None, "don_vi": None, "dien_giai": "", "canh_bao": ["Bản vẽ không còn trong dự án."]}
        else:
            try:
                kq = do_luong.tinh_phep_do(pd, m_moi_px(bv, pd["trang"]))
            except LoiDoLuong as exc:
                kq = {"gia_tri": None, "kieu": None, "don_vi": None, "dien_giai": "", "canh_bao": [str(exc)]}
    out = dict(pd)
    out.update({"khoi_luong": kq["gia_tri"], "don_vi_do": kq["don_vi"], "kieu_do": kq["kieu"],
                "hien_thi": f"{do_luong.so_vn(kq['gia_tri'])} {kq['don_vi']}" if kq["gia_tri"] is not None else "chưa tính được",
                "dien_giai": kq["dien_giai"], "canh_bao": kq["canh_bao"]})
    return out


def them_phep_do(thu_muc: str | os.PathLike, phep_do: dict[str, Any], nguon: str = "mcp",
                 ban_sua: int | None = None) -> dict[str, Any]:
    def _them(data: dict[str, Any]) -> dict[str, Any]:
        pd = dict(phep_do)
        pd["id"] = _ma_phep_do_moi(data)
        pd["tao_luc"] = bay_gio()
        pd["nguon"] = nguon
        sach = _chuan_hoa_phep_do(data, pd)
        data["phep_do"].append(sach)
        return ket_qua_phep_do(data, sach)

    return sua_du_an(thu_muc, _them, "them_phep_do", nguon, ban_sua)


def them_phep_do_tep(thu_muc: str | os.PathLike, tep: Path, nguon_so_lieu: str, kieu: str, gia_tri: float,
                     hang_muc: str, ten: str = "", he_so: float = 1.0, ghi_chu: str = "",
                     nguon: str = "mcp") -> dict[str, Any]:
    """Phép đo lấy số từ DXF, IFC: giá trị do code tính từ tệp, lưu kèm bản băm để phát hiện tệp đổi."""
    if kieu not in ("dai", "dien_tich", "the_tich", "dem"):
        raise LoiDuAn("kieu phải là dai, dien_tich, the_tich hoặc dem.")
    bam = bam_tep(tep)

    def _them(data: dict[str, Any]) -> dict[str, Any]:
        pd = {"id": _ma_phep_do_moi(data), "loai": "tep", "ten": str(ten or "")[:200],
              "tep": str(tep), "bam_sha256": bam, "nguon_so_lieu": f"{tep.name}: {nguon_so_lieu}",
              "nguon": nguon, "kieu": kieu, "gia_tri": float(gia_tri),
              "he_so": float(he_so or 1), "hang_muc": tim_hang_muc(data, hang_muc)["id"],
              "ghi_chu": str(ghi_chu or "")[:1000], "tao_luc": bay_gio()}
        if pd["he_so"] <= 0:
            raise LoiDuAn("he_so phải lớn hơn 0.")
        data["phep_do"].append(pd)
        return ket_qua_phep_do(data, pd)

    return sua_du_an(thu_muc, _them, "them_phep_do_tep", nguon)


def sua_phep_do(thu_muc: str | os.PathLike, ma: str, thay_doi: dict[str, Any], nguon: str = "mcp",
                ban_sua: int | None = None) -> dict[str, Any]:
    la = [k for k in thay_doi if k not in TRUONG_SUA_DUOC]
    if la:
        raise LoiDuAn(f"Không sửa được trường: {', '.join(la)}. Sửa được: {', '.join(TRUONG_SUA_DUOC)}.")

    def _sua(data: dict[str, Any]) -> dict[str, Any]:
        pd = tim(data["phep_do"], ma, "phép đo")
        cu = copy.deepcopy(pd)
        if pd.get("loai") == "tep":
            for key in ("ten", "he_so", "hang_muc", "ghi_chu"):
                if key in thay_doi:
                    pd[key] = tim_hang_muc(data, thay_doi[key])["id"] if key == "hang_muc" and thay_doi[key] else thay_doi[key]
            return {**ket_qua_phep_do(data, pd), "truoc_khi_sua": cu}
        moi = dict(pd)
        for key, value in thay_doi.items():
            if value is None and key in ("chieu_cao", "day", "lo_mo", "tru", "hang_muc"):
                moi.pop(key, None)
            else:
                moi[key] = value
        sach = _chuan_hoa_phep_do(data, moi)
        sach["sua_luc"] = bay_gio()
        pd.clear()
        pd.update(sach)
        return {**ket_qua_phep_do(data, pd), "truoc_khi_sua": cu}

    return sua_du_an(thu_muc, _sua, "sua_phep_do", nguon, ban_sua)


# ---------------------------------------------------------------- đề xuất chờ duyệt (bóc tự động)
#
# Kết quả của các công cụ bóc tự động (đếm ký hiệu, tìm phòng, đếm cửa, vật liệu sàn...) không vào
# thẳng bảng khối lượng. Chúng nằm trong data["de_xuat"] như nét bút chì: giao diện vẽ nét đứt,
# tong_hop bỏ qua. Người duyệt (bấm trên giao diện, hoặc nói rõ với Claude) thì mới thành phép đo.

TRUONG_DE_XUAT = ("cong_cu", "do_tin_cay", "ly_do", "diem_nghi_ngo", "chi_tiet")


def _ma_de_xuat_moi(data: dict[str, Any]) -> str:
    data["so_de_xuat"] = int(data.get("so_de_xuat", 0)) + 1
    return f"dx{data['so_de_xuat']}"


def ket_qua_de_xuat(data: dict[str, Any], dx: dict[str, Any]) -> dict[str, Any]:
    """Đề xuất kèm khối lượng tính thử (chưa tính vào tổng hợp)."""
    out = ket_qua_phep_do(data, dx)
    out["trang_thai"] = "cho_duyet"
    return out


def them_de_xuat(thu_muc: str | os.PathLike, ds: list[dict[str, Any]], cong_cu: str, mo_ta: str = "",
                 nguon: str = "mcp") -> dict[str, Any]:
    """Lưu một lượt kết quả bóc tự động thành các đề xuất chờ duyệt.

    Mỗi phần tử của `ds` có dạng phép đo (ban_ve, trang, loai, diem, ten, hang_muc, chieu_cao...) cộng thêm:
    do_tin_cay (0..1), ly_do (vì sao đề xuất), diem_nghi_ngo (điểm gần khớp nhưng KHÔNG tính, để người xem),
    chi_tiet (số liệu phụ của công cụ). Trả {"lan": "lanN", "de_xuat": [...]}.
    """
    if not isinstance(ds, list) or not ds:
        raise LoiDuAn("Không có đề xuất nào để lưu.")
    if len(ds) > 500:
        raise LoiDuAn("Một lượt tối đa 500 đề xuất.")

    def _them(data: dict[str, Any]) -> dict[str, Any]:
        data["so_lan_tu_dong"] = int(data.get("so_lan_tu_dong", 0)) + 1
        lan = f"lan{data['so_lan_tu_dong']}"
        ket_qua = []
        for item in ds:
            pd = {k: v for k, v in item.items() if k not in TRUONG_DE_XUAT}
            pd["id"] = "dx_tam"
            pd["tao_luc"] = bay_gio()
            pd["nguon"] = f"{nguon}:{cong_cu}"
            sach = _chuan_hoa_phep_do(data, pd)
            sach["id"] = _ma_de_xuat_moi(data)
            sach["lan"] = lan
            sach["cong_cu"] = str(cong_cu)[:60]
            sach["mo_ta_lan"] = str(mo_ta or "")[:300]
            if item.get("do_tin_cay") is not None:
                sach["do_tin_cay"] = max(0.0, min(1.0, float(item["do_tin_cay"])))
            sach["ly_do"] = str(item.get("ly_do") or "")[:500]
            if item.get("diem_nghi_ngo"):
                sach["diem_nghi_ngo"] = [list(p) for p in do_luong.kiem_diem(item["diem_nghi_ngo"], 1, "diem_nghi_ngo")]
            if isinstance(item.get("chi_tiet"), dict):
                sach["chi_tiet"] = copy.deepcopy(item["chi_tiet"])
            data["de_xuat"].append(sach)
            ket_qua.append(ket_qua_de_xuat(data, sach))
        return {"id": lan, "lan": lan, "de_xuat": ket_qua}

    return sua_du_an(thu_muc, _them, f"them_de_xuat:{cong_cu}", nguon)


def _chon_de_xuat(data: dict[str, Any], ma: list[str] | None, lan: str | None) -> list[dict[str, Any]]:
    if not ma and not lan:
        raise LoiDuAn("Cần danh sách mã đề xuất (dx1, dx2...) hoặc mã lượt (lan1).")
    chon = []
    if ma:
        for m in ma:
            chon.append(tim(data["de_xuat"], m, "đề xuất"))
    if lan:
        theo_lan = [d for d in data["de_xuat"] if d.get("lan") == lan]
        if not theo_lan:
            raise LoiDuAn(f"Không có đề xuất nào chờ duyệt thuộc lượt '{lan}'.")
        chon += [d for d in theo_lan if d not in chon]
    return chon


def duyet_de_xuat(thu_muc: str | os.PathLike, ma: list[str] | None = None, lan: str | None = None,
                  hang_muc: str | None = None, nguon: str = "mcp", ban_sua: int | None = None) -> dict[str, Any]:
    """Duyệt đề xuất: chuyển thành phép đo thật (tính vào bảng khối lượng). hang_muc: gán cho tất cả nếu có."""
    def _duyet(data: dict[str, Any]) -> dict[str, Any]:
        chon = _chon_de_xuat(data, ma, lan)
        hm = tim_hang_muc(data, hang_muc)["id"] if hang_muc else None
        phep_do = []
        for dx in chon:
            pd = {k: v for k, v in dx.items() if k not in ("lan", "mo_ta_lan", "diem_nghi_ngo")}
            pd["id"] = _ma_phep_do_moi(data)
            pd["tu_de_xuat"] = dx["id"]
            pd["duyet_luc"] = bay_gio()
            pd["nguon"] = f"{dx.get('nguon', '')} (duyệt qua {nguon})"
            if hm:
                pd["hang_muc"] = hm
            data["de_xuat"].remove(dx)
            data["phep_do"].append(pd)
            data.setdefault("de_xuat_da_xu_ly", []).append(
                {"id": dx["id"], "ket_qua": "duyet", "phep_do": pd["id"], "luc": pd["duyet_luc"], "nguon": nguon})
            phep_do.append(ket_qua_phep_do(data, pd))
        return {"id": ",".join(p["id"] for p in phep_do), "phep_do": phep_do, "so_da_duyet": len(phep_do)}

    return sua_du_an(thu_muc, _duyet, "duyet_de_xuat", nguon, ban_sua)


def bo_de_xuat(thu_muc: str | os.PathLike, ma: list[str] | None = None, lan: str | None = None,
               nguon: str = "mcp", ban_sua: int | None = None) -> dict[str, Any]:
    """Bỏ đề xuất (không tính). Bản đầy đủ giữ trong de_xuat_da_xu_ly để tra lại."""
    def _bo(data: dict[str, Any]) -> dict[str, Any]:
        chon = _chon_de_xuat(data, ma, lan)
        for dx in chon:
            data["de_xuat"].remove(dx)
            data.setdefault("de_xuat_da_xu_ly", []).append(
                {"id": dx["id"], "ket_qua": "bo", "luc": bay_gio(), "nguon": nguon, "de_xuat": dx})
        return {"id": ",".join(d["id"] for d in chon), "so_da_bo": len(chon)}

    return sua_du_an(thu_muc, _bo, "bo_de_xuat", nguon, ban_sua)


def xoa_phep_do(thu_muc: str | os.PathLike, ma: str, nguon: str = "mcp", ban_sua: int | None = None) -> dict[str, Any]:
    """Xóa một phép đo; bản đầy đủ được giữ trong lịch sử để khôi phục."""
    def _xoa(data: dict[str, Any]) -> dict[str, Any]:
        pd = tim(data["phep_do"], ma, "phép đo")
        data["phep_do"].remove(pd)
        data.setdefault("da_xoa", []).append({"luc": bay_gio(), "nguon": nguon, "phep_do": pd})
        return {"id": pd["id"], "da_xoa": pd}

    return sua_du_an(thu_muc, _xoa, "xoa_phep_do", nguon, ban_sua)
