import pytest

ifcopenshell = pytest.importorskip("ifcopenshell")
import ifcopenshell.api  # noqa: E402

from boc_khoi_luong import ifc  # noqa: E402


def _tao_ifc(path):
    m = ifcopenshell.file(schema="IFC4")
    project = ifcopenshell.api.run("root.create_entity", m, ifc_class="IfcProject", name="Du an mau")
    ifcopenshell.api.run("unit.assign_unit", m)  # mặc định: dài mm, diện tích m2, thể tích m3
    site = ifcopenshell.api.run("root.create_entity", m, ifc_class="IfcSite", name="Site")
    building = ifcopenshell.api.run("root.create_entity", m, ifc_class="IfcBuilding", name="Nha")
    tang = ifcopenshell.api.run("root.create_entity", m, ifc_class="IfcBuildingStorey", name="Tang 1")
    ifcopenshell.api.run("aggregate.assign_object", m, products=[site], relating_object=project)
    ifcopenshell.api.run("aggregate.assign_object", m, products=[building], relating_object=site)
    ifcopenshell.api.run("aggregate.assign_object", m, products=[tang], relating_object=building)
    for i, vol in enumerate((1.2, 0.8)):
        wall = ifcopenshell.api.run("root.create_entity", m, ifc_class="IfcWall", name=f"T{i}")
        ifcopenshell.api.run("spatial.assign_container", m, products=[wall], relating_structure=tang)
        q = ifcopenshell.api.run("pset.add_qto", m, product=wall, name="Qto_WallBaseQuantities")
        ifcopenshell.api.run("pset.edit_qto", m, qto=q, properties={"NetVolume": vol, "Length": 5000.0, "NetSideArea": 15.0})
    slab = ifcopenshell.api.run("root.create_entity", m, ifc_class="IfcSlab", name="San khong Qto")
    ifcopenshell.api.run("spatial.assign_container", m, products=[slab], relating_structure=tang)
    m.write(str(path))
    return path


def test_boc_ifc_qto_va_bao_thieu(tmp_path):
    kq = ifc.boc(_tao_ifc(tmp_path / "m.ifc"))
    tuong = next(g for g in kq["theo_loai_tang_vat_lieu"] if g["loai_ifc"] == "IfcWall")
    assert tuong["so_luong"] == 2
    assert tuong["the_tich_m3"] == pytest.approx(2.0)
    assert tuong["dai_m"] == pytest.approx(10.0)
    assert tuong["tang"] == "Tang 1"
    san = next(g for g in kq["theo_loai_tang_vat_lieu"] if g["loai_ifc"] == "IfcSlab")
    assert san["the_tich_m3"] is None  # không có Qto: không ghi 0
    assert kq["cau_kien_khong_co_qto"]["IfcSlab"]["so_luong"] == 1
    assert "canh_bao" in kq
