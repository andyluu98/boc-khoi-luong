"""Bóc khối lượng từ mô hình IFC bằng IfcOpenShell (phần tùy chọn [ifc], chỉ đọc).

Khối lượng lấy từ bộ khối lượng có sẵn trong mô hình (Qto_*BaseQuantities hoặc BaseQuantities).
Mô hình không xuất bộ khối lượng thì báo rõ cấu kiện nào thiếu, không tự đoán từ hình học.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

LOAI_MAC_DINH = ["IfcFooting", "IfcPile", "IfcColumn", "IfcBeam", "IfcSlab", "IfcWall", "IfcStair", "IfcRamp",
                 "IfcRoof", "IfcMember", "IfcPlate", "IfcCovering", "IfcDoor", "IfcWindow", "IfcRailing",
                 "IfcCurtainWall", "IfcReinforcingBar"]

TEN_VN = {"IfcFooting": "Móng", "IfcPile": "Cọc", "IfcColumn": "Cột", "IfcBeam": "Dầm", "IfcSlab": "Sàn",
          "IfcWall": "Tường", "IfcStair": "Cầu thang", "IfcRamp": "Đường dốc", "IfcRoof": "Mái",
          "IfcMember": "Thanh", "IfcPlate": "Tấm", "IfcCovering": "Lớp phủ, hoàn thiện", "IfcDoor": "Cửa đi",
          "IfcWindow": "Cửa sổ", "IfcRailing": "Lan can", "IfcCurtainWall": "Vách kính",
          "IfcReinforcingBar": "Thanh cốt thép"}

# Thứ tự ưu tiên: khối lượng tịnh trước, toàn phần sau
TEN_THE_TICH = ["NetVolume", "GrossVolume", "Volume"]
TEN_DIEN_TICH = ["NetSideArea", "NetArea", "NetFootprintArea", "NetSurfaceArea", "GrossSideArea", "GrossArea",
                 "GrossFootprintArea", "GrossSurfaceArea", "Area", "CrossSectionArea"]
TEN_DAI = ["Length", "NetLength", "GrossLength", "Perimeter", "Width"]
TEN_KHOI_LUONG = ["NetWeight", "GrossWeight", "Weight"]


class ThieuIfcOpenShell(RuntimeError):
    pass


def nap_thu_vien():
    try:
        import ifcopenshell  # noqa: F401
        import ifcopenshell.util.element  # noqa: F401
        import ifcopenshell.util.unit  # noqa: F401
    except ImportError as exc:
        raise ThieuIfcOpenShell(
            "Chưa cài phần đọc IFC. Cài lại kèm tùy chọn ifc: "
            "uv tool install \"boc-khoi-luong[ifc] @ git+https://github.com/andyluu98/boc-khoi-luong\" "
            "hoặc trong thư mục mã nguồn: uv sync --extra ifc") from exc
    import ifcopenshell

    return ifcopenshell


def _lay(qtos: dict[str, dict[str, Any]], ten: list[str]) -> tuple[float | None, str | None]:
    for key in ten:
        for qset, values in qtos.items():
            v = values.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                return float(v), f"{qset}.{key}"
    return None, None


def _ty_le_don_vi(model, kieu: str) -> float:
    import ifcopenshell.util.unit as uu

    try:
        return float(uu.calculate_unit_scale(model, kieu))
    except Exception:  # noqa: BLE001
        return 1.0


def _tang(element) -> str | None:
    import ifcopenshell.util.element as ue

    c = ue.get_container(element)
    while c is not None and not c.is_a("IfcBuildingStorey"):
        c = ue.get_aggregate(c) if not c.is_a("IfcSite") else None
    if c is not None:
        return c.Name or c.LongName or f"#{c.id()}"
    return None


def _vat_lieu(element) -> str | None:
    import ifcopenshell.util.element as ue

    mats = ue.get_materials(element) if hasattr(ue, "get_materials") else []
    names = sorted({m.Name for m in mats if getattr(m, "Name", None)})
    return ", ".join(names) or None


def boc(path: str | Path, loai: list[str] | str | None = None, chi_tiet: bool = False,
        gioi_han_chi_tiet: int = 500) -> dict[str, Any]:
    ifcopenshell = nap_thu_vien()
    import ifcopenshell.util.element as ue

    try:
        model = ifcopenshell.open(str(path))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"Không mở được tệp IFC: {Path(path).name} ({type(exc).__name__})") from exc

    if isinstance(loai, str):
        loai = [loai]
    ds_loai = loai or LOAI_MAC_DINH
    k_dai = _ty_le_don_vi(model, "LENGTHUNIT")
    k_dt = _ty_le_don_vi(model, "AREAUNIT")
    k_tt = _ty_le_don_vi(model, "VOLUMEUNIT")
    k_kl = _ty_le_don_vi(model, "MASSUNIT")

    nhom: dict[tuple, dict[str, Any]] = {}
    thieu_qto: dict[str, list[str]] = defaultdict(list)
    chi_tiet_ds: list[dict[str, Any]] = []
    da_dem: set[int] = set()
    nguon_dung: set[str] = set()

    for cls in ds_loai:
        try:
            elements = model.by_type(cls)
        except RuntimeError:
            continue  # lớp không có trong schema của tệp
        for el in elements:
            if el.id() in da_dem:
                continue
            da_dem.add(el.id())
            qtos = ue.get_psets(el, qtos_only=True)
            the_tich, n1 = _lay(qtos, TEN_THE_TICH)
            dien_tich, n2 = _lay(qtos, TEN_DIEN_TICH)
            dai, n3 = _lay(qtos, TEN_DAI)
            kl, n4 = _lay(qtos, TEN_KHOI_LUONG)
            for n in (n1, n2, n3, n4):
                if n:
                    nguon_dung.add(n)
            lop = el.is_a()
            tang = _tang(el)
            vl = _vat_lieu(el)
            key = (lop, tang, vl)
            g = nhom.setdefault(key, {"loai_ifc": lop, "ten_vn": TEN_VN.get(cls, lop), "tang": tang, "vat_lieu": vl,
                                      "so_luong": 0, "the_tich_m3": 0.0, "dien_tich_m2": 0.0, "dai_m": 0.0,
                                      "khoi_luong_kg": 0.0, "thieu_the_tich": 0, "thieu_dien_tich": 0, "thieu_dai": 0})
            g["so_luong"] += 1
            for value, field, scale, miss in ((the_tich, "the_tich_m3", k_tt, "thieu_the_tich"),
                                             (dien_tich, "dien_tich_m2", k_dt, "thieu_dien_tich"),
                                             (dai, "dai_m", k_dai, "thieu_dai"),
                                             (kl, "khoi_luong_kg", k_kl, None)):
                if value is None:
                    if miss:
                        g[miss] += 1
                else:
                    g[field] += value * scale
            if not qtos:
                thieu_qto[lop].append(el.GlobalId)
            if chi_tiet and len(chi_tiet_ds) < gioi_han_chi_tiet:
                chi_tiet_ds.append({"global_id": el.GlobalId, "ten": el.Name, "loai_ifc": lop, "tang": tang,
                                    "vat_lieu": vl,
                                    "the_tich_m3": the_tich * k_tt if the_tich is not None else None,
                                    "dien_tich_m2": dien_tich * k_dt if dien_tich is not None else None,
                                    "dai_m": dai * k_dai if dai is not None else None,
                                    "nguon": [n for n in (n1, n2, n3) if n]})

    ds = sorted(nhom.values(), key=lambda g: (g["loai_ifc"], g["tang"] or "", g["vat_lieu"] or ""))
    for g in ds:
        for field, miss in (("the_tich_m3", "thieu_the_tich"), ("dien_tich_m2", "thieu_dien_tich"), ("dai_m", "thieu_dai")):
            if g[miss] == g["so_luong"]:
                g[field] = None  # không cấu kiện nào có số liệu: không ghi 0 gây hiểu nhầm
        if not g["khoi_luong_kg"]:
            g["khoi_luong_kg"] = None
    project = model.by_type("IfcProject")
    ket_qua: dict[str, Any] = {
        "tep": str(Path(path)),
        "schema": model.schema,
        "du_an": project[0].Name if project else None,
        "tang": [s.Name for s in model.by_type("IfcBuildingStorey")],
        "don_vi": {"m_moi_don_vi_dai": k_dai, "m2_moi_don_vi_dien_tich": k_dt, "m3_moi_don_vi_the_tich": k_tt},
        "theo_loai_tang_vat_lieu": ds,
        "nguon_khoi_luong_da_dung": sorted(nguon_dung),
        "cau_kien_khong_co_qto": {k: {"so_luong": len(v), "global_id_dau": v[:20]} for k, v in thieu_qto.items()},
        "ghi_chu": [
            "Khối lượng lấy từ Qto/BaseQuantities trong mô hình; ưu tiên số tịnh (Net) rồi đến toàn phần (Gross).",
            "Cấu kiện không có Qto được liệt kê riêng, không tự tính từ hình học.",
            "Phần giao giữa các cấu kiện phụ thuộc cách phần mềm xuất IFC; đối chiếu bản vẽ trước khi dùng.",
        ],
    }
    if thieu_qto:
        ket_qua["canh_bao"] = ("Một số cấu kiện không có bộ khối lượng (Qto). Xuất lại IFC với tùy chọn "
                               "'Export base quantities' (Revit, Tekla, ArchiCAD đều có) rồi chạy lại.")
    if chi_tiet:
        ket_qua["chi_tiet"] = chi_tiet_ds
    return ket_qua
