---
name: truy-vet-nguon-so-lieu
description: Truy vết mỗi con số trong bảng khối lượng về nguồn (bản vẽ, trang, tọa độ, tỷ lệ, tệp DXF/IFC, người đo, thời điểm). Dùng khi người dùng hỏi "số này lấy từ đâu", "ai đo phép đo này", "bản vẽ đổi thì khối lượng nào bị ảnh hưởng", "khôi phục phép đo đã xóa".
---

# Truy vết nguồn số liệu

> Việt hóa và điều chỉnh từ skill `data-lineage-tracker` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/2.6-Data-Quality-Validation/data-lineage-tracker/SKILL.md

## Ý chính giữ lại từ bản gốc

- Mỗi số liệu cần biết: đến từ nguồn nào, qua bước biến đổi nào, ai làm, lúc nào; dùng mã băm để phát hiện nguồn đã đổi.
- Truy ngược (số này từ đâu) và truy xuôi (nguồn đổi thì số nào bị ảnh hưởng).

## Cách repo này lưu nguồn

| Câu hỏi | Nơi trả lời |
|---|---|
| Số của dòng Excel lấy từ đâu | Cột Ghi chú, nguồn: tên bản vẽ, trang, mã phép đo (pdN) |
| Cách tính | Cột Diễn giải; `liet_ke_phep_do(kem_toa_do=true)` cho tọa độ |
| Tỷ lệ dùng | `du-an.json` > ban_ve > trang > ty_le (cách hiệu chỉnh, hai điểm, khoảng cách, thời điểm, nguồn mcp hoặc web); sheet Nguon của Excel |
| Ai thêm, sửa | Trường `nguon` (mcp: Claude, web: người đo trên giao diện), `tao_luc`, `sua_luc`; mục `lich_su` |
| Phép đo đã xóa | Mục `da_xoa` trong du-an.json (bản đầy đủ), và `_backup/du-an_yymmdd-HHMM.json` |
| Tệp DXF, IFC đã đổi chưa | `bam_sha256` của phép đo loại tep; `kiem_tra_du_an` báo `tep_nguon_da_doi` |
| Bản vẽ PDF đổi | `bam_sha256` của bản vẽ; bản mới thêm thành bản vẽ mới, đo lại, so sánh |

## Quy trình

1. Hỏi số nào: `liet_ke_phep_do(hang_muc=...)`, trích `dien_giai`, bản vẽ, trang.
2. Cần cho người dùng thấy: `xem_trang` có lớp phủ, cắt vùng quanh phép đo.
3. Truy xuôi khi bản vẽ đổi: liệt kê phép đo của bản vẽ cũ (`liet_ke_phep_do(ban_ve=...)`), các hạng mục bị ảnh hưởng, đề xuất đo lại trên bản mới.
4. Khôi phục phép đo đã xóa: đọc mục `da_xoa`, thêm lại bằng `them_phep_do` với cùng thông số khi người dùng đồng ý.
