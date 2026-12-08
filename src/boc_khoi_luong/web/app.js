/* Giao diện đo bóc khối lượng. JavaScript thuần, không thư viện ngoài, chạy offline.
 * Mọi khối lượng hiển thị là số do máy chủ (Python) tính; số "tạm tính" khi đang vẽ chỉ để xem trước. */
"use strict";

const $ = (s) => document.querySelector(s);
const SVG = "http://www.w3.org/2000/svg";
const MAU = ["#e03131", "#1971c2", "#2f9e44", "#f08c00", "#9c36b5", "#0c8599", "#c2255c", "#5c940d", "#e8590c", "#3b5bdb"];
const TEN_LOAI = { dai: "Dài", dien_tich: "Diện tích", the_tich: "Thể tích", dem: "Đếm", tep: "Từ tệp" };
const HUONG_DAN = {
  chon: "Kéo để di chuyển bản vẽ, lăn chuột để phóng to. Nhấp vào một phép đo để chọn; kéo các điểm vuông để sửa.",
  ty_le: "Nhấp 2 điểm ở hai đầu một kích thước đã biết (ví dụ đường kích thước 10000), rồi nhập khoảng cách thật bằng mét.",
  dai: "Nhấp từng điểm. Giữ Shift để vẽ ngang, dọc. Nhấp đúp, chuột phải hoặc Enter để kết thúc; Backspace xóa điểm cuối; Esc hủy.",
  dien_tich: "Nhấp các đỉnh đa giác theo một chiều. Nhấp đúp, chuột phải hoặc Enter để khép kín và lưu.",
  the_tich: "Vẽ đa giác như diện tích, sau đó nhập chiều cao hoặc chiều dày (m).",
  dem: "Nhấp vào từng cấu kiện cần đếm. Enter hoặc chuột phải để lưu.",
  lo_mo: "Chọn trước một phép đo diện tích, rồi vẽ đa giác lỗ mở để trừ. Enter để lưu.",
  mau: "Kéo một khung ôm sát MỘT ký hiệu mẫu (đèn, ổ cắm...). Chương trình đếm mọi ký hiệu giống mẫu trên trang, kể cả xoay, lật. Kết quả là đề xuất chờ duyệt.",
  phong: "Nhấp vào bên trong một phòng. Chương trình tô loang theo nét tường để tính diện tích. Kết quả là đề xuất chờ duyệt.",
};
const TEN_VIEC = {
  tu_doc_ty_le: "Tự đọc tỷ lệ", dem_ky_hieu: "Đếm ký hiệu theo chú thích", dem_giong_mau: "Đếm giống mẫu",
  tim_phong: "Tìm phòng", dem_cua: "Đếm cửa", vat_lieu_san: "Vật liệu sàn", doc_bang: "Đọc bảng",
};
const CAM = "#f76707";
const XAM = "#868e96";

const S = {
  khoa: new URLSearchParams(location.hash.slice(1)).get("k") || "",
  data: null, bv: null, trang: null, cheDo: "chon", diem: [], chon: null, hmChon: null,
  zoom: 1, tx: 0, ty: 0, w: 0, h: 0, keo: null, chuot: null, space: false, suaHm: null,
  // bóc tự động
  chonDx: null, hienDx: true, hmLan: {}, khungTam: null, khungBang: [], dangChay: null, ketQua: [],
};

const soVN = (x, n = 2) => (x === null || x === undefined) ? "?" :
  new Intl.NumberFormat("vi-VN", { minimumFractionDigits: n, maximumFractionDigits: n }).format(x);

function bao(text, loi = false) {
  const el = $("#thong-bao");
  el.textContent = text;
  el.classList.toggle("loi", loi);
  clearTimeout(bao.t);
  bao.t = setTimeout(() => { el.textContent = ""; }, loi ? 9000 : 4000);
}

async function api(method, url, body) {
  const opt = { method, headers: { "X-Khoa": S.khoa } };
  if (body !== undefined) {
    opt.headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(Object.assign({}, body, { ban_sua: S.data ? S.data.du_an.ban_sua : null }));
  } else if (method === "DELETE" && S.data) {
    url += (url.includes("?") ? "&" : "?") + "ban_sua=" + S.data.du_an.ban_sua;
  }
  const r = await fetch(url, opt);
  const j = await r.json().catch(() => ({ loi: "Phản hồi không hợp lệ" }));
  if (!r.ok) {
    if (r.status === 409) await taiLai();
    throw new Error(j.loi || r.statusText);
  }
  if (j.trang_thai) { S.data = j.trang_thai; veLai(); }
  return j;
}

async function taiLai() {
  const r = await fetch("/api/du-an", { headers: { "X-Khoa": S.khoa } });
  const j = await r.json();
  if (!r.ok) { bao(j.loi || "Không tải được dự án", true); return; }
  S.data = j;
  if (!S.bv && j.du_an.ban_ve.length) chonTrang(j.du_an.ban_ve[0].id, 1);
  veLai();
}

// ------------------------------------------------------------------ tra cứu
const banVe = () => S.data && S.data.du_an.ban_ve.find((b) => b.id === S.bv);
const tyLe = () => { const b = banVe(); return b && S.trang ? b.trang[String(S.trang)].ty_le : null; };
const hangMuc = (id) => S.data.du_an.hang_muc.find((h) => h.id === id);
const mauHm = (id) => { const i = S.data.du_an.hang_muc.findIndex((h) => h.id === id); return i < 0 ? "#868e96" : MAU[i % MAU.length]; };
const phepDoTrang = () => S.data ? S.data.phep_do.filter((p) => p.ban_ve === S.bv && p.trang === S.trang) : [];
const phepDoChon = () => S.data && S.chon ? S.data.phep_do.find((p) => p.id === S.chon) : null;
const deXuatTatCa = () => (S.data && S.data.de_xuat) || [];
const deXuatTrang = () => deXuatTatCa().filter((d) => d.ban_ve === S.bv && d.trang === S.trang);

// ------------------------------------------------------------------ hiển thị
function veLai() {
  if (!S.data) return;
  $("#ten-du-an").textContent = S.data.du_an.ten + "  |  " + S.data.thu_muc;
  veBanVe(); veHangMuc(); vePhepDo(); veChiTiet(); veDeXuat(); veTongHop(); veTyLe(); veSvg();
}

function moThe(ten) {
  for (const x of document.querySelectorAll("[data-the]")) x.classList.toggle("dang-chon", x.dataset.the === ten);
  for (const s of document.querySelectorAll(".noi-dung-the")) s.classList.toggle("an", s.id !== "the-" + ten);
  if (ten === "kiem-tra") kiemTra();
}

function li(text, onClick, cls) {
  const el = document.createElement("li");
  if (text !== null) el.textContent = text;
  if (onClick) el.addEventListener("click", onClick);
  if (cls) el.className = cls;
  return el;
}

