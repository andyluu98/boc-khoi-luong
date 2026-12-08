"""Bóc khối lượng từ bản vẽ DXF bằng ezdxf (chỉ đọc).

- Tổng chiều dài theo layer: LINE, LWPOLYLINE, POLYLINE 2D, ARC, CIRCLE (chu vi), ELLIPSE, SPLINE.
- Diện tích theo layer: LWPOLYLINE, POLYLINE kín (tính cả đoạn cong theo bulge), CIRCLE.
- Đếm block (INSERT) theo tên và layer.
- Đơn vị lấy từ biến $INSUNITS. Bản vẽ không ghi đơn vị thì không tự đoán: trả số theo đơn vị bản vẽ
  và yêu cầu người dùng cho biết (tham số don_vi).

Chỉ đọc không gian mô hình (Model). Block lồng trong block không được bung ra (đếm theo INSERT ngoài cùng).
"""

from __future__ import annotations

import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

import ezdxf
from ezdxf import recover

# $INSUNITS -> số mét của 1 đơn vị bản vẽ
INSUNITS_M = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0, 7: 1000.0, 14: 0.1, 3: 1609.344, 10: 0.9144}
TEN_DON_VI = {"mm": 0.001, "cm": 0.01, "dm": 0.1, "m": 1.0, "inch": 0.0254, "ft": 0.3048}
TEN_INSUNITS = {0: "không ghi", 1: "inch", 2: "feet", 4: "mm", 5: "cm", 6: "m", 7: "km", 14: "dm"}


class LoiDxf(ValueError):
    pass


def mo(path: str | Path):
    try:
        return ezdxf.readfile(str(path))
    except IOError as exc:
        raise LoiDxf(f"Không đọc được tệp DXF: {Path(path).name}") from exc
    except ezdxf.DXFStructureError:
        try:
            doc, auditor = recover.readfile(str(path))
        except ezdxf.DXFStructureError as exc:
            raise LoiDxf(f"Tệp DXF bị hỏng, không khôi phục được: {Path(path).name}") from exc
        return doc


# ---------------------------------------------------------------- hình học có bulge

def _doan_bulge(p1: tuple[float, float], p2: tuple[float, float], bulge: float) -> tuple[float, float]:
    """(chiều dài cung, diện tích hình viên phân có dấu) của đoạn polyline có bulge."""
    c = math.dist(p1, p2)
    if abs(bulge) < 1e-12 or c == 0:
        return c, 0.0
    theta = 4 * math.atan(bulge)  # góc ở tâm, có dấu
    r = c / (2 * math.sin(abs(theta) / 2))
    dai = r * abs(theta)
    seg = r * r / 2 * (abs(theta) - math.sin(abs(theta)))
    return dai, math.copysign(seg, bulge)


def polyline_dai_dien_tich(diem: list[tuple[float, float, float]], kin: bool) -> tuple[float, float | None]:
    """Chiều dài và diện tích (nếu kín) của polyline [(x, y, bulge), ...]."""
    n = len(diem)
    if n < 2:
        return 0.0, None
    so_doan = n if kin else n - 1
    dai = 0.0
    shoelace = 0.0
    vien = 0.0
    for i in range(so_doan):
        x1, y1, b = diem[i]
        x2, y2, _ = diem[(i + 1) % n]
        d, s = _doan_bulge((x1, y1), (x2, y2), b)
        dai += d
        shoelace += x1 * y2 - x2 * y1
        vien += s
    if not kin or n < 3:
        return dai, None
    # diện tích có dấu = đa giác dây cung (shoelace) + các viên phân có dấu theo bulge
    return dai, abs(shoelace / 2 + vien)


def _flatten_dai(entity, sai_so: float) -> float:
    from ezdxf import path as ezpath

    pts = list(ezpath.make_path(entity).flattening(sai_so))
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def _do_entity(e, sai_so: float) -> tuple[float, float | None]:
    """(chiều dài, diện tích nếu là hình kín) theo đơn vị bản vẽ."""
    t = e.dxftype()
    if t == "LINE":
        return math.dist(e.dxf.start, e.dxf.end), None
    if t == "LWPOLYLINE":
        pts = [(x, y, b) for x, y, b in e.get_points("xyb")]
        return polyline_dai_dien_tich(pts, e.closed)
    if t == "POLYLINE":
        if e.is_2d_polyline:
            pts = [(v.dxf.location.x, v.dxf.location.y, v.dxf.bulge) for v in e.vertices]
            return polyline_dai_dien_tich(pts, e.is_closed)
        if e.is_3d_polyline:
            pts = [v.dxf.location for v in e.vertices]
            if e.is_closed and pts:
                pts.append(pts[0])
            return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)), None
        return 0.0, None
    if t == "ARC":
        span = (e.dxf.end_angle - e.dxf.start_angle) % 360 or 360
        return e.dxf.radius * math.radians(span), None
    if t == "CIRCLE":
        r = e.dxf.radius
        return 2 * math.pi * r, math.pi * r * r
    if t in ("ELLIPSE", "SPLINE"):
        return _flatten_dai(e, sai_so), None
    return 0.0, None


