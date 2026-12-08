---
name: boc-khoi-luong-ifc
description: Bóc khối lượng từ mô hình BIM dạng IFC (xuất từ Revit, Tekla, ArchiCAD) theo loại cấu kiện, tầng, vật liệu bằng công cụ boc_ifc. Dùng khi người dùng đưa tệp .ifc và hỏi khối lượng bê tông, tường, sàn, cột, dầm, móng.
---

# Bóc khối lượng từ IFC

> Việt hóa và điều chỉnh từ skill `ifc-qto-extraction` và `ifc-data-extraction` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/1_DDC_Toolkit/BIM-Analysis/ifc-qto-extraction/SKILL.md và https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/5_DDC_Innovative/ifc-data-extraction/SKILL.md

## Ý chính giữ lại từ bản gốc

- Khối lượng trong IFC nằm ở bộ khối lượng (Quantity Set) gắn với từng cấu kiện: `Qto_WallBaseQuantities`, `Qto_SlabBaseQuantities`, `Qto_ColumnBaseQuantities`, `Qto_BeamBaseQuantities`, `Qto_FootingBaseQuantities`, hoặc bộ chung `BaseQuantities`.
- Nhóm theo loại cấu kiện, tầng (IfcBuildingStorey), vật liệu để ra bảng tổng hợp.
- Thực hành tốt: mô hình phải gán tầng, loại, vật liệu nhất quán; kiểm đơn vị mô hình; chạy lại sau mỗi lần sửa thiết kế; đối chiếu vài cấu kiện bằng tay.

## Điều chỉnh cho Việt Nam và cho repo này

- Dùng công cụ `boc_ifc` (IfcOpenShell chạy trên máy, chỉ đọc). Cần cài tùy chọn `[ifc]`.
- Ưu tiên số tịnh (NetVolume, NetSideArea) rồi mới đến số toàn phần (Gross). Kết quả ghi rõ tên trường đã dùng trong `nguon_khoi_luong_da_dung`.
- Đơn vị đổi theo đơn vị khai báo trong mô hình sang m, m2, m3.
- Bản gốc có công thức ước lượng nhanh (ván khuôn theo thể tích bê tông, thép theo kg/m3). Bản Việt hóa **không dùng**: ván khuôn đo theo diện tích tiếp xúc, cốt thép lấy từ bảng thống kê thép.
- Cấu kiện không có Qto: báo danh sách (`cau_kien_khong_co_qto`), đề nghị người dùng xuất lại IFC kèm base quantities (Revit: IFC Export, tùy chọn Export base quantities). Không tự tính từ hình học.

## Quy trình

1. `boc_ifc(tep, loai=["IfcFooting", "IfcColumn", "IfcBeam", "IfcSlab", "IfcWall"])`.
2. Đọc `theo_loai_tang_vat_lieu`; báo người dùng theo bảng: loại, tầng, vật liệu, số lượng, thể tích, diện tích.
3. Đọc `canh_bao` và `cau_kien_khong_co_qto`; báo rõ phần còn thiếu.
4. Cần đưa vào bảng khối lượng: tạo hạng mục (`them_hang_muc`), rồi `gan_khoi_luong_tu_tep(chi_so="the_tich", loai_ifc=..., tang=..., vat_lieu=...)`. Code lấy lại số từ tệp, AI không nhập số.
5. Ghi chú trong báo cáo: phần giao nhau giữa dầm, sàn, cột phụ thuộc cách phần mềm xuất IFC; đối chiếu bản vẽ trước khi dùng cho hợp đồng.
