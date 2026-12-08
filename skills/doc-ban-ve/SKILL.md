---
name: doc-ban-ve
description: Đọc bản vẽ PDF để chuẩn bị bóc khối lượng: khung tên, tỷ lệ, ký hiệu, kích thước, bảng thống kê, ghi chú. Dùng khi người dùng đưa bản vẽ PDF và hỏi "bản vẽ này tỷ lệ bao nhiêu", "có những ký hiệu cửa nào", "tìm kích thước để hiệu chỉnh tỷ lệ", "đọc bảng thống kê trên bản vẽ".
---

# Đọc bản vẽ PDF trước khi đo

> Việt hóa và điều chỉnh từ skill `drawing-analyzer` và `pdf-to-structured` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/2.4-PDF-CAD-to-Data/drawing-analyzer/SKILL.md và https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/2.4-PDF-CAD-to-Data/pdf-to-structured/SKILL.md

## Ý chính giữ lại từ bản gốc

- Một tờ bản vẽ gồm: khung tên (tên công trình, số hiệu bản vẽ, tỷ lệ, ngày, lần sửa, người vẽ, người kiểm), kích thước, ký hiệu (cửa, phòng, trục), ghi chú, bảng thống kê.
- Tách chữ theo trang rồi nhận dạng bằng mẫu: tỷ lệ, ký hiệu trục, ký hiệu cửa, cao độ.
- Kiểm chất lượng hồ sơ: thiếu tỷ lệ, thiếu số hiệu bản vẽ, ghi "không theo tỷ lệ" (NTS) là các lỗi cần báo trước khi đo.

## Điều chỉnh cho Việt Nam

- Tỷ lệ ghi dạng "TL 1:100", "TỶ LỆ 1/50"; kích thước ghi bằng mm (6000, 3300); cao độ dạng "+3.300", "±0.000"; trục ký hiệu số (1, 2, 3) và chữ (A, B, C).
- Ký hiệu cửa thường gặp: D1, D2 (cửa đi), S1, S2 (cửa sổ), kèm bảng thống kê cửa.
- Bản vẽ kết cấu có bảng thống kê cốt thép: khối lượng thép lấy ở đây, không đo trên mặt bằng.
- Bản gốc dùng mẫu tỷ lệ kiểu Mỹ (1/4" = 1'-0"): không áp dụng.

## Quy trình với MCP boc-khoi-luong

1. `thong_tin_ban_ve`: khổ giấy, số trang, `ty_le_ghi_trong_chu` (gợi ý), trang có lớp chữ hay là bản scan.
2. `doc_chu_trang`: đọc khung tên, ghi chú; `tu_khoa` để lấy vị trí (pixel) của kích thước tổng, ký hiệu cửa, tên phòng.
3. `xem_trang` với `vung` để nhìn kỹ một khu vực (khung tên, đường kích thước).
4. Chọn kích thước dài nhất, rõ nhất (kích thước tổng giữa hai trục) để hiệu chỉnh: `hieu_chinh_ty_le(cach="hai_diem")`. Hai điểm là hai vạch giới hạn của đường kích thước, không phải vị trí con chữ.
5. So `tuong_duong` trả về với tỷ lệ ghi trên khung tên. Lệch quá 2% thì báo người dùng (PDF in không đúng khổ, hoặc chọn nhầm điểm).
6. Trang là bản scan (không có lớp chữ): đọc bằng ảnh; mọi số đọc từ ảnh ghi `Cần xác nhận lại` và nhờ người dùng xác nhận.

## Không làm

- Không suy tỷ lệ từ cảm giác nhìn ảnh. Không dùng tỷ lệ mặt bằng cho chi tiết phóng to.
- Không chép số đọc từ ảnh vào bảng khối lượng khi người dùng chưa xác nhận.
