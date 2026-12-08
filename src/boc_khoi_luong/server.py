"""boc-khoi-luong: MCP server tiếng Việt để bóc khối lượng xây dựng trên máy.

Nguyên tắc "AI chọn việc, code tính": Claude chọn bản vẽ, vị trí đo, hạng mục; mọi chiều dài,
diện tích, thể tích, tổng cộng do code trong gói này tính và trả về. Không mở cổng mạng nào
trừ giao diện đo (chỉ 127.0.0.1) khi người dùng yêu cầu.
"""

from __future__ import annotations

import asyncio
import io
import platform
import sys
from importlib import metadata
from pathlib import Path
from typing import Any, Callable

from mcp.server.mcpserver import Image, MCPServer
from mcp.types import ToolAnnotations

from . import __version__, do_luong, du_an, pdf, tong_hop

INSTRUCTIONS = """\
boc-khoi-luong đo bóc khối lượng trên bản vẽ PDF, đọc DXF, IFC và xuất bảng khối lượng Excel chuẩn Việt Nam.

Quy tắc bắt buộc:
- AI chọn việc, code tính. Không tự nhẩm, tự cộng, tự đổi đơn vị. Mọi con số báo cho người dùng phải lấy
  từ kết quả công cụ (trường khoi_luong, hien_thi, tong). Cần số mới thì gọi công cụ.
- Gọi kiem_tra_moi_truong trước. Mọi công cụ dự án nhận thu_muc là đường dẫn tuyệt đối của thư mục dự án.
- Tỷ lệ là gốc của mọi số: hiệu chỉnh từng trang bằng hai điểm của một kích thước ghi trên bản vẽ
  (hieu_chinh_ty_le cach=hai_diem). Tỷ lệ ghi trên khung tên (cach=ty_le) chỉ đúng khi PDF in đúng khổ:
  phải đối chiếu một kích thước. Không đo bản chi tiết phóng to bằng tỷ lệ của mặt bằng.
- Tọa độ điểm là pixel của ảnh trang ở DPI của bản vẽ (gốc trên trái, y xuống). Lấy vị trí bằng doc_chu_trang
  (tu_khoa) và xem_trang; khi không chắc vị trí, nhờ người dùng đo trên giao diện (mo_giao_dien_do).
- Sau khi thêm phép đo, gọi xem_trang có lớp phủ để tự kiểm hình đã đúng chỗ.
- Không tự điền mã hiệu định mức, đơn giá, hao hụt. Chỗ thiếu ghi [Chờ bổ sung]; mã hiệu do người dùng cung cấp.
- xoa_phep_do mặc định chỉ xem trước; chỉ xóa thật (xac_nhan=true) khi người dùng đồng ý rõ ràng.
- Trước khi xuất Excel, chạy kiem_tra_du_an và báo các lỗi, cảnh báo cho người dùng.
- DXF không ghi đơn vị thì hỏi người dùng (mm, cm, m), không đoán. IFC không có Qto thì báo, không tự tính.

Bóc tự động (PDF xuất từ CAD, không dùng cho bản scan):
- Thứ tự nên làm: muc_luc_ban_ve -> tu_doc_ty_le từng trang -> dem_ky_hieu, dem_cua, tim_phong (tat_ca=true),
  vat_lieu_san, doc_bang -> xem_trang để soát -> người dùng duyệt.
- Kết quả tự động là ĐỀ XUẤT chờ duyệt, chưa tính vào bảng khối lượng. Báo số đếm, điểm nghi ngờ, độ tin cậy;
  nhờ người dùng xem trên giao diện. duyet_de_xuat, bo_de_xuat chỉ chạy thật (xac_nhan=true) khi người dùng đồng ý.
- tu_doc_ty_le trả "hoi" thì hỏi người dùng chọn tỷ lệ, không tự chọn. Đối chiếu số cửa đếm được với bảng thống
  kê cửa nếu có; lệch thì báo cả hai số, không tự sửa.
"""

mcp = MCPServer(name="boc-khoi-luong", instructions=INSTRUCTIONS, version=__version__)

READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)
WRITES_FILE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False)
MODIFIES_MODEL = ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=False, openWorldHint=False)


