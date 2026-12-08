"""Đọc bảng đơn giá người dùng cung cấp (.xlsx, .csv) và ghép giá vào hạng mục để lập sheet "Dự toán".

Công cụ không có, không tự điền đơn giá: mọi số giá lấy nguyên từ tệp người dùng đưa, ghi rõ dòng nguồn.
Không tự thêm thuế, chi phí chung, hao hụt, dự phòng. Hạng mục không ghép được giá ghi [Chờ bổ sung].

Tên cột nhận linh hoạt, có dấu hoặc không dấu: Mã hiệu, Tên công tác, Đơn vị, Vật liệu, Nhân công, Máy,
Đơn giá. Hỗ trợ tiêu đề hai tầng thường gặp (ô "Đơn giá" gộp, tầng dưới "Vật liệu, Nhân công, Máy").
"""

from __future__ import annotations

import csv
import io
import math
import re
import unicodedata
from pathlib import Path
from typing import Any

from . import do_luong

CHO_BO_SUNG = "[Chờ bổ sung]"
DUOI_HOP_LE = (".xlsx", ".xlsm", ".csv")
KICH_THUOC_TOI_DA = 20 * 1024 * 1024
SO_DONG_TIM_TIEU_DE = 30
THANH_PHAN = ("vat_lieu", "nhan_cong", "may")


class LoiDuToan(ValueError):
    """Lỗi đọc bảng đơn giá; thông báo tiếng Việt cho người dùng."""


def _khong_dau(text: Any) -> str:
    t = unicodedata.normalize("NFD", str(text or "")).replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in t if unicodedata.category(c) != "Mn").lower()


def _chuan_tieu_de(text: Any) -> str:
    """'Đơn giá (VNĐ)' -> 'don gia'; bỏ phần trong ngoặc, dấu câu, khoảng trắng thừa."""
    t = _khong_dau(text)
    t = re.sub(r"\(.*?\)|\[.*?\]", " ", t)
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(t.split())


_TEN_COT = {
    "ma_hieu": {"ma hieu", "ma", "ma cong tac", "ma dinh muc", "ma hieu dinh muc", "ma hieu don gia", "ma dm",
                "ma hieu dm", "ma dg", "ma so", "ma cv", "ma hieu cong tac"},
    "ten": {"ten cong tac", "ten cong viec", "noi dung cong viec", "noi dung", "ten hang muc", "hang muc",
            "ten", "cong tac", "noi dung cong tac", "dien giai", "ten cong tac xay lap"},
    "don_vi": {"don vi", "dvt", "don vi tinh", "dv", "dv tinh"},
    "vat_lieu": {"vat lieu", "vl", "don gia vat lieu", "dg vat lieu", "dg vl", "chi phi vat lieu", "gia vat lieu"},
    "nhan_cong": {"nhan cong", "nc", "don gia nhan cong", "dg nhan cong", "dg nc", "chi phi nhan cong",
                  "gia nhan cong"},
    "may": {"may", "m", "may thi cong", "don gia may", "dg may", "dg m", "chi phi may", "chi phi may thi cong",
            "ca may", "gia may"},
    "don_gia": {"don gia", "dg", "tong don gia", "don gia tong hop", "don gia tong", "gia", "don gia tong cong",
                "tong cong don gia", "don gia day du"},
}


def nhan_dien_cot(tieu_de: Any) -> str | None:
    """Tên cột người dùng -> khóa chuẩn (ma_hieu, ten, don_vi, vat_lieu, nhan_cong, may, don_gia) hoặc None."""
    t = _chuan_tieu_de(tieu_de)
    if not t:
        return None
    for khoa, ds in _TEN_COT.items():
        if t in ds:
            return khoa
    # Tên dài hơn: xét theo cụm từ, thành phần giá trước "đơn giá" chung.
    if "vat lieu" in t:
        return "vat_lieu"
    if "nhan cong" in t:
        return "nhan_cong"
    if re.search(r"\bmay\b", t):
        return "may"
    if t.startswith("ma hieu") or t.startswith("ma dinh muc"):
        return "ma_hieu"
    if t.startswith(("ten cong tac", "ten cong viec", "noi dung cong")):
        return "ten"
    if t.startswith("don vi"):
        return "don_vi"
    if t.startswith("don gia"):
        return "don_gia"
    return None


