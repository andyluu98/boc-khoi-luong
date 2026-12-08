# boc-khoi-luong

Công cụ **bóc khối lượng xây dựng chạy trên máy**, để **Claude** (hoặc AI khác hỗ trợ MCP) điều khiển và ra **bảng khối lượng Excel theo cách trình bày Việt Nam**.

| Phần | Làm gì |
|---|---|
| **Đo trên bản vẽ PDF** | Hiệu chỉnh tỷ lệ từng trang, đo dài, diện tích, thể tích (diện tích x chiều cao), đếm; trừ lỗ mở, trừ cửa theo kích thước; hệ số |
| **Giao diện đo** | Trang web chạy trên máy (chỉ 127.0.0.1, không cần Internet): xem bản vẽ, phóng to, vẽ đường, đa giác, điểm đếm bằng chuột |
| **Bóc tự động** | Đọc nét vẽ của PDF xuất từ CAD: tự đọc tỷ lệ, đếm ký hiệu theo chú thích, diện tích phòng, đếm cửa, vật liệu sàn, đọc bảng thống kê. Kết quả là đề xuất chờ người duyệt |
| **Đọc DXF, IFC** | Tổng chiều dài, diện tích theo layer, đếm block (DXF); khối lượng theo loại cấu kiện, tầng, vật liệu từ Qto (IFC) |
| **Xuất Excel** | STT, Mã hiệu, Tên công tác, Đơn vị, Diễn giải, Khối lượng (công thức SUM sống), Đơn giá, Thành tiền, Ghi chú, nguồn; sheet tổng hợp; Times New Roman |
| **MCP + skill** | 32 công cụ tiếng Việt; 9 skill hướng dẫn Claude bóc khối lượng đúng quy trình |

Nguyên tắc xuyên suốt: **AI chọn việc, code tính.** Claude chọn bản vẽ, vị trí đo, hạng mục; mọi con số do code tính từ tọa độ và tỷ lệ. Mã hiệu định mức, đơn giá không bao giờ tự điền: chỗ thiếu ghi `[Chờ bổ sung]`.