function veBanVe() {
  const ul = $("#ds-ban-ve");
  ul.replaceChildren();
  if (!S.data.du_an.ban_ve.length) {
    ul.append(li("Chưa có bản vẽ. Nhờ Claude: \"thêm bản vẽ D:\\...\\KT-01.pdf vào dự án\".", null, "phu"));
    return;
  }
  for (const b of S.data.du_an.ban_ve) {
    const item = li(null, null);
    item.style.flexDirection = "column";
    item.style.alignItems = "stretch";
    const ten = document.createElement("div");
    ten.textContent = `${b.id}: ${b.ten}`;
    item.append(ten);
    const sub = document.createElement("ul");
    for (let t = 1; t <= b.so_trang; t++) {
      const tt = b.trang[String(t)];
      const so = S.data.phep_do.filter((p) => p.ban_ve === b.id && p.trang === t).length;
      const soDx = deXuatTatCa().filter((d) => d.ban_ve === b.id && d.trang === t).length;
      const x = li(`Trang ${t} (${tt.kho_giay})`, (e) => { e.stopPropagation(); chonTrang(b.id, t); },
        b.id === S.bv && t === S.trang ? "dang-chon" : "");
      const phu = document.createElement("span");
      phu.className = "gia-tri phu";
      phu.textContent = (tt.ty_le ? tt.ty_le.tuong_duong : "chưa tỷ lệ") + (so ? `, ${so} đo` : "") +
        (soDx ? `, ${soDx} chờ duyệt` : "");
      x.append(phu);
      sub.append(x);
    }
    item.append(sub);
    ul.append(item);
  }
}

function veHangMuc() {
  const ul = $("#ds-hang-muc");
  ul.replaceChildren();
  const th = Object.fromEntries(S.data.tong_hop.map((g) => [g.id, g]));
  if (!S.data.du_an.hang_muc.length) ul.append(li("Chưa có hạng mục.", null, "phu"));
  for (const h of S.data.du_an.hang_muc) {
    const item = li(null, () => { S.hmChon = S.hmChon === h.id ? null : h.id; veHangMuc(); },
      S.hmChon === h.id ? "dang-chon" : "");
    const mau = document.createElement("span");
    mau.className = "mau";
    mau.style.background = mauHm(h.id);
    const ten = document.createElement("span");
    ten.textContent = `${h.ma_hieu ? h.ma_hieu + " " : ""}${h.ten}`;
    ten.title = `${h.id}, đơn vị ${h.don_vi}`;
    const gt = document.createElement("span");
    gt.className = "gia-tri";
    gt.textContent = th[h.id] ? th[h.id].hien_thi : "";
    const sua = document.createElement("button");
    sua.className = "nho"; sua.textContent = "Sửa"; sua.title = "Sửa tên, đơn vị, mã hiệu";
    sua.addEventListener("click", (e) => { e.stopPropagation(); batDauSuaHm(h); });
    const xoa = document.createElement("button");
    xoa.className = "nho nguy-hiem"; xoa.textContent = "x"; xoa.title = "Xóa hạng mục (chỉ khi chưa có phép đo)";
    xoa.addEventListener("click", async (e) => {
      e.stopPropagation();
      if (!confirm(`Xóa hạng mục "${h.ten}"?`)) return;
      try { await api("DELETE", `/api/hang-muc/${h.id}`); bao("Đã xóa hạng mục."); } catch (err) { bao(err.message, true); }
    });
    item.append(mau, ten, gt, sua, xoa);
    ul.append(item);
  }
}

function batDauSuaHm(h) {
  const f = $("#form-hang-muc");
  S.suaHm = h.id;
  for (const k of ["ten", "don_vi", "ma_hieu", "nhom"]) f.elements[k].value = h[k] || "";
  f.querySelector("button").textContent = `Lưu sửa ${h.id}`;
  f.elements.ten.focus();
}

function vePhepDo() {
  const ul = $("#ds-phep-do");
  ul.replaceChildren();
  const ds = phepDoTrang();
  if (!ds.length) ul.append(li(S.bv ? "Chưa có phép đo trên trang này." : "", null, "phu"));
  for (const p of ds) {
    const item = li(null, () => { S.chon = p.id; veLai(); }, p.id === S.chon ? "dang-chon" : "");
    const mau = document.createElement("span");
    mau.className = "mau"; mau.style.background = mauHm(p.hang_muc);
    const ten = document.createElement("span");
    ten.textContent = `${p.id} ${p.ten || TEN_LOAI[p.loai]}`;
    if (!p.hang_muc) ten.title = "Chưa gắn hạng mục";
    const gt = document.createElement("span");
    gt.className = "gia-tri"; gt.textContent = p.hien_thi;
    item.append(mau, ten, gt);
    ul.append(item);
  }
}

function oNhap(nhan, ten, giaTri, kieu = "text") {
  const lab = document.createElement("label");
  lab.textContent = nhan;
  const inp = document.createElement("input");
  inp.name = ten; inp.type = kieu;
  if (kieu === "number") { inp.step = "any"; inp.min = "0"; }
  inp.value = giaTri === undefined || giaTri === null ? "" : giaTri;
  lab.append(inp);
  return lab;
}

function chonHangMuc(giaTri) {
  const sel = document.createElement("select");
  sel.name = "hang_muc";
  sel.append(new Option("(chưa gắn hạng mục)", ""));
  for (const h of S.data.du_an.hang_muc) sel.append(new Option(`${h.ten} (${h.don_vi})`, h.id, false, h.id === giaTri));
  return sel;
}

const truThanhChu = (tru) => (tru || []).map((t) => `${t.ten}; ${t.rong}; ${t.cao}; ${t.so_luong}`).join("\n");

function docTru(text) {
  const ds = [];
  for (const dong of (text || "").split("\n")) {
    if (!dong.trim()) continue;
    const a = dong.split(";").map((x) => x.trim());
    const so = (x) => Number(String(x || "").replace(",", "."));
    if (a.length < 3) throw new Error(`Dòng trừ "${dong}" cần dạng: tên; rộng; cao; số lượng`);
    ds.push({ ten: a[0] || "Lỗ mở", rong: so(a[1]), cao: so(a[2]), so_luong: a[3] ? so(a[3]) : 1 });
  }
  return ds;
}

