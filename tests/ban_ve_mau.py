"""Bộ bản vẽ PDF mẫu có đáp án, dùng để kiểm các công cụ bóc tự động.

Vẽ bằng matplotlib (chỉ cần khi chạy test) thành PDF vector giống PDF xuất từ CAD: mỗi nét là một
đường, chữ là chữ thật (phông TrueType, đọc được). Mọi kích thước tính từ mét thật nên đáp án chính xác.

Trang 1 (KT-01, 1:100): mặt bằng 12 x 9 m, 3 phòng, 3 cửa (một cửa đôi), ký hiệu điện kèm bảng chú thích,
    gạch chéo vật liệu sàn kèm chú thích vật liệu, bảng thống kê cửa, đường kích thước, khung tên.
Trang 2 (KT-02, "NHƯ HÌNH"): hai hình chi tiết khác tỷ lệ (1:20 và 1:50) -> tỷ lệ không rõ, phải hỏi.
Trang 3: bản scan (chỉ có ảnh).
Trang 4 (KT-03): khung tên ghi 1:50 nhưng kích thước đo ra 1:100 (bản in thu nhỏ) -> phải hỏi.

Hệ tọa độ: mét thật (x sang phải, y xuống dưới) quy ra điểm PDF (pt) bằng p_pt(); ra pixel bằng px().
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

MM_PT = 72 / 25.4
A3 = (420 * MM_PT, 297 * MM_PT)
GOC = (60.0, 60.0)          # gốc mặt bằng trên trang 1 (pt)
TY_LE = 100                 # trang 1


def s_pt(ty_le: int = TY_LE) -> float:
    """Số pt trên giấy ứng với 1 m thật."""
    return 1000 / ty_le * MM_PT


def p_pt(x: float, y: float, goc=GOC, ty_le: int = TY_LE) -> tuple[float, float]:
    s = s_pt(ty_le)
    return goc[0] + x * s, goc[1] + y * s


def px(x: float, y: float, dpi: int = 150, goc=GOC, ty_le: int = TY_LE) -> tuple[float, float]:
    """Mét thật trên mặt bằng trang 1 -> pixel ảnh trang ở dpi."""
    a, b = p_pt(x, y, goc, ty_le)
    return a * dpi / 72, b * dpi / 72


def m_moi_px(dpi: int = 150, ty_le: int = TY_LE) -> float:
    return 0.0254 / dpi * ty_le


# ---------------------------------------------------------------- đáp án trang 1

TUONG_NGOAI = 0.22
TUONG_TRONG = 0.11

PHONG = {
    "P. KHÁCH": {"khung_m": (0.11, 0.11, 6.945, 8.89), "vat_lieu": "VL1"},
    "P. NGỦ": {"khung_m": (7.055, 0.11, 11.89, 4.945), "vat_lieu": "VL2"},
    "BẾP": {"khung_m": (7.055, 5.055, 11.89, 8.89), "vat_lieu": "VL3"},
}
for _ten, _p in PHONG.items():
    x0, y0, x1, y1 = _p["khung_m"]
    _p["dien_tich_m2"] = (x1 - x0) * (y1 - y0)
    _p["tam_m"] = ((x0 + x1) / 2, (y0 + y1) / 2)

# cửa: bản lề, điểm lá cửa khi mở (vuông góc tường), điểm khi đóng (mép đối diện)
CUA = [
    {"ma": "D1", "rong_m": 0.9, "ban_le": (6.945, 1.0), "dau_mo": (6.045, 1.0), "dau_dong": (6.945, 1.9)},
    {"ma": "D2", "rong_m": 0.8, "ban_le": (8.0, 5.055), "dau_mo": (8.0, 5.855), "dau_dong": (8.8, 5.055)},
    # cửa đôi 1,4 m = hai cánh 0,7 m
    {"ma": "D3a", "rong_m": 0.7, "ban_le": (2.0, 8.89), "dau_mo": (2.0, 8.19), "dau_dong": (2.7, 8.89), "doi": "D3"},
    {"ma": "D3b", "rong_m": 0.7, "ban_le": (3.4, 8.89), "dau_mo": (3.4, 8.19), "dau_dong": (2.7, 8.89), "doi": "D3"},
]

# ký hiệu điện: (x, y, góc xoay độ)
DEN = [(2, 2, 0), (5, 2, 0), (2, 6, 0), (5, 6, 0), (9.5, 1.5, 0), (9.5, 6.0, 0)]
O_CAM = [(0.4, 3, 90), (3, 8.6, 0), (6.6, 4, 90), (11.6, 2, 90), (9, 0.4, 0), (11.6, 7, 90)]
CONG_TAC = [(6.6, 6, 0), (7.4, 4.5, 180), (7.4, 6.2, 0)]
MOI_NHU = [(4.5, 3.4)]        # vòng tròn trơn giống đèn nhưng thiếu dấu X: KHÔNG được đếm là đèn

CHU_THICH = {               # dòng chú thích ký hiệu: vị trí ký hiệu mẫu (m)
    "ĐÈN ỐP TRẦN": (14.5, 1.2),
    "Ổ CẮM ĐÔI": (14.5, 2.0),
    "CÔNG TẮC ĐƠN": (14.5, 2.8),
}

VAT_LIEU = {                # mã: (mô tả, kiểu gạch chéo, góc trên trái ô mẫu 1,8 x 1,2 m ở chú thích)
    "VL1": ("GẠCH CERAMIC 300x300", "cheo", (14.2, 4.4)),
    "VL2": ("GẠCH GRANITE 600x600", "luoi", (14.2, 5.9)),
    "VL3": ("SÀN GỖ CÔNG NGHIỆP", "ngang", (14.2, 7.4)),
}

BANG_CUA = [["KÝ HIỆU", "KÍCH THƯỚC (mm)", "SỐ LƯỢNG"],
            ["D1", "900x2200", "1"], ["D2", "800x2200", "1"], ["D3", "1400x2400", "1"]]
BANG_CUA_GOC = (14.0, 9.6)
BANG_CUA_COT = (1.2, 2.2, 1.2)
BANG_CUA_HANG = 0.5

KICH_THUOC = [  # (x0, x1, y_đường, chữ) đường kích thước ngang trên mặt bằng
    (0.0, 7.0, -0.9, "7000"), (7.0, 12.0, -0.9, "5000"), (0.0, 12.0, -1.6, "12000")]


def dap_an(dpi: int = 150) -> dict[str, Any]:
    """Đáp án quy ra pixel ở dpi (để so với kết quả công cụ)."""
    return {
        "dpi": dpi,
        "m_moi_px_trang_1": m_moi_px(dpi),
        "ty_le": {1: "1:100", 2: None, 3: None, 4: None},
        "phong": {ten: {"dien_tich_m2": p["dien_tich_m2"], "tam_px": px(*p["tam_m"], dpi=dpi),
                        "vat_lieu": p["vat_lieu"],
                        "khung_px": (*px(p["khung_m"][0], p["khung_m"][1], dpi), *px(p["khung_m"][2], p["khung_m"][3], dpi))}
                  for ten, p in PHONG.items()},
        "cua": {"so_canh": 4, "so_bo": 3, "theo_rong_m": {0.9: 1, 0.8: 1, 0.7: 2},
                "ds": [{**c, "ban_le_px": px(*c["ban_le"], dpi=dpi), "dau_dong_px": px(*c["dau_dong"], dpi=dpi)} for c in CUA]},
        "ky_hieu": {"ĐÈN ỐP TRẦN": len(DEN), "Ổ CẮM ĐÔI": len(O_CAM), "CÔNG TẮC ĐƠN": len(CONG_TAC)},
        "vi_tri_ky_hieu_px": {"ĐÈN ỐP TRẦN": [px(x, y, dpi) for x, y, _ in DEN],
                               "Ổ CẮM ĐÔI": [px(x, y, dpi) for x, y, _ in O_CAM],
                               "CÔNG TẮC ĐƠN": [px(x, y, dpi) for x, y, _ in CONG_TAC]},
        "moi_nhu_px": [px(x, y, dpi) for x, y in MOI_NHU],
        "chu_thich_px": {ten: px(*xy, dpi=dpi) for ten, xy in CHU_THICH.items()},
        "vat_lieu": {ma: v[0] for ma, v in VAT_LIEU.items()},
        "bang_cua": BANG_CUA,
        "ky_hieu_ban_ve": {1: "KT-01", 2: "KT-02", 4: "KT-03"},
        "ten_ban_ve": {1: "MẶT BẰNG TẦNG 1", 2: "CHI TIẾT CẦU THANG", 4: "MẶT BẰNG MÁI"},
    }


# ---------------------------------------------------------------- vẽ

def _ve(path: str | Path) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.patches import Arc, Circle, Polygon

    plt.rcParams.update({"pdf.fonttype": 42, "path.simplify": False, "font.family": "DejaVu Sans"})
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    def trang_moi(size=A3):
        fig = plt.figure(figsize=(size[0] / 72, size[1] / 72))
        fig.patch.set_visible(False)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, size[0])
        ax.set_ylim(size[1], 0)
        ax.axis("off")
        return fig, ax

    def line(ax, pts, lw, color="k"):
        xs, ys = zip(*pts)
        ax.plot(xs, ys, lw=lw, color=color, solid_capstyle="butt", solid_joinstyle="miter")

    def chu(ax, x, y, text, size=7, ha="left", va="baseline", rot=0):
        ax.text(x, y, text, fontsize=size, ha=ha, va=va, rotation=rot)

    def khung_ten(ax, ky_hieu, ten, ty_le_chu):
        x0, y0 = A3[0] - 300, A3[1] - 110
        line(ax, [(x0, y0), (A3[0] - 30, y0), (A3[0] - 30, A3[1] - 30), (x0, A3[1] - 30), (x0, y0)], 0.5)
        chu(ax, x0 + 8, y0 + 18, "CÔNG TRÌNH: NHÀ Ở MẪU", 8)
        chu(ax, x0 + 8, y0 + 36, f"TÊN BẢN VẼ: {ten}", 8)
        chu(ax, x0 + 8, y0 + 54, f"KÝ HIỆU BẢN VẼ: {ky_hieu}", 8)
        chu(ax, x0 + 8, y0 + 72, f"TỶ LỆ: {ty_le_chu}", 8)

    def mm(x, y, goc=GOC, ty_le=TY_LE):
        return p_pt(x, y, goc, ty_le)

    def cung(ax, c, a, b, lw):
        """Cung tròn tâm c qua a tới b (một phần tư vòng), tọa độ pt."""
        r = math.dist(c, a)
        t1 = math.degrees(math.atan2(a[1] - c[1], a[0] - c[0]))
        t2 = math.degrees(math.atan2(b[1] - c[1], b[0] - c[0]))
        if (t2 - t1) % 360 > 180:
            t1, t2 = t2, t1
        ax.add_patch(Arc(c, 2 * r, 2 * r, theta1=t1, theta2=t2, lw=lw, color="k"))

    def xoay(pts, x, y, goc):
        g = math.radians(goc)
        return [(x + a * math.cos(g) - b * math.sin(g), y + a * math.sin(g) + b * math.cos(g)) for a, b in pts]

    def den(ax, x, y, lw=0.35):
        r = 0.15 * s_pt()
        c = mm(x, y)
        ax.add_patch(Circle(c, r, fill=False, lw=lw, color="k"))
        d = r * math.sqrt(0.5)
        line(ax, [(c[0] - d, c[1] - d), (c[0] + d, c[1] + d)], lw)
        line(ax, [(c[0] - d, c[1] + d), (c[0] + d, c[1] - d)], lw)

    def vong_tron_tron(ax, x, y, lw=0.35):
        ax.add_patch(Circle(mm(x, y), 0.15 * s_pt(), fill=False, lw=lw, color="k"))

    def o_cam(ax, x, y, goc, lw=0.35):
        hcn = xoay([(-0.15, -0.075), (0.15, -0.075), (0.15, 0.075), (-0.15, 0.075), (-0.15, -0.075)], x, y, goc)
        line(ax, [mm(*p) for p in hcn], lw)
        for dx in (-0.05, 0.05):
            g = xoay([(dx, -0.075), (dx, 0.075)], x, y, goc)
            line(ax, [mm(*p) for p in g], lw)

    def cong_tac(ax, x, y, goc, lw=0.35):
        h = 0.25 * math.sqrt(3) / 2
        tg = xoay([(-0.125, h / 3), (0.125, h / 3), (0, -2 * h / 3), (-0.125, h / 3)], x, y, goc)
        line(ax, [mm(*p) for p in tg], lw)

    def gach_cheo(ax, khung, kieu, lw=0.15, color="0.45"):
        x0, y0, x1, y1 = khung
        if kieu == "ngang":
            y = y0 + 0.15
            while y < y1 - 1e-9:
                line(ax, [mm(x0, y), mm(x1, y)], lw, color)
                y += 0.15
        elif kieu == "luoi":
            y = y0 + 0.6
            while y < y1 - 1e-9:
                line(ax, [mm(x0, y), mm(x1, y)], lw, color)
                y += 0.6
            x = x0 + 0.6
            while x < x1 - 1e-9:
                line(ax, [mm(x, y0), mm(x, y1)], lw, color)
                x += 0.6
        elif kieu == "cheo":
            buoc = 0.3 * math.sqrt(2)        # khoảng cách vuông góc 0,3 m giữa các đường 45 độ
            c = (x0 - y1) + buoc
            while c < x1 - y0 - 1e-9:
                # đường x - y = c cắt khung
                pts = []
                for x in (x0, x1):
                    y = x - c
                    if y0 - 1e-9 <= y <= y1 + 1e-9:
                        pts.append((x, y))
                for y in (y0, y1):
                    x = y + c
                    if x0 - 1e-9 <= x <= x1 + 1e-9:
                        pts.append((x, y))
                pts = sorted(set((round(a, 9), round(b, 9)) for a, b in pts))
                if len(pts) >= 2:
                    line(ax, [mm(*pts[0]), mm(*pts[-1])], lw, color)
                c += buoc

    def kich_thuoc_ngang(ax, x0, x1, y, text, goc=GOC, ty_le=TY_LE, lw=0.18):
        a, b = p_pt(x0, y, goc, ty_le), p_pt(x1, y, goc, ty_le)
        line(ax, [a, b], lw)
        t = 2.0
        for p in (a, b):
            line(ax, [(p[0] - t, p[1] + t), (p[0] + t, p[1] - t)], lw)       # gạch xiên đầu kích thước
            line(ax, [(p[0], p[1] - 4), (p[0], p[1] + 8)], lw)               # đường gióng
        chu(ax, (a[0] + b[0]) / 2, a[1] - 2, text, 6, ha="center")

    with PdfPages(path) as pdf:
        # ---------------- trang 1
        fig, ax = trang_moi()
        W = TUONG_NGOAI / 2
        w = TUONG_TRONG / 2
        lw_t = 0.7
        # tường ngoài: mặt ngoài, mặt trong; khe cửa D3 ở tường dưới x 2.0..3.4
        line(ax, [mm(-W, -W), mm(12 + W, -W), mm(12 + W, 9 + W), mm(3.4, 9 + W)], lw_t)
        line(ax, [mm(2.0, 9 + W), mm(-W, 9 + W), mm(-W, -W)], lw_t)
        line(ax, [mm(W, W), mm(7 - w, W)], lw_t)
        line(ax, [mm(7 + w, W), mm(12 - W, W), mm(12 - W, 5 - w)], lw_t)
        line(ax, [mm(12 - W, 5 + w), mm(12 - W, 9 - W), mm(7 + w, 9 - W)], lw_t)
        line(ax, [mm(7 - w, 9 - W), mm(3.4, 9 - W)], lw_t)
        line(ax, [mm(2.0, 9 - W), mm(W, 9 - W), mm(W, W)], lw_t)
        line(ax, [mm(2.0, 9 - W), mm(2.0, 9 + W)], lw_t)                     # má cửa D3
        line(ax, [mm(3.4, 9 - W), mm(3.4, 9 + W)], lw_t)
        # tường trong đứng x=7 (khe D1 ở y 1.0..1.9)
        line(ax, [mm(7 - w, W), mm(7 - w, 1.0), mm(7 + w, 1.0), mm(7 + w, W)], lw_t)
        line(ax, [mm(7 - w, 1.9), mm(7 - w, 9 - W)], lw_t)
        line(ax, [mm(7 + w, 1.9), mm(7 + w, 5 - w)], lw_t)
        line(ax, [mm(7 - w, 1.9), mm(7 + w, 1.9)], lw_t)
        line(ax, [mm(7 + w, 5 + w), mm(7 + w, 9 - W)], lw_t)
        # tường trong ngang y=5 (khe D2 ở x 8.0..8.8)
        line(ax, [mm(7 + w, 5 - w), mm(8.0, 5 - w), mm(8.0, 5 + w), mm(7 + w, 5 + w)], lw_t)
        line(ax, [mm(8.8, 5 - w), mm(12 - W, 5 - w)], lw_t)
        line(ax, [mm(8.8, 5 + w), mm(12 - W, 5 + w)], lw_t)
        line(ax, [mm(8.8, 5 - w), mm(8.8, 5 + w)], lw_t)
        # cửa: lá cửa + cung mở
        for c in CUA:
            line(ax, [mm(*c["ban_le"]), mm(*c["dau_mo"])], 0.25)
            cung(ax, mm(*c["ban_le"]), mm(*c["dau_mo"]), mm(*c["dau_dong"]), 0.25)
        # ký hiệu điện
        for x, y, _ in DEN:
            den(ax, x, y)
        for x, y, g in O_CAM:
            o_cam(ax, x, y, g)
        for x, y, g in CONG_TAC:
            cong_tac(ax, x, y, g)
        for x, y in MOI_NHU:
            vong_tron_tron(ax, x, y)
        # vật liệu sàn
        for p in PHONG.values():
            gach_cheo(ax, p["khung_m"], VAT_LIEU[p["vat_lieu"]][1])
        # tên phòng + diện tích ghi
        for ten, p in PHONG.items():
            cx, cy = p["tam_m"]
            if ten == "P. KHÁCH":
                cy = 4.6
            chu(ax, *mm(cx, cy), ten, 8, ha="center")
            chu(ax, *mm(cx, cy + 0.45), f"S = {p['dien_tich_m2']:.2f} m2".replace(".", ","), 6, ha="center")
        # kích thước
        for x0, x1, y, t in KICH_THUOC:
            kich_thuoc_ngang(ax, x0, x1, y, t)
        a, b = mm(-1.0, 0), mm(-1.0, 9)
        line(ax, [a, b], 0.18)
        chu(ax, a[0] - 3, (a[1] + b[1]) / 2, "9000", 6, ha="center", va="center", rot=90)
        # chú thích ký hiệu
        chu(ax, *mm(14.0, 0.6), "CHÚ THÍCH", 9)
        for ten, (x, y) in CHU_THICH.items():
            if ten == "ĐÈN ỐP TRẦN":
                den(ax, x, y)
            elif ten == "Ổ CẮM ĐÔI":
                o_cam(ax, x, y, 0)
            else:
                cong_tac(ax, x, y, 0)
            chu(ax, *mm(15.1, y + 0.08), ten, 7)
        # chú thích vật liệu sàn
        chu(ax, *mm(14.0, 4.0), "CHÚ THÍCH VẬT LIỆU SÀN", 9)
        for ma, (mo_ta, kieu, (x, y)) in VAT_LIEU.items():
            k = (x, y, x + 1.8, y + 1.2)
            line(ax, [mm(k[0], k[1]), mm(k[2], k[1]), mm(k[2], k[3]), mm(k[0], k[3]), mm(k[0], k[1])], 0.18)
            gach_cheo(ax, k, kieu)
            chu(ax, *mm(16.3, y + 0.68), f"{ma} - {mo_ta}", 7)
        # bảng thống kê cửa
        bx, by = BANG_CUA_GOC
        chu(ax, *mm(bx, by - 0.2), "BẢNG THỐNG KÊ CỬA", 9)
        tong_rong = sum(BANG_CUA_COT)
        for i in range(len(BANG_CUA) + 1):
            line(ax, [mm(bx, by + i * BANG_CUA_HANG), mm(bx + tong_rong, by + i * BANG_CUA_HANG)], 0.25)
        x = bx
        for cw in (0,) + BANG_CUA_COT:
            x += cw
            line(ax, [mm(x, by), mm(x, by + len(BANG_CUA) * BANG_CUA_HANG)], 0.25)
        for i, hang in enumerate(BANG_CUA):
            x = bx
            for j, o in enumerate(hang):
                chu(ax, *mm(x + 0.08, by + i * BANG_CUA_HANG + 0.33), o, 6)
                x += BANG_CUA_COT[j]
        khung_ten(ax, "KT-01", "MẶT BẰNG TẦNG 1", "1:100")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- trang 2: hai tỷ lệ
        fig, ax = trang_moi()
        g1, g2 = (80.0, 120.0), (600.0, 120.0)
        chu(ax, g1[0], g1[1] - 45, "CHI TIẾT 1 - TL 1:20", 9)
        line(ax, [p_pt(0, 0, g1, 20), p_pt(1.2, 0, g1, 20), p_pt(1.2, 0.9, g1, 20), p_pt(0, 0.9, g1, 20), p_pt(0, 0, g1, 20)], 0.5)
        kich_thuoc_ngang(ax, 0, 1.2, -0.25, "1200", g1, 20)
        chu(ax, g2[0], g2[1] - 50, "MẶT CẮT A-A - TL 1:50", 9)
        line(ax, [p_pt(0, 0, g2, 50), p_pt(4.0, 0, g2, 50), p_pt(4.0, 3.0, g2, 50), p_pt(0, 3.0, g2, 50), p_pt(0, 0, g2, 50)], 0.5)
        kich_thuoc_ngang(ax, 0, 4.0, -0.5, "4000", g2, 50)
        khung_ten(ax, "KT-02", "CHI TIẾT CẦU THANG", "NHƯ HÌNH")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- trang 3: bản scan
        import numpy as np

        fig = plt.figure(figsize=(A3[0] / 72, A3[1] / 72))
        fig.patch.set_visible(False)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")
        img = np.ones((300, 420))
        img[100:105, 50:350] = 0
        img[50:250, 200:204] = 0
        ax.imshow(img, cmap="gray", aspect="auto")
        pdf.savefig(fig)
        plt.close(fig)

        # ---------------- trang 4: khung tên 1:50 nhưng in ở 1:100
        fig, ax = trang_moi()
        g4 = (100.0, 150.0)
        line(ax, [p_pt(0, 0, g4, 100), p_pt(10, 0, g4, 100), p_pt(10, 6, g4, 100), p_pt(0, 6, g4, 100), p_pt(0, 0, g4, 100)], 0.7)
        kich_thuoc_ngang(ax, 0, 10, -0.8, "10000", g4, 100)
        kich_thuoc_ngang(ax, 0, 4, -1.5, "4000", g4, 100)
        khung_ten(ax, "KT-03", "MẶT BẰNG MÁI", "1:50")
        pdf.savefig(fig)
        plt.close(fig)
    return path


def tao_ban_ve_mau(path: str | Path) -> Path:
    """Tạo tệp PDF mẫu 4 trang tại path (ghi đè). Trả đường dẫn."""
    return _ve(path)