async def _call(func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    return await asyncio.to_thread(func, *args, **kwargs)


def _error(exc: Exception) -> dict[str, Any]:
    from .ifc import ThieuIfcOpenShell

    if isinstance(exc, du_an.XungDot):
        return {"loi": "xung_dot", "thong_bao": str(exc)}
    if isinstance(exc, ThieuIfcOpenShell):
        return {"loi": "thieu_thu_vien_ifc", "thong_bao": str(exc)}
    if isinstance(exc, (du_an.LoiDuAn, do_luong.LoiDoLuong, ValueError)):
        return {"loi": "dau_vao_khong_hop_le", "thong_bao": str(exc)}
    if isinstance(exc, FileNotFoundError):
        return {"loi": "khong_thay_tep", "thong_bao": str(exc)}
    return {"loi": "loi_khong_ro", "thong_bao": f"{type(exc).__name__}: {exc}"}


def _phien_ban(goi: str) -> str | None:
    try:
        return metadata.version(goi)
    except metadata.PackageNotFoundError:
        return None


def _gon_phep_do(p: dict[str, Any]) -> dict[str, Any]:
    keys = ("id", "ten", "loai", "ban_ve", "trang", "hang_muc", "khoi_luong", "don_vi_do", "hien_thi", "dien_giai",
            "canh_bao", "chieu_cao", "day", "he_so", "tru", "ghi_chu", "nguon_so_lieu")
    out = {k: p[k] for k in keys if k in p and (k in ("khoi_luong", "hien_thi") or p[k] not in (None, [], ""))}
    out["so_diem"] = len(p.get("diem") or [])
    if p.get("lo_mo"):
        out["so_lo_mo"] = len(p["lo_mo"])
    return out


# ---------------------------------------------------------------- môi trường, dự án

@mcp.tool(annotations=READ_ONLY)
async def kiem_tra_moi_truong() -> dict[str, Any]:
    """Kiểm tra máy đã đủ thư viện chưa (PDF, DXF, IFC, Excel). Gọi đầu tiên."""
    data: dict[str, Any] = {
        "phien_ban_boc_khoi_luong": __version__,
        "python": platform.python_version(),
        "he_dieu_hanh": f"{platform.system()} {platform.release()}",
        "thu_vien": {g: _phien_ban(g) for g in ("pypdfium2", "ezdxf", "openpyxl", "pillow", "ifcopenshell", "mcp")},
    }
    goi_y = []
    if not data["thu_vien"]["ifcopenshell"]:
        goi_y.append("Chưa có ifcopenshell: boc_ifc chưa dùng được. Cài kèm tùy chọn [ifc] nếu cần đọc IFC (xem README).")
    data["san_sang"] = {"pdf": bool(data["thu_vien"]["pypdfium2"]), "dxf": bool(data["thu_vien"]["ezdxf"]),
                        "ifc": bool(data["thu_vien"]["ifcopenshell"]), "excel": bool(data["thu_vien"]["openpyxl"])}
    data["goi_y"] = goi_y or ["Đủ thư viện. Bước tiếp: tao_du_an hoặc mo_du_an."]
    return data


@mcp.tool(annotations=WRITES_FILE)
async def tao_du_an(thu_muc: str, ten: str | None = None) -> dict[str, Any]:
    """Tạo dự án mới: thư mục (tuyệt đối) chứa du-an.json và tệp mẫu mã công tác ma-cong-tac-mau.csv.

    Thư mục cha phải có sẵn. Thư mục đã có dự án thì báo lỗi, không ghi đè.
    """
    try:
        kq = await _call(du_an.tao, thu_muc, ten)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    kq["buoc_tiep"] = "Thêm bản vẽ PDF bằng them_ban_ve, rồi hiệu chỉnh tỷ lệ từng trang."
    return kq


@mcp.tool(annotations=READ_ONLY)
async def mo_du_an(thu_muc: str) -> dict[str, Any]:
    """Tóm tắt dự án: bản vẽ, trang và tình trạng tỷ lệ, hạng mục kèm khối lượng, số phép đo."""
    try:
        data = await _call(du_an.doc, thu_muc)
        kq = await _call(tong_hop.tinh, data)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    ban_ve = []
    for bv in data["ban_ve"]:
        ban_ve.append({"id": bv["id"], "ten": bv["ten"], "tep": bv["tep"], "so_trang": bv["so_trang"], "dpi": bv["dpi"],
                       "trang": {so: {"kho_giay": tt["kho_giay"], "kich_thuoc_px": [tt["rong_px"], tt["cao_px"]],
                                      "ty_le": tt["ty_le"]["tuong_duong"] if tt.get("ty_le") else "chưa hiệu chỉnh"}
                                 for so, tt in bv["trang"].items()}})
    return {
        "ten": data["ten"], "thu_muc": str(du_an.kiem_thu_muc(thu_muc)), "ban_sua": data["ban_sua"],
        "cap_nhat_luc": data.get("cap_nhat_luc"), "ban_ve": ban_ve,
        "hang_muc": [{k: g[k] for k in ("id", "ma_hieu", "ten", "don_vi", "so_phep_do", "hien_thi")} for g in kq["theo_hang_muc"]],
        "so_phep_do": len(data["phep_do"]), "so_phep_do_chua_gan": len(kq["phep_do_chua_gan_hang_muc"]),
    }


# ---------------------------------------------------------------- bản vẽ

@mcp.tool(annotations=WRITES_FILE)
async def them_ban_ve(thu_muc: str, tep: str, ten: str | None = None, dpi: int = 150) -> dict[str, Any]:
    """Thêm bản vẽ PDF vào dự án. Tệp được chép vào thư mục ban-ve/ của dự án (tệp gốc không bị sửa).

    ten: tên ngắn, ví dụ "KT-01 Mặt bằng tầng 1". dpi: độ phân giải ảnh trang dùng làm hệ tọa độ đo
    (mặc định 150; bản vẽ A0, A1 nên dùng 100). Không đổi DPI sau khi đã đo.
    """
    try:
        bv = await _call(du_an.them_ban_ve, thu_muc, tep, ten, dpi)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"id": bv["id"], "ten": bv["ten"], "tep": bv["tep"], "so_trang": bv["so_trang"], "dpi": bv["dpi"],
            "trang": {so: {"kho_giay": t["kho_giay"], "kich_thuoc_px": [t["rong_px"], t["cao_px"]]} for so, t in bv["trang"].items()},
            "buoc_tiep": "Gọi thong_tin_ban_ve hoặc doc_chu_trang để tìm tỷ lệ, rồi hieu_chinh_ty_le từng trang."}


@mcp.tool(annotations=READ_ONLY)
async def thong_tin_ban_ve(thu_muc: str, ban_ve: str) -> dict[str, Any]:
    """Thông tin một bản vẽ: số trang, khổ giấy, kích thước pixel, tỷ lệ đã hiệu chỉnh, tỷ lệ ghi trong chữ (gợi ý)."""
    try:
        path = du_an.kiem_thu_muc(thu_muc)
        data = await _call(du_an.doc, path)
        bv = du_an.tim_ban_ve(data, ban_ve)
        tep = du_an.duong_dan_ban_ve(path, bv)
        trang = {}
        for so, tt in bv["trang"].items():
            chu = await _call(pdf.doc_chu, tep, int(so), bv["dpi"], None, 4000)
            trang[so] = {"kho_giay": tt["kho_giay"], "kich_thuoc_px": [tt["rong_px"], tt["cao_px"]],
                         "ty_le_da_hieu_chinh": tt.get("ty_le"), "ty_le_ghi_trong_chu": chu["goi_y_ty_le"],
                         "co_lop_chu": bool(chu["so_ky_tu"]),
                         "so_phep_do": sum(1 for p in data["phep_do"] if p.get("ban_ve") == bv["id"] and p.get("trang") == int(so))}
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"id": bv["id"], "ten": bv["ten"], "tep": str(tep), "dpi": bv["dpi"], "trang": trang,
            "ghi_chu": "Tỷ lệ ghi trong chữ chỉ là gợi ý; bản vẽ có thể có nhiều tỷ lệ (mặt bằng, chi tiết)."}


