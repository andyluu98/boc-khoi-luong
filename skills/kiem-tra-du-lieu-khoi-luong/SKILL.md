---
name: kiem-tra-du-lieu-khoi-luong
description: Soát chất lượng dữ liệu bóc khối lượng trước khi xuất: thiếu tỷ lệ, hạng mục trống, phép đo chưa gắn hạng mục, đơn vị lệch, đa giác tự cắt, số bất thường, tệp nguồn đã đổi. Dùng khi người dùng hỏi "kiểm tra lại khối lượng", "soát bảng khối lượng", "có số nào bất thường không".
---

# Kiểm tra dữ liệu khối lượng

> Việt hóa và điều chỉnh từ skill `data-quality-check` và `data-anomaly-detector` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/2.6-Data-Quality-Validation/data-quality-check/SKILL.md và https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/2.6-Data-Quality-Validation/data-anomaly-detector/SKILL.md

## Ý chính giữ lại từ bản gốc

Năm tiêu chí chất lượng dữ liệu, áp vào bóc khối lượng:

| Tiêu chí | Trong bóc khối lượng |
|---|---|
| Đầy đủ | Mọi trang có phép đo đều đã hiệu chỉnh tỷ lệ; mọi hạng mục có phép đo; mọi phép đo có hạng mục; mã hiệu đã điền |
| Chính xác | Đa giác không tự cắt; chiều cao, độ dày trong khoảng hợp lý; khối lượng dương |
| Nhất quán | Đơn vị phép đo khớp đơn vị hạng mục (m2 không cộng vào hạng mục m3) |
| Hợp lệ | Tọa độ nằm trong trang; tệp nguồn còn tồn tại |
| Kịp thời | Tệp DXF, IFC chưa đổi sau khi lấy số (so bản băm) |

Phát hiện bất thường theo thống kê: giá trị lệch xa trung vị của nhóm cùng loại là dấu hiệu nhập sai.

## Điều chỉnh cho repo này

- Mọi phép kiểm chạy bằng code trong `kiem_tra_du_an`; Claude không tự đánh giá bằng mắt rồi kết luận "đúng".
- Ngưỡng bất thường: phép đo lớn hơn 10 lần trung vị của hạng mục (khi hạng mục có từ 4 phép đo); diện tích gần bằng cả tờ giấy; chiều cao ngoài 0,01 đến 30 m; độ dày ngoài 0,005 đến 3 m (thường do nhập mm thành m).
- Bản gốc có kiểm chi phí, tiến độ, năng suất: không thuộc phạm vi bóc khối lượng nên bỏ.

## Quy trình

1. `kiem_tra_du_an`: đọc `loi` (phải sửa), `canh_bao` (nên xem), `nhac` (thông tin thiếu).
2. Với từng lỗi: chỉ ra phép đo, bản vẽ, trang; gọi `xem_trang` vùng quanh phép đo để người dùng thấy.
3. Đề xuất cách sửa (sửa điểm, đổi đơn vị hạng mục, gắn hạng mục), chờ người dùng đồng ý rồi dùng `sua_phep_do`, `sua_hang_muc`.
4. Chạy lại `kiem_tra_du_an` tới khi `dat = true`, rồi mới `xuat_excel`.
5. Cảnh báo "số bất thường" không chắc là sai: hỏi người dùng, không tự xóa.