function veChiTiet() {
  const box = $("#chi-tiet");
  box.replaceChildren();
  const p = phepDoChon();
  if (!p) return;
  const tieuDe = document.createElement("h3");
  tieuDe.textContent = `${p.id}: ${TEN_LOAI[p.loai]}`;
  const gt = document.createElement("div");
  gt.className = "gia-tri-lon"; gt.textContent = p.hien_thi;
  const dg = document.createElement("div");
  dg.className = "phu"; dg.textContent = p.dien_giai;
  box.append(tieuDe, gt, dg);
  for (const c of p.canh_bao || []) {
    const w = document.createElement("div"); w.className = "canh-bao"; w.textContent = c; box.append(w);
  }
  const f = document.createElement("form");
  f.append(oNhap("Tên", "ten", p.ten));
  const labHm = document.createElement("label"); labHm.textContent = "Hạng mục"; labHm.append(chonHangMuc(p.hang_muc));
  f.append(labHm);
  if (p.loai !== "tep") {
    const hang = document.createElement("div"); hang.className = "hang";
    if (p.loai === "dai" || p.loai === "the_tich") hang.append(oNhap("Chiều cao (m)", "chieu_cao", p.chieu_cao, "number"));
    if (p.loai === "dai") hang.append(oNhap("Dày (m)", "day", p.day, "number"));
    hang.append(oNhap("Hệ số", "he_so", p.he_so, "number"));
    f.append(hang);
    if (p.loai !== "dem") {
      const lab = document.createElement("label");
      lab.textContent = "Trừ theo kích thước (tên; rộng; cao; số lượng)";
      const ta = document.createElement("textarea"); ta.name = "tru"; ta.rows = 2; ta.value = truThanhChu(p.tru);
      lab.append(ta); f.append(lab);
    }
  } else {
    f.append(oNhap("Hệ số", "he_so", p.he_so, "number"));
  }
  f.append(oNhap("Ghi chú", "ghi_chu", p.ghi_chu));
  const nut = document.createElement("div"); nut.className = "nut-hop";
  const luu = document.createElement("button"); luu.textContent = "Lưu thay đổi"; luu.className = "chinh"; luu.type = "submit";
  nut.append(luu);
  if (p.lo_mo && p.lo_mo.length) {
    const xLo = document.createElement("button"); xLo.type = "button"; xLo.textContent = `Bỏ ${p.lo_mo.length} lỗ mở`;
    xLo.addEventListener("click", () => suaPhepDo(p.id, { lo_mo: null }));
    nut.append(xLo);
  }
  const xoa = document.createElement("button"); xoa.type = "button"; xoa.textContent = "Xóa"; xoa.className = "nguy-hiem";
  xoa.addEventListener("click", () => xoaPhepDo(p));
  nut.append(xoa);
  f.append(nut);
  f.addEventListener("submit", (e) => {
    e.preventDefault();
    const thay = { ten: f.elements.ten.value, hang_muc: f.elements.hang_muc.value || null, ghi_chu: f.elements.ghi_chu.value };
    const so = (k) => f.elements[k] && f.elements[k].value !== "" ? Number(f.elements[k].value) : null;
    thay.he_so = so("he_so") || 1;
    if (p.loai !== "tep") {
      if (f.elements.chieu_cao) thay.chieu_cao = so("chieu_cao");
      if (f.elements.day) thay.day = so("day");
      if (f.elements.tru) {
        try { thay.tru = docTru(f.elements.tru.value); } catch (err) { bao(err.message, true); return; }
        if (!thay.tru.length) thay.tru = null;
      }
    }
    suaPhepDo(p.id, thay);
  });
  box.append(f);
}

async function suaPhepDo(id, thay) {
  try { const j = await api("PUT", `/api/phep-do/${id}`, thay); bao(`Đã lưu ${id}: ${j.ket_qua.hien_thi}`); }
  catch (err) { bao(err.message, true); }
}

async function xoaPhepDo(p) {
  if (!confirm(`Xóa phép đo ${p.id} (${p.ten || TEN_LOAI[p.loai]}, ${p.hien_thi})?\nBản đầy đủ vẫn được giữ trong du-an.json (mục da_xoa).`)) return;
  try { await api("DELETE", `/api/phep-do/${p.id}`); S.chon = null; veLai(); bao(`Đã xóa ${p.id}.`); }
  catch (err) { bao(err.message, true); }
}

function veTongHop() {
  const tb = $("#bang-tong-hop tbody");
  tb.replaceChildren();
  for (const g of S.data.tong_hop) {
    const tr = document.createElement("tr");
    const a = document.createElement("td"); a.textContent = `${g.ma_hieu || "[Chờ bổ sung]"} ${g.ten}`;
    const b = document.createElement("td"); b.textContent = g.don_vi;
    const c = document.createElement("td"); c.className = "so";
    c.textContent = g.khoi_luong === null ? "chưa có" : soVN(g.khoi_luong, 3);
    if (g.phep_do_khong_cong_duoc.length) { c.textContent += " (!)"; c.title = g.phep_do_khong_cong_duoc.join("\n"); }
    tr.append(a, b, c);
    tb.append(tr);
  }
}

async function kiemTra() {
  const box = $("#ket-qua-kiem-tra");
  try {
    const r = await fetch("/api/kiem-tra", { headers: { "X-Khoa": S.khoa } });
    const j = await r.json();
    box.replaceChildren();
    const kl = document.createElement("p"); kl.textContent = j.ket_luan; box.append(kl);
    const ul = document.createElement("ul");
    for (const [ds, cls, nhan] of [[j.loi, "muc-loi", "Lỗi"], [j.canh_bao, "muc-canh-bao", "Cảnh báo"], [j.nhac, "muc-nhac", "Nhắc"]]) {
      for (const v of ds) { const x = document.createElement("li"); x.className = cls; x.textContent = `${nhan}: ${v.noi_dung}`; ul.append(x); }
    }
    box.append(ul);
  } catch (err) { bao(err.message, true); }
}

// ------------------------------------------------------------------ đề xuất chờ duyệt
function phan(tag, cls, text) {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined && text !== null) el.textContent = text;
  return el;
}

function nut(text, cls, onClick, title) {
  const b = phan("button", cls, text);
  b.type = "button";
  if (title) b.title = title;
  b.addEventListener("click", (e) => { e.stopPropagation(); onClick(); });
  return b;
}

function veDeXuat() {
  const tatCa = deXuatTatCa();
  const ds = deXuatTrang();
  $("#the-nut-de-xuat").textContent = tatCa.length ? `Đề xuất (${tatCa.length})` : "Đề xuất";
  const box = $("#ds-de-xuat");
  box.replaceChildren();
  const khac = tatCa.length - ds.length;
  $("#de-xuat-trang-khac").textContent = khac ? `Còn ${khac} đề xuất chờ duyệt ở trang khác (xem số "chờ duyệt" ở danh sách bản vẽ).` : "";
  if (!ds.length) {
    box.append(phan("p", "phu", S.bv ? "Trang này chưa có đề xuất chờ duyệt. Dùng các nút ở thanh Tự động." : ""));
    return;
  }
  const theoLan = new Map();
  for (const d of ds) {
    if (!theoLan.has(d.lan)) theoLan.set(d.lan, []);
    theoLan.get(d.lan).push(d);
  }
  for (const [lan, items] of theoLan) box.append(veLuot(lan, items));
}

