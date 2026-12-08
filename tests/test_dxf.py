import math

import ezdxf
import pytest

from boc_khoi_luong import dxf


def _tao(path, insunits=4):
    doc = ezdxf.new("R2018")
    doc.header["$INSUNITS"] = insunits
    msp = doc.modelspace()
    for ten in ("TUONG", "SAN", "COT", "ONG"):
        doc.layers.add(ten)
    msp.add_line((0, 0), (5000, 0), dxfattribs={"layer": "TUONG"})
    msp.add_line((5000, 0), (5000, 3000), dxfattribs={"layer": "TUONG"})
    msp.add_lwpolyline([(0, 0), (4000, 0), (4000, 3000), (0, 3000)], close=True, dxfattribs={"layer": "SAN"})
    # hình 2000x2000 thêm nửa tròn bán kính 1000 ở cạnh phải
    msp.add_lwpolyline([(10000, 0, 0), (12000, 0, 1), (12000, 2000, 0), (10000, 2000, 0)], format="xyb",
                       close=True, dxfattribs={"layer": "SAN"})
    msp.add_arc((0, 0), 1000, 0, 90, dxfattribs={"layer": "ONG"})
    blk = doc.blocks.new("COT220")
    blk.add_lwpolyline([(0, 0), (220, 0), (220, 220), (0, 220)], close=True)
    for x in (0, 4000, 8000):
        msp.add_blockref("COT220", (x, 0), dxfattribs={"layer": "COT"})
    doc.saveas(path)
    return path


def test_boc_theo_layer_mm(tmp_path):
    kq = dxf.boc(_tao(tmp_path / "a.dxf"))
    lay = {g["layer"]: g for g in kq["theo_layer"]}
    assert lay["TUONG"]["dai_m"] == pytest.approx(8.0)
    assert lay["SAN"]["so_hinh_kin"] == 2
    assert lay["SAN"]["dien_tich_hinh_kin_m2"] == pytest.approx(12 + 4 + math.pi * 1 / 2)
    assert lay["ONG"]["dai_m"] == pytest.approx(math.pi / 2)
    assert kq["tong_block_theo_ten"] == {"COT220": 3}
    assert "mm" in kq["don_vi_ban_ve"]


def test_loc_layer(tmp_path):
    kq = dxf.boc(_tao(tmp_path / "a.dxf"), ["tuong"])
    assert [g["layer"] for g in kq["theo_layer"]] == ["TUONG"]
    assert kq["block"] == []


def test_khong_ghi_don_vi_thi_khong_doan(tmp_path):
    kq = dxf.boc(_tao(tmp_path / "b.dxf", insunits=0))
    assert kq["m_moi_don_vi"] is None
    assert "canh_bao" in kq
    tuong = next(g for g in kq["theo_layer"] if g["layer"] == "TUONG")
    assert tuong["dai_m"] is None and tuong["dai_don_vi_ban_ve"] == pytest.approx(8000)
    kq = dxf.boc(tmp_path / "b.dxf", don_vi="mm")
    assert next(g for g in kq["theo_layer"] if g["layer"] == "TUONG")["dai_m"] == pytest.approx(8)


def test_bulge_dung_cong_thuc():
    dai, dt = dxf.polyline_dai_dien_tich([(0, 0, 0), (2, 0, 1), (2, 2, 0), (0, 2, 0)], True)
    assert dai == pytest.approx(6 + math.pi)
    assert dt == pytest.approx(4 + math.pi / 2)