LOAI_DO = ("LINE", "LWPOLYLINE", "POLYLINE", "ARC", "CIRCLE", "ELLIPSE", "SPLINE")


def _he_so_m(doc, don_vi: str | None) -> tuple[float | None, str]:
    if don_vi:
        key = don_vi.strip().lower()
        if key not in TEN_DON_VI:
            raise LoiDxf(f"don_vi phải là một trong: {', '.join(TEN_DON_VI)}.")
        return TEN_DON_VI[key], f"{key} (người dùng chỉ định)"
    insunits = int(doc.header.get("$INSUNITS", 0) or 0)
    if insunits in INSUNITS_M:
        return INSUNITS_M[insunits], f"{TEN_INSUNITS.get(insunits, insunits)} (theo $INSUNITS = {insunits})"
    return None, f"{TEN_INSUNITS.get(insunits, insunits)} ($INSUNITS = {insunits})"


def boc(path: str | Path, layer: str | Iterable[str] | None = None, don_vi: str | None = None,
        sai_so_cung: float | None = None) -> dict[str, Any]:
    """Tổng hợp chiều dài, diện tích, số block theo layer trong không gian mô hình."""
    doc = mo(path)
    msp = doc.modelspace()
    k, mo_ta_don_vi = _he_so_m(doc, don_vi)
    loc = None
    if layer:
        loc = {layer.lower()} if isinstance(layer, str) else {x.lower() for x in layer}

    ext = None
    try:
        from ezdxf import bbox

        ext = bbox.extents(msp, fast=True)
    except Exception:  # noqa: BLE001
        ext = None
    if sai_so_cung is None:
        kich_thuoc = max(ext.size.x, ext.size.y) if ext is not None and ext.has_data else 1000.0
        sai_so_cung = max(kich_thuoc * 1e-5, 1e-6)

    theo_layer: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "dai": 0.0, "so_doi_tuong_dai": 0, "dien_tich": 0.0, "so_hinh_kin": 0, "theo_loai": defaultdict(int)})
    block: dict[tuple[str, str], int] = defaultdict(int)
    bo_qua: dict[str, int] = defaultdict(int)

    for e in msp:
        lay = e.dxf.get("layer", "0")
        if loc is not None and lay.lower() not in loc:
            continue
        t = e.dxftype()
        if t == "INSERT":
            block[(e.dxf.name, lay)] += 1
            continue
        if t not in LOAI_DO:
            bo_qua[t] += 1
            continue
        dai, dien_tich = _do_entity(e, sai_so_cung)
        g = theo_layer[lay]
        g["theo_loai"][t] += 1
        if dien_tich is not None:
            g["dien_tich"] += dien_tich
            g["so_hinh_kin"] += 1
        g["dai"] += dai
        g["so_doi_tuong_dai"] += 1

    def m(v: float) -> float | None:
        return v * k if k is not None else None

    def m2(v: float) -> float | None:
        return v * k * k if k is not None else None

    layers = []
    for ten in sorted(theo_layer):
        g = theo_layer[ten]
        layers.append({
            "layer": ten,
            "dai_m": m(g["dai"]),
            "dai_don_vi_ban_ve": g["dai"],
            "dien_tich_hinh_kin_m2": m2(g["dien_tich"]),
            "dien_tich_don_vi_ban_ve": g["dien_tich"],
            "so_hinh_kin": g["so_hinh_kin"],
            "so_doi_tuong": g["so_doi_tuong_dai"],
            "theo_loai": dict(g["theo_loai"]),
        })
    blocks = [{"ten_block": n, "layer": lay, "so_luong": c} for (n, lay), c in sorted(block.items())]
    tong_block: dict[str, int] = defaultdict(int)
    for (n, _), c in block.items():
        tong_block[n] += c

    ket_qua: dict[str, Any] = {
        "tep": str(Path(path)),
        "phien_ban_dxf": doc.dxfversion,
        "don_vi_ban_ve": mo_ta_don_vi,
        "m_moi_don_vi": k,
        "layer_loc": sorted(loc) if loc else None,
        "theo_layer": layers,
        "block": blocks,
        "tong_block_theo_ten": dict(sorted(tong_block.items())),
        "doi_tuong_bo_qua": dict(bo_qua),
        "ghi_chu": [
            "Chỉ đọc không gian mô hình (Model); block lồng không bung ra.",
            "Diện tích chỉ tính polyline kín và đường tròn; HATCH, REGION không tính.",
            "Chiều dài gồm cả chu vi hình kín. Đường chồng lên nhau bị cộng hai lần.",
        ],
    }
    if k is None:
        ket_qua["canh_bao"] = ("Bản vẽ không ghi đơn vị ($INSUNITS). Không tự đoán: hỏi người dùng bản vẽ vẽ theo "
                               "mm, cm hay m rồi gọi lại với tham số don_vi.")
    if loc and not layers and not blocks:
        ket_qua["canh_bao_layer"] = f"Không có đối tượng nào trên layer {sorted(loc)}. Xem danh sách layer bằng cách bỏ tham số layer."
    ket_qua["danh_sach_layer"] = sorted(l.dxf.name for l in doc.layers)
    return ket_qua