function veLuot(lan, items) {
  const nhom = phan("div", "nhom-dx");
  const dau = phan("div", "dau-luot");
  dau.append(phan("strong", null, lan));
  const dau0 = items[0];
  dau.append(phan("span", "phu", `${TEN_VIEC[dau0.cong_cu] || dau0.cong_cu || ""}${dau0.mo_ta_lan ? ": " + dau0.mo_ta_lan : ""}, ${items.length} đề xuất`));
  nhom.append(dau);

  const sel = document.createElement("select");
  sel.title = "Hạng mục gắn cho phép đo khi duyệt";
  sel.append(new Option("(giữ hạng mục của đề xuất)", ""));
  for (const h of S.data.du_an.hang_muc) sel.append(new Option(`${h.ten} (${h.don_vi})`, h.id, false, h.id === S.hmLan[lan]));
  sel.addEventListener("change", () => { S.hmLan[lan] = sel.value || null; });
  sel.addEventListener("click", (e) => e.stopPropagation());
  const labHm = phan("label", "chon-hm", "Hạng mục khi duyệt");
  labHm.append(sel);
  nhom.append(labHm);

  const caLuot = deXuatTatCa().filter((d) => d.lan === lan).length === items.length;
  const chonLuot = () => caLuot ? { lan } : { ma: items.map((d) => d.id) };
  const hang = phan("div", "nut-hop trai");
  hang.append(
    nut("Duyệt cả lượt", "chinh", () => {
      const hm = S.hmLan[lan] ? hangMuc(S.hmLan[lan]) : null;
      if (!confirm(`Duyệt ${items.length} đề xuất của ${lan} thành phép đo${hm ? `, gắn hạng mục "${hm.ten}"` : ""}?\nSau khi duyệt, số được tính vào bảng khối lượng.`)) return;
      duyetDeXuat(chonLuot(), lan);
    }),
    nut("Bỏ cả lượt", "nguy-hiem", () => {
      if (!confirm(`Bỏ ${items.length} đề xuất của ${lan}? Không tính vào khối lượng; bản đầy đủ vẫn giữ trong du-an.json (mục de_xuat_da_xu_ly).`)) return;
      boDeXuat(chonLuot());
    }));
  nhom.append(hang);

  const ul = phan("ul", "ds");
  for (const d of items) {
    const item = li(null, () => { S.chonDx = S.chonDx === d.id ? null : d.id; veDeXuat(); veSvg(); },
      d.id === S.chonDx ? "dang-chon" : "");
    const mau = phan("span", "mau mau-dx");
    const ten = phan("span", "ten-dx", `${d.id} ${d.ten || TEN_LOAI[d.loai]}`);
    ten.title = [d.ly_do, ...(d.canh_bao || [])].filter(Boolean).join("\n");
    item.append(mau, ten);
    if (d.do_tin_cay !== undefined && d.do_tin_cay !== null) {
      const tc = phan("span", "tin-cay" + (d.do_tin_cay < 0.7 ? " thap" : ""), `${Math.round(d.do_tin_cay * 100)}%`);
      tc.title = "Độ tin cậy do thuật toán chấm";
      item.append(tc);
    }
    item.append(phan("span", "gia-tri", d.hien_thi),
      nut("Duyệt", "nho", () => duyetDeXuat({ ma: [d.id] }, lan), "Duyệt đề xuất này thành phép đo"),
      nut("Bỏ", "nho nguy-hiem", () => boDeXuat({ ma: [d.id] }), "Bỏ đề xuất này (không tính)"));
    ul.append(item);
    if (d.id === S.chonDx) {
      const ct = phan("li", "chi-tiet-dx");
      const dong = [];
      if (d.ly_do) dong.push(d.ly_do);
      if (d.diem_nghi_ngo && d.diem_nghi_ngo.length) dong.push(`${d.diem_nghi_ngo.length} điểm nghi ngờ (vòng xám), không đếm; xem trên bản vẽ, cần thì đếm tay.`);
      if (d.dien_giai) dong.push(d.dien_giai);
      for (const c of d.canh_bao || []) dong.push("Cảnh báo: " + c);
      ct.textContent = dong.join("\n") || "Không có ghi chú.";
      ul.append(ct);
    }
  }
  nhom.append(ul);
  return nhom;
}

async function duyetDeXuat(chon, lan) {
  const body = Object.assign({ hang_muc: S.hmLan[lan] || null }, chon);
  try {
    const j = await api("POST", "/api/de-xuat/duyet", body);
    const ds = j.ket_qua.phep_do || [];
    const chuaGan = ds.filter((p) => !p.hang_muc).length;
    S.chonDx = null;
    veLai();
    bao(`Đã duyệt ${j.ket_qua.so_da_duyet} đề xuất thành phép đo` + (chuaGan ? `; ${chuaGan} phép đo chưa gắn hạng mục.` : "."));
  } catch (err) { bao(err.message, true); }
}

async function boDeXuat(chon) {
  try {
    const j = await api("POST", "/api/de-xuat/bo", chon);
    S.chonDx = null;
    veLai();
    bao(`Đã bỏ ${j.ket_qua.so_da_bo} đề xuất.`);
  } catch (err) { bao(err.message, true); }
}

// ------------------------------------------------------------------ bóc tự động
function datBan(ban) {
  document.body.classList.toggle("dang-chay", ban);
  for (const b of document.querySelectorAll(".nut-tu-dong")) b.disabled = ban;
}

async function tuDong(viec, thamSo) {
  if (!S.bv) throw new Error("Chọn một trang bản vẽ trước.");
  if (S.dangChay) throw new Error(`Đang chạy "${TEN_VIEC[S.dangChay]}", đợi xong rồi làm tiếp.`);
  S.dangChay = viec;
  datBan(true);
  bao(`Đang chạy: ${TEN_VIEC[viec]}...`);
  try {
    const j = await api("POST", "/api/tu-dong", Object.assign({ viec, ban_ve: S.bv, trang: S.trang }, thamSo || {}));
    return j.ket_qua;
  } finally {
    S.dangChay = null;
    datBan(false);
  }
}

const motDoiTuong = (x) => (x && typeof x === "object" && !Array.isArray(x)) ? x : {};

function ghiKetQua(viec, kq, loi) {
  S.ketQua.unshift({ viec, kq: motDoiTuong(kq), loi, luc: new Date().toLocaleTimeString("vi-VN") });
  S.ketQua = S.ketQua.slice(0, 4);
  veKetQua();
}

function veKetQua() {
  const box = $("#ket-qua-tu-dong");
  box.replaceChildren();
  if (!S.ketQua.length) return;
  for (const { viec, kq, loi, luc } of S.ketQua) {
    const the = phan("div", "kq-tu-dong" + (loi ? " co-loi" : ""));
    the.append(phan("strong", null, `${TEN_VIEC[viec] || viec}${kq.lan ? " (" + kq.lan + ")" : ""}`), phan("span", "phu", " " + luc));
    if (loi) the.append(phan("div", "muc-loi", loi));
    const tomTat = kq.tom_tat || (kq.quyet_dinh === "hoi" ? "Chưa kết luận được, cần anh chị chọn." : "");
    if (tomTat) the.append(phan("div", null, tomTat));
    if (kq.ly_do && kq.ly_do !== tomTat) the.append(phan("div", "phu", kq.ly_do));
    if (Array.isArray(kq.de_xuat)) the.append(phan("div", "phu", `${kq.de_xuat.length} đề xuất mới chờ duyệt.`));
    for (const c of kq.canh_bao || []) the.append(phan("div", "canh-bao", typeof c === "string" ? c : JSON.stringify(c)));
    box.append(the);
  }
  box.append(nut("Xóa thông báo", "nho", () => { S.ketQua = []; veKetQua(); }));
}

async function chayViec(viec, thamSo) {
  try {
    const kq = await tuDong(viec, thamSo);
    ghiKetQua(viec, kq, null);
    const o = motDoiTuong(kq);
    bao(`${TEN_VIEC[viec]}: ${o.tom_tat || (Array.isArray(o.de_xuat) ? o.de_xuat.length + " đề xuất chờ duyệt" : "xong")}`);
    if (o.lan) moThe("de-xuat");
    return kq;
  } catch (err) {
    ghiKetQua(viec, null, err.message);
    bao(`${TEN_VIEC[viec]}: ${err.message}`, true);
    moThe("de-xuat");
    return null;
  }
}

function tenTyLe(qd) {
  if (!qd) return null;
  if (typeof qd === "string") return qd;
  return qd.ty_le || (qd.mau_so ? `1:${qd.mau_so}` : null);
}