@mcp.tool(annotations=READ_ONLY)
async def doc_chu_trang(thu_muc: str, ban_ve: str, trang: int = 1, tu_khoa: str | None = None) -> dict[str, Any]:
    """Đọc chữ của một trang PDF (ký hiệu, ghi chú, kích thước, khung tên).

    tu_khoa: tìm một cụm chữ (ví dụ "1:100", "D1", "6000") và trả vị trí từng lần xuất hiện theo pixel trang,
    dùng để chọn điểm hiệu chỉnh tỷ lệ hoặc điểm đếm. Bản scan không có lớp chữ.
    """
    try:
        path = du_an.kiem_thu_muc(thu_muc)
        data = await _call(du_an.doc, path)
        bv = du_an.tim_ban_ve(data, ban_ve)
        du_an.thong_tin_trang(bv, trang)
        return await _call(pdf.doc_chu, du_an.duong_dan_ban_ve(path, bv), trang, bv["dpi"], tu_khoa)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


def _anh_co_lop_phu(path: Path, data: dict[str, Any], bv: dict[str, Any], trang: int, vung: list[float] | None,
                    co_toi_da: int, lop_phu: bool) -> tuple[bytes, dict[str, Any]]:
    from PIL import Image as PILImage
    from PIL import ImageDraw

    anh_path = pdf.anh_trang(path, bv, trang, du_an.duong_dan_ban_ve(path, bv))
    img = PILImage.open(anh_path).convert("RGB")
    if lop_phu:
        ve = ImageDraw.Draw(img)
        mau = ["#e03131", "#1971c2", "#2f9e44", "#f08c00", "#9c36b5", "#0c8599"]
        hm_ids = [h["id"] for h in data["hang_muc"]]
        for p in data["phep_do"]:
            if p.get("ban_ve") != bv["id"] or p.get("trang") != trang or p.get("loai") == "tep":
                continue
            c = mau[hm_ids.index(p["hang_muc"]) % len(mau)] if p.get("hang_muc") in hm_ids else "#868e96"
            pts = [tuple(x) for x in p["diem"]]
            if p["loai"] == "dai":
                ve.line(pts, fill=c, width=4)
            elif p["loai"] in ("dien_tich", "the_tich"):
                ve.polygon(pts, outline=c, width=4)
                for lo in p.get("lo_mo") or []:
                    ve.polygon([tuple(x) for x in lo], outline="#868e96", width=3)
            else:
                for x, y in pts:
                    ve.ellipse([x - 9, y - 9, x + 9, y + 9], outline=c, width=4)
            ve.text((pts[0][0] + 8, pts[0][1] + 8), p["id"], fill=c)
        # đề xuất chờ duyệt: màu cam, điểm nghi ngờ màu xám
        for dx in data.get("de_xuat", []):
            if dx.get("ban_ve") != bv["id"] or dx.get("trang") != trang:
                continue
            pts = [tuple(x) for x in dx["diem"]]
            if dx["loai"] == "dai":
                ve.line(pts, fill="#f76707", width=2)
            elif dx["loai"] in ("dien_tich", "the_tich"):
                ve.polygon(pts, outline="#f76707", width=2)
            else:
                for x, y in pts:
                    ve.rectangle([x - 11, y - 11, x + 11, y + 11], outline="#f76707", width=3)
            for x, y in dx.get("diem_nghi_ngo") or []:
                ve.rectangle([x - 11, y - 11, x + 11, y + 11], outline="#868e96", width=2)
            ve.text((pts[0][0] + 12, pts[0][1] - 18), dx["id"], fill="#f76707")
    goc =[0.0, 0.0, float(img.width), float(img.height)]
    if vung:
        if len(vung) != 4:
            raise ValueError("vung phải là [x, y, rong, cao] theo pixel trang.")
        x, y, w, h = (float(v) for v in vung)
        x0, y0 = max(0.0, x), max(0.0, y)
        x1, y1 = min(float(img.width), x + w), min(float(img.height), y + h)
        if x1 - x0 < 10 or y1 - y0 < 10:
            raise ValueError("Vùng cắt quá nhỏ hoặc nằm ngoài trang.")
        img = img.crop((int(x0), int(y0), int(x1), int(y1)))
        goc = [float(int(x0)), float(int(y0)), float(img.width), float(img.height)]
    he_so = min(1.0, co_toi_da / max(img.width, img.height))
    if he_so < 1:
        img = img.resize((max(1, round(img.width * he_so)), max(1, round(img.height * he_so))))
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    info = {"vung_pixel_trang": goc, "he_so_thu_anh": he_so,
            "cach_doi_toa_do": "x_trang = vung[0] + x_anh / he_so_thu_anh; y_trang = vung[1] + y_anh / he_so_thu_anh"}
    return buf.getvalue(), info


@mcp.tool(annotations=READ_ONLY, structured_output=False)
async def xem_trang(thu_muc: str, ban_ve: str, trang: int = 1, vung: list[float] | None = None,
                    co_toi_da: int = 1400, lop_phu: bool = True) -> Any:
    """Xem ảnh một trang (hoặc một vùng) kèm lớp phủ các phép đo đã có, để tự kiểm vị trí đo.

    vung: [x, y, rong, cao] theo pixel trang để phóng to một chỗ. co_toi_da: cạnh dài nhất của ảnh trả về (px).
    Ảnh trả về có thể đã thu nhỏ: đổi tọa độ theo hướng dẫn trong phần chữ đi kèm.
    """
    try:
        path = du_an.kiem_thu_muc(thu_muc)
        data = await _call(du_an.doc, path)
        bv = du_an.tim_ban_ve(data, ban_ve)
        du_an.thong_tin_trang(bv, trang)
        co_toi_da = max(300, min(int(co_toi_da), 2000))
        png, info = await _call(_anh_co_lop_phu, path, data, bv, trang, vung, co_toi_da, lop_phu)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return [str(info), Image(data=png, format="png")]


@mcp.tool(annotations=WRITES_FILE)
async def hieu_chinh_ty_le(thu_muc: str, ban_ve: str, trang: int, cach: str = "hai_diem",
                           diem_1: list[float] | None = None, diem_2: list[float] | None = None,
                           khoang_cach_m: float | None = None, ty_le: str | None = None,
                           ap_dung_moi_trang: bool = False) -> dict[str, Any]:
    """Hiệu chỉnh tỷ lệ một trang. Bắt buộc trước khi đo dài, diện tích, thể tích.

    cach="hai_diem" (nên dùng): diem_1, diem_2 là [x, y] pixel ở hai đầu một kích thước ghi trên bản vẽ,
    khoang_cach_m là kích thước thật (m), ví dụ đường kích thước 6000 thì khoang_cach_m=6.
    cach="ty_le": ty_le="1:100" (chỉ đúng khi PDF in đúng khổ giấy; kiểm lại bằng một kích thước).
    ap_dung_moi_trang=True: dùng cho mọi trang cùng bản vẽ (chỉ khi các trang cùng tỷ lệ).
    """
    try:
        kq = await _call(du_an.hieu_chinh_ty_le, thu_muc, ban_ve, trang, cach, diem_1, diem_2, khoang_cach_m,
                         ty_le, ap_dung_moi_trang)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    t = kq["ty_le"]
    return {"ban_ve": kq["id"], "trang_ap_dung": kq["trang"], "cach": t["cach"], "m_moi_px": t["m_moi_px"],
            "tuong_duong": t["tuong_duong"],
            "ghi_chu": "Đối chiếu: tỷ lệ tương đương nên gần tỷ lệ ghi trên khung tên. Lệch nhiều thì PDF không in đúng khổ "
                       "hoặc chọn sai điểm."}


