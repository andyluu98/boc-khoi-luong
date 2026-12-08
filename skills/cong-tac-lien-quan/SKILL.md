---
name: cong-tac-lien-quan
description: Gợi ý các công tác đi kèm để không sót khi bóc khối lượng (bê tông kéo theo ván khuôn, cốt thép; xây kéo theo trát, sơn; lát nền kéo theo láng, chống thấm). Dùng khi người dùng hỏi "còn thiếu công tác nào", "bóc đủ chưa", "lập danh mục công tác cho hạng mục này".
---

# Công tác liên quan: bóc không sót

> Việt hóa và điều chỉnh từ skill `cwicr-takeoff-helper` của DataDrivenConstruction (giấy phép MIT, xem NOTICE.md).
> Nguồn: https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction/blob/main/1_DDC_Toolkit/CWICR-Database/cwicr-takeoff-helper/SKILL.md

## Ý chính giữ lại từ bản gốc

- Mỗi công tác chính thường kéo theo các công tác phụ; gợi ý danh sách liên quan giúp bóc đủ phạm vi.
- Tính từ kích thước phải ghi rõ cách tính để người khác kiểm lại.

## Điều chỉnh cho Việt Nam

Bản gốc có bảng hệ số hao hụt cố định và quy đổi đơn vị Mỹ. Bản Việt hóa **bỏ toàn bộ hệ số**: hao hụt, định mức theo tài liệu đơn vị áp dụng, ghi `[Chờ bổ sung]`. Chỉ giữ phần danh mục công tác liên quan, viết lại theo cách chia công tác quen dùng ở Việt Nam:

| Công tác chính | Công tác liên quan cần hỏi hoặc bóc |
|---|---|
| Đào đất móng | Lấp đất, vận chuyển đất thừa, bê tông lót |
| Bê tông móng, cột, dầm, sàn | Ván khuôn (diện tích tiếp xúc), cốt thép (theo bảng thống kê thép), bảo dưỡng |
| Xây tường | Trát trong, trát ngoài, lanh tô, bả, sơn |
| Lát nền | Láng vữa lót, chống thấm (khu vệ sinh, ban công), len chân tường |
| Ốp tường | Chống thấm khu ướt, keo, nẹp |
| Trần | Khung xương, sơn trần |
| Mái | Xà gồ, lợp, chống thấm, máng, ống thoát nước mái |
| Cửa | Khuôn, phụ kiện, sơn hoặc hoàn thiện khuôn |

## Quy trình với MCP boc-khoi-luong

1. `mo_du_an` để xem danh sách hạng mục hiện có.
2. Đối chiếu bảng trên, liệt kê công tác liên quan còn thiếu, **hỏi người dùng** công tác nào thuộc phạm vi hồ sơ. Không tự thêm hạng mục khi chưa được đồng ý.
3. Người dùng đồng ý: `them_hang_muc` (mã hiệu để trống nếu chưa có), rồi đo bằng `them_phep_do` hoặc giao diện đo.
4. Ván khuôn đo theo diện tích tiếp xúc (chu vi x chiều cao cho cột, đáy và thành cho dầm), không suy từ thể tích bê tông.
