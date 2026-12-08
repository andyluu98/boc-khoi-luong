import pytest

from boc_khoi_luong import pdf


def test_thong_tin_kho_giay(pdf_mau):
    info = pdf.thong_tin(pdf_mau)
    assert info["so_trang"] == 1
    t = info["trang"][0]
    assert t["kho_giay"] == "A3 ngang"
    assert t["rong_mm"] == pytest.approx(420, abs=0.5)


def test_doc_chu_va_tim_vi_tri(pdf_mau):
    kq = pdf.doc_chu(pdf_mau, 1, dpi=150, tu_khoa="10000")
    assert "MAT BANG TANG 1" in kq["chu"]
    assert kq["goi_y_ty_le"] == ["1:50"]
    assert len(kq["vi_tri"]) == 1
    assert kq["vi_tri"][0]["chu"] == "10000"
    with pytest.raises(ValueError):
        pdf.doc_chu(pdf_mau, 3)


def test_xuat_anh_dung_kich_thuoc(pdf_mau, tmp_path):
    png = pdf.xuat_anh(pdf_mau, 1, 72, tmp_path / "a.png")
    from PIL import Image

    with Image.open(png) as img:
        assert img.size == (1191, 842) or img.size == (1190, 842)


def test_kho_giay():
    assert pdf.kho_giay(595.28, 841.89) == "A4 dọc"
    assert pdf.kho_giay(100, 100).startswith("khổ riêng")


def test_pdf_hong(tmp_path):
    f = tmp_path / "hong.pdf"
    f.write_bytes(b"khong phai pdf")
    with pytest.raises(ValueError):
        pdf.thong_tin(f)