# ---------------------------------------------------------------- hạng mục, phép đo

@mcp.tool(annotations=WRITES_FILE)
async def them_hang_muc(thu_muc: str, ten: str, don_vi: str, ma_hieu: str = "", nhom: str = "",
                        ghi_chu: str = "") -> dict[str, Any]:
    """Thêm hạng mục (dòng công tác của bảng khối lượng).

    ten: tên công tác, ví dụ "Bê tông sàn mái, đá 1x2, mác 250". don_vi: m, m2, m3, 100m2, cái, bộ...
    ma_hieu: mã định mức do người dùng cung cấp; không tự đặt, bỏ trống thì Excel ghi [Chờ bổ sung].
    nhom: nhóm để gom dòng trong Excel (Móng, Khung, Hoàn thiện...).
    """
    try:
        return await _call(du_an.them_hang_muc, thu_muc, ten, don_vi, ma_hieu, ghi_chu, nhom)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@mcp.tool(annotations=WRITES_FILE)
async def sua_hang_muc(thu_muc: str, hang_muc: str, ten: str | None = None, don_vi: str | None = None,
                       ma_hieu: str | None = None, nhom: str | None = None, ghi_chu: str | None = None) -> dict[str, Any]:
    """Sửa tên, đơn vị, mã hiệu, nhóm, ghi chú của một hạng mục (hmN hoặc mã hiệu). Chỉ truyền trường cần đổi."""
    try:
        return await _call(du_an.sua_hang_muc, thu_muc, hang_muc,
                           {"ten": ten, "don_vi": don_vi, "ma_hieu": ma_hieu, "nhom": nhom, "ghi_chu": ghi_chu})
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@mcp.tool(annotations=WRITES_FILE)
async def them_phep_do(thu_muc: str, ban_ve: str, trang: int, loai: str, diem: list[list[float]],
                       hang_muc: str | None = None, ten: str = "", chieu_cao: float | None = None,
                       day: float | None = None, he_so: float = 1.0, lo_mo: list[list[list[float]]] | None = None,
                       tru: list[dict[str, Any]] | None = None, ghi_chu: str = "") -> dict[str, Any]:
    """Thêm một phép đo trên trang PDF. Khối lượng do code tính và trả về ngay (khoi_luong, hien_thi).

    loai: "dai" (đường gấp khúc, m; có chieu_cao thì ra m2; thêm day thì ra m3),
          "dien_tich" (đa giác, m2), "the_tich" (đa giác x chieu_cao, m3), "dem" (mỗi điểm một cái).
    diem: [[x, y], ...] pixel trang. lo_mo: các đa giác trừ (cho dien_tich, the_tich).
    tru: trừ theo kích thước [{"ten": "D1", "rong": 0.9, "cao": 2.2, "so_luong": 2}] (m).
    he_so: nhân thêm, ví dụ 2 cho trát hai mặt, số tầng giống nhau. Chiều cao, độ dày tính bằng mét.
    """
    pd = {"ban_ve": ban_ve, "trang": trang, "loai": loai, "diem": diem, "hang_muc": hang_muc, "ten": ten,
          "chieu_cao": chieu_cao, "day": day, "he_so": he_so, "lo_mo": lo_mo, "tru": tru, "ghi_chu": ghi_chu}
    try:
        kq = await _call(du_an.them_phep_do, thu_muc, pd)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    out = _gon_phep_do(kq)
    if kq["khoi_luong"] is None:
        out["goi_y"] = "Trang chưa hiệu chỉnh tỷ lệ: gọi hieu_chinh_ty_le rồi số sẽ tự tính."
    return out


@mcp.tool(annotations=MODIFIES_MODEL)
async def sua_phep_do(thu_muc: str, phep_do: str, ten: str | None = None, hang_muc: str | None = None,
                      diem: list[list[float]] | None = None, chieu_cao: float | None = None, day: float | None = None,
                      he_so: float | None = None, lo_mo: list[list[list[float]]] | None = None,
                      tru: list[dict[str, Any]] | None = None, ghi_chu: str | None = None,
                      bo_truong: list[str] | None = None) -> dict[str, Any]:
    """Sửa một phép đo (pdN). Chỉ truyền trường cần đổi; bo_truong=["chieu_cao", "lo_mo", ...] để xóa trường.

    Trả khối lượng mới và bản trước khi sửa (truoc_khi_sua) để đối chiếu.
    """
    thay: dict[str, Any] = {k: v for k, v in {"ten": ten, "hang_muc": hang_muc, "diem": diem, "chieu_cao": chieu_cao,
                                               "day": day, "he_so": he_so, "lo_mo": lo_mo, "tru": tru,
                                               "ghi_chu": ghi_chu}.items() if v is not None}
    for k in bo_truong or []:
        if k not in ("chieu_cao", "day", "lo_mo", "tru", "hang_muc"):
            return _error(ValueError("bo_truong chỉ nhận: chieu_cao, day, lo_mo, tru, hang_muc."))
        thay[k] = None
    if not thay:
        return _error(ValueError("Không có gì để sửa."))
    try:
        kq = await _call(du_an.sua_phep_do, thu_muc, phep_do, thay)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    cu = kq.pop("truoc_khi_sua")
    data = await _call(du_an.doc, thu_muc)
    return {**_gon_phep_do(kq), "truoc_khi_sua": _gon_phep_do(du_an.ket_qua_phep_do(data, cu))}


