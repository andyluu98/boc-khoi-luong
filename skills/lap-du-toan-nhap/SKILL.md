---
name: lap-du-toan-nhap
description: Chuyển bảng khối lượng thành dự toán nháp có cột đơn giá, thành tiền bằng công thức, chờ kỹ sư điền đơn giá theo định mức và giá địa phương. Dùng khi người dùng hỏi "lập dự toán từ khối lượng", "thêm đơn giá vào bảng khối lượng", "tính thành tiền".
---

# Dự toán nháp từ bảng khối lượng

> Việt hóa và điều chỉnh từ skill `estimate-builder` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/3.1-Cost-Estimation/estimate-builder/SKILL.md

## Ý chính giữ lại từ bản gốc

- Dự toán gồm các dòng công tác có khối lượng, đơn giá, thành tiền; tổng hợp theo nhóm; kiểm tra dòng thiếu giá trước khi chốt.
- Thành tiền là phép tính, không phải số gõ tay.

## Điều chỉnh cho Việt Nam

- Cơ cấu chi phí (chi phí trực tiếp, chung, thu nhập chịu thuế tính trước, thuế) và phương pháp lập theo quy định hiện hành của Việt Nam; skill này **không** đưa tỷ lệ phần trăm nào. Bản gốc có tỷ lệ chi phí chung, lợi nhuận kiểu Mỹ: bỏ.
- Đơn giá do kỹ sư nhập từ bộ đơn giá, báo giá mà đơn vị áp dụng. Thiếu thì để `[Chờ bổ sung]`.
- Bảng Excel do `xuat_excel` tạo đã có cột Đơn giá (tô vàng, ghi `[Chờ bổ sung]`) và Thành tiền là công thức `=IF(ISNUMBER(G),F*G,"[Chờ bổ sung]")`. Người dùng điền đơn giá là thành tiền tự ra.

## Quy trình

1. `kiem_tra_du_an`, rồi `xuat_excel`.
2. Nhắc người dùng: điền Mã hiệu (cột B) và Đơn giá (cột G) trong sheet BangKhoiLuong; sheet TongHop tự cập nhật.
3. Người dùng đưa đơn giá trong chat: chỉ ghi vào Excel khi họ yêu cầu, ghi nguồn đơn giá vào cột Ghi chú ("theo anh chị cung cấp ngày dd/mm").
4. Báo cáo: các dòng còn `[Chờ bổ sung]`; tổng thành tiền chỉ cộng dòng đã có đơn giá (ghi rõ điều này).

## Không làm

- Không tự tra, tự đặt đơn giá, định mức, tỷ lệ chi phí.
- Không gọi dự toán nháp là dự toán chính thức.