async function tuDocTyLe() {
  if (!S.bv) { bao("Chọn một trang bản vẽ trước.", true); return; }
  const kq = await chayViec("tu_doc_ty_le", { ap_dung: false });
  if (!kq) return;
  const qd = motDoiTuong(kq.quyet_dinh && typeof kq.quyet_dinh === "object" ? kq.quyet_dinh : kq);
  const tl = tenTyLe(qd);
  if (qd.quyet_dinh === "ap_dung" && tl) {
    if (!confirm(`Tự đọc được tỷ lệ ${tl}.\n${qd.ly_do || ""}\n\nÁp dụng tỷ lệ này cho trang ${S.trang}?`)) return;
    if (await chayViec("tu_doc_ty_le", { ap_dung: true })) bao(`Đã áp dụng tỷ lệ ${tl} cho trang ${S.trang}.`);
    return;
  }
  const luaChon = (qd.lua_chon || []).map((x) => tenTyLe(x)).filter(Boolean);
  const text = prompt(`Chưa kết luận được tỷ lệ của trang.\n${qd.ly_do || ""}\n` +
    (luaChon.length ? `Tỷ lệ tìm thấy: ${luaChon.join(", ")}\n` : "") +
    "Nhập tỷ lệ muốn dùng (ví dụ 1:100), hoặc Hủy để tự đo bằng 2 điểm:", luaChon[0] || "");
  if (!text) return;
  try {
    await api("POST", "/api/ty-le", { ban_ve: S.bv, trang: S.trang, cach: "ty_le", ty_le: text, ap_dung_moi_trang: false });
    bao(`Đã đặt tỷ lệ ${text} cho trang ${S.trang}.`);
  } catch (err) { bao(err.message, true); }
}

async function demGiongMau(khung) {
  const ten = prompt("Tên ký hiệu mẫu (ví dụ: Đèn ốp trần). Có thể để trống:", "");
  if (ten === null) { S.khungTam = null; veSvg(); return; }
  await chayViec("dem_giong_mau", { khung_mau: khung, ten, hang_muc: S.hmChon });
  S.khungTam = null;
  veSvg();
}

async function timPhong(diem) {
  await chayViec("tim_phong", { diem, hang_muc: S.hmChon });
}

async function bocCaTrang() {
  if (!S.bv) { bao("Chọn một trang bản vẽ trước.", true); return; }
  const viec = [["dem_ky_hieu", {}], ["dem_cua", {}], ["tim_phong", { tat_ca: true }], ["vat_lieu_san", {}]];
  let ok = 0;
  for (const [v, ts] of viec) if (await chayViec(v, ts)) ok++;
  moThe("de-xuat");
  bao(`Bóc tự động cả trang: ${ok}/${viec.length} việc chạy xong. Xem và duyệt ở thẻ Đề xuất.`, ok < viec.length);
}

function oBang(c) {
  if (c === null || c === undefined) return "";
  if (typeof c === "object") return c.text ?? c.chu ?? c.noi_dung ?? JSON.stringify(c);
  return String(c);
}

async function docBang() {
  if (!S.bv) { bao("Chọn một trang bản vẽ trước.", true); return; }
  const kq = await chayViec("doc_bang", {});
  if (!kq) return;
  const ds = Array.isArray(kq) ? kq : (kq.bang || kq.ds || []);
  S.khungBang = ds.map((b) => b && b.khung).filter((k) => Array.isArray(k) && k.length === 4);
  veSvg();
  const box = $("#noi-dung-bang");
  box.replaceChildren();
  if (!ds.length) box.append(phan("p", null, "Không tìm thấy bảng kẻ ô nào trên trang."));
  ds.forEach((b, i) => {
    box.append(phan("h4", null, `${i + 1}. ${b.tieu_de || "Bảng không có tiêu đề"}`));
    const tb = document.createElement("table");
    tb.className = "bang-doc";
    for (const hang of b.hang || []) {
      const tr = document.createElement("tr");
      for (const c of hang) tr.append(phan("td", null, oBang(c)));
      tb.append(tr);
    }
    box.append(tb);
  });
  $("#hop-bang").showModal();
}

function veTyLe() {
  const el = $("#trang-thai-ty-le");
  if (!S.bv) { el.textContent = ""; return; }
  const t = tyLe();
  el.className = t ? "co" : "chua";
  el.textContent = t ? `Tỷ lệ trang: ${t.cach === "hai_diem" ? "đo 2 điểm" : t.ty_le}, tương đương ${t.tuong_duong}` :
    "Trang chưa hiệu chỉnh tỷ lệ: chưa tính được dài, diện tích";
}

// ------------------------------------------------------------------ SVG
function svgEl(ten, thuocTinh, cha) {
  const el = document.createElementNS(SVG, ten);
  for (const [k, v] of Object.entries(thuocTinh)) el.setAttribute(k, v);
  if (cha) cha.append(el);
  return el;
}

const chuoiDiem = (ds) => ds.map((p) => `${p[0]},${p[1]}`).join(" ");

function trongTam(ds) {
  let x = 0, y = 0;
  for (const p of ds) { x += p[0]; y += p[1]; }
  return [x / ds.length, y / ds.length];
}

function nhan(g, x, y, text, mau) {
  const k = 1 / S.zoom;
  const t = svgEl("text", { x, y, fill: mau, "font-size": 13 * k, "stroke-width": 3 * k, "text-anchor": "middle" }, g);
  t.textContent = text;
}

function veSvg() {
  const svg = $("#ve");
  svg.replaceChildren();
  if (!S.bv || !S.w) return;
  const k = 1 / S.zoom;
  for (const p of phepDoTrang()) {
    if (p.loai === "tep") continue;
    const mau = mauHm(p.hang_muc);
    const chon = p.id === S.chon;
    const g = svgEl("g", { "data-id": p.id }, svg);
    const net = { stroke: mau, "stroke-width": (chon ? 4 : 2.5) * k, "stroke-linejoin": "round", "stroke-linecap": "round" };
    if (p.loai === "dai") {
      svgEl("polyline", Object.assign({ points: chuoiDiem(p.diem), fill: "none" }, net), g);
      const giua = p.diem[Math.floor((p.diem.length - 1) / 2)];
      nhan(g, giua[0], giua[1] - 8 * k, p.hien_thi, mau);
    } else if (p.loai === "dien_tich" || p.loai === "the_tich") {
      svgEl("polygon", Object.assign({ points: chuoiDiem(p.diem), fill: mau, "fill-opacity": chon ? 0.3 : 0.18 }, net), g);
      for (const lo of p.lo_mo || []) {
        svgEl("polygon", { points: chuoiDiem(lo), fill: "#ffffff", "fill-opacity": 0.75, stroke: mau,
          "stroke-width": 1.5 * k, "stroke-dasharray": `${6 * k} ${4 * k}` }, g);
      }
      const c = trongTam(p.diem);
      nhan(g, c[0], c[1], p.hien_thi, mau);
    } else if (p.loai === "dem") {
      p.diem.forEach((d, i) => {
        svgEl("circle", { cx: d[0], cy: d[1], r: (chon ? 9 : 7) * k, fill: mau, "fill-opacity": 0.85, stroke: "#fff", "stroke-width": 1.5 * k }, g);
        const t = svgEl("text", { x: d[0], y: d[1] - 10 * k, fill: mau, "font-size": 11 * k, "stroke-width": 3 * k, "text-anchor": "middle" }, g);
        t.textContent = String(i + 1);
      });
    }
    if (chon && S.cheDo === "chon") {
      p.diem.forEach((d, i) => {
        svgEl("rect", { x: d[0] - 5 * k, y: d[1] - 5 * k, width: 10 * k, height: 10 * k, fill: "#fff", stroke: mau,
          "stroke-width": 2 * k, "data-dinh": i, "data-id": p.id, cursor: "move" }, svg);
      });
    }
  }
  const t = tyLe();
  if (t && t.cach === "hai_diem" && S.cheDo === "ty_le") {
    svgEl("line", { x1: t.diem_1[0], y1: t.diem_1[1], x2: t.diem_2[0], y2: t.diem_2[1], stroke: "#00a99d",
      "stroke-width": 2 * k, "stroke-dasharray": `${8 * k} ${4 * k}` }, svg);
  }
  if (S.hienDx) for (const d of deXuatTrang()) veMotDeXuat(svg, d, k);
  for (const b of S.khungBang) veKhung(svg, b, "#00a99d", k);
  if (S.khungTam) veKhung(svg, hopBao(S.khungTam), CAM, k);
  veDangVe(svg, k);
}

