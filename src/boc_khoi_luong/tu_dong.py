"""Bóc tự động: nối các thuật toán đọc nét vẽ với dự án (đọc trang, chạy, lưu đề xuất chờ duyệt).

Mỗi hàm ở đây đọc dự án, chạy thuật toán trên nét vẽ của trang, rồi lưu kết quả thành đề xuất
(du_an.them_de_xuat). Không hàm nào ghi thẳng vào bảng khối lượng: người duyệt mới tính.

Kết quả chung: {"lan": "lanN" | None, "de_xuat": [...], "tom_tat": str, "canh_bao": [...], ...}.
"""

from __future__ import annotations

from typing import Any


def _chua_co(*_a: Any, **_k: Any) -> dict[str, Any]:
    raise NotImplementedError("Chức năng đang được viết.")


def tu_doc_ty_le(thu_muc: str, ban_ve: str, trang: int, ap_dung: bool = False, nguon: str = "mcp") -> dict[str, Any]:
    """Đọc tỷ lệ ghi trên trang, kiểm bằng kích thước ghi. ap_dung=True và kết luận rõ thì ghi tỷ lệ."""
    return _chua_co()


def dem_ky_hieu(thu_muc: str, ban_ve: str, trang: int, ten_chu_thich: list[str] | None = None,
                hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Đếm ký hiệu theo bảng chú thích của trang (hoặc chỉ các dòng có tên trong ten_chu_thich)."""
    return _chua_co()


def dem_giong_mau(thu_muc: str, ban_ve: str, trang: int, khung_mau: list[float], ten: str = "",
                  hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Đếm mọi ký hiệu giống ký hiệu nằm trong khung_mau [x0, y0, x1, y1] (pixel)."""
    return _chua_co()


def tim_phong(thu_muc: str, ban_ve: str, trang: int, diem: list[float] | None = None, tat_ca: bool = False,
              hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Diện tích phòng: bấm một điểm trong phòng (diem), hoặc tat_ca=True để tìm mọi phòng có tên ghi."""
    return _chua_co()


def dem_cua(thu_muc: str, ban_ve: str, trang: int, hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Đếm cửa đi theo cung mở cửa, nhóm theo bề rộng."""
    return _chua_co()


def vat_lieu_san(thu_muc: str, ban_ve: str, trang: int, nguon: str = "mcp") -> dict[str, Any]:
    """Diện tích sàn theo từng mã vật liệu: so mẫu gạch chéo của phòng với chú thích vật liệu."""
    return _chua_co()


def doc_bang(thu_muc: str, ban_ve: str, trang: int, tu_khoa: str | None = None) -> dict[str, Any]:
    """Đọc các bảng kẻ ô trên trang (bảng thống kê cửa, thép...). Chỉ đọc, không ghi."""
    return _chua_co()


def muc_luc(thu_muc: str) -> dict[str, Any]:
    """Danh mục bản vẽ của dự án: ký hiệu, tên, tỷ lệ ghi trên khung tên từng trang. Chỉ đọc."""
    return _chua_co()
