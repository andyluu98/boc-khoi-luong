"""Dự án mẫu để học viên thử: một mặt bằng nhà đơn giản tự vẽ bằng code (không phải công trình thật).

- `tao_pdf_mat_bang(dest)`: ghi PDF vector khổ A3 ngang, tỷ lệ 1:50, chữ không dấu.
- `tao_du_an_mau(thu_muc)`: tạo dự án, thêm bản vẽ, hiệu chỉnh tỷ lệ bằng đường kích thước 10000,
  thêm hạng mục mẫu (mã hiệu để trống) và vài phép đo.

Lệnh: `boc-khoi-luong vi-du <thu-muc-moi>`.
"""

from __future__ import annotations

import zlib
from pathlib import Path
from typing import Any

from . import du_an

A3_NGANG = (1190.551, 841.890)
TY_LE = 50
PT_MOI_M = 1000 / TY_LE / 25.4 * 72  # 1 m thật = 20 mm giấy = 56,69 pt
GOC = (170.0, 230.0)  # vị trí giao trục A-1 trên trang (pt, gốc dưới trái)
DAI, RONG, DAY = 10.0, 6.0, 0.22
DPI = 150

# Hình học mặt bằng theo trục (m), x dọc nhà, y ngang nhà
TUONG_TRUC = [((0, 0), (DAI, 0)), ((DAI, 0), (DAI, RONG)), ((DAI, RONG), (0, RONG)), ((0, RONG), (0, 0)),
              ((4.5, 0), (4.5, RONG)), ((4.5, 3.0), (DAI, 3.0))]
COT = [(0, 0), (4.5, 0), (DAI, 0), (0, RONG), (4.5, RONG), (DAI, RONG), (4.5, 3.0), (DAI, 3.0)]
# Lỗ mở: (tên, tâm x, tâm y, rộng, hướng tường 'x' hoặc 'y')
LO_MO = [("D1 1400x2400", 0.0, 3.0, 1.4, "y"), ("S1 1200x1500", 2.25, 0.0, 1.2, "x"),
         ("S1 1200x1500", 2.25, RONG, 1.2, "x"), ("D2 900x2200", 4.5, 1.5, 0.9, "y"),
         ("D2 900x2200", 4.5, 4.5, 0.9, "y")]


def _pt(x_m: float, y_m: float) -> tuple[float, float]:
    return GOC[0] + x_m * PT_MOI_M, GOC[1] + y_m * PT_MOI_M


def px(x_m: float, y_m: float, dpi: int = DPI) -> list[float]:
    """Tọa độ trục (m) -> pixel ảnh trang ở `dpi` (gốc trên trái, y xuống)."""
    x, y = _pt(x_m, y_m)
    k = dpi / 72
    return [x * k, (A3_NGANG[1] - y) * k]


def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


class _Ve:
    def __init__(self) -> None:
        self.ops: list[str] = []

    def chu(self, x: float, y: float, text: str, co: float = 10) -> None:
        self.ops.append(f"BT /F1 {co:g} Tf {x:.2f} {y:.2f} Td ({_esc(text)}) Tj ET")

    def duong(self, a: tuple[float, float], b: tuple[float, float], day: float = 0.5) -> None:
        self.ops.append(f"{day:g} w {a[0]:.2f} {a[1]:.2f} m {b[0]:.2f} {b[1]:.2f} l S")

    def chu_nhat(self, x: float, y: float, w: float, h: float, xam: float | None = None, day: float = 0.5) -> None:
        if xam is None:
            self.ops.append(f"{day:g} w {x:.2f} {y:.2f} {w:.2f} {h:.2f} re S")
        else:
            self.ops.append(f"{xam:g} g {x:.2f} {y:.2f} {w:.2f} {h:.2f} re f 0 g")


