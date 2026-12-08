"""Tổng hợp khối lượng theo hạng mục và kiểm tra dự án trước khi xuất.

Mọi con số do code tính từ du-an.json. Giá trị giữ đủ chữ số; trường `hien_thi` mới làm tròn.
"""

from __future__ import annotations

import statistics
from pathlib import Path
from typing import Any

from . import do_luong, du_an


def tinh(data: dict[str, Any]) -> dict[str, Any]:
    """Tính mọi phép đo và cộng theo hạng mục (đã quy đổi sang đơn vị hạng mục)."""
    phep_do = [du_an.ket_qua_phep_do(data, pd) for pd in data["phep_do"]]
    theo_hm: list[dict[str, Any]] = []
    for hm in data["hang_muc"]:
        ds = [p for p in phep_do if p.get("hang_muc") == hm["id"]]
        tong = 0.0
        loi = []
        dong = []
        for p in ds:
            if p["khoi_luong"] is None:
                loi.append(f"{p['id']}: chưa tính được ({'; '.join(p['canh_bao'])})")
                continue
            v = do_luong.quy_doi(p["khoi_luong"], p["kieu_do"], hm["don_vi"])
            if v is None:
                loi.append(f"{p['id']}: đo ra {p['don_vi_do']} nhưng hạng mục tính theo {hm['don_vi']}")
                continue
            tong += v
            dong.append({"phep_do": p["id"], "gia_tri": v})
        theo_hm.append({
            "id": hm["id"], "ma_hieu": hm.get("ma_hieu") or "", "ten": hm["ten"], "don_vi": hm["don_vi"],
            "nhom": hm.get("nhom", ""), "so_phep_do": len(ds), "khoi_luong": tong if dong else None,
            "hien_thi": f"{do_luong.so_vn(tong, 3)} {hm['don_vi']}" if dong else "chưa có số",
            "phep_do_khong_cong_duoc": loi, "chi_tiet": dong,
        })
    chua_gan = [p for p in phep_do if not p.get("hang_muc")]
    # Đề xuất bóc tự động chưa duyệt (data["de_xuat"]) KHÔNG tính vào tổng hợp; chỉ báo số lượng.
    return {"theo_hang_muc": theo_hm, "phep_do": phep_do, "phep_do_chua_gan_hang_muc": chua_gan,
            "so_de_xuat_chua_duyet": so_de_xuat_chua_duyet(data)}


def so_de_xuat_chua_duyet(data: dict[str, Any]) -> int:
    """Số đề xuất bóc tự động đang chờ duyệt (đề xuất đã duyệt hoặc bỏ đã rời data["de_xuat"])."""
    return len(data.get("de_xuat") or [])


def thong_bao_de_xuat(data: dict[str, Any]) -> str | None:
    """Câu cảnh báo "còn N đề xuất chưa duyệt", None khi không còn."""
    ds = data.get("de_xuat") or []
    if not ds:
        return None
    lan = sorted({str(d.get("lan")) for d in ds if d.get("lan")}, key=lambda x: (len(x), x))
    them = f" (lượt {', '.join(lan)})" if lan else ""
    return (f"Còn {len(ds)} đề xuất chưa duyệt{them}: không tính vào bảng khối lượng và tệp Excel. "
            "Duyệt hoặc bỏ trước khi xuất.")