@mcp.tool(annotations=MODIFIES_MODEL)
async def xoa_phep_do(thu_muc: str, phep_do: str, xac_nhan: bool = False) -> dict[str, Any]:
    """Xóa một phép đo. Mặc định chỉ xem trước (xac_nhan=False) phép đo sẽ bị xóa.

    Chỉ dùng xac_nhan=True khi người dùng đã đồng ý rõ ràng. Bản đầy đủ vẫn giữ trong du-an.json (mục da_xoa).
    """
    try:
        if not xac_nhan:
            data = await _call(du_an.doc, thu_muc)
            p = du_an.tim(data["phep_do"], phep_do, "phép đo")
            return {"che_do": "xem_truoc", "se_xoa": _gon_phep_do(du_an.ket_qua_phep_do(data, p)),
                    "goi_y": "Hỏi người dùng. Đồng ý thì gọi lại với xac_nhan=true."}
        kq = await _call(du_an.xoa_phep_do, thu_muc, phep_do)
        data = await _call(du_an.doc, thu_muc)
        con = any(p["id"] == phep_do for p in data["phep_do"])
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"che_do": "da_xoa", "id": kq["id"], "kiem_lai": "đã xóa" if not con else "VẪN CÒN, kiểm tra lại",
            "khoi_phuc": "Bản đầy đủ nằm trong mục da_xoa của du-an.json và các bản trong _backup/."}


@mcp.tool(annotations=READ_ONLY)
async def liet_ke_phep_do(thu_muc: str, ban_ve: str | None = None, trang: int | None = None,
                          hang_muc: str | None = None, kem_toa_do: bool = False) -> dict[str, Any]:
    """Liệt kê phép đo kèm khối lượng do code tính; lọc theo bản vẽ, trang, hạng mục."""
    try:
        data = await _call(du_an.doc, thu_muc)
        bv_id = du_an.tim_ban_ve(data, ban_ve)["id"] if ban_ve else None
        hm_id = du_an.tim_hang_muc(data, hang_muc)["id"] if hang_muc else None
        ds = []
        for p in data["phep_do"]:
            if bv_id and p.get("ban_ve") != bv_id:
                continue
            if trang is not None and p.get("trang") != trang:
                continue
            if hm_id and p.get("hang_muc") != hm_id:
                continue
            g = _gon_phep_do(du_an.ket_qua_phep_do(data, p))
            if kem_toa_do:
                g["diem"] = p.get("diem")
                if p.get("lo_mo"):
                    g["lo_mo"] = p["lo_mo"]
            ds.append(g)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"so_phep_do": len(ds), "phep_do": ds}


@mcp.tool(annotations=READ_ONLY)
async def tong_hop_khoi_luong(thu_muc: str) -> dict[str, Any]:
    """Tổng hợp khối lượng theo hạng mục (đã quy đổi sang đơn vị hạng mục), kèm phép đo chưa gắn hạng mục.

    khoi_luong giữ đủ chữ số; hien_thi đã làm tròn 3 chữ số. Báo người dùng đúng các số này.
    """
    try:
        data = await _call(du_an.doc, thu_muc)
        kq = await _call(tong_hop.tinh, data)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {
        "du_an": data["ten"],
        "theo_hang_muc": [{k: g[k] for k in ("id", "ma_hieu", "ten", "don_vi", "nhom", "so_phep_do", "khoi_luong",
                                             "hien_thi", "phep_do_khong_cong_duoc")} for g in kq["theo_hang_muc"]],
        "phep_do_chua_gan_hang_muc": [_gon_phep_do(p) for p in kq["phep_do_chua_gan_hang_muc"]],
        "ghi_chu": "Mã hiệu trống = [Chờ bổ sung]. Đơn giá không thuộc công cụ này.",
    }


@mcp.tool(annotations=READ_ONLY)
async def kiem_tra_du_an(thu_muc: str) -> dict[str, Any]:
    """Soát dự án trước khi xuất: trang chưa hiệu chỉnh tỷ lệ, hạng mục trống, phép đo chưa gắn hạng mục,
    đơn vị không khớp, đa giác tự cắt, số bất thường, tệp nguồn DXF/IFC đã đổi."""
    try:
        path = du_an.kiem_thu_muc(thu_muc)
        data = await _call(du_an.doc, path)
        return await _call(tong_hop.kiem_tra, data, path)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


# ---------------------------------------------------------------- DXF, IFC

@mcp.tool(annotations=READ_ONLY)
async def boc_dxf(tep: str, layer: list[str] | None = None, don_vi: str | None = None) -> dict[str, Any]:
    """Đọc tệp DXF: tổng chiều dài, diện tích hình kín theo layer, số block theo tên; đổi sang m, m2.

    layer: lọc một số layer (bỏ trống = mọi layer). don_vi: "mm", "cm", "m" khi bản vẽ không ghi đơn vị
    (hỏi người dùng, không đoán). DWG cần lưu sang DXF trước (AutoCAD: Save As DXF).
    """
    from . import dxf

    try:
        path = du_an.kiem_tep(tep, (".dxf",))
        return await _call(dxf.boc, path, layer, don_vi)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@mcp.tool(annotations=READ_ONLY)
async def boc_ifc(tep: str, loai: list[str] | None = None, chi_tiet: bool = False) -> dict[str, Any]:
    """Đọc mô hình IFC: khối lượng theo loại cấu kiện, tầng, vật liệu từ Qto/BaseQuantities (m, m2, m3).

    loai: ví dụ ["IfcWall", "IfcSlab", "IfcColumn", "IfcBeam", "IfcFooting"]; bỏ trống = các loại thường gặp.
    Cấu kiện không có Qto được liệt kê riêng (không tự tính). Cần cài tùy chọn [ifc].
    """
    from . import ifc

    try:
        path = du_an.kiem_tep(tep, (".ifc",))
        return await _call(ifc.boc, path, loai, chi_tiet)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


