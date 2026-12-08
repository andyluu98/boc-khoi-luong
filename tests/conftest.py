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