> **Trạng thái: bản thử 0.2.0.** Đã chạy kiểm thử tự động (210 phép thử, gồm bộ bản vẽ mẫu có đáp án cho phần bóc tự động) và chạy thử giao diện đo trên bản vẽ mẫu tự tạo. Chưa chạy trên hồ sơ công trình thật: hãy thử trên bản sao bản vẽ trước. Gặp lỗi xin mở [Issue](https://github.com/andyluu98/boc-khoi-luong/issues).

---

## Mục lục

1. [Cách hoạt động](#1-cách-hoạt-động)
2. [Yêu cầu](#2-yêu-cầu)
3. [Cài đặt](#3-cài-đặt)
4. [Quy trình bóc khối lượng cho học viên](#4-quy-trình-bóc-khối-lượng-cho-học-viên)
5. [Câu lệnh mẫu cho Claude](#5-câu-lệnh-mẫu-cho-claude)
6. [Giao diện đo](#6-giao-diện-đo)
7. [Bóc tự động](#7-bóc-tự-động)
8. [Danh sách công cụ MCP](#8-danh-sách-công-cụ-mcp)
9. [Skill tiếng Việt](#9-skill-tiếng-việt)
10. [Dữ liệu dự án và tệp Excel](#10-dữ-liệu-dự-án-và-tệp-excel)
11. [An toàn và dữ liệu](#11-an-toàn-và-dữ-liệu)
12. [Xử lý lỗi](#12-xử-lý-lỗi)
13. [Gỡ cài đặt](#13-gỡ-cài-đặt)
14. [Phát triển](#14-phát-triển)
15. [Nguồn tham khảo và giấy phép](#15-nguồn-tham-khảo-và-giấy-phép)

---

## 1. Cách hoạt động

```text
            Claude Code / Claude Desktop / Cursor ...
                 │  (MCP qua stdio, chạy trên máy)            Trình duyệt của bạn
                 ▼                                                   │
        boc-khoi-luong (Python)  ──── mo_giao_dien_do ────►  http://127.0.0.1:<cổng>
          │      │      │      │                                     │ đo bằng chuột
          │      │      │      └── openpyxl  ──► NN_bang-khoi-luong-<du-an>.xlsx
          │      │      └───────── IfcOpenShell ◄── mô hình .ifc (tùy chọn)
          │      └──────────────── ezdxf ◄──────── bản vẽ .dxf
          └─────────────────────── pypdfium2 ◄──── bản vẽ .pdf
                         │
                         ▼
           Thư mục dự án: du-an.json (bản vẽ, tỷ lệ, hạng mục, phép đo, lịch sử)
```

- Một **dự án** là một thư mục chứa `du-an.json`. Claude (qua MCP) và giao diện đo (qua trình duyệt) cùng đọc, ghi tệp này; ai sửa trước thì người sau được báo tải lại, không ghi đè lẫn nhau.
- Tọa độ phép đo là **pixel của ảnh trang** xuất ở DPI cố định của bản vẽ (mặc định 150). Tỷ lệ của từng trang đổi pixel sang mét.
- Mỗi con số trong Excel truy được về bản vẽ, trang, mã phép đo và cách tính.

## 2. Yêu cầu

| Thứ | Ghi chú |
|---|---|
| Windows 10, 11 (hoặc macOS, Linux) | Kiểm thử tự động chạy trên Windows và Ubuntu |
| [uv](https://docs.astral.sh/uv/getting-started/installation/) | Trình cài gói Python; tự tải Python 3.10 trở lên nếu máy chưa có |
| Claude Code hoặc Claude Desktop | Hoặc Cursor, VS Code, client MCP khác |
| Bản vẽ PDF dạng vector | Bản scan vẫn đo được nhưng không đọc được chữ |
| (Tùy chọn) tệp DXF | DWG cần lưu sang DXF trong AutoCAD |
| (Tùy chọn) tệp IFC có Qto | Xuất từ Revit, Tekla, ArchiCAD kèm base quantities |

Không cần AutoCAD, Revit hay phần mềm dự toán nào. Không cần Internet khi đo (chỉ cần khi cài lần đầu).

## 3. Cài đặt

### 3.1. Cách nhanh: nhờ Claude cài

Mở Claude Code và dán:

```text
Cài MCP boc-khoi-luong cho tôi theo README ở https://github.com/andyluu98/boc-khoi-luong, mục 3.2.
Kiểm tra máy đã có uv chưa; thiếu thì hướng dẫn tôi từng bước vì tôi không rành terminal.
Cài cả skill (lệnh cai-skill), tạo dự án mẫu ở D:\BocKhoiLuong\nha-mau, rồi nhắc tôi khởi động lại Claude Code.
```

### 3.2. Cách tự làm

Các lệnh chạy trong **PowerShell** (bấm Start, gõ PowerShell).

**Bước 1. Cài uv** (bỏ qua nếu đã có):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Đóng PowerShell, mở cửa sổ mới, kiểm tra: `uv --version`.

**Bước 2. Đăng ký MCP với Claude Code** (cho mọi thư mục):

```powershell
claude mcp add boc-khoi-luong --scope user '--' uvx --from git+https://github.com/andyluu98/boc-khoi-luong boc-khoi-luong
```

Trên PowerShell phải để `'--'` trong ngoặc đơn; trên cmd hoặc bash viết `--` không ngoặc.

Cần đọc **IFC** thì cài kèm tùy chọn `[ifc]` (tải thêm IfcOpenShell, vài chục MB):

```powershell
claude mcp add boc-khoi-luong --scope user '--' uvx --from "boc-khoi-luong[ifc] @ git+https://github.com/andyluu98/boc-khoi-luong" boc-khoi-luong
```

**Claude Desktop:** mở Settings, Developer, Edit Config, thêm vào `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "boc-khoi-luong": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/andyluu98/boc-khoi-luong", "boc-khoi-luong"]
    }
  }
}
```

**Bước 3. Cài skill tiếng Việt** cho Claude Code:

```powershell
uvx --from git+https://github.com/andyluu98/boc-khoi-luong boc-khoi-luong cai-skill
```

Skill được chép vào `%USERPROFILE%\.claude\skills\<tên-skill>`. Bản cũ khác nội dung được **chuyển** vào `Documents\boc-khoi-luong\_backup`, không bị xóa.

**Bước 4. Tạo dự án mẫu để tập** (thư mục cha phải có sẵn):

```powershell
mkdir D:\BocKhoiLuong
uvx --from git+https://github.com/andyluu98/boc-khoi-luong boc-khoi-luong vi-du D:\BocKhoiLuong\nha-mau
```

**Bước 5. Khởi động lại Claude Code**, kiểm tra `claude mcp list` thấy `boc-khoi-luong`, rồi hỏi: *"Kiểm tra môi trường bóc khối lượng"*.

Lệnh dòng lệnh đầy đủ:

| Lệnh | Việc |
|---|---|
| `boc-khoi-luong` | Chạy MCP server (Claude tự gọi, bạn không cần chạy tay) |
| `boc-khoi-luong giao-dien <thư-mục-dự-án>` | Mở giao diện đo, không cần Claude |
| `boc-khoi-luong cai-skill [--chi tên...] [--liet-ke]` | Cài skill cho Claude Code |
| `boc-khoi-luong vi-du <thư-mục-mới>` | Tạo dự án mẫu |

Khi cài bằng `uvx`, thêm `uvx --from git+https://github.com/andyluu98/boc-khoi-luong` ở đầu mỗi lệnh.

## 4. Quy trình bóc khối lượng cho học viên

Ví dụ: bóc bê tông sàn, xây tường, lát nền cho một nhà phố từ bản vẽ PDF `D:\DuAn\NhaPho\KT-01.pdf`.

**Bước 1. Tạo dự án và thêm bản vẽ.**

```text
Tạo dự án bóc khối lượng ở D:\DuAn\NhaPho\boc-khoi-luong, tên "Nhà phố mẫu".
Thêm bản vẽ D:\DuAn\NhaPho\KT-01.pdf, đặt tên "KT-01 Mặt bằng". Cho tôi biết có mấy trang, khổ giấy, tỷ lệ ghi trên bản vẽ.
```

**Bước 2. Hiệu chỉnh tỷ lệ** (bước quan trọng nhất: sai tỷ lệ thì mọi số đều sai).

```text
Trang 1 hiệu chỉnh tỷ lệ bằng đường kích thước tổng giữa trục 1 và trục 5 (ghi 15000).
So với tỷ lệ ghi trên khung tên, lệch bao nhiêu?
```

Hoặc tự làm trên giao diện: bấm **Tỷ lệ 2 điểm**, nhấp hai đầu đường kích thước, nhập `15`. Trang có tỷ lệ khác (chi tiết 1:20) phải hiệu chỉnh riêng.

**Bước 3. Lập danh mục hạng mục.** Mở tệp `ma-cong-tac-mau.csv` trong thư mục dự án, điền mã hiệu theo định mức đơn vị anh chị áp dụng (tệp mẫu chỉ có tên công tác, **không có mã định mức thật**).

```text
Thêm các hạng mục theo tệp ma-cong-tac-mau.csv tôi đã điền: bê tông sàn (m3), xây tường 220 (m3),
trát tường trong (m2), lát nền 600x600 (m2). Nhóm theo Khung và Hoàn thiện.
```

**Bước 4. Đo.** Hai cách, dùng kết hợp:

- Nhờ Claude đo những gì rõ ràng: *"Đo diện tích sàn theo mép ngoài tường bao, dày 0,12 m, gắn hạng mục bê tông sàn. Đo xong xem lại ảnh để kiểm."*
- Tự đo trên giao diện những chỗ cần mắt người: *"Mở giao diện đo cho dự án này."* Claude trả đường dẫn `http://127.0.0.1:...`, mở bằng trình duyệt, chọn hạng mục bên trái, vẽ.

**Bước 5. Tổng hợp và kiểm tra.**

```text
Tổng hợp khối lượng theo hạng mục và chạy kiểm tra dự án. Liệt kê lỗi, cảnh báo; chưa sửa gì khi tôi chưa đồng ý.
```

**Bước 6. Xuất Excel.**

```text
Xuất bảng khối lượng ra Excel vào D:\DuAn\NhaPho\KhoiLuong.
```

Mở tệp Excel, điền **mã hiệu** (cột B) và **đơn giá** (cột G, ô tô vàng). Thành tiền tự tính. Kỹ sư kiểm tra, ký duyệt trước khi dùng.

**Bước 7 (tùy chọn). Đối chiếu DXF, IFC.**

```text
Đọc D:\DuAn\NhaPho\KC-01.dxf, cho tôi danh sách layer và số block. Đếm block COT-220 rồi so với số cột tôi đã đếm trên PDF.
```

## 5. Câu lệnh mẫu cho Claude

1. *"Trong bản vẽ KT-01 trang 2, tìm tất cả ký hiệu D1, D2, S1 và đếm từng loại. Gắn vào hạng mục cửa đi, cửa sổ."*
2. *"Đo chiều dài tường bao tầng 1 theo trục, cao 3,3 m, dày 0,22 m, trừ cửa D1 1,4x2,4 và hai cửa sổ S1 1,2x1,5. Gắn hạng mục xây tường 220."*
3. *"Trát tường trong phòng khách: chu vi mép trong, cao 3,0 m, trừ cửa, hệ số 1. Báo diễn giải cách tính."*
4. *"Lát nền khu vệ sinh tầng 2: đo đa giác theo mép trong, trừ lỗ hộp kỹ thuật 0,6x0,6."*
5. *"Ván khuôn cột tầng 1: 12 cột 220x220, cao 3,3 m. Hạng mục tính theo 100m2."* (Claude đo chu vi một cột, dùng hệ số 12; code tự chia 100.)
6. *"Đọc mô hình D:\DuAn\NhaPho\KC.ifc, tổng thể tích bê tông theo cấu kiện và tầng. Cấu kiện nào thiếu số liệu thì liệt kê."*
7. *"Phép đo pd7 sai hạng mục, chuyển sang lát nền. Phép đo pd9 vẽ nhầm, xem trước rồi xóa khi tôi đồng ý."*
8. *"Kiểm tra dự án lần cuối rồi xuất Excel. Báo tôi các dòng còn [Chờ bổ sung]."*
9. *"Đọc danh mục bản vẽ, tự đọc tỷ lệ từng trang. Trang nào không chắc thì hỏi tôi."*
10. *"Trang điện tầng 1: đếm ký hiệu theo bảng chú thích, báo số đếm và các điểm nghi ngờ để tôi xem trên giao diện."*
11. *"Đếm cửa trên mặt bằng KT-01 rồi so với bảng thống kê cửa. Tìm diện tích tất cả các phòng, phòng nào lệch diện tích ghi thì báo."*
12. *"Xuất Excel kèm sheet dự toán theo bảng đơn giá D:\DuAn\don-gia-2026.xlsx."*

## 6. Giao diện đo

Mở bằng câu *"Mở giao diện đo"* (Claude gọi `mo_giao_dien_do`) hoặc lệnh `boc-khoi-luong giao-dien <thư-mục-dự-án>`.

| Vùng | Nội dung |
|---|---|
| Trái | Danh sách bản vẽ, trang (kèm tình trạng tỷ lệ); hạng mục kèm khối lượng; thêm, sửa, xóa hạng mục |
| Giữa | Thanh công cụ và bản vẽ |
| Phải | Phép đo trên trang (chọn để sửa: tên, hạng mục, chiều cao, dày, hệ số, trừ, ghi chú, xóa); thẻ Tổng hợp; thẻ Kiểm tra |

| Công cụ | Phím | Cách dùng |
|---|---|---|
| Chọn | V | Kéo để di chuyển bản vẽ; nhấp phép đo để chọn; kéo ô vuông để sửa điểm |
| Tỷ lệ 2 điểm | K | Nhấp hai đầu một kích thước đã biết, nhập khoảng cách thật (m) |
| Tỷ lệ 1:N | | Nhập tỷ lệ ghi trên khung tên (chỉ đúng khi PDF in đúng khổ) |
| Dài | L | Nhấp từng điểm; nhấp đúp, chuột phải hoặc Enter để kết thúc |
| Diện tích | A | Nhấp các đỉnh đa giác; Enter để khép kín |
| Thể tích | T | Vẽ như diện tích, rồi nhập chiều cao hoặc chiều dày |
| Đếm | C | Mỗi cú nhấp một cái; Enter để lưu |
| Lỗ mở | O | Chọn trước một phép đo diện tích, vẽ đa giác lỗ để trừ |

Phím chung: lăn chuột để phóng to, thu nhỏ; giữ **Shift** để vẽ ngang, dọc; **Backspace** xóa điểm cuối; **Esc** hủy nét đang vẽ; **0** vừa khung; giữ **Space** và kéo để di chuyển khi đang vẽ.

Số "tạm tính" khi đang vẽ chỉ để xem trước; số chính thức do chương trình tính khi lưu. Giao diện chạy offline, không tải thư viện từ Internet.

## 7. Bóc tự động

Với **PDF xuất thẳng từ CAD** (AutoCAD, Revit...), mỗi nét vẽ trong PDF vẫn là một đường thẳng, đường cong thật. Chương trình đọc các nét đó (không nhìn ảnh, không gọi dịch vụ AI nào, không mất phí) để tự đếm, tự đo. Claude chỉ chọn việc, đọc chữ và báo cáo.

| Chức năng | Cách làm | Công cụ MCP | Nút trên giao diện |
|---|---|---|---|
| Danh mục bản vẽ | Đọc khung tên từng trang: ký hiệu, tên bản vẽ, tỷ lệ ghi | `muc_luc_ban_ve` | |
| Tự đọc tỷ lệ | Đọc chữ "TỶ LỆ 1:100", "TL 1/50"; kiểm bằng các kích thước ghi đo trên nét vẽ. Hai nguồn khớp thì áp dụng; nhiều tỷ lệ, lệch hoặc "NHƯ HÌNH" thì hỏi | `tu_doc_ty_le` | Tự đọc tỷ lệ |
| Đếm ký hiệu theo chú thích | Mỗi dòng chú thích là một mẫu; tìm mọi chỗ giống mẫu, kể cả xoay 90 độ, lật gương; chỗ gần giống ghi nghi ngờ, không đếm | `dem_ky_hieu` | Bóc tự động cả trang |
| Đếm giống mẫu | Kéo khung quanh một ký hiệu trên mặt bằng, đếm mọi ký hiệu giống nó (khi bản vẽ không có chú thích) | `dem_giong_mau` | Đếm giống mẫu (M) |
| Diện tích phòng | Bấm vào trong phòng: tô loang theo nét tường, tự đóng khe cửa theo cung cửa; hoặc tìm mọi phòng có ghi tên và so với diện tích ghi "S = ... m2". Phòng hở thì báo, không trả số | `tim_phong` | Bấm tìm phòng (P) |
| Đếm cửa đi | Cung mở cửa một phần tư vòng kèm lá cửa; gom cửa đôi; nhóm theo bề rộng | `dem_cua` | Bóc tự động cả trang |
| Vật liệu sàn | So mẫu gạch chéo trong từng phòng với ô mẫu ở chú thích vật liệu; không khớp rõ thì để trống | `vat_lieu_san` | Bóc tự động cả trang |
| Đọc bảng | Bảng kẻ ô (thống kê cửa, thép, vật tư) thành hàng, ô | `doc_bang` | Đọc bảng |

**Mọi kết quả tự động là đề xuất chờ duyệt**, giống nét bút chì: hiện nét đứt màu cam trên bản vẽ, điểm nghi ngờ màu xám, chưa tính vào bảng khối lượng. Người xem rồi bấm **Duyệt** (thành phép đo thật) hoặc **Bỏ**, từng cái hoặc cả lượt, ở thẻ "Đề xuất" của giao diện. Qua Claude: `xem_de_xuat`, `duyet_de_xuat`, `bo_de_xuat` (hai công cụ sau chỉ chạy thật khi bạn đồng ý).

Kiểm thử trên bộ bản vẽ mẫu có đáp án (`tests/ban_ve_mau.py`): đếm đúng 6 đèn, 6 ổ cắm (4 cái xoay), 3 công tắc, không đếm nhầm vòng tròn trơn; 3 bộ cửa (0,9 m; 0,8 m; cửa đôi 1,4 m); diện tích 3 phòng lệch dưới 0,01%; gán đúng 3 mã vật liệu sàn; đọc đúng bảng thống kê cửa; trang hai tỷ lệ và trang in thu nhỏ đều được hỏi lại, không áp dụng sai.

**Giới hạn cần biết:**

- Bản scan (chỉ có ảnh) không bóc tự động được: công cụ báo rõ, bạn đo tay trên giao diện.
- Nét tường được chọn theo độ dày nét. PDF xuất mọi nét cùng độ dày thì phòng có thể vỡ vụn (có cảnh báo).
- Ký hiệu chỉ xét xoay bội số 90 độ, cỡ lệch mẫu trong khoảng 0,85 đến 1,18 lần. Chú thích vẽ to hơn ký hiệu trên mặt bằng thì dùng "Đếm giống mẫu".
- Cửa chỉ nhận dạng cửa đi có vẽ cung mở. Cửa trượt, cửa không vẽ cung phải đếm tay hoặc đối chiếu bảng thống kê.
- Chưa chạy trên hồ sơ công trình thật. Hãy so kết quả với bóc tay ở vài tờ đầu.

**So với OpenTakeoff:** OpenTakeoff là phần mềm cài đặt đầy đủ (dự toán, hồ sơ thầu, 3D, làm việc nhóm) và có các mô hình AI đọc bản vẽ chạy trên nền tảng trả phí của họ. boc-khoi-luong chỉ làm phần bóc khối lượng, chạy hoàn toàn trên máy, phần tự động dùng thuật toán đọc nét vẽ, trợ lý là Claude của chính bạn. Mã nguồn viết mới, không dùng mã OpenTakeoff.

## 8. Danh sách công cụ MCP

| Công cụ | Việc | Ghi dữ liệu? |
|---|---|---|
| `kiem_tra_moi_truong` | Phiên bản, thư viện PDF, DXF, IFC, Excel đã sẵn sàng chưa | Không |
| `tao_du_an` | Tạo thư mục dự án, `du-an.json`, tệp mẫu mã công tác | Có (tạo mới, không ghi đè) |
| `mo_du_an` | Tóm tắt dự án: bản vẽ, tỷ lệ từng trang, hạng mục, số phép đo | Không |
| `them_ban_ve` | Thêm PDF (chép vào `ban-ve/`, tệp gốc không bị sửa) | Có |
| `thong_tin_ban_ve` | Khổ giấy, kích thước pixel, tỷ lệ đã hiệu chỉnh, tỷ lệ ghi trong chữ | Không |
| `doc_chu_trang` | Chữ của trang; tìm từ khóa và trả vị trí pixel | Không |
| `xem_trang` | Ảnh trang hoặc một vùng, kèm lớp phủ các phép đo | Không |
| `hieu_chinh_ty_le` | Tỷ lệ bằng hai điểm và khoảng cách thật, hoặc tỷ lệ 1:N | Có |
| `them_hang_muc`, `sua_hang_muc` | Dòng công tác: tên, đơn vị, mã hiệu (người dùng cung cấp), nhóm | Có |
| `them_phep_do` | Đo dài, diện tích, thể tích, đếm; trả khối lượng do code tính | Có |
| `sua_phep_do` | Sửa phép đo; trả số mới và số trước khi sửa | Có |
| `xoa_phep_do` | Mặc định chỉ xem trước; xóa thật khi `xac_nhan=true` | Có (sau khi xác nhận) |
| `liet_ke_phep_do` | Phép đo kèm khối lượng, lọc theo bản vẽ, trang, hạng mục | Không |
| `tong_hop_khoi_luong` | Khối lượng theo hạng mục, đã đổi sang đơn vị hạng mục | Không |
| `kiem_tra_du_an` | Soát lỗi trước khi xuất | Không |
| `boc_dxf` | Chiều dài, diện tích theo layer, đếm block | Không |
| `boc_ifc` | Khối lượng theo loại cấu kiện, tầng, vật liệu (cần `[ifc]`) | Không |
| `gan_khoi_luong_tu_tep` | Ghi số từ DXF, IFC vào hạng mục; lưu bản băm tệp | Có |
| `xuat_excel` | Xuất bảng khối lượng, đọc lại tệp để kiểm | Có (tệp mới) |
| `mo_giao_dien_do` | Chạy giao diện đo trên 127.0.0.1, trả đường dẫn | Không |
| `muc_luc_ban_ve` | Danh mục bản vẽ đọc từ khung tên: ký hiệu, tên, tỷ lệ ghi, trang scan | Không |
| `tu_doc_ty_le` | Tự đọc tỷ lệ, kiểm bằng kích thước ghi; `ap_dung=true` ghi khi kết luận rõ | Có (khi `ap_dung`) |
| `dem_ky_hieu` | Đếm ký hiệu theo bảng chú thích | Đề xuất chờ duyệt |
| `dem_giong_mau` | Đếm ký hiệu giống ký hiệu trong một khung | Đề xuất chờ duyệt |
| `tim_phong` | Diện tích phòng theo nét tường (bấm một điểm, hoặc mọi phòng có tên) | Đề xuất chờ duyệt |
| `dem_cua` | Đếm cửa đi theo cung mở, nhóm theo bề rộng | Đề xuất chờ duyệt |
| `vat_lieu_san` | Diện tích sàn theo mã vật liệu (so mẫu gạch chéo) | Đề xuất chờ duyệt |
| `doc_bang` | Đọc bảng kẻ ô thành hàng, ô | Không |
| `xem_de_xuat` | Đề xuất chờ duyệt theo lượt, kèm khối lượng tính thử | Không |
| `duyet_de_xuat`, `bo_de_xuat` | Duyệt thành phép đo, hoặc bỏ; mặc định chỉ xem trước | Có (sau khi xác nhận) |

**Loại phép đo:**

| `loai` | Kết quả | Tham số thêm |
|---|---|---|
| `dai` | m | có `chieu_cao` thì ra m2 (dài x cao); có thêm `day` thì ra m3; `tru` trừ cửa theo kích thước |
| `dien_tich` | m2 | `lo_mo` (đa giác trừ), `tru` (trừ theo kích thước) |
| `the_tich` | m3 | `chieu_cao` bắt buộc; `lo_mo`, `tru` như diện tích |
| `dem` | cái | không cần tỷ lệ |

Mọi loại có `he_so` (ví dụ 2 cho trát hai mặt, số tầng giống nhau). Đơn vị hạng mục `100m2`, `100m3` được code tự chia 100. Hạng mục tính `kg`, `tấn` không cộng được từ phép đo hình học (thép lấy từ bảng thống kê thép).

## 9. Skill tiếng Việt

| Skill | Dùng khi | Nguồn |
|---|---|---|
| `boc-khoi-luong` | Quy trình chính, thứ tự gọi công cụ, chọn loại phép đo | Viết mới |
| `doc-ban-ve` | Đọc khung tên, tỷ lệ, ký hiệu, chọn điểm hiệu chỉnh | DDC `drawing-analyzer`, `pdf-to-structured` |
| `boc-tu-cad` | Bóc theo layer, block của DXF | DDC `cad-to-data`, `dwg-to-excel` |
| `boc-khoi-luong-ifc` | Bóc từ IFC theo Qto | DDC `ifc-qto-extraction`, `ifc-data-extraction` |
| `cong-tac-lien-quan` | Gợi ý công tác đi kèm để không sót | DDC `cwicr-takeoff-helper` |
| `kiem-tra-du-lieu-khoi-luong` | Soát chất lượng dữ liệu, số bất thường | DDC `data-quality-check`, `data-anomaly-detector` |
| `bao-cao-khoi-luong` | Tổng hợp, trình bày bảng khối lượng | DDC `qto-report`, `bim-qto` |
| `lap-du-toan-nhap` | Thêm đơn giá, thành tiền bằng công thức (không tự điền giá) | DDC `estimate-builder` |
| `truy-vet-nguon-so-lieu` | Số này từ đâu, bản vẽ đổi ảnh hưởng gì | DDC `data-lineage-tracker` |

Các skill DDC đã được dịch và điều chỉnh: bỏ đơn vị Mỹ, hệ số hao hụt, tỷ lệ chi phí, công thức ước lượng nhanh; thay bằng quy trình gọi công cụ và cách làm Việt Nam. Xem [NOTICE.md](NOTICE.md).

## 10. Dữ liệu dự án và tệp Excel

### du-an.json

```text
<thư-mục-dự-án>/
  du-an.json              bản vẽ, trang, tỷ lệ, hạng mục, phép đo, lịch sử, phép đo đã xóa
  ma-cong-tac-mau.csv     MẪU để tự điền mã hiệu định mức (không có mã thật)
  ban-ve/                 bản sao các PDF đã thêm
  _backup/                bản cũ của du-an.json, tối đa một bản mỗi phút, không tự xóa
  .anh-trang/             ảnh PNG trang để giao diện hiển thị (tạo lại được)
  xuat-excel/             các bảng khối lượng đã xuất
```

- `phien_ban_schema` (hiện là 1): bản mới hơn của chương trình mở được tệp cũ; tệp từ bản mới hơn thì báo cập nhật.
- Mỗi lần ghi: khóa tệp, đọc bản mới nhất, ghi tệp tạm rồi đổi tên (không bao giờ để tệp ghi dở), tăng `ban_sua`, thêm một dòng `lich_su` (ai: `mcp` hay `web`, việc gì, lúc nào).
- Phép đo bị xóa được giữ nguyên trong mục `da_xoa`.
- Dự án mẫu dựng sẵn: [`vi-du/nha-mau/`](vi-du/nha-mau) (bản vẽ mẫu tự tạo bằng code, không phải công trình thật; mã hiệu để trống).

### Tệp Excel

Tên `NN_bang-khoi-luong-<ten-du-an>.xlsx`, số tăng dần, **không ghi đè**. Ba sheet (thêm sheet `Dự toán` khi bạn đưa bảng đơn giá):

| Sheet | Nội dung |
|---|---|
| `BangKhoiLuong` | Mỗi hạng mục một dòng in đậm: Khối lượng = `SUM` các dòng chi tiết bên dưới; mỗi phép đo một dòng diễn giải (cách tính, trừ, hệ số) và nguồn (bản vẽ, trang, mã phép đo). Mã hiệu trống và Đơn giá ghi `[Chờ bổ sung]` (ô tô vàng); Thành tiền là công thức, tự ra số khi điền đơn giá |
| `TongHop` | Một dòng mỗi hạng mục, tham chiếu sang `BangKhoiLuong`; dòng tổng thành tiền |
| `Dự toán` | Chỉ khi `xuat_excel` có `bang_don_gia` (tệp .xlsx, .csv đơn giá do bạn cung cấp: mã hiệu, tên, đơn vị, VL, NC, M). Khối lượng là công thức trỏ sang `TongHop`; thành tiền là công thức; hạng mục không có giá ghi `[Chờ bổ sung]`. Không tự thêm thuế, chi phí chung, hao hụt |
| `Nguon` | Dự án, thời điểm xuất, tỷ lệ và cách hiệu chỉnh từng trang, kết quả kiểm tra, lưu ý |

Khối lượng tính trên số đầy đủ; Excel chỉ định dạng 3 chữ số thập phân khi hiển thị. Chữ người dùng nhập không bao giờ bị hiểu thành công thức.

## 11. An toàn và dữ liệu

- **Chạy trên máy.** Bản vẽ được đọc trên máy bạn. MCP nói chuyện với Claude qua stdio, không mở cổng mạng.
- **Giao diện đo chỉ nghe 127.0.0.1**, cổng ngẫu nhiên. Mỗi lần chạy có một khóa phiên ngẫu nhiên trong đường dẫn (`#k=...`); trang web khác trên máy không đọc, ghi được dự án. Máy chủ kiểm header Host, chặn yêu cầu quá lớn, chỉ phục vụ tệp của giao diện và ảnh trang của dự án đang mở.
- **Không chạy code tùy ý.** Mọi công cụ là hàm viết sẵn; tham số đều được kiểm (đường dẫn tuyệt đối, không đường dẫn mạng, tọa độ trong trang, số dương).
- **Không ghi đè, không xóa.** Tệp gốc của bạn chỉ được đọc. Excel không ghi đè. `du-an.json` có bản sao lưu. Xóa phép đo cần xác nhận và vẫn giữ bản trong `da_xoa`.
- **Dữ liệu gửi cho nhà cung cấp AI.** Những gì công cụ trả về (chữ trên bản vẽ, ảnh trang khi dùng `xem_trang`, số liệu) được gửi tới mô hình AI bạn đang dùng. Kiểm tra quy định bảo mật của dự án trước khi dùng với hồ sơ khách hàng.
- **Không thay kỹ sư.** Bảng khối lượng là bản nháp có căn cứ; người có trách nhiệm phải kiểm tra, ký duyệt trước khi dùng cho hợp đồng, thanh quyết toán.

## 12. Xử lý lỗi

| Lỗi, hiện tượng | Nghĩa | Cách xử lý |
|---|---|---|
| `dau_vao_khong_hop_le` | Tham số sai | Đọc `thong_bao` (tiếng Việt) |
| "Không thấy du-an.json" | Chưa tạo dự án hoặc sai thư mục | `tao_du_an`, kiểm đường dẫn tuyệt đối |
| "chưa tính được" | Trang chưa hiệu chỉnh tỷ lệ | `hieu_chinh_ty_le` |
| Tỷ lệ tương đương lệch tỷ lệ khung tên | PDF in không đúng khổ, hoặc chọn sai điểm | Hiệu chỉnh lại bằng kích thước dài nhất |
| "đo ra m2 nhưng hạng mục tính theo m3" | Đơn vị phép đo không khớp hạng mục | Thêm chiều cao, độ dày, hoặc sửa đơn vị hạng mục |
| `xung_dot` / giao diện báo tải lại | Claude và giao diện cùng sửa | Tải lại trang (F5), làm lại thao tác |
| DXF "không ghi đơn vị" | `$INSUNITS = 0` | Cho biết bản vẽ vẽ theo mm, cm hay m (`don_vi`) |
| `thieu_thu_vien_ifc` | Chưa cài phần IFC | Cài lại với `[ifc]` (mục 3.2) |
| IFC "không có Qto" | Mô hình xuất thiếu khối lượng | Xuất lại IFC kèm base quantities |
| Trang không có lớp chữ | PDF scan | Vẫn đo được; chữ đọc từ ảnh phải người xác nhận |
| Ảnh trang quá lớn | Khổ A0 ở DPI cao | Thêm lại bản vẽ với `dpi=100` |
| Mở đường dẫn giao diện báo thiếu khóa | Mở thiếu phần `#k=...` | Mở nguyên đường dẫn Claude trả về |

## 13. Gỡ cài đặt

```powershell
claude mcp remove boc-khoi-luong --scope user
uv cache clean boc-khoi-luong
```

Skill nằm ở `%USERPROFILE%\.claude\skills\` (các thư mục `boc-khoi-luong`, `doc-ban-ve`, `boc-tu-cad`, `boc-khoi-luong-ifc`, `cong-tac-lien-quan`, `kiem-tra-du-lieu-khoi-luong`, `bao-cao-khoi-luong`, `lap-du-toan-nhap`, `truy-vet-nguon-so-lieu`): muốn bỏ thì xóa bằng tay. Dữ liệu dự án của bạn không bị đụng tới.

## 14. Phát triển

```powershell
git clone https://github.com/andyluu98/boc-khoi-luong
cd boc-khoi-luong
uv sync --extra ifc
uv run pytest
```

| Thư mục, tệp | Nội dung |
|---|---|
| `src/boc_khoi_luong/server.py` | MCP server, 32 công cụ, lệnh dòng lệnh |
| `src/boc_khoi_luong/net_ve.py` | Đọc nét vẽ PDF (pdfplumber): đoạn thẳng, đường cong, vùng tô, chữ; raster nét vẽ |
| `src/boc_khoi_luong/ty_le_tu_dong.py`, `muc_luc.py` | Tự đọc tỷ lệ; đọc khung tên, tìm chữ mọi trang |
| `src/boc_khoi_luong/ky_hieu.py`, `bang.py` | Đếm ký hiệu theo mẫu; đọc bảng kẻ ô |
| `src/boc_khoi_luong/cua.py`, `phong.py`, `vat_lieu_san.py` | Cửa, diện tích phòng, vật liệu sàn |
| `src/boc_khoi_luong/tu_dong.py` | Nối thuật toán với dự án, lưu đề xuất chờ duyệt |
| `src/boc_khoi_luong/du_toan.py` | Đọc bảng đơn giá người dùng cung cấp, ghép vào hạng mục |
| `src/boc_khoi_luong/du_an.py` | Thư mục dự án, `du-an.json`, khóa tệp, ghi an toàn, sao lưu |
| `src/boc_khoi_luong/do_luong.py` | Hình học: dài, diện tích (công thức Gauss), đa giác tự cắt, tỷ lệ, đơn vị, làm tròn |
| `src/boc_khoi_luong/pdf.py` | pypdfium2: trang, khổ giấy, chữ, vị trí từ khóa, ảnh PNG |
| `src/boc_khoi_luong/dxf.py` | ezdxf: chiều dài, diện tích (cả đoạn cong bulge), block theo layer |
| `src/boc_khoi_luong/ifc.py` | IfcOpenShell: khối lượng từ Qto theo loại, tầng, vật liệu |
| `src/boc_khoi_luong/tong_hop.py` | Tổng hợp theo hạng mục, kiểm tra dự án |
| `src/boc_khoi_luong/excel.py` | Xuất Excel |
| `src/boc_khoi_luong/giao_dien.py`, `web/` | Máy chủ giao diện đo và HTML, CSS, JavaScript thuần |
| `src/boc_khoi_luong/vi_du.py` | Vẽ PDF mặt bằng mẫu bằng code, tạo dự án mẫu |
| `skills/` | 9 skill tiếng Việt |
| `vi-du/nha-mau/` | Dự án mẫu dựng sẵn |
| `tests/` | 210 phép thử; `tests/ban_ve_mau.py` vẽ bộ bản vẽ mẫu 4 trang có đáp án cho bóc tự động; hình học có ca tính tay, schema dự án, PDF, DXF, IFC (bỏ qua nếu thiếu IfcOpenShell), Excel đọc lại công thức, gọi công cụ MCP, máy chủ web cổng tạm |

## 15. Nguồn tham khảo và giấy phép

boc-khoi-luong dùng giấy phép [MIT](LICENSE), Copyright (c) 2026 Andy Luu. Mã nguồn viết mới hoàn toàn.

| Nguồn | Giấy phép | Cách dùng |
|---|---|---|
| [Kentucky-ai/opentakeoff](https://github.com/Kentucky-ai/opentakeoff) | AGPL-3.0 | **Chỉ học cấu trúc, không dùng mã**: đọc README, tài liệu agent, danh sách công cụ MCP để học cách tổ chức dự án, trang bản vẽ, cổng tỷ lệ (không đo khi chưa xác nhận tỷ lệ), phép đo, hạng mục, xuất |
| [datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction](https://github.com/datadrivenconstruction/DDC_Skills_for_AI_Agents_in_Construction) | MIT | 8 skill đã Việt hóa, điều chỉnh; ghi nguồn trong từng skill; giấy phép gốc chép nguyên văn trong [NOTICE.md](NOTICE.md) |
| [zeussilver/bim-ifc-mcp](https://github.com/zeussilver/bim-ifc-mcp) | Không ghi giấy phép khi tra | Chỉ học ý tưởng "mô hình đề xuất, code tính" và ghi nguồn từng con số |
| [masoodkaramoozian/ifc-agent-tools](https://github.com/masoodkaramoozian/ifc-agent-tools), [smartaec/ifcMCP](https://github.com/smartaec/ifcMCP) | MIT, Apache-2.0 | Chỉ học cách chia công cụ MCP cho IFC |

Thư viện khi chạy: [pypdfium2](https://github.com/pypdfium2-team/pypdfium2), [pdfplumber](https://github.com/jsvine/pdfplumber) (MIT), [NumPy](https://numpy.org), [SciPy](https://scipy.org), [ezdxf](https://github.com/mozman/ezdxf), [openpyxl](https://openpyxl.readthedocs.io), [Pillow](https://python-pillow.org), [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk), [IfcOpenShell](https://ifcopenshell.org) (tùy chọn). Các nguồn trên tra ngày 08/12/2026.
