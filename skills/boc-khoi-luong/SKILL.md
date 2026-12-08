---
name: boc-khoi-luong
description: Bóc khối lượng xây dựng từ bản vẽ PDF, DXF, mô hình IFC bằng MCP boc-khoi-luong, ra bảng khối lượng Excel chuẩn Việt Nam (STT, mã hiệu, tên công tác, đơn vị, diễn giải, khối lượng). Dùng khi người dùng nói "bóc khối lượng", "đo bản vẽ", "tính diện tích sàn, chiều dài tường trên PDF", "lập bảng khối lượng", "xuất Excel khối lượng", "đếm cột, cửa trên bản vẽ".
---

# Bóc khối lượng với MCP boc-khoi-luong

Skill này hướng dẫn Claude dùng các công cụ của MCP `boc-khoi-luong` đúng thứ tự, đúng cách làm của kỹ sư dự toán Việt Nam.

## Nguyên tắc không được bỏ

1. **AI chọn việc, code tính.** Claude chọn bản vẽ, vị trí đo, hạng mục. Mọi chiều dài, diện tích, thể tích, tổng cộng, đổi đơn vị lấy từ kết quả công cụ (`khoi_luong`, `hien_thi`). Không tự nhẩm, không tự cộng, không làm tròn lại.
2. **Tỷ lệ trước, đo sau.** Trang chưa hiệu chỉnh tỷ lệ thì chưa có số. Hiệu chỉnh bằng hai điểm của một kích thước ghi trên bản vẽ. Chi tiết phóng to (1:20, 1:10) có tỷ lệ riêng.
3. **Không bịa mã hiệu, đơn giá, hao hụt.** Mã hiệu do người dùng cung cấp (tệp `ma-cong-tac-mau.csv` trong dự án là mẫu để họ tự điền). Chỗ thiếu ghi `[Chờ bổ sung]`.
4. **Ghi xong đọc lại.** Sau mỗi lần thêm phép đo, gọi `xem_trang` có lớp phủ hoặc `liet_ke_phep_do` để kiểm.
5. **Xóa phải hỏi.** `xoa_phep_do` mặc định xem trước; chỉ `xac_nhan=true` khi người dùng đồng ý rõ.
6. **Không chắc vị trí thì nhờ người đo.** Mở `mo_giao_dien_do` để kỹ sư đo bằng chuột; Claude đọc lại kết quả.

## Quy trình chuẩn

```text
kiem_tra_moi_truong
tao_du_an (hoặc mo_du_an)
them_ban_ve  ->  thong_tin_ban_ve  ->  doc_chu_trang(tu_khoa = kích thước, "1:100")
hieu_chinh_ty_le (cach=hai_diem, hai đầu đường kích thước, khoang_cach_m)
them_hang_muc (tên công tác, đơn vị; mã hiệu nếu người dùng đưa)
them_phep_do / mo_giao_dien_do (người đo)  ->  xem_trang (kiểm lớp phủ)
tong_hop_khoi_luong  ->  kiem_tra_du_an  ->  báo lỗi, cảnh báo cho người dùng
xuat_excel  ->  báo đường dẫn tệp
```

## Bóc tự động (PDF xuất từ CAD)

Bản vẽ PDF xuất thẳng từ CAD thì nên chạy phần tự động trước, đo tay sau cho phần còn thiếu:

```text
muc_luc_ban_ve                          biết trang nào là mặt bằng nào, trang nào là bản scan
tu_doc_ty_le (từng trang)               "ap_dung": hỏi người dùng rồi gọi lại ap_dung=true
                                        "hoi": đưa các lựa chọn cho người dùng chọn, KHÔNG tự chọn
dem_ky_hieu                             đếm theo bảng chú thích (điện, nước, thiết bị)
dem_cua  +  doc_bang("thống kê cửa")    đối chiếu số cửa đếm được với bảng; lệch thì báo cả hai số
tim_phong(tat_ca=true)                  diện tích phòng, so với diện tích ghi trên bản vẽ
vat_lieu_san                            diện tích sàn theo mã vật liệu
xem_trang (lớp phủ: cam = đề xuất, xám = nghi ngờ)  ->  mo_giao_dien_do để người dùng soát
duyet_de_xuat / bo_de_xuat              chỉ xac_nhan=true khi người dùng đồng ý rõ
```