def _so_tu_tep(path: Path, chi_so: str, layer: str | None, ten_block: str | None, don_vi: str | None,
               loai_ifc: str | None, tang: str | None, vat_lieu: str | None) -> tuple[float, str, str]:
    """(giá trị, kiểu đo, mô tả nguồn) do code tính lại từ tệp."""
    if path.suffix.lower() == ".dxf":
        from . import dxf

        kq = dxf.boc(path, [layer] if layer else None, don_vi)
        if kq["m_moi_don_vi"] is None:
            raise ValueError(kq["canh_bao"])
        if chi_so == "so_block":
            if not ten_block:
                raise ValueError("chi_so=so_block cần ten_block.")
            so = sum(b["so_luong"] for b in kq["block"] if b["ten_block"] == ten_block)
            if not so:
                raise ValueError(f"Không có block '{ten_block}'" + (f" trên layer {layer}." if layer else "."))
            return float(so), "dem", f"block {ten_block}" + (f", layer {layer}" if layer else "")
        if not layer:
            raise ValueError("Lấy chiều dài, diện tích từ DXF cần chỉ rõ layer.")
        g = next((x for x in kq["theo_layer"] if x["layer"].lower() == layer.lower()), None)
        if g is None:
            raise ValueError(f"Layer '{layer}' không có đối tượng đo được.")
        if chi_so == "dai":
            return g["dai_m"], "dai", f"tổng chiều dài layer {layer} ({g['so_doi_tuong']} đối tượng)"
        if chi_so == "dien_tich":
            if not g["so_hinh_kin"]:
                raise ValueError(f"Layer '{layer}' không có hình kín.")
            return g["dien_tich_hinh_kin_m2"], "dien_tich", f"diện tích hình kín layer {layer} ({g['so_hinh_kin']} hình)"
        raise ValueError("Với DXF, chi_so là dai, dien_tich hoặc so_block.")
    from . import ifc

    if not loai_ifc:
        raise ValueError("Lấy số từ IFC cần loai_ifc, ví dụ IfcSlab.")
    kq = ifc.boc(path, [loai_ifc])
    nhom = [g for g in kq["theo_loai_tang_vat_lieu"]
            if (tang is None or g["tang"] == tang) and (vat_lieu is None or g["vat_lieu"] == vat_lieu)]
    if not nhom:
        raise ValueError("Không có cấu kiện khớp loai_ifc, tang, vat_lieu đã chọn.")
    truong = {"the_tich": ("the_tich_m3", "thieu_the_tich"), "dien_tich": ("dien_tich_m2", "thieu_dien_tich"),
              "dai": ("dai_m", "thieu_dai")}
    if chi_so == "so_luong":
        return float(sum(g["so_luong"] for g in nhom)), "dem", f"số cấu kiện {loai_ifc}"
    if chi_so not in truong:
        raise ValueError("Với IFC, chi_so là the_tich, dien_tich, dai hoặc so_luong.")
    f, thieu = truong[chi_so]
    so_thieu = sum(g[thieu] for g in nhom)
    if so_thieu:
        raise ValueError(f"{so_thieu} cấu kiện {loai_ifc} không có số {chi_so} trong Qto. Xuất lại IFC kèm base quantities.")
    gia_tri = sum(g[f] for g in nhom)
    mo_ta = f"{loai_ifc} {chi_so}" + (f", tầng {tang}" if tang else "") + (f", vật liệu {vat_lieu}" if vat_lieu else "")
    return gia_tri, chi_so, mo_ta


@mcp.tool(annotations=WRITES_FILE)
async def gan_khoi_luong_tu_tep(thu_muc: str, tep: str, chi_so: str, hang_muc: str, layer: str | None = None,
                                ten_block: str | None = None, don_vi: str | None = None, loai_ifc: str | None = None,
                                tang: str | None = None, vat_lieu: str | None = None, he_so: float = 1.0,
                                ten: str = "", ghi_chu: str = "") -> dict[str, Any]:
    """Ghi một khối lượng lấy từ tệp DXF hoặc IFC vào hạng mục của dự án (code tính lại từ tệp, AI không nhập số).

    DXF: chi_so "dai" hoặc "dien_tich" (cần layer), "so_block" (cần ten_block); don_vi khi bản vẽ không ghi đơn vị.
    IFC: chi_so "the_tich", "dien_tich", "dai", "so_luong" (cần loai_ifc; lọc thêm tang, vat_lieu).
    Tệp được ghi bản băm; tệp đổi sau đó thì kiem_tra_du_an báo lỗi để lấy lại số.
    """
    try:
        path = du_an.kiem_tep(tep, (".dxf", ".ifc"))
        gia_tri, kieu, mo_ta = await _call(_so_tu_tep, path, chi_so, layer, ten_block, don_vi, loai_ifc, tang, vat_lieu)
        kq = await _call(du_an.them_phep_do_tep, thu_muc, path, mo_ta, kieu, gia_tri, hang_muc, ten, he_so, ghi_chu)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return _gon_phep_do(kq)


# ---------------------------------------------------------------- bóc tự động (đọc nét vẽ PDF, ra đề xuất chờ duyệt)

