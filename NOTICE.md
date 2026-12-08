# NOTICE

## Nội dung lấy từ DataDrivenConstruction (giấy phép MIT)

Các skill sau trong thư mục `skills/` được Việt hóa và điều chỉnh cho cách bóc khối lượng ở Việt Nam
từ kho [DDC_Skills_for_AI_Agents_in_Construction](https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction)
của DataDrivenConstruction (tra ngày 08/12/2026, nhánh `main`). Mỗi tệp SKILL.md ghi đường dẫn tệp gốc.

| Skill trong repo này | Skill gốc của DDC |
|---|---|
| `bao-cao-khoi-luong` | `2_DDC_Book/3.2-QTO-Auto-Estimates/qto-report`, `2_DDC_Book/3.2-QTO-Auto-Estimates/bim-qto` |
| `boc-khoi-luong-ifc` | `1_DDC_Toolkit/BIM-Analysis/ifc-qto-extraction`, `5_DDC_Innovative/ifc-data-extraction` |
| `doc-ban-ve` | `2_DDC_Book/2.4-PDF-CAD-to-Data/drawing-analyzer`, `2_DDC_Book/2.4-PDF-CAD-to-Data/pdf-to-structured` |
| `boc-tu-cad` | `2_DDC_Book/2.4-PDF-CAD-to-Data/cad-to-data`, `1_DDC_Toolkit/CAD-Converters/dwg-to-excel` |
| `kiem-tra-du-lieu-khoi-luong` | `2_DDC_Book/2.6-Data-Quality-Validation/data-quality-check`, `2_DDC_Book/2.6-Data-Quality-Validation/data-anomaly-detector` |
| `cong-tac-lien-quan` | `1_DDC_Toolkit/CWICR-Database/cwicr-takeoff-helper` |
| `lap-du-toan-nhap` | `2_DDC_Book/3.1-Cost-Estimation/estimate-builder` |
| `truy-vet-nguon-so-lieu` | `2_DDC_Book/2.6-Data-Quality-Validation/data-lineage-tracker` |

Thay đổi so với bản gốc: dịch sang tiếng Việt; bỏ mã Python minh họa, đơn vị Mỹ, hệ số hao hụt, tỷ lệ chi phí,
công thức ước lượng nhanh; thay bằng quy trình gọi công cụ MCP `boc-khoi-luong` và quy ước bóc khối lượng Việt Nam.
Skill `boc-khoi-luong` là nội dung mới của repo này.

Giấy phép gốc của DataDrivenConstruction, chép nguyên văn:

```text
MIT License

Copyright (c) 2026 DataDrivenConstruction

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Repo chỉ tham khảo cấu trúc, không dùng mã nguồn

- [Kentucky-ai/opentakeoff](https://github.com/Kentucky-ai/opentakeoff) (AGPL-3.0): chỉ đọc README, `docs/AGENT_WIKI.md`,
  `mcp/README.md` để học cách tổ chức (dự án, trang bản vẽ, cổng tỷ lệ, phép đo, hạng mục, xuất). Không chép mã.
- [zeussilver/bim-ifc-mcp](https://github.com/zeussilver/bim-ifc-mcp): học nguyên tắc "mô hình đề xuất, code tính" và
  việc ghi rõ nguồn của từng con số. Không chép mã.
- [masoodkaramoozian/ifc-agent-tools](https://github.com/masoodkaramoozian/ifc-agent-tools), [smartaec/ifcMCP](https://github.com/smartaec/ifcMCP):
  chỉ học cách chia công cụ MCP cho IFC. Không chép mã.

## Thư viện dùng khi chạy

pypdfium2 (Apache-2.0 hoặc BSD-3-Clause; PDFium: BSD-3-Clause), ezdxf (MIT), openpyxl (MIT), Pillow (MIT-CMU),
MCP Python SDK (MIT), IfcOpenShell (LGPL-3.0, phần tùy chọn `[ifc]`, cài riêng, không đóng gói kèm).
