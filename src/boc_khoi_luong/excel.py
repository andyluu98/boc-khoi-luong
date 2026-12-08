"""Xuất bảng khối lượng Excel theo cách trình bày quen dùng ở Việt Nam.

Sheet "BangKhoiLuong": mỗi hạng mục một dòng (STT, Mã hiệu, Tên công tác, Đơn vị, Khối lượng = SUM
các dòng chi tiết, Đơn giá, Thành tiền, Ghi chú), bên dưới là các dòng diễn giải từng phép đo.
Sheet "TongHop": một dòng mỗi hạng mục, khối lượng tham chiếu sang sheet chính.
Sheet "Nguon": dự án, bản vẽ, tỷ lệ từng trang, thời điểm xuất, lưu ý.

Sheet "Dự toán" (chỉ khi người dùng đưa bảng đơn giá): mỗi hạng mục một dòng, khối lượng là công thức trỏ
sang sheet TongHop, đơn giá VL, NC, M lấy nguyên từ bảng người dùng, thành tiền là công thức, tổng SUM.
Hạng mục không ghép được giá ghi [Chờ bổ sung], không tính vào tổng, liệt kê ở cuối sheet. Không tự thêm
thuế, chi phí chung, hao hụt, dự phòng.

Không có bảng đơn giá thì Đơn giá ghi [Chờ bổ sung]; Thành tiền là công thức, tự ra số khi kỹ sư điền đơn giá.
Đề xuất bóc tự động chưa duyệt không vào Excel; chỉ báo "còn N đề xuất chưa duyệt".
Tệp đánh số NN_ trong thư mục đích và không bao giờ ghi đè.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import do_luong, du_an, du_toan, tong_hop

FONT = "Times New Roman"
THIN = Side(style="thin", color="808080")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
HEADER_FILL = PatternFill("solid", fgColor="DDEBF7")
GROUP_FILL = PatternFill("solid", fgColor="F2F2F2")
INPUT_FILL = PatternFill("solid", fgColor="FFF2CC")
SO = "#,##0.000"
TIEN = "#,##0"
CHO_BO_SUNG = "[Chờ bổ sung]"
CAN_XAC_NHAN = "Cần xác nhận lại"
_NUMBERED = re.compile(r"^(\d{2,3})_")
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")

COT = ["STT", "Mã hiệu", "Tên công tác", "Đơn vị", "Diễn giải", "Khối lượng", "Đơn giá", "Thành tiền", "Ghi chú, nguồn"]
RONG = [6, 14, 46, 9, 60, 14, 14, 16, 40]

SHEET_DU_TOAN = "Dự toán"
COT_DU_TOAN = ["STT", "Mã hiệu", "Tên công tác", "Đơn vị", "Khối lượng", "Đơn giá vật liệu", "Đơn giá nhân công",
               "Đơn giá máy", "Đơn giá", "Thành tiền vật liệu", "Thành tiền nhân công", "Thành tiền máy", "Thành tiền",
               "Nguồn đơn giá, ghi chú"]
RONG_DU_TOAN = [6, 14, 46, 9, 14, 14, 14, 14, 15, 16, 16, 16, 18, 48]
DONG_DAU_DU_TOAN = 6  # dòng hạng mục đầu tiên của sheet Dự toán
DONG_DAU_TONG_HOP = 4  # dòng hạng mục đầu tiên của sheet TongHop


def _slug(text: str) -> str:
    t = unicodedata.normalize("NFD", text or "").replace("đ", "d").replace("Đ", "D")
    t = "".join(c for c in t if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:50] or "du-an"


def kiem_thu_muc_xuat(thu_muc: str | None, mac_dinh: Path) -> Path:
    if not thu_muc:
        mac_dinh.mkdir(parents=True, exist_ok=True)
        return mac_dinh
    if thu_muc.startswith("\\\\") or thu_muc.startswith("//"):
        raise ValueError("Không ghi ra đường dẫn mạng. Chọn một thư mục trên máy.")
    path = Path(thu_muc).expanduser()
    if not path.is_absolute():
        raise ValueError("Thư mục xuất phải là đường dẫn tuyệt đối.")
    path = path.resolve()
    if path.exists() and not path.is_dir():
        raise ValueError("Đường dẫn đã có nhưng không phải thư mục.")
    if not path.exists():
        if not path.parent.is_dir():
            raise ValueError("Thư mục cha không tồn tại.")
        path.mkdir()
    return path


def tep_tiep_theo(thu_muc: Path, ten: str) -> Path:
    """NN_bang-khoi-luong-<du-an>.xlsx, NN = số lớn nhất trong thư mục + 1 (bỏ qua _backup)."""
    so = [int(m.group(1)) for p in thu_muc.iterdir() if (m := _NUMBERED.match(p.name))]
    n = (max(so) + 1) if so else 1
    while True:
        path = thu_muc / f"{n:02d}_bang-khoi-luong-{_slug(ten)}.xlsx"
        if not path.exists():
            return path
        n += 1


def _o(ws, row: int, col: int, value: Any, bold: bool = False, fmt: str | None = None, fill=None,
       wrap: bool = False, italic: bool = False, cong_thuc: bool = False):
    cell = ws.cell(row=row, column=col, value=value)
    if isinstance(value, str) and value[:1] in _FORMULA_START and not cong_thuc:
        cell.data_type = "s"  # chữ do người dùng nhập không bao giờ thành công thức
    cell.font = Font(name=FONT, bold=bold, italic=italic, size=11)
    cell.border = BORDER
    cell.alignment = Alignment(vertical="top", wrap_text=wrap)
    if fmt:
        cell.number_format = fmt
    if fill is not None:
        cell.fill = fill
    return cell


def _chu(value: Any) -> str:
    """Chữ do người dùng nhập: luôn ghi dạng chữ."""
    return "" if value is None else str(value)


def _tieu_de(ws, row: int) -> None:
    for c, ten in enumerate(COT, start=1):
        cell = _o(ws, row, c, ten, bold=True, fill=HEADER_FILL, wrap=True)
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for c, w in enumerate(RONG, start=1):
        ws.column_dimensions[get_column_letter(c)].width = w


def nguon_phep_do(data: dict[str, Any], p: dict[str, Any]) -> str:
    if p.get("loai") == "tep":
        return f"{p.get('nguon_so_lieu', '')} ({p['id']})"
    bv = next((b for b in data["ban_ve"] if b["id"] == p["ban_ve"]), None)
    ten = bv["ten"] if bv else p["ban_ve"]
    return f"{ten}, trang {p['trang']} ({p['id']})"


def xuat(thu_muc_du_an: str, thu_muc_xuat: str | None = None, bang_don_gia: str | None = None,
         sheet_don_gia: str | None = None) -> dict[str, Any]:
    """Xuất tệp Excel mới (không ghi đè). `bang_don_gia`: đường dẫn tuyệt đối tệp .xlsx/.csv đơn giá người
    dùng cung cấp; có thì thêm sheet "Dự toán". `sheet_don_gia`: tên sheet chứa bảng (bỏ trống: tự tìm)."""
    goc = du_an.kiem_thu_muc(thu_muc_du_an)
    data = du_an.doc(goc)
    kq = tong_hop.tinh(data)
    kiem = tong_hop.kiem_tra(data, goc)
    dich = kiem_thu_muc_xuat(thu_muc_xuat, goc / "xuat-excel")
    bang = du_toan.doc_bang_don_gia(bang_don_gia, sheet_don_gia) if bang_don_gia else None
    ghep = {x["id"]: x for x in du_toan.ghep_don_gia(kq["theo_hang_muc"], bang)} if bang else {}
    dong_du_toan = {g["id"]: DONG_DAU_DU_TOAN + i for i, g in enumerate(kq["theo_hang_muc"])}

    wb = Workbook()
    ws = wb.active
    ws.title = "BangKhoiLuong"
    ws.cell(row=1, column=1, value=f"BẢNG TÍNH KHỐI LƯỢNG: {_chu(data['ten'])}").font = Font(name=FONT, bold=True, size=14)
    ws.cell(row=2, column=1, value=(
        "Khối lượng đo trên bản vẽ bằng boc-khoi-luong; mọi con số do chương trình tính từ tọa độ đo và tỷ lệ đã hiệu chỉnh. "
        f"Mã hiệu, đơn giá chưa có ghi {CHO_BO_SUNG}. Kỹ sư kiểm tra, duyệt trước khi sử dụng."
    )).font = Font(name=FONT, italic=True, size=10)
    ws.cell(row=2, column=1).data_type = "s"
    _tieu_de(ws, 4)
    for c in range(1, len(COT) + 1):
        _o(ws, 5, c, f"({c})", italic=True).alignment = Alignment(horizontal="center")
    row = 6
    dong_hang_muc: dict[str, int] = {}
    pd_theo_id = {p["id"]: p for p in kq["phep_do"]}

    nhom_ds: list[tuple[str, list[dict[str, Any]]]] = []
    for g in kq["theo_hang_muc"]:
        ten_nhom = g.get("nhom") or ""
        if not nhom_ds or nhom_ds[-1][0] != ten_nhom:
            nhom_ds.append((ten_nhom, []))
        nhom_ds[-1][1].append(g)

    stt = 0
    for ten_nhom, ds in nhom_ds:
        if ten_nhom:
            _o(ws, row, 1, "", fill=GROUP_FILL)
            _o(ws, row, 2, "", fill=GROUP_FILL)
            _o(ws, row, 3, _chu(ten_nhom).upper(), bold=True, fill=GROUP_FILL)
            for c in range(4, len(COT) + 1):
                _o(ws, row, c, "", fill=GROUP_FILL)
            row += 1
        for g in ds:
            stt += 1
            r0 = row
            dong_hang_muc[g["id"]] = r0
            _o(ws, r0, 1, stt, bold=True).alignment = Alignment(horizontal="center", vertical="top")
            _o(ws, r0, 2, _chu(g["ma_hieu"]) or CHO_BO_SUNG, bold=True, fill=None if g["ma_hieu"] else INPUT_FILL)
            _o(ws, r0, 3, _chu(g["ten"]), bold=True, wrap=True)
            _o(ws, r0, 4, _chu(g["don_vi"]), bold=True).alignment = Alignment(horizontal="center", vertical="top")
            _o(ws, r0, 5, "")
            if ghep.get(g["id"], {}).get("gia"):
                # đơn giá sống, trỏ sang sheet Dự toán (sửa giá ở đó thì bảng này đổi theo)
                _o(ws, r0, 7, f"='{SHEET_DU_TOAN}'!I{dong_du_toan[g['id']]}", fmt=TIEN, cong_thuc=True)
            else:
                _o(ws, r0, 7, CHO_BO_SUNG, fill=INPUT_FILL)
            hm = next(h for h in data["hang_muc"] if h["id"] == g["id"])
            ghi_chu = [_chu(hm.get("ghi_chu"))] if hm.get("ghi_chu") else []
            row += 1
            for d in g["chi_tiet"]:
                p = pd_theo_id[d["phep_do"]]
                he = do_luong.phan_tich_don_vi(g["don_vi"])
                dien_giai = f"{p.get('ten') or 'Phép đo'}: {p['dien_giai']}"
                if he and he[1] != 1:
                    dien_giai += f"; đổi sang {g['don_vi']}: chia {he[1]:g}"
                _o(ws, row, 1, "")
                _o(ws, row, 2, "")
                _o(ws, row, 3, "")
                _o(ws, row, 4, _chu(g["don_vi"])).alignment = Alignment(horizontal="center", vertical="top")
                _o(ws, row, 5, _chu("- " + dien_giai), wrap=True)
                _o(ws, row, 6, d["gia_tri"], fmt=SO)
                _o(ws, row, 7, "")
                _o(ws, row, 8, "")
                _o(ws, row, 9, _chu(nguon_phep_do(data, p) + (f". {p['ghi_chu']}" if p.get("ghi_chu") else "")), wrap=True)
                row += 1
            for text in g["phep_do_khong_cong_duoc"]:
                for c in range(1, len(COT) + 1):
                    _o(ws, row, c, "")
                _o(ws, row, 5, _chu(f"- {CAN_XAC_NHAN}: {text}"), wrap=True, italic=True)
                row += 1
            if row > r0 + 1:
                _o(ws, r0, 6, f"=SUM(F{r0 + 1}:F{row - 1})", bold=True, fmt=SO, cong_thuc=True)
            else:
                _o(ws, r0, 6, None, bold=True, fmt=SO)
                ghi_chu.append(f"{CAN_XAC_NHAN}: chưa có phép đo")
            _o(ws, r0, 8, f'=IF(ISNUMBER(G{r0}),F{r0}*G{r0},"{CHO_BO_SUNG}")', bold=True, fmt=TIEN, cong_thuc=True)
            _o(ws, r0, 9, _chu("; ".join(ghi_chu)), wrap=True)

    if kq["phep_do_chua_gan_hang_muc"]:
        _o(ws, row, 3, "PHÉP ĐO CHƯA GẮN HẠNG MỤC (không cộng vào bảng)", bold=True, fill=GROUP_FILL)
        row += 1
        for p in kq["phep_do_chua_gan_hang_muc"]:
            _o(ws, row, 4, _chu(p["don_vi_do"] or ""))
            _o(ws, row, 5, _chu(f"- {p.get('ten') or 'Phép đo'}: {p['dien_giai']}"), wrap=True)
            _o(ws, row, 6, p["khoi_luong"], fmt=SO)
            _o(ws, row, 9, _chu(f"{CAN_XAC_NHAN}: chưa gắn hạng mục. {nguon_phep_do(data, p)}"), wrap=True)
            row += 1
    dong_cuoi_bang = row - 1
    ws.freeze_panes = "A6"
    ws.print_title_rows = "4:5"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True

    # ---- Tổng hợp
    th = wb.create_sheet("TongHop")
    th.cell(row=1, column=1, value=f"TỔNG HỢP KHỐI LƯỢNG THEO HẠNG MỤC: {_chu(data['ten'])}").font = Font(name=FONT, bold=True, size=14)
    cot_th = ["STT", "Mã hiệu", "Tên công tác", "Đơn vị", "Khối lượng", "Đơn giá", "Thành tiền", "Số phép đo", "Ghi chú"]
    for c, ten in enumerate(cot_th, start=1):
        _o(th, 3, c, ten, bold=True, fill=HEADER_FILL, wrap=True).alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for c, w in enumerate([6, 14, 50, 9, 14, 14, 16, 10, 36], start=1):
        th.column_dimensions[get_column_letter(c)].width = w
    r = 4
    for i, g in enumerate(kq["theo_hang_muc"], start=1):
        r_bkl = dong_hang_muc[g["id"]]
        _o(th, r, 1, i)
        _o(th, r, 2, _chu(g["ma_hieu"]) or CHO_BO_SUNG)
        _o(th, r, 3, _chu(g["ten"]), wrap=True)
        _o(th, r, 4, _chu(g["don_vi"]))
        _o(th, r, 5, f"='BangKhoiLuong'!F{r_bkl}", fmt=SO, cong_thuc=True)
        _o(th, r, 6, f"=IF(ISNUMBER('BangKhoiLuong'!G{r_bkl}),'BangKhoiLuong'!G{r_bkl},\"{CHO_BO_SUNG}\")", fmt=TIEN,
           cong_thuc=True)
        _o(th, r, 7, f"='BangKhoiLuong'!H{r_bkl}", fmt=TIEN, cong_thuc=True)
        _o(th, r, 8, g["so_phep_do"])
        _o(th, r, 9, CAN_XAC_NHAN + ": chưa có phép đo" if not g["so_phep_do"] else "")
        r += 1
    _o(th, r, 3, "TỔNG CỘNG (chỉ cộng các dòng đã có đơn giá)", bold=True)
    _o(th, r, 7, f"=SUM(G4:G{r - 1})" if r > 4 else 0, bold=True, fmt=TIEN, cong_thuc=True)
    th.freeze_panes = "A4"

    du_toan_kq = _sheet_du_toan(wb, data, kq, bang, ghep) if bang else None

    # ---- Nguồn
    ng = wb.create_sheet("Nguon")
    ng.column_dimensions["A"].width = 30
    ng.column_dimensions["B"].width = 110
    dong = [
        ("Dự án", data["ten"]),
        ("Thư mục dự án", str(goc)),
        ("Thời điểm xuất", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Số lần sửa dự án", str(data["ban_sua"])),
        ("Công cụ", "boc-khoi-luong (MCP và giao diện đo trên máy)"),
        ("Cách tính", "Chiều dài đường gấp khúc, diện tích đa giác (công thức Gauss), đếm điểm; quy đổi pixel sang mét "
                      "theo tỷ lệ đã hiệu chỉnh từng trang. Tính trên số đầy đủ, ô Excel chỉ định dạng 3 chữ số thập phân."),
        ("Mã hiệu, đơn giá", f"{CHO_BO_SUNG}: kỹ sư điền theo định mức, đơn giá đơn vị áp dụng. Công cụ không tự điền."),
        ("Kiểm tra trước khi xuất", f"{kiem['so_loi']} lỗi, {kiem['so_canh_bao']} cảnh báo, {kiem['so_nhac']} nhắc. {kiem['ket_luan']}"),
    ]
    if bang:
        dong.append(("Bảng đơn giá", (
            f"Tệp người dùng cung cấp: {bang['tep']} (sheet {bang['sheet']}, dòng tiêu đề {bang['dong_tieu_de']}). "
            f"{du_toan_kq['so_hang_muc_co_gia']}/{len(kq['theo_hang_muc'])} hạng mục ghép được giá; "
            f"{len(bang['loi'])} dòng lỗi trong bảng. Sheet '{SHEET_DU_TOAN}' chưa gồm thuế, chi phí chung, "
            "hao hụt, dự phòng.")))
    tb_de_xuat = tong_hop.thong_bao_de_xuat(data)
    for bv in data["ban_ve"]:
        for so, tt in sorted(bv["trang"].items(), key=lambda x: int(x[0])):
            ty_le = tt.get("ty_le")
            if ty_le:
                cach = (f"hai điểm cách {do_luong.so_vn(ty_le['khoang_cach_m'], 3)} m" if ty_le["cach"] == "hai_diem"
                        else f"tỷ lệ ghi {ty_le['ty_le']}")
                mo_ta = f"{cach}, tương đương {ty_le['tuong_duong']} ở {bv['dpi']} DPI"
            else:
                mo_ta = "chưa hiệu chỉnh tỷ lệ"
            dong.append((f"Bản vẽ {bv['id']} trang {so}", f"{bv['ten']} ({bv['tep']}, {tt['kho_giay']}): {mo_ta}"))
    for i, v in enumerate(kiem["loi"] + kiem["canh_bao"], start=1):
        dong.append((f"Vấn đề {i}", v["noi_dung"]))
    dong.append(("Lưu ý", "Bảng khối lượng phục vụ học tập và lập dự toán nháp. Đối chiếu hồ sơ thiết kế và "
                          "quy định hiện hành trước khi dùng cho hợp đồng, thanh quyết toán."))
    for i, (a, b) in enumerate(dong, start=1):
        _o(ng, i, 1, _chu(a), bold=True)
        _o(ng, i, 2, _chu(b), wrap=True)

    wb.calculation.fullCalcOnLoad = True
    dest = tep_tiep_theo(dich, data["ten"])
    tmp = dest.with_suffix(".tmp.xlsx")
    wb.save(tmp)
    tmp.replace(dest)
    out = {
        "tep": str(dest),
        "so_hang_muc": len(kq["theo_hang_muc"]),
        "so_phep_do": len(kq["phep_do"]),
        "dong_cuoi_bang": dong_cuoi_bang,
        "kiem_tra": {"so_loi": kiem["so_loi"], "so_canh_bao": kiem["so_canh_bao"], "ket_luan": kiem["ket_luan"]},
        "so_de_xuat_chua_duyet": kq["so_de_xuat_chua_duyet"],
    }
    if tb_de_xuat:
        out["canh_bao_de_xuat"] = tb_de_xuat
    if du_toan_kq is not None:
        out["du_toan"] = du_toan_kq
    return out


def _sheet_du_toan(wb, data: dict[str, Any], kq: dict[str, Any], bang: dict[str, Any],
                   ghep: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Sheet "Dự toán": khối lượng trỏ sang TongHop, đơn giá từ bảng người dùng, thành tiền và tổng là công thức."""
    ws = wb.create_sheet(SHEET_DU_TOAN)
    ws.cell(row=1, column=1, value=f"BẢNG DỰ TOÁN THEO ĐƠN GIÁ NGƯỜI DÙNG CUNG CẤP: {_chu(data['ten'])}").font = Font(
        name=FONT, bold=True, size=14)
    ws.cell(row=1, column=1).data_type = "s"
    ws.cell(row=2, column=1, value=(
        f"Khối lượng lấy từ sheet TongHop; đơn giá lấy nguyên từ tệp {Path(bang['tep']).name}. Thành tiền = khối lượng "
        f"x đơn giá. Hạng mục chưa có giá ghi {CHO_BO_SUNG}, không tính vào tổng. Chưa gồm thuế, chi phí chung, "
        "hao hụt, dự phòng.")).font = Font(name=FONT, italic=True, size=10)
    ws.cell(row=2, column=1).data_type = "s"
    for c, ten in enumerate(COT_DU_TOAN, start=1):
        _o(ws, 4, c, ten, bold=True, fill=HEADER_FILL, wrap=True).alignment = Alignment(
            horizontal="center", vertical="center", wrap_text=True)
        _o(ws, 5, c, f"({c})", italic=True).alignment = Alignment(horizontal="center")
    for c, w in enumerate(RONG_DU_TOAN, start=1):
        ws.column_dimensions[get_column_letter(c)].width = w

    ten_tep = Path(bang["tep"]).name
    thieu: list[dict[str, Any]] = []
    co_gia = 0
    tong_python = 0.0
    r = DONG_DAU_DU_TOAN
    for i, g in enumerate(kq["theo_hang_muc"]):
        r = DONG_DAU_DU_TOAN + i
        r_th = DONG_DAU_TONG_HOP + i
        gh = ghep[g["id"]]
        gia = gh["gia"]
        _o(ws, r, 1, i + 1).alignment = Alignment(horizontal="center", vertical="top")
        ma = _chu(g["ma_hieu"]) or (_chu(gia["ma_hieu"]) if gia else "")
        _o(ws, r, 2, ma or CHO_BO_SUNG, fill=None if ma else INPUT_FILL)
        _o(ws, r, 3, _chu(g["ten"]), wrap=True)
        _o(ws, r, 4, _chu(g["don_vi"])).alignment = Alignment(horizontal="center", vertical="top")
        _o(ws, r, 5, f"='TongHop'!E{r_th}", fmt=SO, cong_thuc=True)
        ghi_chu = []
        if gia:
            co_gia += 1
            if gia["co_thanh_phan"]:
                for c, k in ((6, "vat_lieu"), (7, "nhan_cong"), (8, "may")):
                    _o(ws, r, c, gia[k], fmt=TIEN)
                _o(ws, r, 9, f"=SUM(F{r}:H{r})", fmt=TIEN, cong_thuc=True)
                for c, cg in ((10, "F"), (11, "G"), (12, "H")):
                    _o(ws, r, c, f"=E{r}*{cg}{r}", fmt=TIEN, cong_thuc=True)
            else:
                for c in (6, 7, 8, 10, 11, 12):
                    _o(ws, r, c, None, fmt=TIEN)
                _o(ws, r, 9, gia["don_gia"], fmt=TIEN)
                ghi_chu.append("bảng chỉ ghi đơn giá tổng, không tách VL, NC, M")
            _o(ws, r, 13, f"=E{r}*I{r}", bold=True, fmt=TIEN, cong_thuc=True)
            ghi_chu.insert(0, f"{ten_tep}, sheet {bang['sheet']}, dòng {gia['dong']} "
                              f"(khớp theo {'mã hiệu' if gh['khop_theo'] == 'ma_hieu' else 'tên công tác'})")
            if g["khoi_luong"] is not None:
                tong_python += g["khoi_luong"] * gia["don_gia"]
            else:
                ghi_chu.append(f"{CAN_XAC_NHAN}: chưa có phép đo")
        else:
            for c in (6, 7, 8, 9):
                _o(ws, r, c, CHO_BO_SUNG, fill=INPUT_FILL)
            for c, cg in ((10, "F"), (11, "G"), (12, "H")):
                _o(ws, r, c, f'=IF(ISNUMBER({cg}{r}),E{r}*{cg}{r},"")', fmt=TIEN, cong_thuc=True)
            _o(ws, r, 13, f'=IF(ISNUMBER(I{r}),E{r}*I{r},"{CHO_BO_SUNG}")', bold=True, fmt=TIEN, cong_thuc=True)
            ghi_chu.append(gh["ly_do"])
            thieu.append({"id": g["id"], "ten": g["ten"], "don_vi": g["don_vi"], "ly_do": gh["ly_do"]})
        _o(ws, r, 14, _chu("; ".join(ghi_chu)), wrap=True)

    cuoi = DONG_DAU_DU_TOAN + len(kq["theo_hang_muc"]) - 1
    r_tong = cuoi + 1
    for c in range(1, len(COT_DU_TOAN) + 1):
        _o(ws, r_tong, c, "", fill=GROUP_FILL)
    _o(ws, r_tong, 3, "TỔNG CỘNG (chỉ cộng các hạng mục đã có đơn giá)", bold=True, fill=GROUP_FILL)
    for c in (10, 11, 12, 13):
        col = get_column_letter(c)
        val = f"=SUM({col}{DONG_DAU_DU_TOAN}:{col}{cuoi})" if cuoi >= DONG_DAU_DU_TOAN else 0
        _o(ws, r_tong, c, val, bold=True, fmt=TIEN, fill=GROUP_FILL, cong_thuc=True)

    r = r_tong + 2
    _o(ws, r, 3, "Chưa gồm thuế GTGT, chi phí chung, thu nhập chịu thuế tính trước, hao hụt, dự phòng: công cụ "
                 "không tự thêm. Kỹ sư bổ sung theo quy định áp dụng.", italic=True, wrap=True)
    r += 2
    if thieu:
        _o(ws, r, 3, f"HẠNG MỤC CHƯA CÓ ĐƠN GIÁ ({len(thieu)}, không tính vào tổng)", bold=True, fill=GROUP_FILL)
        r += 1
        for t in thieu:
            _o(ws, r, 2, CHO_BO_SUNG, fill=INPUT_FILL)
            _o(ws, r, 3, _chu(f"{t['ten']} ({t['don_vi']})"), wrap=True)
            _o(ws, r, 14, _chu(t["ly_do"]), wrap=True)
            r += 1
        r += 1
    van_de = [x["noi_dung"] for x in bang["loi"]] + list(bang["canh_bao"])
    if van_de:
        _o(ws, r, 3, f"VẤN ĐỀ TRONG BẢNG ĐƠN GIÁ ({len(van_de)}, {CAN_XAC_NHAN})", bold=True, fill=GROUP_FILL)
        r += 1
        for text in van_de:
            _o(ws, r, 3, _chu(text), wrap=True)
            r += 1
    ws.freeze_panes = "A6"
    ws.print_title_rows = "4:5"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    return {
        "sheet": SHEET_DU_TOAN,
        "tep_don_gia": bang["tep"],
        "sheet_don_gia": bang["sheet"],
        "so_dong_gia_doc_duoc": bang["so_dong_doc_duoc"],
        "so_hang_muc_co_gia": co_gia,
        "dong_tong": r_tong,
        "tong_tinh_lai": tong_python,
        "ghi_chu_tong": "Tổng tính lại bằng Python trên số đầy đủ để đối chiếu; số trong Excel là công thức sống.",
        "thieu_gia": thieu,
        "loi_bang_gia": bang["loi"],
        "canh_bao_bang_gia": bang["canh_bao"],
    }
