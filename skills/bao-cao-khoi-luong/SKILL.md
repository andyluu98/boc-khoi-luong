---
name: bao-cao-khoi-luong
description: Lập bảng tổng hợp khối lượng (QTO) theo hạng mục, tầng, vật liệu và trình bày theo mẫu bảng khối lượng Việt Nam. Dùng khi người dùng muốn "tổng hợp khối lượng", "bảng khối lượng theo hạng mục", "so sánh khối lượng thiết kế với thực tế", "xuất bảng khối lượng".
---

# Báo cáo khối lượng (QTO) theo cách trình bày Việt Nam

> Việt hóa và điều chỉnh từ skill `qto-report` và `bim-qto` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/3.2-QTO-Auto-Estimates/qto-report/SKILL.md và https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/3.2-QTO-Auto-Estimates/bim-qto/SKILL.md

## Ý chính giữ lại từ bản gốc

- Bóc khối lượng là bước gom dữ liệu theo thuộc tính (loại cấu kiện, tầng, vật liệu) rồi cộng thể tích, diện tích, chiều dài, số lượng.
- Một bảng khối lượng tốt có nhiều cấp: tổng theo hạng mục, chi tiết theo tầng hoặc vị trí, và dòng diễn giải truy được về nguồn.
- So sánh hai lần bóc (thiết kế và thực tế, hoặc hai phiên bản bản vẽ) theo cùng nhóm để thấy chênh lệch.

## Điều chỉnh cho Việt Nam

- Cột bảng: STT, Mã hiệu, Tên công tác, Đơn vị, Diễn giải, Khối lượng, Đơn giá, Thành tiền, Ghi chú. Đây là bố cục mà `xuat_excel` của MCP boc-khoi-luong tạo sẵn.
- Đơn vị: m, m2, m3, 100m2, 100m3, cái, bộ, kg, tấn. Bản gốc có đơn vị Mỹ (sf, cy, lf): không dùng.
- Bản gốc có ví dụ gán đơn giá, hệ số hao hụt cố định trong code. Bản Việt hóa **bỏ phần này**: đơn giá, hao hụt theo định mức và đơn giá do đơn vị áp dụng, ghi `[Chờ bổ sung]` cho tới khi kỹ sư điền.
- Diễn giải ghi rõ cách tính (ví dụ "S = 24,74 m2 x cao 0,120 m") và nguồn (bản vẽ, trang, mã phép đo).

## Quy trình với MCP boc-khoi-luong

1. `tong_hop_khoi_luong`: lấy khối lượng theo hạng mục (đã đổi sang đơn vị hạng mục). Không tự cộng lại.
2. Muốn nhóm theo tầng hoặc khu vực: đặt `nhom` cho hạng mục (Móng, Tầng 1, Tầng 2...) bằng `them_hang_muc` hoặc `sua_hang_muc`; Excel gom dòng theo nhóm.
3. `kiem_tra_du_an` trước khi xuất; báo người dùng mọi lỗi.
4. `xuat_excel`: tệp `NN_bang-khoi-luong-<du-an>.xlsx`, không ghi đè tệp cũ.
5. So sánh hai lần bóc: xuất hai tệp Excel (trước và sau khi sửa bản vẽ), đối chiếu sheet TongHop theo mã hạng mục; chênh lệch tính bằng công thức Excel, không nhẩm.

## Không làm

- Không gán đơn giá, hệ số hao hụt, mã hiệu tự nghĩ ra.
- Không làm tròn khối lượng trước khi cộng; chỉ làm tròn khi hiển thị.