- Kết quả tự động là **đề xuất chờ duyệt**, chưa vào bảng khối lượng. Báo người dùng: số đếm, số điểm nghi ngờ, độ tin cậy, đề xuất nào lệch diện tích ghi.
- Điểm nghi ngờ (xám) không được đếm. Nhắc người dùng xem từng điểm nghi ngờ trước khi duyệt.
- Bản scan, chú thích vẽ khác cỡ, cửa không vẽ cung: tự động không làm được, chuyển sang `dem_giong_mau` (kéo khung quanh một ký hiệu trên mặt bằng) hoặc đo tay.
- Khi duyệt, gắn hạng mục (`hang_muc`) để số vào đúng dòng công tác.

## Chọn loại phép đo

| Công tác | Đơn vị | Loại phép đo | Ghi chú |
|---|---|---|---|
| Bê tông sàn, móng băng, giằng | m3 | `the_tich` (đa giác x chiều dày) hoặc `dai` + `chieu_cao` + `day` | chiều dày, chiều cao tính bằng mét |
| Xây tường | m3 | `dai` + `chieu_cao` + `day`, `tru` cửa | trừ cửa theo kích thước thông thủy |
| Trát, sơn tường | m2 | `dai` + `chieu_cao`, `he_so=2` nếu hai mặt, `tru` cửa | |
| Lát nền, trần | m2 | `dien_tich`, `lo_mo` cho phần không lát | đo theo mép trong tường |
| Ván khuôn | m2 hoặc 100m2 | `dai` (chu vi) + `chieu_cao` | hạng mục 100m2 thì code tự chia 100 |
| Cột, cọc, thiết bị, cửa | cái, bộ | `dem` | |
| Cốt thép | kg, tấn | không đo trên mặt bằng | lấy từ bảng thống kê thép của bản vẽ kết cấu |

Tọa độ điểm là pixel của ảnh trang ở DPI của bản vẽ. Lấy vị trí ký hiệu, kích thước bằng `doc_chu_trang` với `tu_khoa`; xem ảnh bằng `xem_trang` (có thể cắt `vung` để phóng to). Ảnh trả về có thể đã thu nhỏ: đổi tọa độ theo hướng dẫn đi kèm ảnh.

## DXF và IFC

- `boc_dxf`: tổng chiều dài, diện tích hình kín theo layer, đếm block. Bản vẽ không ghi đơn vị thì hỏi người dùng (mm, cm, m), không đoán. DWG cần lưu sang DXF.
- `boc_ifc`: khối lượng theo loại cấu kiện, tầng, vật liệu từ Qto. Thiếu Qto thì báo người dùng xuất lại IFC kèm base quantities.
- `gan_khoi_luong_tu_tep`: ghi số DXF, IFC vào hạng mục; code tính lại từ tệp và lưu bản băm để phát hiện tệp đổi.

## Báo cáo cho người dùng

- Trích đúng `hien_thi` của công cụ, kèm nguồn (bản vẽ, trang, mã phép đo).
- Nêu rõ các mục `kiem_tra_du_an` trả về: lỗi phải sửa, cảnh báo nên xem, nhắc (mã hiệu thiếu).
- Kết thúc bằng đường dẫn tệp Excel và nhắc kỹ sư điền mã hiệu, đơn giá, duyệt trước khi dùng.

## Skill liên quan

`doc-ban-ve`, `boc-tu-cad`, `boc-khoi-luong-ifc`, `cong-tac-lien-quan`, `kiem-tra-du-lieu-khoi-luong`, `bao-cao-khoi-luong`, `lap-du-toan-nhap`, `truy-vet-nguon-so-lieu`.