async def _tu_dong(ten: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    from . import tu_dong

    try:
        return await _call(getattr(tu_dong, ten), *args, **kwargs)
    except NotImplementedError as exc:
        return {"loi": "chua_ho_tro", "thong_bao": str(exc)}
    except Exception as exc:  # noqa: BLE001
        return _error(exc)


@mcp.tool(annotations=READ_ONLY)
async def muc_luc_ban_ve(thu_muc: str) -> dict[str, Any]:
    """Danh mục bản vẽ của dự án đọc từ khung tên từng trang: ký hiệu (KT-01...), tên bản vẽ, tỷ lệ ghi,
    trang nào là bản scan. Gọi sau khi thêm bản vẽ để biết trang nào là mặt bằng nào."""
    return await _tu_dong("muc_luc", thu_muc)


@mcp.tool(annotations=WRITES_FILE)
async def tu_doc_ty_le(thu_muc: str, ban_ve: str, trang: int, ap_dung: bool = False) -> dict[str, Any]:
    """Tự đọc tỷ lệ trang: chữ ghi tỷ lệ trên bản vẽ, kiểm bằng các kích thước ghi đo trên nét vẽ.

    Trả quyet_dinh "ap_dung" (rõ ràng) hoặc "hoi" (nhiều tỷ lệ, lệch, không ghi) kèm các lựa chọn.
    Mặc định chỉ đọc. ap_dung=True: ghi tỷ lệ vào trang khi kết luận rõ ràng (trang đã hiệu chỉnh tay thì giữ).
    Khi "hoi": hỏi người dùng, không tự chọn.
    """
    return await _tu_dong("tu_doc_ty_le", thu_muc, ban_ve, trang, ap_dung)


@mcp.tool(annotations=WRITES_FILE)
async def dem_ky_hieu(thu_muc: str, ban_ve: str, trang: int, ten_chu_thich: list[str] | None = None,
                      hang_muc: str | None = None) -> dict[str, Any]:
    """Đếm ký hiệu theo bảng chú thích của trang (đèn, ổ cắm, công tắc, thiết bị vệ sinh...).

    Mỗi dòng chú thích là một mẫu; công cụ tìm mọi chỗ giống mẫu trên nét vẽ (kể cả xoay, lật).
    Kết quả là ĐỀ XUẤT chờ duyệt (không vào bảng khối lượng) kèm điểm nghi ngờ không đếm.
    ten_chu_thich: chỉ đếm một số dòng. Báo người dùng số đếm và điểm nghi ngờ, nhờ xem trên giao diện rồi duyệt.
    """
    return await _tu_dong("dem_ky_hieu", thu_muc, ban_ve, trang, ten_chu_thich, hang_muc)


@mcp.tool(annotations=WRITES_FILE)
async def dem_giong_mau(thu_muc: str, ban_ve: str, trang: int, khung_mau: list[float], ten: str = "",
                        hang_muc: str | None = None) -> dict[str, Any]:
    """Đếm mọi ký hiệu giống ký hiệu nằm trong khung_mau [x0, y0, x1, y1] (pixel trang), khi bản vẽ không có
    chú thích. Lấy khung bằng xem_trang (vùng phóng to) hoặc nhờ người dùng kéo khung trên giao diện.
    Kết quả là đề xuất chờ duyệt."""
    return await _tu_dong("dem_giong_mau", thu_muc, ban_ve, trang, khung_mau, ten, hang_muc)


@mcp.tool(annotations=WRITES_FILE)
async def tim_phong(thu_muc: str, ban_ve: str, trang: int, diem: list[float] | None = None, tat_ca: bool = False,
                    hang_muc: str | None = None) -> dict[str, Any]:
    """Diện tích phòng theo nét tường: diem=[x, y] là một điểm bên trong phòng; hoặc tat_ca=True để tìm mọi phòng
    có ghi tên (so luôn với diện tích ghi trên bản vẽ nếu có). Khe cửa được đóng theo cung cửa.
    Phòng hở (tô loang tràn ra ngoài) thì báo, không trả số. Kết quả là đề xuất chờ duyệt. Cần tỷ lệ trang."""
    return await _tu_dong("tim_phong", thu_muc, ban_ve, trang, diem, tat_ca, hang_muc)


@mcp.tool(annotations=WRITES_FILE)
async def dem_cua(thu_muc: str, ban_ve: str, trang: int, hang_muc: str | None = None) -> dict[str, Any]:
    """Đếm cửa đi theo cung mở cửa và lá cửa trên nét vẽ, gom cửa đôi, nhóm theo bề rộng (cần tỷ lệ trang để ra mét).
    Kết quả là đề xuất chờ duyệt. Đối chiếu với bảng thống kê cửa (doc_bang) nếu bản vẽ có."""
    return await _tu_dong("dem_cua", thu_muc, ban_ve, trang, hang_muc)


@mcp.tool(annotations=WRITES_FILE)
async def vat_lieu_san(thu_muc: str, ban_ve: str, trang: int) -> dict[str, Any]:
    """Diện tích sàn theo mã vật liệu: tìm phòng, so mẫu gạch chéo trong phòng với chú thích vật liệu sàn.
    Phòng không khớp mẫu nào thì để trống, không đoán. Kết quả là đề xuất chờ duyệt. Cần tỷ lệ trang."""
    return await _tu_dong("vat_lieu_san", thu_muc, ban_ve, trang)


@mcp.tool(annotations=READ_ONLY)
async def doc_bang(thu_muc: str, ban_ve: str, trang: int, tu_khoa: str | None = None) -> dict[str, Any]:
    """Đọc các bảng kẻ ô trên trang (bảng thống kê cửa, thép, vật tư...) thành hàng, ô. tu_khoa: lọc theo tiêu đề
    bảng, ví dụ "thống kê cửa". Chỉ đọc. Số trong bảng là số của bản vẽ: ghi rõ nguồn (tờ, bảng) khi dùng."""
    return await _tu_dong("doc_bang", thu_muc, ban_ve, trang, tu_khoa)


@mcp.tool(annotations=READ_ONLY)
async def xem_de_xuat(thu_muc: str, lan: str | None = None, ban_ve: str | None = None) -> dict[str, Any]:
    """Liệt kê đề xuất chờ duyệt (từ các công cụ tự động), nhóm theo lượt, kèm khối lượng tính thử, độ tin cậy,
    lý do, số điểm nghi ngờ. Đề xuất chưa tính vào bảng khối lượng."""
    try:
        data = await _call(du_an.doc, thu_muc)
        bv_id = du_an.tim_ban_ve(data, ban_ve)["id"] if ban_ve else None
        nhom: dict[str, dict[str, Any]] = {}
        for dx in data["de_xuat"]:
            if (lan and dx.get("lan") != lan) or (bv_id and dx.get("ban_ve") != bv_id):
                continue
            g = nhom.setdefault(dx.get("lan", "?"), {"lan": dx.get("lan"), "cong_cu": dx.get("cong_cu"),
                                                     "mo_ta": dx.get("mo_ta_lan"), "de_xuat": []})
            kq = du_an.ket_qua_de_xuat(data, dx)
            g["de_xuat"].append({**_gon_phep_do(kq), "do_tin_cay": dx.get("do_tin_cay"), "ly_do": dx.get("ly_do"),
                                 "so_diem_nghi_ngo": len(dx.get("diem_nghi_ngo") or [])})
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"so_de_xuat": sum(len(g["de_xuat"]) for g in nhom.values()), "theo_lan": list(nhom.values()),
            "goi_y": "Nhờ người dùng xem trên giao diện (mo_giao_dien_do) hoặc xem_trang, rồi duyệt hoặc bỏ."}


@mcp.tool(annotations=MODIFIES_MODEL)
async def duyet_de_xuat(thu_muc: str, ma: list[str] | None = None, lan: str | None = None,
                        hang_muc: str | None = None, xac_nhan: bool = False) -> dict[str, Any]:
    """Duyệt đề xuất thành phép đo thật (tính vào bảng khối lượng). ma: ["dx1", ...] hoặc lan: "lan1" (cả lượt).
    hang_muc: gán cho các phép đo mới. Mặc định chỉ xem trước; xac_nhan=True khi người dùng đã đồng ý rõ ràng."""
    try:
        if not xac_nhan:
            data = await _call(du_an.doc, thu_muc)
            chon = du_an._chon_de_xuat(data, ma, lan)
            return {"che_do": "xem_truoc", "se_duyet": [_gon_phep_do(du_an.ket_qua_de_xuat(data, d)) for d in chon],
                    "goi_y": "Hỏi người dùng. Đồng ý thì gọi lại với xac_nhan=true."}
        kq = await _call(du_an.duyet_de_xuat, thu_muc, ma, lan, hang_muc)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"che_do": "da_duyet", "so_da_duyet": kq["so_da_duyet"], "phep_do": [_gon_phep_do(p) for p in kq["phep_do"]]}