def doc_so(value: Any) -> float | None:
    """Đọc số tiền: số Excel giữ nguyên; chữ kiểu Việt Nam '1.234.567', '1.234,5', '12 500 đ'.

    Trống trả None. Không đọc được hoặc âm thì báo LoiDuToan.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise LoiDuToan(f"'{value}' không phải số tiền.")
    if isinstance(value, (int, float)):
        v = float(value)
    else:
        s = str(value).strip()
        if not s or s in ("-", "--"):
            return None
        s = re.sub(r"(?i)\s*(vnđ|vnd|đồng|dong|đ)\s*$", "", s)
        s = s.replace(" ", "").replace(" ", "")
        if not re.fullmatch(r"-?[\d.,]+", s) or not re.search(r"\d", s):
            raise LoiDuToan(f"'{value}' không phải số tiền.")
        if "." in s and "," in s:
            if s.rfind(",") > s.rfind("."):
                s = s.replace(".", "").replace(",", ".")
            else:
                s = s.replace(",", "")
        elif "." in s:
            if re.fullmatch(r"-?\d{1,3}(\.\d{3})+", s):
                s = s.replace(".", "")
        elif "," in s:
            s = s.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
        try:
            v = float(s)
        except ValueError as exc:
            raise LoiDuToan(f"'{value}' không phải số tiền.") from exc
    if not math.isfinite(v):
        raise LoiDuToan(f"'{value}' không phải số hữu hạn.")
    if v < 0:
        raise LoiDuToan(f"Đơn giá âm ({value}).")
    return v


def chuan_ma_hieu(ma: Any) -> str:
    return re.sub(r"\s+", "", str(ma or "")).upper()


def chuan_ten(ten: Any) -> str:
    return " ".join(re.sub(r"[^a-z0-9]+", " ", _khong_dau(ten)).split())


def cung_don_vi(a: Any, b: Any) -> bool:
    """'m2' và 'm²' cùng đơn vị; '100m2' khác 'm2'; đơn vị đếm cái, bộ... so theo chữ không dấu."""
    pa, pb = do_luong.phan_tich_don_vi(str(a or "")), do_luong.phan_tich_don_vi(str(b or ""))
    if pa and pb and pa[0] != "dem" and pb[0] != "dem":
        return pa == pb
    na = _khong_dau(a).replace(" ", "").replace("²", "2").replace("³", "3")
    nb = _khong_dau(b).replace(" ", "").replace("²", "2").replace("³", "3")
    return na == nb


# ---------------------------------------------------------------- đọc tệp

def _doc_luoi_xlsx(path: Path, sheet: str | None) -> list[tuple[str, list[list[Any]]]]:
    from openpyxl import load_workbook

    try:
        wb = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # noqa: BLE001
        raise LoiDuToan(f"Không mở được tệp Excel {path.name}: {exc}") from exc
    try:
        if sheet is not None:
            if sheet not in wb.sheetnames:
                raise LoiDuToan(f"Không có sheet '{sheet}'. Các sheet: {', '.join(wb.sheetnames)}.")
            ten_ds = [sheet]
        else:
            ten_ds = list(wb.sheetnames)
        out = []
        for ten in ten_ds:
            ws = wb[ten]
            out.append((ten, [list(r) for r in ws.iter_rows(values_only=True)]))
        return out
    finally:
        wb.close()


def _doc_luoi_csv(path: Path) -> list[tuple[str, list[list[Any]]]]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1258", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise LoiDuToan(f"Không đọc được mã ký tự của {path.name}. Lưu lại dạng CSV UTF-8.")
    mau = text[:4096]
    try:
        dialect = csv.Sniffer().sniff(mau, delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
        if mau.count(";") > mau.count(","):
            dialect = type("ChamPhay", (csv.excel,), {"delimiter": ";"})
    rows = [list(r) for r in csv.reader(io.StringIO(text), dialect)]
    return [(path.name, rows)]


def _tim_tieu_de(rows: list[list[Any]]) -> tuple[int, int, dict[str, int]] | None:
    """Tìm dòng tiêu đề (có thể hai tầng). Trả (dòng đầu, dòng cuối tiêu đề, {khóa: cột}) theo chỉ số 0."""
    for i, row in enumerate(rows[:SO_DONG_TIM_TIEU_DE]):
        cot: dict[str, int] = {}
        for j, v in enumerate(row):
            khoa = nhan_dien_cot(v) if isinstance(v, str) else None
            if khoa and khoa not in cot:
                cot[khoa] = j
        if not (("ma_hieu" in cot or "ten" in cot) and ("don_vi" in cot or "ten" in cot)):
            continue
        cuoi = i
        # Tầng dưới: "Vật liệu, Nhân công, Máy" nằm dưới ô "Đơn giá" gộp.
        if i + 1 < len(rows):
            duoi = {}
            for j, v in enumerate(rows[i + 1]):
                khoa = nhan_dien_cot(v) if isinstance(v, str) else None
                if khoa in THANH_PHAN + ("don_gia",) and khoa not in duoi:
                    duoi[khoa] = j
            if any(k in duoi for k in THANH_PHAN):
                for k, j in duoi.items():
                    if k == "don_gia" or k in THANH_PHAN:
                        cot[k] = j
                if "don_gia" in cot and "don_gia" not in duoi and cot["don_gia"] in duoi.values():
                    del cot["don_gia"]
                cuoi = i + 1
        if not any(k in cot for k in THANH_PHAN + ("don_gia",)):
            continue
        return i, cuoi, cot
    return None


def _la_dong_so_cot(row: list[Any]) -> bool:
    """Dòng đánh số cột '(1) (2) (3)' hoặc '1 2 3' ngay dưới tiêu đề."""
    o = [str(v).strip() for v in row if v not in (None, "")]
    return bool(o) and all(re.fullmatch(r"\(?\d{1,2}\)?|[a-zA-Z]", x) for x in o) and len(o) >= 3


def doc_bang_don_gia(tep: str | Path, sheet: str | None = None) -> dict[str, Any]:
    """Đọc bảng đơn giá người dùng cung cấp (.xlsx, .xlsm, .csv).

    Trả {"tep", "sheet", "dong_tieu_de", "cot": {khóa: tên cột gốc}, "dong": [...], "loi": [...],
    "so_dong_doc_duoc"}. Mỗi dòng giá: {"dong" (số dòng trong tệp, từ 1), "ma_hieu", "ten", "don_vi",
    "vat_lieu", "nhan_cong", "may", "don_gia", "co_thanh_phan", "canh_bao"}. `don_gia` = VL + NC + M khi
    có thành phần; nếu bảng chỉ có cột "Đơn giá" thì lấy cột đó. Dòng lỗi không vào `dong`, ghi ở `loi`
    dạng {"dong", "noi_dung"}. Dòng nhóm (có tên, không đơn vị, không giá) bỏ qua, không báo lỗi.
    """
    path = Path(tep).expanduser()
    if not path.is_absolute():
        raise LoiDuToan("Đường dẫn bảng đơn giá phải là đường dẫn tuyệt đối.")
    if not path.is_file():
        raise LoiDuToan(f"Không thấy tệp bảng đơn giá: {path}")
    if path.suffix.lower() not in DUOI_HOP_LE:
        raise LoiDuToan(f"Bảng đơn giá phải là .xlsx hoặc .csv (tệp đưa: {path.suffix or 'không đuôi'}).")
    if path.stat().st_size > KICH_THUOC_TOI_DA:
        raise LoiDuToan("Tệp bảng đơn giá lớn quá 20 MB.")

    luoi = _doc_luoi_csv(path) if path.suffix.lower() == ".csv" else _doc_luoi_xlsx(path, sheet)
    chon = None
    for ten_sheet, rows in luoi:
        td = _tim_tieu_de(rows)
        if td:
            chon = (ten_sheet, rows, td)
            break
    if chon is None:
        raise LoiDuToan(
            "Không tìm thấy dòng tiêu đề bảng đơn giá. Cần các cột như: Mã hiệu (hoặc Tên công tác), Đơn vị, "
            "và ít nhất một cột giá: Vật liệu, Nhân công, Máy hoặc Đơn giá.")
    ten_sheet, rows, (dau, cuoi, cot) = chon

    tieu_de_goc = {}
    for k, j in cot.items():
        v = rows[cuoi][j] if j < len(rows[cuoi]) and rows[cuoi][j] not in (None, "") else rows[dau][j]
        tieu_de_goc[k] = str(v).strip()

    def lay(row: list[Any], khoa: str) -> Any:
        j = cot.get(khoa)
        if j is None or j >= len(row):
            return None
        v = row[j]
        return v.strip() if isinstance(v, str) else v

    dong: list[dict[str, Any]] = []
    loi: list[dict[str, Any]] = []
    for idx in range(cuoi + 1, len(rows)):
        row = rows[idx]
        so_dong = idx + 1
        if all(v in (None, "") or (isinstance(v, str) and not v.strip()) for v in row):
            continue
        if idx == cuoi + 1 and _la_dong_so_cot(row):
            continue
        ma = lay(row, "ma_hieu")
        ten = lay(row, "ten")
        dv = lay(row, "don_vi")
        gia: dict[str, float | None] = {}
        sai = []
        for k in THANH_PHAN + ("don_gia",):
            try:
                gia[k] = doc_so(lay(row, k))
            except LoiDuToan as exc:
                gia[k] = None
                sai.append(f"cột {tieu_de_goc.get(k, k)}: {exc}")
        co_gia = any(gia[k] is not None for k in gia)
        ma_s = "" if ma is None else str(ma).strip()
        ten_s = "" if ten is None else str(ten).strip()
        dv_s = "" if dv is None else str(dv).strip()
        if sai:
            loi.append({"dong": so_dong, "noi_dung": f"Dòng {so_dong}: " + "; ".join(sai) + "."})
            continue
        if not co_gia:
            if dv_s and (ma_s or ten_s):
                loi.append({"dong": so_dong, "noi_dung": f"Dòng {so_dong} ({ma_s or ten_s}): có đơn vị nhưng thiếu đơn giá."})
            continue  # dòng nhóm, dòng ghi chú
        if not ma_s and not ten_s:
            loi.append({"dong": so_dong, "noi_dung": f"Dòng {so_dong}: có giá nhưng thiếu cả mã hiệu và tên công tác."})
            continue
        if not dv_s:
            loi.append({"dong": so_dong, "noi_dung": f"Dòng {so_dong} ({ma_s or ten_s}): thiếu đơn vị tính."})
            continue
        co_tp = any(gia[k] is not None for k in THANH_PHAN)
        canh_bao = []
        if co_tp:
            tong = sum(gia[k] or 0.0 for k in THANH_PHAN)
            if gia["don_gia"] is not None and abs(gia["don_gia"] - tong) > max(0.5, 1e-6 * tong):
                canh_bao.append(
                    f"Dòng {so_dong}: cột {tieu_de_goc.get('don_gia', 'Đơn giá')} ghi {do_luong.so_vn(gia['don_gia'], 0)} "
                    f"khác tổng VL + NC + M = {do_luong.so_vn(tong, 0)}; dùng tổng thành phần.")
            don_gia = tong
        else:
            don_gia = gia["don_gia"]
        dong.append({
            "dong": so_dong, "ma_hieu": ma_s, "ten": ten_s, "don_vi": dv_s,
            "vat_lieu": gia["vat_lieu"], "nhan_cong": gia["nhan_cong"], "may": gia["may"],
            "don_gia": don_gia, "co_thanh_phan": co_tp, "canh_bao": canh_bao,
        })

    # Mã hiệu trùng mà giá khác nhau: không biết dùng dòng nào.
    theo_ma: dict[str, list[dict[str, Any]]] = {}
    for d in dong:
        if d["ma_hieu"]:
            theo_ma.setdefault(chuan_ma_hieu(d["ma_hieu"]), []).append(d)
    for ma, ds in theo_ma.items():
        if len(ds) > 1 and len({(d["don_vi"], d["vat_lieu"], d["nhan_cong"], d["may"], d["don_gia"]) for d in ds}) > 1:
            loi.append({"dong": ds[1]["dong"], "noi_dung": (
                f"Mã hiệu {ds[0]['ma_hieu']} xuất hiện ở các dòng {', '.join(str(d['dong']) for d in ds)} với giá khác "
                "nhau: không dùng mã này cho tới khi sửa bảng.")})

    return {
        "tep": str(path), "sheet": ten_sheet, "dong_tieu_de": dau + 1, "cot": tieu_de_goc,
        "dong": dong, "loi": loi, "so_dong_doc_duoc": len(dong),
        "canh_bao": [c for d in dong for c in d["canh_bao"]],
    }


# ---------------------------------------------------------------- ghép giá vào hạng mục

def ghep_don_gia(theo_hang_muc: list[dict[str, Any]], bang: dict[str, Any]) -> list[dict[str, Any]]:
    """Ghép mỗi hạng mục (từ tong_hop.tinh) với một dòng giá; không ghép được thì `gia` = None kèm lý do.

    Thứ tự: hạng mục có mã hiệu thì chỉ ghép theo mã hiệu (không đoán theo tên); hạng mục chưa có mã hiệu
    thì ghép theo tên công tác trùng khớp (bỏ dấu, hoa thường, dấu câu). Đơn vị phải trùng (m2 với m²
    được, m2 với 100m2 không). Trả [{"id", "gia" (dòng giá hoặc None), "khop_theo", "ly_do"}].
    """
    theo_ma: dict[str, list[dict[str, Any]]] = {}
    theo_ten: dict[str, list[dict[str, Any]]] = {}
    for d in bang["dong"]:
        if d["ma_hieu"]:
            theo_ma.setdefault(chuan_ma_hieu(d["ma_hieu"]), []).append(d)
        if d["ten"]:
            theo_ten.setdefault(chuan_ten(d["ten"]), []).append(d)

    def khac_gia(ds: list[dict[str, Any]]) -> bool:
        return len({(d["vat_lieu"], d["nhan_cong"], d["may"], d["don_gia"], chuan_ten(d["don_vi"])) for d in ds}) > 1

    out = []
    for g in theo_hang_muc:
        ket = {"id": g["id"], "gia": None, "khop_theo": None, "ly_do": ""}
        if g.get("ma_hieu"):
            ds = theo_ma.get(chuan_ma_hieu(g["ma_hieu"]), [])
            khop_theo = "ma_hieu"
            if not ds:
                ket["ly_do"] = f"Mã hiệu {g['ma_hieu']} không có trong bảng đơn giá."
                out.append(ket)
                continue
        else:
            ds = theo_ten.get(chuan_ten(g["ten"]), [])
            khop_theo = "ten"
            if not ds:
                ket["ly_do"] = "Hạng mục chưa có mã hiệu và không có dòng nào trong bảng đơn giá trùng tên công tác."
                out.append(ket)
                continue
        if khac_gia(ds):
            ket["ly_do"] = (f"Bảng đơn giá có {len(ds)} dòng khớp ({', '.join(str(d['dong']) for d in ds)}) "
                            "với giá khác nhau: chưa chọn được.")
            out.append(ket)
            continue
        d = ds[0]
        if not cung_don_vi(d["don_vi"], g["don_vi"]):
            ket["ly_do"] = (f"Đơn vị lệch: bảng đơn giá (dòng {d['dong']}) tính theo '{d['don_vi']}', "
                            f"hạng mục tính theo '{g['don_vi']}'.")
            out.append(ket)
            continue
        ket.update(gia=d, khop_theo=khop_theo,
                   ly_do=f"Khớp theo {'mã hiệu' if khop_theo == 'ma_hieu' else 'tên công tác'}, dòng {d['dong']}.")
        out.append(ket)
    return out
