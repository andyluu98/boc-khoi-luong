---
name: boc-tu-cad
description: Bóc khối lượng từ bản vẽ CAD dạng DXF theo layer và block: chiều dài tường, ống, dầm; diện tích hình kín; đếm cột, thiết bị. Dùng khi người dùng đưa tệp .dxf (hoặc .dwg cần lưu sang DXF) và muốn tổng hợp theo layer.
---

# Bóc khối lượng từ DXF theo layer

> Việt hóa và điều chỉnh từ skill `cad-to-data` và `dwg-to-excel` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/2_DDC_Book/2.4-PDF-CAD-to-Data/cad-to-data/SKILL.md và https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/1_DDC_Toolkit/CAD-Converters/dwg-to-excel/SKILL.md

## Ý chính giữ lại từ bản gốc

- Chuyển bản vẽ CAD thành dữ liệu có cấu trúc: mỗi đối tượng có loại, layer, kích thước; từ đó gom theo layer, theo block để ra khối lượng.
- Chất lượng kết quả phụ thuộc vào kỷ luật layer của người vẽ: mỗi loại cấu kiện một layer, block đặt tên rõ.

## Điều chỉnh cho Việt Nam và cho repo này

- Công cụ chuyển đổi của DDC (DwgExporter, chạy tệp .exe riêng) **không dùng**. Repo này đọc DXF bằng thư viện ezdxf trên máy, chỉ đọc.
- DWG: nhờ người dùng mở AutoCAD và lưu sang DXF (Save As, chọn DXF).
- Đơn vị: lấy từ biến `$INSUNITS`. Bản vẽ Việt Nam thường vẽ theo mm nhưng nhiều tệp không ghi đơn vị: **hỏi người dùng**, rồi truyền `don_vi="mm"`. Không đoán.
- Đặt tên layer thường gặp: TUONG, COT, DAM, SAN, CUA, ONG-CAP, ONG-THOAT; nhưng mỗi đơn vị một kiểu, luôn đọc `danh_sach_layer` trước.

## Quy trình

1. `boc_dxf(tep)` không lọc: xem `danh_sach_layer`, `theo_layer`, `tong_block_theo_ten`, `don_vi_ban_ve`.
2. Hỏi người dùng layer nào ứng với công tác nào (ví dụ layer TUONG-220 là tường xây 220). Không tự gán khi tên layer mơ hồ.
3. `boc_dxf(tep, layer=[...])` để lấy số của các layer đã chọn.
4. Đưa vào bảng khối lượng: `them_hang_muc`, rồi `gan_khoi_luong_tu_tep(chi_so="dai" | "dien_tich" | "so_block", layer=..., ten_block=...)`.
5. Chiều dài tường trên layer là chiều dài nét vẽ: tường vẽ hai nét thì tổng dài gấp đôi chiều dài tường. Báo người dùng và dùng `he_so=0.5` khi họ xác nhận vẽ hai nét.

## Giới hạn cần báo

- Chỉ đọc không gian Model; block lồng không bung; HATCH, REGION chưa tính diện tích.
- Đường chồng nhau bị cộng hai lần. Nên kiểm bằng lệnh OVERKILL trong AutoCAD trước.