@mcp.tool(annotations=MODIFIES_MODEL)
async def bo_de_xuat(thu_muc: str, ma: list[str] | None = None, lan: str | None = None,
                     xac_nhan: bool = False) -> dict[str, Any]:
    """Bỏ đề xuất (không tính). Mặc định chỉ xem trước; xac_nhan=True khi người dùng đồng ý. Bản đầy đủ vẫn lưu
    trong du-an.json (de_xuat_da_xu_ly)."""
    try:
        if not xac_nhan:
            data = await _call(du_an.doc, thu_muc)
            chon = du_an._chon_de_xuat(data, ma, lan)
            return {"che_do": "xem_truoc", "se_bo": [d["id"] for d in chon],
                    "goi_y": "Hỏi người dùng. Đồng ý thì gọi lại với xac_nhan=true."}
        kq = await _call(du_an.bo_de_xuat, thu_muc, ma, lan)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    return {"che_do": "da_bo", **kq}


# ---------------------------------------------------------------- xuất, giao diện

@mcp.tool(annotations=WRITES_FILE)
async def xuat_excel(thu_muc: str, thu_muc_xuat: str | None = None, bang_don_gia: str | None = None,
                     sheet_don_gia: str | None = None) -> dict[str, Any]:
    """Xuất bảng khối lượng Excel (BangKhoiLuong, TongHop, Nguon), Times New Roman, công thức SUM sống.

    thu_muc_xuat: thư mục tuyệt đối; bỏ trống thì lưu vào <dự án>/xuat-excel. Tệp đánh số NN_, không ghi đè.
    bang_don_gia: tệp .xlsx/.csv đơn giá DO NGƯỜI DÙNG CUNG CẤP (mã hiệu, tên, đơn vị, VL, NC, M): thêm sheet
    "Dự toán" có công thức thành tiền. Hạng mục không có giá ghi [Chờ bổ sung]; không tự thêm thuế, chi phí chung.
    Đề xuất chưa duyệt không vào Excel (có cảnh báo). Đọc lại tệp sau khi ghi để kiểm.
    """
    from openpyxl import load_workbook

    from . import excel

    try:
        kq = await _call(excel.xuat, thu_muc, thu_muc_xuat, bang_don_gia, sheet_don_gia)
        wb = await _call(load_workbook, kq["tep"])
        kq["kiem_lai_tep"] = {"sheet": wb.sheetnames, "so_dong_bang": wb["BangKhoiLuong"].max_row}
        wb.close()
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    kq["ghi_chu"] = "Mở bằng Excel để công thức tự tính. Kỹ sư điền mã hiệu, đơn giá và duyệt trước khi dùng."
    return kq


@mcp.tool(annotations=WRITES_FILE)
async def mo_giao_dien_do(thu_muc: str, mo_trinh_duyet: bool = False) -> dict[str, Any]:
    """Khởi chạy giao diện đo trên máy (chỉ 127.0.0.1) cho dự án và trả đường dẫn để người dùng mở.

    Người dùng đo bằng chuột: hiệu chỉnh tỷ lệ, vẽ đường, đa giác, điểm đếm, gán hạng mục. Kết quả lưu vào
    du-an.json; Claude đọc lại bằng liet_ke_phep_do, tong_hop_khoi_luong. Máy chủ dừng khi tắt Claude.
    mo_trinh_duyet=True: mở trình duyệt mặc định của máy.
    """
    from . import giao_dien

    try:
        may = await _call(giao_dien.chay_nen, thu_muc)
    except Exception as exc:  # noqa: BLE001
        return _error(exc)
    if mo_trinh_duyet:
        import webbrowser

        await _call(webbrowser.open, may.url)
    return {"url": may.url, "cong": may.cong, "chi_may_nay": True,
            "ghi_chu": "Đường dẫn chứa khóa phiên (#k=...): mở nguyên đường dẫn. Tắt Claude thì giao diện dừng; "
                       "muốn chạy riêng: boc-khoi-luong giao-dien <thu-muc>."}


# ---------------------------------------------------------------- dòng lệnh

TRO_GIUP = """\
boc-khoi-luong {v}

  boc-khoi-luong                         chạy MCP server (stdio) cho Claude
  boc-khoi-luong giao-dien <thu-muc>     mở giao diện đo cho một dự án (127.0.0.1)
  boc-khoi-luong cai-skill               cài các skill bóc khối lượng cho Claude Code
  boc-khoi-luong vi-du <thu-muc-moi>     tạo dự án mẫu (bản vẽ mẫu tự tạo) để tập
  boc-khoi-luong --version
"""


def main() -> None:
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help", "tro-giup"):
        print(TRO_GIUP.format(v=__version__))
        return
    if args and args[0] == "--version":
        print(__version__)
        return
    if args and args[0] == "cai-skill":
        from . import cai_skill

        sys.exit(cai_skill.main(args[1:]))
    if args and args[0] == "giao-dien":
        from . import giao_dien

        sys.exit(giao_dien.main(args[1:]))
    if args and args[0] == "vi-du":
        from . import vi_du

        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        if len(args) < 2:
            print("Cần thư mục mới, ví dụ: boc-khoi-luong vi-du D:\\BocKhoiLuong\\nha-mau", file=sys.stderr)
            sys.exit(2)
        try:
            kq = vi_du.tao_du_an_mau(args[1])
        except (du_an.LoiDuAn, OSError, ValueError) as exc:
            print(f"Lỗi: {exc}", file=sys.stderr)
            sys.exit(1)
        print(f"Đã tạo dự án mẫu: {kq['thu_muc']}")
        print(f"Mở giao diện đo: boc-khoi-luong giao-dien \"{kq['thu_muc']}\"")
        return
    if args:
        print(TRO_GIUP.format(v=__version__), file=sys.stderr)
        sys.exit(2)
    mcp.run("stdio")


if __name__ == "__main__":
    main()