def _noi_dung() -> bytes:
    v = _Ve()
    W, H = A3_NGANG
    v.chu_nhat(20, 20, W - 40, H - 40, day=1.2)
    v.chu(40, H - 60, "MAT BANG TANG 1 - TY LE 1:50", 18)
    v.chu(40, H - 82, "BAN VE MAU TU TAO DE HOC BOC KHOI LUONG. KHONG PHAI CONG TRINH THAT.", 10)
    v.chu(40, H - 98, "Don vi kich thuoc: mm. Tuong gach 220. Cot BTCT 220x220. Cao tang 3300.", 10)
    # tường (đặc, xám đậm)
    for (x1, y1), (x2, y2) in TUONG_TRUC:
        a, b = _pt(min(x1, x2) - DAY / 2, min(y1, y2) - DAY / 2), _pt(max(x1, x2) + DAY / 2, max(y1, y2) + DAY / 2)
        v.chu_nhat(a[0], a[1], b[0] - a[0], b[1] - a[1], xam=0.55)
    # lỗ mở (khoét trắng) và ký hiệu
    for ten, cx, cy, rong, huong in LO_MO:
        if huong == "x":
            a, b = _pt(cx - rong / 2, cy - DAY / 2 - 0.01), _pt(cx + rong / 2, cy + DAY / 2 + 0.01)
        else:
            a, b = _pt(cx - DAY / 2 - 0.01, cy - rong / 2), _pt(cx + DAY / 2 + 0.01, cy + rong / 2)
        v.chu_nhat(a[0], a[1], b[0] - a[0], b[1] - a[1], xam=1)
        v.chu_nhat(a[0], a[1], b[0] - a[0], b[1] - a[1], day=0.3)
        t = _pt(cx + 0.15, cy + 0.25)
        v.chu(t[0], t[1], ten, 7)
    # cột (đen)
    for cx, cy in COT:
        a = _pt(cx - 0.11, cy - 0.11)
        v.chu_nhat(a[0], a[1], 0.22 * PT_MOI_M, 0.22 * PT_MOI_M, xam=0)
    # tên phòng
    for ten, (x, y) in [("PHONG KHACH", (1.4, 3.3)), ("PHONG NGU", (6.4, 1.4)), ("BEP + AN", (6.6, 4.4))]:
        p = _pt(x, y)
        v.chu(p[0], p[1], ten, 11)
    # trục và đường kích thước dưới (10000) và trái (6000)
    y_kt = -1.2
    for x in (0, 4.5, DAI):
        v.duong(_pt(x, -0.3), _pt(x, y_kt - 0.2), 0.3)
    v.duong(_pt(0, y_kt), _pt(DAI, y_kt), 0.4)
    for x in (0, 4.5, DAI):
        v.duong(_pt(x - 0.08, y_kt - 0.08), _pt(x + 0.08, y_kt + 0.08), 0.8)
    for text, x in (("4500", 2.0), ("5500", 7.0)):
        p = _pt(x, y_kt + 0.1)
        v.chu(p[0], p[1], text, 9)
    y_kt2 = -2.0
    v.duong(_pt(0, y_kt2), _pt(DAI, y_kt2), 0.4)
    for x in (0, DAI):
        v.duong(_pt(x, y_kt - 0.2), _pt(x, y_kt2 - 0.2), 0.3)
        v.duong(_pt(x - 0.08, y_kt2 - 0.08), _pt(x + 0.08, y_kt2 + 0.08), 0.8)
    p = _pt(4.6, y_kt2 + 0.1)
    v.chu(p[0], p[1], "10000", 9)
    x_kt = -1.2
    v.duong(_pt(x_kt, 0), _pt(x_kt, RONG), 0.4)
    for y in (0, 3.0, RONG):
        v.duong(_pt(-0.3, y), _pt(x_kt - 0.2, y), 0.3)
        v.duong(_pt(x_kt - 0.08, y - 0.08), _pt(x_kt + 0.08, y + 0.08), 0.8)
    p = _pt(x_kt - 0.6, 2.9)
    v.chu(p[0], p[1], "6000", 9)
    for ten, x in (("1", 0), ("2", 4.5), ("3", DAI)):
        p = _pt(x - 0.08, -2.8)
        v.chu(p[0], p[1], ten, 12)
    for ten, y in (("A", 0), ("B", 3.0), ("C", RONG)):
        p = _pt(-2.0, y - 0.08)
        v.chu(p[0], p[1], ten, 12)
    v.chu(W - 260, 40, "Ty le 1:50 - Kho A3 ngang", 10)
    return "\n".join(v.ops).encode("latin-1")