function hopBao(hai) {
  const [a, b] = hai;
  return [Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])];
}

function veKhung(svg, kh, mau, k) {
  svgEl("rect", { x: kh[0], y: kh[1], width: kh[2] - kh[0], height: kh[3] - kh[1], fill: mau, "fill-opacity": 0.06,
    stroke: mau, "stroke-width": 2 * k, "stroke-dasharray": `${6 * k} ${4 * k}`, "pointer-events": "none" }, svg);
}

// Đề xuất chờ duyệt: nét đứt màu cam; điểm nghi ngờ: vòng xám có dấu hỏi (không đếm).
function veMotDeXuat(svg, d, k) {
  const chon = d.id === S.chonDx;
  const g = svgEl("g", { "data-dx": d.id, cursor: "pointer" }, svg);
  const net = { stroke: CAM, "stroke-width": (chon ? 3.5 : 2) * k, "stroke-dasharray": `${7 * k} ${4 * k}`,
    "stroke-linejoin": "round" };
  if (d.loai === "dem") {
    for (const p of d.diem) {
      svgEl("circle", Object.assign({ cx: p[0], cy: p[1], r: (chon ? 11 : 9) * k, fill: CAM, "fill-opacity": chon ? 0.25 : 0.1 },
        net, { "stroke-dasharray": `${3 * k} ${2.5 * k}` }), g);
    }
  } else if (d.loai === "dai") {
    svgEl("polyline", Object.assign({ points: chuoiDiem(d.diem), fill: "none" }, net), g);
  } else {
    svgEl("polygon", Object.assign({ points: chuoiDiem(d.diem), fill: CAM, "fill-opacity": chon ? 0.2 : 0.07 }, net), g);
    const c = trongTam(d.diem);
    nhan(g, c[0], c[1], `${d.ten ? d.ten + ": " : ""}${d.hien_thi}`, CAM);
  }
  for (const p of d.diem_nghi_ngo || []) {
    svgEl("circle", { cx: p[0], cy: p[1], r: 9 * k, fill: XAM, "fill-opacity": 0.12, stroke: XAM, "stroke-width": 2 * k,
      "stroke-dasharray": `${3 * k} ${2.5 * k}` }, g);
    const q = svgEl("text", { x: p[0], y: p[1] + 4 * k, fill: XAM, "font-size": 11 * k, "stroke-width": 3 * k, "text-anchor": "middle" }, g);
    q.textContent = "?";
  }
}

function veDangVe(svg, k) {
  if (!S.diem.length) return;
  const ds = S.diem.slice();
  if (S.chuot && S.cheDo !== "dem") ds.push(S.chuot);
  const mau = S.cheDo === "ty_le" ? "#00a99d" : S.cheDo === "lo_mo" ? "#868e96" : "#f08c00";
  if (S.cheDo === "dem") {
    for (const d of ds) svgEl("circle", { cx: d[0], cy: d[1], r: 7 * k, fill: mau, stroke: "#fff", "stroke-width": 1.5 * k }, svg);
  } else {
    const kin = ["dien_tich", "the_tich", "lo_mo"].includes(S.cheDo);
    svgEl(kin ? "polygon" : "polyline", { points: chuoiDiem(ds), fill: kin ? mau : "none", "fill-opacity": 0.15,
      stroke: mau, "stroke-width": 2 * k, "stroke-dasharray": `${8 * k} ${4 * k}` }, svg);
    for (const d of S.diem) svgEl("circle", { cx: d[0], cy: d[1], r: 3.5 * k, fill: mau }, svg);
  }
  const tt = tamTinh(ds);
  if (tt) nhan(svg, ds[ds.length - 1][0], ds[ds.length - 1][1] - 14 * k, tt, mau);
}

function tamTinh(ds) {
  const t = tyLe();
  if (S.cheDo === "dem") return `${ds.length} cái`;
  if (!t) return S.cheDo === "ty_le" ? "" : "chưa có tỷ lệ";
  const m = t.m_moi_px;
  let dai = 0;
  for (let i = 0; i + 1 < ds.length; i++) dai += Math.hypot(ds[i + 1][0] - ds[i][0], ds[i + 1][1] - ds[i][1]);
  if (S.cheDo === "dai" || S.cheDo === "ty_le") return `${soVN(dai * m)} m (tạm tính)`;
  if (ds.length < 3) return "";
  let s = 0;
  for (let i = 0; i < ds.length; i++) { const a = ds[i], b = ds[(i + 1) % ds.length]; s += a[0] * b[1] - b[0] * a[1]; }
  return `${soVN(Math.abs(s) / 2 * m * m)} m2 (tạm tính)`;
}

// ------------------------------------------------------------------ xem, phóng to
function apDungBienDoi() {
  $("#lop").style.transform = `translate(${S.tx}px, ${S.ty}px) scale(${S.zoom})`;
  $("#muc-zoom").textContent = Math.round(S.zoom * 100) + "%";
}

function zoomTai(heSo, cx, cy) {
  const z = Math.min(8, Math.max(0.05, S.zoom * heSo));
  S.tx = cx - (cx - S.tx) * (z / S.zoom);
  S.ty = cy - (cy - S.ty) * (z / S.zoom);
  S.zoom = z;
  apDungBienDoi();
  veSvg();
}

function vuaKhung() {
  if (!S.w) return;
  const k = $("#khung").getBoundingClientRect();
  S.zoom = Math.min(k.width / S.w, k.height / S.h) * 0.97;
  S.tx = (k.width - S.w * S.zoom) / 2;
  S.ty = (k.height - S.h * S.zoom) / 2;
  apDungBienDoi();
  veSvg();
}

