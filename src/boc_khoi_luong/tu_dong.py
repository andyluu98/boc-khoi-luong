"""Bóc tự động: nối các thuật toán đọc nét vẽ với dự án (đọc trang, chạy, lưu đề xuất chờ duyệt).

Mỗi hàm ở đây đọc dự án, chạy thuật toán trên nét vẽ của trang, rồi lưu kết quả thành đề xuất
(du_an.them_de_xuat). Không hàm nào ghi thẳng vào bảng khối lượng: người duyệt mới tính.

Kết quả chung: {"lan": "lanN" | None, "de_xuat": [...], "tom_tat": str, "canh_bao": [...], ...}.
"""

from __future__ import annotations

from typing import Any

from . import du_an, net_ve


def _trang(thu_muc: str, ban_ve: str, trang: int) -> tuple[net_ve.TrangNetVe, dict[str, Any], dict[str, Any]]:
    """(nét vẽ trang, bản vẽ, dữ liệu dự án). Báo rõ khi trang là bản scan."""
    tnv, bv = net_ve.doc_trang_du_an(thu_muc, ban_ve, trang)
    return tnv, bv, du_an.doc(thu_muc)


def _can_ty_le(bv: dict[str, Any], trang: int) -> float:
    m = net_ve.m_moi_px_trang(bv, trang)
    if not m:
        raise du_an.LoiDuAn(f"Trang {trang} của {bv['id']} chưa có tỷ lệ. Gọi tu_doc_ty_le hoặc hieu_chinh_ty_le trước.")
    return m


def _so(x: float | None, so_le: int = 2) -> str:
    from .do_luong import so_vn

    return so_vn(x, so_le)


def _luu(thu_muc: str, ds: list[dict[str, Any]], cong_cu: str, mo_ta: str, nguon: str) -> dict[str, Any]:
    """Lưu đề xuất (nếu có). Trả {"lan", "de_xuat": [bản gọn]}."""
    if not ds:
        return {"lan": None, "de_xuat": []}
    kq = du_an.them_de_xuat(thu_muc, ds, cong_cu, mo_ta, nguon)
    gon = []
    for d in kq["de_xuat"]:
        gon.append({"id": d["id"], "ten": d.get("ten"), "loai": d["loai"], "khoi_luong": d["khoi_luong"],
                    "hien_thi": d["hien_thi"], "do_tin_cay": d.get("do_tin_cay"), "ly_do": d.get("ly_do"),
                    "so_diem": len(d.get("diem") or []), "so_nghi_ngo": len(d.get("diem_nghi_ngo") or []),
                    "hang_muc": d.get("hang_muc"), "canh_bao": d.get("canh_bao") or []})
    return {"lan": kq["lan"], "de_xuat": gon}


def tu_doc_ty_le(thu_muc: str, ban_ve: str, trang: int, ap_dung: bool = False, nguon: str = "mcp") -> dict[str, Any]:
    """Đọc tỷ lệ ghi trên trang, kiểm bằng kích thước ghi. ap_dung=True và kết luận rõ thì ghi tỷ lệ."""
    from . import ty_le_tu_dong

    path = du_an.kiem_thu_muc(thu_muc)
    data = du_an.doc(path)
    bv = du_an.tim_ban_ve(data, ban_ve)
    tt = du_an.thong_tin_trang(bv, trang)
    tnv = net_ve.doc_trang(du_an.duong_dan_ban_ve(path, bv), trang, bv["dpi"])
    kq = ty_le_tu_dong.quyet_dinh_ty_le(tnv)
    kq["ban_ve"] = bv["id"]
    kq["ty_le_hien_tai"] = tt["ty_le"]["tuong_duong"] if tt.get("ty_le") else None
    kq["da_ap_dung"] = False
    if ap_dung:
        if kq["quyet_dinh"] != "ap_dung":
            kq["ghi_chu"] = "Chưa ghi tỷ lệ vì kết luận chưa rõ: hỏi người dùng chọn một lựa chọn."
        elif tt.get("ty_le") and not str(tt["ty_le"].get("nguon", "")).startswith("tu_dong"):
            kq["ghi_chu"] = "Trang đã có tỷ lệ do người hiệu chỉnh: giữ nguyên, không ghi đè."
        else:
            du_an.hieu_chinh_ty_le(path, bv["id"], trang, "ty_le", ty_le=kq["ty_le"], nguon=f"tu_dong:{nguon}")
            doc_lai = du_an.doc(path)
            moi = du_an.tim_ban_ve(doc_lai, bv["id"])["trang"][str(trang)]["ty_le"]
            kq["da_ap_dung"] = True
            kq["ty_le_hien_tai"] = moi["tuong_duong"]
            kq["kiem_lai"] = f"Đã ghi tỷ lệ {moi.get('ty_le')} (đọc lại du-an.json: tương đương {moi['tuong_duong']})."
    kq["tom_tat"] = (f"Trang {trang}: {kq['quyet_dinh']}" +
                     (f" {kq['ty_le']}" if kq.get("ty_le") else "") + f". {kq.get('ly_do', '')}")
    return kq