def tao_pdf_mat_bang(dest: str | Path) -> Path:
    """Ghi PDF mặt bằng mẫu (PDF 1.4 tối giản, nội dung nén Flate)."""
    dest = Path(dest)
    noi_dung = zlib.compress(_noi_dung())
    W, H = A3_NGANG
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W:.3f} {H:.3f}] "
        f"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>".encode(),
        f"<< /Length {len(noi_dung)} /Filter /FlateDecode >>\nstream\n".encode() + noi_dung + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Title (Mat bang mau tu tao) /Producer (boc-khoi-luong) >>",
    ]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, obj in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R /Info 6 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(bytes(out))
    return dest


def tao_du_an_mau(thu_muc: str | Path) -> dict[str, Any]:
    """Tạo dự án mẫu đầy đủ trong thư mục mới (thư mục cha phải có sẵn)."""
    thu_muc = Path(thu_muc).expanduser().resolve()
    du_an.tao(thu_muc, "Nhà mẫu 1 tầng (bản vẽ mẫu tự tạo)")
    pdf = tao_pdf_mat_bang(thu_muc / "ban-ve" / "01_mat-bang-mau-tu-tao.pdf")
    bv = du_an.them_ban_ve(thu_muc, str(pdf), "MB-01 Mặt bằng tầng 1 (mẫu)", DPI)
    y_kt2 = -2.0
    du_an.hieu_chinh_ty_le(thu_muc, bv["id"], 1, "hai_diem", px(0, y_kt2), px(DAI, y_kt2), 10.0)
    hm = {}
    for key, ten, dv in [
        ("san", "Bê tông sàn tầng 2, dày 120, đá 1x2, mác 250 (mẫu)", "m3"),
        ("tuong", "Xây tường gạch đặc dày 220, vữa mác 75 (mẫu)", "m3"),
        ("lat", "Lát nền phòng khách gạch 600x600 (mẫu)", "m2"),
        ("cot", "Cột BTCT 220x220, đếm để đối chiếu (mẫu)", "cái"),
    ]:
        hm[key] = du_an.them_hang_muc(thu_muc, ten, dv, "", "Mã hiệu để trống: kỹ sư tự điền theo định mức đơn vị dùng")["id"]
    vien_truc = [px(0, 0), px(DAI, 0), px(DAI, RONG), px(0, RONG)]
    du_an.them_phep_do(thu_muc, {"ban_ve": bv["id"], "trang": 1, "loai": "the_tich", "ten": "Sàn trục 1-3, A-C",
                                 "diem": vien_truc, "chieu_cao": 0.12, "hang_muc": hm["san"],
                                 "ghi_chu": "Tính theo trục, chưa trừ phần cột"})
    du_an.them_phep_do(thu_muc, {"ban_ve": bv["id"], "trang": 1, "loai": "dai", "ten": "Tường bao theo trục",
                                 "diem": vien_truc + [px(0, 0)], "chieu_cao": 3.3, "day": DAY,
                                 "tru": [{"ten": "D1", "rong": 1.4, "cao": 2.4, "so_luong": 1},
                                         {"ten": "S1", "rong": 1.2, "cao": 1.5, "so_luong": 2}],
                                 "hang_muc": hm["tuong"], "ghi_chu": "Chưa trừ cột"})
    a = DAY / 2
    du_an.them_phep_do(thu_muc, {"ban_ve": bv["id"], "trang": 1, "loai": "dien_tich", "ten": "Phòng khách (mép trong)",
                                 "diem": [px(a, a), px(4.5 - a, a), px(4.5 - a, RONG - a), px(a, RONG - a)],
                                 "hang_muc": hm["lat"]})
    du_an.them_phep_do(thu_muc, {"ban_ve": bv["id"], "trang": 1, "loai": "dem", "ten": "Cột",
                                 "diem": [px(x, y) for x, y in COT], "hang_muc": hm["cot"]})
    return {"thu_muc": str(thu_muc), "ban_ve": bv["id"], "tep_pdf": str(pdf), "hang_muc": hm}