function chonTrang(bv, trang) {
  S.bv = bv; S.trang = trang; S.chon = null; S.diem = []; S.w = 0;
  S.chonDx = null; S.khungBang = []; S.khungTam = null;
  const anh = $("#anh");
  $("#trong").classList.remove("an");
  $("#trong").textContent = "Đang tạo ảnh trang...";
  anh.onload = () => {
    S.w = anh.naturalWidth; S.h = anh.naturalHeight;
    const svg = $("#ve");
    svg.setAttribute("width", S.w); svg.setAttribute("height", S.h);
    svg.setAttribute("viewBox", `0 0 ${S.w} ${S.h}`);
    $("#trong").classList.add("an");
    vuaKhung();
    veLai();
  };
  anh.onerror = () => { $("#trong").textContent = "Không tạo được ảnh trang (xem thông báo của Claude hoặc tệp PDF)."; };
  anh.src = `/api/anh?ban_ve=${encodeURIComponent(bv)}&trang=${trang}&k=${encodeURIComponent(S.khoa)}`;
  veLai();
}

function diemAnh(e) {
  const r = $("#anh").getBoundingClientRect();
  let x = (e.clientX - r.left) / r.width * S.w;
  let y = (e.clientY - r.top) / r.height * S.h;
  if (e.shiftKey && S.diem.length && S.cheDo !== "dem") {
    const p = S.diem[S.diem.length - 1];
    if (Math.abs(x - p[0]) > Math.abs(y - p[1])) y = p[1]; else x = p[0];
  }
  return [Math.round(x * 100) / 100, Math.round(y * 100) / 100];
}

function datCheDo(cd) {
  S.cheDo = cd; S.diem = [];
  for (const b of document.querySelectorAll("[data-che-do]")) b.classList.toggle("dang-chon", b.dataset.cheDo === cd);
  $("#khung").classList.toggle("ve", cd !== "chon");
  $("#khung").focus();
  $("#huong-dan").textContent = HUONG_DAN[cd];
  if (cd === "lo_mo") {
    const p = phepDoChon();
    if (!p || !["dien_tich", "the_tich"].includes(p.loai)) bao("Chọn một phép đo diện tích hoặc thể tích trước khi vẽ lỗ mở.", true);
  }
  veSvg();
}

// ------------------------------------------------------------------ kết thúc nét vẽ
function boTrung(ds) {
  const out = [];
  for (const p of ds) {
    const q = out[out.length - 1];
    if (!q || Math.hypot(p[0] - q[0], p[1] - q[1]) > 0.5) out.push(p);
  }
  return out;
}

async function ketThuc() {
  let ds = S.cheDo === "dem" ? S.diem.slice() : boTrung(S.diem);
  const cd = S.cheDo;
  const toiThieu = { dai: 2, dien_tich: 3, the_tich: 3, dem: 1, lo_mo: 3, ty_le: 2 }[cd];
  if (!toiThieu) return;
  if (ds.length < toiThieu) { bao(`Cần ít nhất ${toiThieu} điểm.`, true); return; }
  if (cd === "ty_le") {
    const text = prompt("Khoảng cách thật giữa hai điểm (mét), ví dụ 10 hoặc 3,6:");
    S.diem = [];
    if (!text) { veSvg(); return; }
    const kc = Number(text.replace(",", "."));
    const apTatCa = confirm("Áp dụng tỷ lệ này cho mọi trang của bản vẽ?\nOK: mọi trang. Cancel: chỉ trang này.");
    try {
      await api("POST", "/api/ty-le", { ban_ve: S.bv, trang: S.trang, cach: "hai_diem", diem_1: ds[0], diem_2: ds[1],
        khoang_cach_m: kc, ap_dung_moi_trang: apTatCa });
      bao(`Đã hiệu chỉnh: ${tyLe().tuong_duong}`);
      datCheDo("chon");
    } catch (err) { bao(err.message, true); veSvg(); }
    return;
  }
  if (cd === "lo_mo") {
    const p = phepDoChon();
    S.diem = [];
    if (!p || !["dien_tich", "the_tich"].includes(p.loai)) { bao("Chọn phép đo diện tích trước.", true); veSvg(); return; }
    await suaPhepDo(p.id, { lo_mo: (p.lo_mo || []).concat([ds]) });
    return;
  }
  moHopLuu(cd, ds);
}

function moHopLuu(cd, ds) {
  const hop = $("#hop-luu");
  const f = $("#form-luu");
  f.reset();
  $("#tieu-de-luu").textContent = `Lưu phép đo: ${TEN_LOAI[cd]}`;
  $("#tam-tinh").textContent = "Xem trước: " + (tamTinh(ds) || "") + ". Số chính thức do chương trình tính khi lưu.";
  const sel = f.elements.hang_muc;
  sel.replaceChildren(new Option("(chưa gắn hạng mục)", ""));
  for (const h of S.data.du_an.hang_muc) sel.append(new Option(`${h.ten} (${h.don_vi})`, h.id, false, h.id === S.hmChon));
  for (const lab of f.querySelectorAll("label")) {
    const chi = [...lab.classList].filter((c) => c.startsWith("chi-"));
    lab.classList.toggle("an", chi.length > 0 && !chi.includes("chi-" + cd.replace("_", "-")));
  }
  f.elements.chieu_cao.required = cd === "the_tich";
  hop.returnValue = "";
  hop.showModal();
  hop.onclose = async () => {
    if (hop.returnValue !== "luu") { S.diem = []; veSvg(); return; }
    const so = (k) => f.elements[k].value !== "" ? Number(f.elements[k].value) : null;
    const body = { ban_ve: S.bv, trang: S.trang, loai: cd, diem: ds, ten: f.elements.ten.value,
      hang_muc: f.elements.hang_muc.value || null, he_so: so("he_so") || 1, ghi_chu: f.elements.ghi_chu.value };
    if (cd === "dai" || cd === "the_tich") body.chieu_cao = so("chieu_cao");
    if (cd === "dai") body.day = so("day");
    try {
      if (cd !== "dem") body.tru = docTru(f.elements.tru.value);
      const j = await api("POST", "/api/phep-do", body);
      S.diem = []; S.chon = j.ket_qua.id;
      veLai();
      bao(`Đã lưu ${j.ket_qua.id}: ${j.ket_qua.hien_thi}`);
    } catch (err) { bao(err.message, true); }
  };
}

