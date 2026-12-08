import asyncio
import json

import pytest

from boc_khoi_luong import vi_du


@pytest.fixture
def du_an_mau(tmp_path):
    """Dự án mẫu đầy đủ (bản vẽ mẫu tự tạo, tỷ lệ, 4 hạng mục, 4 phép đo)."""
    return vi_du.tao_du_an_mau(tmp_path / "nha-mau")


@pytest.fixture
def pdf_mau(tmp_path):
    return vi_du.tao_pdf_mat_bang(tmp_path / "goc" / "mat-bang.pdf")


def goi_cong_cu(name, **arguments):
    from boc_khoi_luong.server import mcp

    result = asyncio.run(mcp.call_tool(name, arguments))
    if getattr(result, "structuredContent", None) is not None:
        data = result.structuredContent
        return data.get("result", data) if set(data) == {"result"} else data
    return json.loads(result.content[0].text)


@pytest.fixture(scope="session")
def ban_ve_tu_dong(tmp_path_factory):
    """PDF mẫu 4 trang có đáp án (tests/ban_ve_mau.py) cho các công cụ bóc tự động. Trả (đường dẫn, đáp án)."""
    import ban_ve_mau

    path = ban_ve_mau.tao_ban_ve_mau(tmp_path_factory.mktemp("ban-ve-tu-dong") / "ban-ve-mau.pdf")
    return path, ban_ve_mau.dap_an(150)


@pytest.fixture
def du_an_tu_dong(tmp_path, ban_ve_tu_dong):
    """Dự án có bản vẽ mẫu tự động (bv1, DPI 150), chưa hiệu chỉnh tỷ lệ. Trả (thư mục, đáp án)."""
    from boc_khoi_luong import du_an

    path, dap_an = ban_ve_tu_dong
    thu_muc = tmp_path / "du-an-tu-dong"
    du_an.tao(thu_muc, "Nhà mẫu tự động")
    du_an.them_ban_ve(thu_muc, str(path), ten="Bản vẽ mẫu", dpi=150)
    return thu_muc, dap_an