def kiem_tra(data: dict[str, Any], thu_muc: Path | None = None) -> dict[str, Any]:
    """Danh sách vấn đề cần người duyệt xem trước khi xuất bảng khối lượng."""
    kq = tinh(data)
    loi: list[dict[str, Any]] = []      # sai số liệu, phải sửa
    canh_bao: list[dict[str, Any]] = []  # nên xem
    nhac: list[dict[str, Any]] = []      # thông tin còn thiếu

    def them(ds: list, ma: str, noi_dung: str, doi_tuong: str | None = None) -> None:
        ds.append({"ma": ma, "noi_dung": noi_dung, "doi_tuong": doi_tuong})

    trang_co_do: set[tuple[str, int]] = {(p["ban_ve"], p["trang"]) for p in data["phep_do"] if p.get("loai") != "tep"}
    for bv in data["ban_ve"]:
        if thu_muc is not None and not du_an.duong_dan_ban_ve(thu_muc, bv).is_file():
            them(loi, "thieu_tep_ban_ve", f"Không thấy tệp bản vẽ {bv['tep']}.", bv["id"])
        for so, tt in bv["trang"].items():
            ty_le = tt.get("ty_le")
            if (bv["id"], int(so)) in trang_co_do and not ty_le:
                them(loi, "chua_hieu_chinh_ty_le",
                     f"{bv['ten']} trang {so} có phép đo nhưng chưa hiệu chỉnh tỷ lệ.", f"{bv['id']}:{so}")
            elif ty_le and ty_le.get("ap_dung_tu_trang") and (bv["id"], int(so)) in trang_co_do:
                them(canh_bao, "ty_le_chep_tu_trang_khac",
                     f"{bv['ten']} trang {so} dùng tỷ lệ chép từ trang {ty_le['ap_dung_tu_trang']}. "
                     "Kiểm lại bằng một kích thước trên chính trang này.", f"{bv['id']}:{so}")

    for g in kq["theo_hang_muc"]:
        if g["so_phep_do"] == 0:
            them(canh_bao, "hang_muc_trong", f"Hạng mục '{g['ten']}' chưa có phép đo nào.", g["id"])
        if not g["ma_hieu"]:
            them(nhac, "thieu_ma_hieu", f"Hạng mục '{g['ten']}' chưa có mã hiệu: [Chờ bổ sung].", g["id"])
        if do_luong.phan_tich_don_vi(g["don_vi"]) is None and g["so_phep_do"]:
            them(loi, "don_vi_khong_do_duoc",
                 f"Hạng mục '{g['ten']}' tính theo '{g['don_vi']}': không quy đổi được từ phép đo hình học "
                 "(kg, tấn cần bảng thống kê thép). Đổi đơn vị hoặc gỡ phép đo.", g["id"])
        for text in g["phep_do_khong_cong_duoc"]:
            them(loi, "khong_cong_duoc", f"Hạng mục '{g['ten']}': {text}.", g["id"])
        gia_tri = [d["gia_tri"] for d in g["chi_tiet"] if d["gia_tri"] > 0]
        if len(gia_tri) >= 4:
            trung_vi = statistics.median(gia_tri)
            for d in g["chi_tiet"]:
                if trung_vi > 0 and d["gia_tri"] > 10 * trung_vi:
                    them(canh_bao, "so_bat_thuong",
                         f"{d['phep_do']} lớn gấp {d['gia_tri'] / trung_vi:.0f} lần trung vị của hạng mục '{g['ten']}'. "
                         "Kiểm tra lại điểm đo, tỷ lệ, hệ số.", d["phep_do"])

    for p in kq["phep_do_chua_gan_hang_muc"]:
        them(canh_bao, "chua_gan_hang_muc", f"Phép đo {p['id']} ({p.get('ten') or p['loai']}) chưa gắn hạng mục.", p["id"])

    bv_theo_id = {b["id"]: b for b in data["ban_ve"]}
    for p in kq["phep_do"]:
        for text in p["canh_bao"]:
            if "chưa hiệu chỉnh" in text:
                continue
            them(loi if ("tự cắt" in text or "âm" in text) else canh_bao, "phep_do", f"{p['id']}: {text}", p["id"])
        if p.get("loai") == "tep":
            tep = Path(p["tep"])
            if not tep.is_file():
                them(canh_bao, "tep_nguon_mat", f"{p['id']}: không thấy tệp nguồn {tep}.", p["id"])
            elif du_an.bam_tep(tep) != p.get("bam_sha256"):
                them(loi, "tep_nguon_da_doi",
                     f"{p['id']}: tệp {tep.name} đã thay đổi sau khi lấy số. Lấy lại số bằng gan_khoi_luong_tu_tep.", p["id"])
            continue
        for key, lo, hi, ten in (("chieu_cao", 0.01, 30, "chiều cao"), ("day", 0.005, 3, "độ dày")):
            v = p.get(key)
            if v is not None and not (lo <= v <= hi):
                them(canh_bao, "kich_thuoc_bat_thuong",
                     f"{p['id']}: {ten} {do_luong.so_vn(v, 3)} m nằm ngoài khoảng thường gặp ({lo} đến {hi} m). "
                     "Có nhập nhầm mm thành m không?", p["id"])
        bv = bv_theo_id.get(p["ban_ve"])
        if bv and p["loai"] in ("dien_tich", "the_tich") and p["khoi_luong"] is not None:
            tt = bv["trang"][str(p["trang"])]
            m = du_an.m_moi_px(bv, p["trang"])
            if m:
                dt_trang = tt["rong_px"] * tt["cao_px"] * m * m
                dt = do_luong.dien_tich_da_giac(p["diem"]) * m * m
                if dt > 0.9 * dt_trang:
                    them(canh_bao, "so_bat_thuong",
                         f"{p['id']}: diện tích gần bằng cả tờ giấy. Kiểm tra tỷ lệ và điểm đo.", p["id"])
        if p.get("he_so", 1) > 50:
            them(canh_bao, "he_so_lon", f"{p['id']}: hệ số {p['he_so']:g} rất lớn.", p["id"])

    tb = thong_bao_de_xuat(data)
    if tb:
        them(canh_bao, "de_xuat_chua_duyet", tb)

    return {
        "so_loi": len(loi), "so_canh_bao": len(canh_bao), "so_nhac": len(nhac),
        "so_de_xuat_chua_duyet": kq["so_de_xuat_chua_duyet"],
        "dat": not loi,
        "loi": loi, "canh_bao": canh_bao, "nhac": nhac,
        "ket_luan": ("Có lỗi phải sửa trước khi xuất." if loi else
                     "Không có lỗi số liệu. Xem cảnh báo, rồi người có trách nhiệm duyệt trước khi dùng."),
    }