// ------------------------------------------------------------------ sự kiện
function ganSuKien() {
  const khung = $("#khung");
  for (const b of document.querySelectorAll("[data-che-do]")) b.addEventListener("click", () => datCheDo(b.dataset.cheDo));
  $("#nut-phong-to").addEventListener("click", () => { const r = khung.getBoundingClientRect(); zoomTai(1.25, r.width / 2, r.height / 2); });
  $("#nut-thu-nho").addEventListener("click", () => { const r = khung.getBoundingClientRect(); zoomTai(0.8, r.width / 2, r.height / 2); });
  $("#nut-vua-khung").addEventListener("click", vuaKhung);
  $("#nut-ty-le-so").addEventListener("click", async () => {
    if (!S.bv) return;
    const text = prompt("Tỷ lệ bản vẽ ghi trên khung tên (ví dụ 1:100).\nChỉ đúng khi PDF in đúng khổ giấy; nên kiểm lại bằng 2 điểm.");
    if (!text) return;
    try {
      await api("POST", "/api/ty-le", { ban_ve: S.bv, trang: S.trang, cach: "ty_le", ty_le: text,
        ap_dung_moi_trang: confirm("Áp dụng cho mọi trang của bản vẽ?") });
      bao("Đã đặt tỷ lệ.");
    } catch (err) { bao(err.message, true); }
  });
  for (const b of document.querySelectorAll("[data-the]")) b.addEventListener("click", () => moThe(b.dataset.the));
  $("#nut-kiem-tra").addEventListener("click", kiemTra);
  $("#nut-tu-doc-ty-le").addEventListener("click", tuDocTyLe);
  $("#nut-boc-ca-trang").addEventListener("click", bocCaTrang);
  $("#nut-doc-bang").addEventListener("click", docBang);
  $("#hien-de-xuat").addEventListener("change", (e) => { S.hienDx = e.target.checked; veSvg(); });
  $("#hop-bang").addEventListener("close", () => { S.khungBang = []; veSvg(); });

  $("#form-hang-muc").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = e.target;
    const body = { ten: f.elements.ten.value, don_vi: f.elements.don_vi.value, ma_hieu: f.elements.ma_hieu.value, nhom: f.elements.nhom.value };
    try {
      if (S.suaHm) { await api("PUT", `/api/hang-muc/${S.suaHm}`, body); bao(`Đã sửa ${S.suaHm}.`); }
      else { const j = await api("POST", "/api/hang-muc", body); S.hmChon = j.ket_qua.id; veLai(); bao(`Đã thêm ${j.ket_qua.id}.`); }
      S.suaHm = null; f.reset(); f.querySelector("button").textContent = "Thêm hạng mục";
    } catch (err) { bao(err.message, true); }
  });

  khung.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = khung.getBoundingClientRect();
    zoomTai(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });

  khung.addEventListener("pointerdown", (e) => {
    if (!S.w) return;
    khung.focus();
    const dinh = e.target.closest && e.target.closest("[data-dinh]");
    if (dinh && e.button === 0) {
      S.keo = { kieu: "dinh", id: dinh.dataset.id, i: Number(dinh.dataset.dinh) };
      khung.setPointerCapture(e.pointerId);
      return;
    }
    if (S.cheDo === "mau" && e.button === 0 && !S.space) {
      if (S.dangChay) return;
      const p = diemAnh(e);
      S.keo = { kieu: "khung" };
      S.khungTam = [p, p];
      khung.setPointerCapture(e.pointerId);
      e.preventDefault();
      return;
    }
    if (e.button === 1 || (e.button === 0 && (S.cheDo === "chon" || S.space))) {
      // giữ phần tử bị nhấp: sau setPointerCapture, pointerup trỏ về #khung chứ không phải nét SVG
      S.keo = { kieu: "xem", x: e.clientX, y: e.clientY, tx: S.tx, ty: S.ty, di: 0, dich: e.target };
      khung.setPointerCapture(e.pointerId);
      khung.classList.add("keo");
      e.preventDefault();
    }
  });
  khung.addEventListener("pointermove", (e) => {
    if (!S.w) return;
    if (S.keo && S.keo.kieu === "xem") {
      S.tx = S.keo.tx + e.clientX - S.keo.x;
      S.ty = S.keo.ty + e.clientY - S.keo.y;
      S.keo.di = Math.max(S.keo.di, Math.hypot(e.clientX - S.keo.x, e.clientY - S.keo.y));
      apDungBienDoi();
      return;
    }
    if (S.keo && S.keo.kieu === "dinh") {
      const p = S.data.phep_do.find((x) => x.id === S.keo.id);
      p.diem[S.keo.i] = diemAnh(e);
      veSvg();
      return;
    }
    if (S.keo && S.keo.kieu === "khung") {
      S.khungTam = [S.khungTam[0], diemAnh(e)];
      veSvg();
      return;
    }
    if (S.cheDo !== "chon" && S.diem.length) { S.chuot = diemAnh(e); veSvg(); }
  });
  khung.addEventListener("pointerup", async (e) => {
    const keo = S.keo;
    S.keo = null;
    khung.classList.remove("keo");
    if (!keo) return;
    if (keo.kieu === "dinh") {
      const p = S.data.phep_do.find((x) => x.id === keo.id);
      await suaPhepDo(p.id, { diem: p.diem });
      return;
    }
    if (keo.kieu === "khung") {
      const kh = hopBao(S.khungTam);
      if (kh[2] - kh[0] < 4 || kh[3] - kh[1] < 4) {
        S.khungTam = null; veSvg();
        bao("Khung quá nhỏ: kéo một khung ôm sát ký hiệu mẫu.", true);
        return;
      }
      await demGiongMau(kh.map((v) => Math.round(v * 100) / 100));
      return;
    }
    if (keo.kieu === "xem" && keo.di < 4 && S.cheDo === "chon" && e.button === 0) {
      const dich = keo.dich || e.target;
      const dx = dich.closest && dich.closest("[data-dx]");
      if (dx) {
        S.chonDx = dx.dataset.dx;
        moThe("de-xuat");
        veLai();
        return;
      }
      const g = dich.closest && dich.closest("[data-id]");
      S.chon = g ? g.dataset.id : null;
      veLai();
    }
  });
  khung.addEventListener("click", (e) => {
    if (!S.w || S.cheDo === "chon" || S.space || e.button !== 0) return;
    if (S.cheDo === "mau") return;
    if (S.cheDo === "phong") { if (!S.dangChay) timPhong(diemAnh(e)); return; }
    S.diem.push(diemAnh(e));
    if (S.cheDo === "ty_le" && S.diem.length === 2) { ketThuc(); return; }
    veSvg();
  });
  khung.addEventListener("dblclick", (e) => { if (S.cheDo !== "chon" && S.cheDo !== "dem") { e.preventDefault(); ketThuc(); } });
  khung.addEventListener("contextmenu", (e) => { if (S.cheDo !== "chon") { e.preventDefault(); ketThuc(); } });

  document.addEventListener("keydown", (e) => {
    if (e.target.matches("input, textarea, select") || $("#hop-luu").open || $("#hop-bang").open) return;
    const r = khung.getBoundingClientRect();
    const phim = { v: "chon", k: "ty_le", l: "dai", a: "dien_tich", t: "the_tich", c: "dem", o: "lo_mo", m: "mau", p: "phong" };
    if (e.key === " ") { S.space = true; e.preventDefault(); return; }
    if (e.key === "Enter") { e.preventDefault(); ketThuc(); return; }
    if (e.key === "Escape") { S.diem = []; S.khungTam = null; S.keo = null; veSvg(); return; }
    if (e.key === "Backspace") { S.diem.pop(); veSvg(); e.preventDefault(); return; }
    if (e.key === "Delete" && phepDoChon()) { xoaPhepDo(phepDoChon()); return; }
    if (e.key === "+" || e.key === "=") { zoomTai(1.25, r.width / 2, r.height / 2); return; }
    if (e.key === "-") { zoomTai(0.8, r.width / 2, r.height / 2); return; }
    if (e.key === "0") { vuaKhung(); return; }
    if (phim[e.key.toLowerCase()] && !e.ctrlKey && !e.metaKey) datCheDo(phim[e.key.toLowerCase()]);
  });
  document.addEventListener("keyup", (e) => { if (e.key === " ") S.space = false; });
  window.addEventListener("resize", () => { if (S.w) apDungBienDoi(); });
}

ganSuKien();
datCheDo("chon");
if (!S.khoa) bao("Thiếu khóa phiên trong đường dẫn (#k=...). Mở lại đúng đường dẫn Claude hoặc lệnh giao-dien in ra.", true);
taiLai().catch((err) => bao(err.message, true));