def dem_ky_hieu(thu_muc: str, ban_ve: str, trang: int, ten_chu_thich: list[str] | None = None,
                hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Đếm ký hiệu theo bảng chú thích của trang (hoặc chỉ các dòng có tên trong ten_chu_thich)."""
    from . import ky_hieu

    tnv, bv, _ = _trang(thu_muc, ban_ve, trang)
    dong = ky_hieu.dem_theo_chu_thich(tnv)
    if not dong:
        raise du_an.LoiDuAn("Không thấy bảng chú thích ký hiệu trên trang (tiêu đề 'CHÚ THÍCH', 'KÝ HIỆU'). "
                            "Dùng dem_giong_mau với khung quanh một ký hiệu trên mặt bằng.")
    if ten_chu_thich:
        muon = {net_ve.khong_dau(t).strip() for t in ten_chu_thich}
        dong = [d for d in dong if net_ve.khong_dau(d["ten"]).strip() in muon]
        if not dong:
            raise du_an.LoiDuAn("Không có dòng chú thích nào trùng tên đã chọn.")
    ds, canh_bao, khong_thay = [], [], []
    for d in dong:
        if not d["vi_tri"]:
            khong_thay.append(d["ten"])
            continue
        tin = min(d["do_tin_cay"]) if d.get("do_tin_cay") else None
        ds.append({"ban_ve": bv["id"], "trang": trang, "loai": "dem", "ten": d["ten"], "hang_muc": hang_muc,
                   "diem": d["vi_tri"], "diem_nghi_ngo": d.get("nghi_ngo") or None, "do_tin_cay": tin,
                   "ly_do": "Khớp ký hiệu mẫu của dòng chú thích (xét cả xoay 90 độ và lật).",
                   "chi_tiet": {"khung_mau": d.get("khung_ky_hieu"), "phan_xu": d.get("phan_xu")}})
        if d.get("nghi_ngo"):
            canh_bao.append(f"{d['ten']}: {len(d['nghi_ngo'])} chỗ gần giống, không đếm (xem điểm xám).")
    if khong_thay:
        canh_bao.append("Không tìm thấy trên mặt bằng: " + ", ".join(khong_thay) +
                        ". Có thể ký hiệu chú thích vẽ khác cỡ: thử dem_giong_mau.")
    kq = _luu(thu_muc, ds, "dem_ky_hieu", "Đếm ký hiệu theo chú thích", nguon)
    kq["canh_bao"] = canh_bao
    kq["theo_chu_thich"] = [{"ten": d["ten"], "so_luong": d["so_luong"], "so_nghi_ngo": len(d.get("nghi_ngo") or [])}
                            for d in dong]
    kq["tom_tat"] = "; ".join(f"{d['ten']}: {d['so_luong']}" for d in dong) + ". Chờ duyệt."
    return kq


def dem_giong_mau(thu_muc: str, ban_ve: str, trang: int, khung_mau: list[float], ten: str = "",
                  hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Đếm mọi ký hiệu giống ký hiệu nằm trong khung_mau [x0, y0, x1, y1] (pixel)."""
    from . import ky_hieu

    tnv, bv, _ = _trang(thu_muc, ban_ve, trang)
    r = ky_hieu.dem_ky_hieu(tnv, khung_mau)
    ds = []
    if r["vi_tri"]:
        ds.append({"ban_ve": bv["id"], "trang": trang, "loai": "dem", "ten": ten or "Ký hiệu theo mẫu",
                   "hang_muc": hang_muc, "diem": r["vi_tri"], "diem_nghi_ngo": r.get("nghi_ngo") or None,
                   "do_tin_cay": min(r["do_tin_cay"]) if r.get("do_tin_cay") else None,
                   "ly_do": "Khớp ký hiệu trong khung mẫu (xét cả xoay 90 độ và lật).",
                   "chi_tiet": {"khung_mau": list(map(float, khung_mau))}})
    kq = _luu(thu_muc, ds, "dem_giong_mau", f"Đếm giống mẫu: {ten}".strip(), nguon)
    kq["so_luong"] = r["so_luong"]
    kq["so_nghi_ngo"] = len(r.get("nghi_ngo") or [])
    kq["canh_bao"] = [] if r["vi_tri"] else ["Không tìm thấy ký hiệu nào giống mẫu (kể cả chính mẫu): kiểm lại khung."]
    kq["tom_tat"] = f"{r['so_luong']} ký hiệu giống mẫu, {kq['so_nghi_ngo']} nghi ngờ. Chờ duyệt."
    return kq


def tim_phong(thu_muc: str, ban_ve: str, trang: int, diem: list[float] | None = None, tat_ca: bool = False,
              hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Diện tích phòng: bấm một điểm trong phòng (diem), hoặc tat_ca=True để tìm mọi phòng có tên ghi."""
    from . import cua, phong

    tnv, bv, _ = _trang(thu_muc, ban_ve, trang)
    m = _can_ty_le(bv, trang)
    ds_cua = cua.tim_cua(tnv, m)
    canh_bao: list[str] = []
    ds: list[dict[str, Any]] = []
    goc = {"ban_ve": bv["id"], "trang": trang, "loai": "dien_tich", "hang_muc": hang_muc}
    if diem is not None:
        if not isinstance(diem, (list, tuple)) or len(diem) != 2:
            raise du_an.LoiDuAn("diem phải có dạng [x, y] (pixel trang), là một điểm bên trong phòng.")
        r = phong.tim_phong(tnv, [float(diem[0]), float(diem[1])], m, cua=ds_cua)
        if r.get("ro_ri") or not r.get("da_giac"):
            raise du_an.LoiDuAn(r.get("loi") or "Không khoanh được phòng tại điểm này (phòng hở hoặc bấm ngoài nhà).")
        canh_bao += [r["canh_bao"]] if isinstance(r.get("canh_bao"), str) else (r.get("canh_bao") or [])
        ds.append({**goc, "ten": "Phòng (bấm chọn)", "diem": r["da_giac"], "do_tin_cay": 0.9,
                   "ly_do": f"Tô loang từ điểm bấm theo nét tường, đóng {r.get('so_doan_dong_cua', 0)} khe cửa.",
                   "chi_tiet": {"dien_tich_m2": r["dien_tich_m2"], "chu_vi_m": r.get("chu_vi_m")}})
        mo_ta = "Bấm tìm phòng"
    elif tat_ca:
        bo_qua: list[dict[str, Any]] = []
        for r in phong.tim_phong_theo_nhan(tnv, m, cua=ds_cua, bo_qua=bo_qua):
            ghi, lech = r.get("dien_tich_ghi_m2"), r.get("chenh_lech_phan_tram")
            if ghi is None:
                tin, ly_do = 0.85, "Khoanh theo nét tường từ vị trí tên phòng; bản vẽ không ghi diện tích để so."
            elif lech is not None and abs(lech) <= 1:
                tin, ly_do = 0.97, f"Khớp diện tích ghi trên bản vẽ {_so(ghi)} m2 (lệch {_so(lech)}%)."
            else:
                tin, ly_do = 0.5, f"LỆCH diện tích ghi {_so(ghi)} m2 ({_so(lech)}%): kiểm lại phòng này."
            if r.get("canh_bao"):
                canh_bao.append(f"{r.get('ten')}: {r['canh_bao']}")
                tin = min(tin, 0.5)
            ds.append({**goc, "ten": r.get("ten") or "Phòng", "diem": r["da_giac"], "do_tin_cay": tin, "ly_do": ly_do,
                       "chi_tiet": {"dien_tich_m2": r["dien_tich_m2"], "dien_tich_ghi_m2": ghi,
                                    "chenh_lech_phan_tram": lech, "vi_tri_nhan": r.get("vi_tri_nhan")}})
        canh_bao += [f"Bỏ qua '{b.get('ten', '?')}': {b.get('ly_do', '')}" for b in bo_qua][:20]
        mo_ta = "Tìm mọi phòng theo tên ghi"
    else:
        raise du_an.LoiDuAn("Cần diem=[x, y] bên trong phòng, hoặc tat_ca=true.")
    kq = _luu(thu_muc, ds, "tim_phong", mo_ta, nguon)
    kq["canh_bao"] = canh_bao
    kq["tom_tat"] = f"{len(ds)} phòng đề xuất" + (f" (lượt {kq['lan']})" if kq["lan"] else "") + ", chờ duyệt."
    return kq


def dem_cua(thu_muc: str, ban_ve: str, trang: int, hang_muc: str | None = None, nguon: str = "mcp") -> dict[str, Any]:
    """Đếm cửa đi theo cung mở cửa, nhóm theo bề rộng."""
    from . import cua

    tnv, bv, _ = _trang(thu_muc, ban_ve, trang)
    m = net_ve.m_moi_px_trang(bv, trang)
    ds_cua = cua.tim_cua(tnv, m)
    chac = [c for c in ds_cua if not c.get("nghi_ngo")]
    nghi = [c["vi_tri"] for c in ds_cua if c.get("nghi_ngo") and c.get("vi_tri")]
    goc = {"ban_ve": bv["id"], "trang": trang, "loai": "dem", "hang_muc": hang_muc}
    ds: list[dict[str, Any]] = []
    canh_bao: list[str] = []
    if m:
        for g in cua.nhom_theo_rong(ds_cua):
            ten = f"Cửa {'đôi' if g['doi'] else 'đơn'} rộng {_so(g['rong_m'])} m"
            ds.append({**goc, "ten": ten, "diem": g["vi_tri"], "do_tin_cay": 0.9,
                       "ly_do": "Cung mở cửa một phần tư vòng kèm lá cửa; bề rộng làm tròn 5 cm.",
                       "chi_tiet": {"rong_m": g["rong_m"], "doi": g["doi"]}})
    else:
        canh_bao.append("Trang chưa có tỷ lệ: chỉ đếm số bộ cửa, chưa nhóm theo bề rộng.")
        if chac:
            ds.append({**goc, "ten": "Cửa đi", "diem": [c["vi_tri"] for c in chac], "do_tin_cay": 0.85,
                       "ly_do": "Cung mở cửa một phần tư vòng kèm lá cửa."})
    if ds and nghi:
        ds[0]["diem_nghi_ngo"] = nghi
    if nghi:
        canh_bao.append(f"{len(nghi)} cung không có lá cửa: để nghi ngờ, không đếm.")
    kq = _luu(thu_muc, ds, "dem_cua", "Đếm cửa đi theo cung mở", nguon)
    kq["canh_bao"] = canh_bao
    kq["so_bo_cua"] = len(chac)
    kq["so_canh"] = sum(2 if c.get("doi") else 1 for c in chac)
    kq["tom_tat"] = f"{len(chac)} bộ cửa ({kq['so_canh']} cánh), {len(nghi)} nghi ngờ, chờ duyệt."
    return kq


def vat_lieu_san(thu_muc: str, ban_ve: str, trang: int, nguon: str = "mcp") -> dict[str, Any]:
    """Diện tích sàn theo từng mã vật liệu: so mẫu gạch chéo của phòng với chú thích vật liệu."""
    from . import cua, phong
    from . import vat_lieu_san as vls

    tnv, bv, _ = _trang(thu_muc, ban_ve, trang)
    m = _can_ty_le(bv, trang)
    chu_thich = vls.doc_chu_thich_vat_lieu(tnv)
    if not chu_thich:
        raise du_an.LoiDuAn("Không thấy chú thích vật liệu sàn (tiêu đề có 'VẬT LIỆU' và các ô mẫu gạch chéo).")
    phong_ds = phong.tim_phong_theo_nhan(tnv, m, cua=cua.tim_cua(tnv, m))
    gan = vls.gan_vat_lieu(tnv, phong_ds, chu_thich=chu_thich)
    ds: list[dict[str, Any]] = []
    chua_gan: list[str] = []
    for r in gan:
        if not r.get("vat_lieu"):
            chua_gan.append(f"{r.get('ten')}: {r.get('ly_do_vat_lieu') or 'không khớp mẫu nào'}")
            continue
        ds.append({"ban_ve": bv["id"], "trang": trang, "loai": "dien_tich", "diem": r["da_giac"],
                   "ten": f"{r['vat_lieu']} {r.get('vat_lieu_mo_ta') or ''}: {r.get('ten')}".strip(),
                   "do_tin_cay": 0.85, "ly_do": r.get("ly_do_vat_lieu") or "Gạch chéo khớp ô mẫu chú thích.",
                   "chi_tiet": {"vat_lieu": r["vat_lieu"], "phong": r.get("ten"),
                                "khoang_cach_mau": r.get("khoang_cach_mau")}})
    kq = _luu(thu_muc, ds, "vat_lieu_san", "Vật liệu sàn theo gạch chéo", nguon)
    theo_ma: dict[str, dict[str, Any]] = {}
    for d, src in zip(kq["de_xuat"], ds):
        g = theo_ma.setdefault(src["chi_tiet"]["vat_lieu"], {"ma": src["chi_tiet"]["vat_lieu"], "so_phong": 0,
                                                             "de_xuat": []})
        g["so_phong"] += 1
        g["de_xuat"].append(d["id"])
    kq["chu_thich"] = [{"ma": c["ma"], "mo_ta": c.get("mo_ta")} for c in chu_thich]
    kq["theo_vat_lieu"] = list(theo_ma.values())
    kq["canh_bao"] = [f"Chưa gán vật liệu: {x}" for x in chua_gan]
    kq["tom_tat"] = f"{len(ds)} phòng gán được vật liệu, {len(chua_gan)} phòng chưa gán (hỏi người dùng)."
    return kq


def doc_bang(thu_muc: str, ban_ve: str, trang: int, tu_khoa: str | None = None) -> dict[str, Any]:
    """Đọc các bảng kẻ ô trên trang (bảng thống kê cửa, thép...). Chỉ đọc, không ghi."""
    from . import bang as bg

    tnv, bv, _ = _trang(thu_muc, ban_ve, trang)
    ds = bg.tim_bang(tnv, tu_khoa)
    out = [{"tieu_de": b.get("tieu_de"), "khung": b.get("khung"), "so_hang": b.get("so_hang"),
            "so_cot": b.get("so_cot"), "hang": b.get("hang")} for b in ds]
    return {"ban_ve": bv["id"], "trang": trang, "so_bang": len(out), "bang": out,
            "nguon": f"{bv['ten']}, trang {trang}",
            "tom_tat": f"{len(out)} bảng" + (f": {', '.join(str(b['tieu_de']) for b in out)}" if out else
                                            ". Bảng phải có đường kẻ ô; bảng không kẻ ô thì đọc bằng doc_chu_trang.")}


def muc_luc(thu_muc: str) -> dict[str, Any]:
    """Danh mục bản vẽ của dự án: ký hiệu, tên, tỷ lệ ghi trên khung tên từng trang. Chỉ đọc."""
    from . import muc_luc as ml

    path = du_an.kiem_thu_muc(thu_muc)
    data = du_an.doc(path)
    ds = []
    for bv in data["ban_ve"]:
        trang = []
        for t in ml.muc_luc_pdf(du_an.duong_dan_ban_ve(path, bv), bv["dpi"]):
            tt = bv["trang"].get(str(t["trang"]), {})
            trang.append({"trang": t["trang"], "ky_hieu": t.get("ky_hieu"), "ten": t.get("ten"),
                          "ty_le_ghi": t.get("ty_le_ghi"), "cong_trinh": t.get("cong_trinh"),
                          "la_ban_scan": t.get("la_ban_scan"),
                          "ty_le_da_hieu_chinh": tt["ty_le"]["tuong_duong"] if tt.get("ty_le") else None})
        ds.append({"id": bv["id"], "ten": bv["ten"], "trang": trang})
    return {"ban_ve": ds, "so_trang": sum(len(b["trang"]) for b in ds),
            "ghi_chu": "Đọc từ khung tên; ô trống (None) là không đọc được, hỏi người dùng hoặc xem_trang."}
