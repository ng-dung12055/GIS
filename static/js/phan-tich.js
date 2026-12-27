/* Phân tích không gian phía client: gọi các API /api/phan-tich/* và hiển thị kết quả.
 *
 *  - Trạm gần nhất (KNN)          - Truy vấn trong bán kính (vùng đệm)
 *  - Khoanh vùng (point-in-polygon) - Bản đồ chuyên đề theo phường/xã (spatial join)
 *  - Vùng phục vụ Voronoi
 */
import {
  FONT_CHU, FONT_DAM, MAU_GIA_TRI_0, MAU_PHAN_TICH, MAU_THEO_TRANG_THAI, MAU_TRANG_THAI,
  TEN_TRANG_THAI, THANG_MAU_TUAN_TU,
} from "./cau-hinh.js";
import { api, congSuat, esc, huong, khoangCach, khungBao, soVN, thongBao } from "./tien-ich.js";

const $ = (id) => document.getElementById(id);
const MAU_VUNG_DAY = "#be185d";
const fcRong = () => ({ type: "FeatureCollection", features: [] });

const pt = {
  donVi: null,            // FeatureCollection phường/xã + thống kê
  donViDangTai: null,     // Promise
  voronoi: null,
  chuyenDe: "",           // chỉ tiêu bản đồ chuyên đề
  cheDoVoronoi: "",
  ranhGioi: false,
  vungDay: null,           // vùng tập trung trạm (kết quả xử lý ảnh raster)
  lopPhu: fcRong(),       // vùng đệm / vùng khoanh / đường nối
  tramKetQua: fcRong(),   // trạm trong kết quả (vẽ vòng tô sáng)
  diemTruyVan: fcRong(),
  dinhVe: [],             // đỉnh đa giác đang vẽ
  viTriChuot: null,
  donViChon: null,
};

const TEN_CHI_TIEU = {
  so_tram: "Số trạm",
  mat_do_tram_100km2: "Mật độ trạm (trạm/100 km²)",
  tong_cong_suat: "Tổng công suất",
  so_qua_tai: "Số trạm quá tải",
  dien_tich_km2: "Diện tích vùng phục vụ (km²)",
};

function dinhDangChiTieu(chiTieu, v) {
  if (chiTieu === "tong_cong_suat") return congSuat(v);
  if (chiTieu === "mat_do_tram_100km2" || chiTieu === "dien_tich_km2") return soVN(v, 1);
  return soVN(v);
}

// ---------------------------------------------------------------------------
// Tải dữ liệu
// ---------------------------------------------------------------------------
export function taiDonVi(app) {
  if (pt.donVi) return Promise.resolve(pt.donVi);
  if (!pt.donViDangTai) {
    pt.donViDangTai = api(`${app.CFG.api}phan-tich/theo-don-vi/`).then((fc) => {
      pt.donVi = fc;
      app.map.getSource("don-vi")?.setData(fc);
      app.map.getSource("don-vi-nhan")?.setData(diemNhan(fc));
      return fc;
    }).catch((err) => {
      pt.donViDangTai = null;
      thongBao(`Không tải được ranh giới hành chính: ${esc(err.message)}`, "loi");
      return fcRong();
    });
  }
  return pt.donViDangTai;
}

/** Làm mới số liệu phường/xã (khi dữ liệu trạm thay đổi). */
export async function lamMoiDonVi(app) {
  pt.donVi = null;
  pt.donViDangTai = null;
  await taiDonVi(app);
  if (pt.chuyenDe) apDungChuyenDe(app);
}

/** Gọi khi dữ liệu trạm thay đổi: làm mới các lớp phân tích đang dùng số liệu trạm. */
export async function khiDuLieuDoi(app) {
  if (pt.donVi) await lamMoiDonVi(app);
  if (pt.vungDay) {
    pt.vungDay = null;
    if (app.state.lop.vungDay) await datVungDay(app, true);
  }
  if (pt.voronoi) {
    pt.voronoi = null;
    if (pt.cheDoVoronoi) await apDungVoronoi(app);
  }
}

function diemNhan(fc) {
  return {
    type: "FeatureCollection",
    features: fc.features.map((f) => ({
      type: "Feature", id: f.id,
      geometry: { type: "Point", coordinates: [f.properties.nhan_lon, f.properties.nhan_lat] },
      properties: { ten: f.properties.ten.replace(/^(Phường|Xã) /, "") },
    })),
  };
}

// ---------------------------------------------------------------------------
// Các lớp bản đồ
// ---------------------------------------------------------------------------
export function themLopDuoi(app) {
  const { map } = app;
  map.addSource("don-vi", { type: "geojson", data: pt.donVi || fcRong() });
  map.addSource("don-vi-nhan", { type: "geojson", data: pt.donVi ? diemNhan(pt.donVi) : fcRong() });
  map.addSource("voronoi", { type: "geojson", data: pt.voronoi || fcRong() });

  map.addLayer({
    id: "don-vi-to", type: "fill", source: "don-vi",
    layout: { visibility: "none" },
    // Giảm độ đậm khi phóng to để vẫn đọc được bản đồ nền
    paint: { "fill-color": MAU_GIA_TRI_0, "fill-opacity": ["interpolate", ["linear"], ["zoom"], 10, 0.72, 14, 0.35] },
  });
  map.addLayer({
    id: "voronoi-to", type: "fill", source: "voronoi",
    layout: { visibility: "none" },
    paint: { "fill-color": MAU_THEO_TRANG_THAI, "fill-opacity": 0.22 },
  });
  map.addLayer({
    id: "voronoi-vien", type: "line", source: "voronoi",
    layout: { visibility: "none" },
    paint: { "line-color": "#334155", "line-width": 1, "line-opacity": 0.7 },
  });
  map.addLayer({
    id: "don-vi-vien", type: "line", source: "don-vi",
    layout: { visibility: "none" },
    paint: { "line-color": "#475569", "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.5, 14, 1.5], "line-opacity": 0.8 },
  });
  map.addLayer({
    id: "don-vi-chon", type: "line", source: "don-vi",
    filter: ["==", ["id"], pt.donViChon ?? -1],
    paint: { "line-color": MAU_PHAN_TICH, "line-width": 3 },
  });
  map.addLayer({
    id: "don-vi-nhan", type: "symbol", source: "don-vi-nhan", minzoom: 11,
    layout: {
      visibility: "none", "text-field": ["get", "ten"], "text-font": FONT_CHU,
      "text-size": 11, "text-max-width": 8,
    },
    paint: { "text-color": "#334155", "text-halo-color": "#ffffff", "text-halo-width": 1.5 },
  });
  map.addSource("vung-day", { type: "geojson", data: pt.vungDay || fcRong() });
  map.addLayer({
    id: "vung-day-to", type: "fill", source: "vung-day", layout: { visibility: "none" },
    paint: { "fill-color": MAU_VUNG_DAY, "fill-opacity": 0.2 },
  });
  map.addLayer({
    id: "vung-day-vien", type: "line", source: "vung-day", layout: { visibility: "none" },
    paint: { "line-color": MAU_VUNG_DAY, "line-width": 2 },
  });
  if (pt.chuyenDe) apDungChuyenDe(app);
  if (pt.cheDoVoronoi) apDungVoronoi(app);
  capNhatHienThiRanhGioi(app);
}

export function themLopKetQua(app) {
  const { map } = app;
  map.addSource("pt-phu", { type: "geojson", data: pt.lopPhu });
  map.addSource("pt-ve", { type: "geojson", data: fcVe() });
  map.addSource("pt-tram", { type: "geojson", data: pt.tramKetQua });
  map.addLayer({
    id: "pt-vung", type: "fill", source: "pt-phu", filter: ["==", ["get", "loai"], "vung"],
    paint: { "fill-color": MAU_PHAN_TICH, "fill-opacity": 0.1 },
  });
  map.addLayer({
    id: "pt-vien", type: "line", source: "pt-phu", filter: ["==", ["get", "loai"], "vung"],
    paint: { "line-color": MAU_PHAN_TICH, "line-width": 2, "line-dasharray": [3, 2] },
  });
  map.addLayer({
    id: "pt-noi", type: "line", source: "pt-phu", filter: ["==", ["get", "loai"], "noi"],
    paint: { "line-color": MAU_PHAN_TICH, "line-width": 1.8, "line-dasharray": [1, 1.5] },
  });
  map.addLayer({
    id: "pt-nhan", type: "symbol", source: "pt-phu", filter: ["==", ["get", "loai"], "noi"],
    layout: {
      "symbol-placement": "line-center", "text-field": ["get", "nhan"], "text-font": FONT_DAM,
      "text-size": 11, "text-offset": [0, -0.7],
    },
    paint: { "text-color": "#3b2a8f", "text-halo-color": "#ffffff", "text-halo-width": 2 },
  });
  map.addLayer({
    id: "pt-ve-vung", type: "fill", source: "pt-ve", filter: ["==", ["geometry-type"], "Polygon"],
    paint: { "fill-color": MAU_PHAN_TICH, "fill-opacity": 0.12 },
  });
  map.addLayer({
    id: "pt-ve-duong", type: "line", source: "pt-ve", filter: ["==", ["geometry-type"], "LineString"],
    paint: { "line-color": MAU_PHAN_TICH, "line-width": 2 },
  });
  map.addLayer({
    id: "pt-tram-vong", type: "circle", source: "pt-tram",
    paint: {
      "circle-color": "rgba(0,0,0,0)",
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 8, 9, 14, 17],
      "circle-stroke-color": MAU_PHAN_TICH, "circle-stroke-width": 2.5,
    },
  });
}

export function themLopTren(app) {
  const { map } = app;
  map.addSource("pt-diem", { type: "geojson", data: pt.diemTruyVan });
  map.addLayer({
    id: "pt-diem", type: "circle", source: "pt-diem",
    paint: { "circle-color": MAU_PHAN_TICH, "circle-radius": 7, "circle-stroke-color": "#fff", "circle-stroke-width": 3 },
  });
  map.addLayer({
    id: "pt-ve-dinh", type: "circle", source: "pt-ve", filter: ["==", ["geometry-type"], "Point"],
    paint: { "circle-color": "#fff", "circle-radius": 4.5, "circle-stroke-color": MAU_PHAN_TICH, "circle-stroke-width": 2 },
  });
}

function datHienThi(map, id, hien) {
  if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", hien ? "visible" : "none");
}

export function datRanhGioi(app, bat) {
  pt.ranhGioi = bat;
  if (bat) taiDonVi(app);
  capNhatHienThiRanhGioi(app);
}

/** Bật/tắt lớp vùng tập trung trạm; tải dữ liệu ở lần bật đầu tiên. */
export async function datVungDay(app, bat) {
  ["vung-day-to", "vung-day-vien"].forEach((id) => datHienThi(app.map, id, bat));
  if (!bat || pt.vungDay) return;
  try {
    pt.vungDay = await api(`${app.CFG.api}phan-tich/vung-tap-trung/`);
    app.map.getSource("vung-day")?.setData(pt.vungDay);
  } catch (err) {
    thongBao(`Không tải được vùng tập trung trạm: ${esc(err.message)}`, "loi");
  }
}

function capNhatHienThiRanhGioi(app) {
  const hien = pt.ranhGioi || Boolean(pt.chuyenDe);
  datHienThi(app.map, "don-vi-vien", hien);
  datHienThi(app.map, "don-vi-nhan", hien);
}

// ---------------------------------------------------------------------------
// Phân lớp giá trị (classification) cho bản đồ chuyên đề
// ---------------------------------------------------------------------------
/** Phân lớp giá trị > 0 thành tối đa `soLop` lớp (giá trị 0 là một lớp riêng).
 *  - Ít giá trị phân biệt (dữ liệu đếm): mỗi giá trị là một lớp.
 *  - Ngược lại: phân vị (quantile); nếu các ngưỡng bị trùng nhiều (phân bố lệch),
 *    chuyển sang phân vị trên tập giá trị phân biệt.
 */
function nguongPhanVi(giaTri, soLop = 5) {
  const v = giaTri.filter((x) => x > 0).sort((a, b) => a - b);
  if (!v.length) return [];
  const u = [...new Set(v)];
  if (u.length <= soLop) return u.slice(1);
  const chon = (ds) => {
    const ng = [];
    for (let i = 1; i < soLop; i += 1) {
      const x = ds[Math.min(ds.length - 1, Math.floor((i * ds.length) / soLop))];
      if (x > ds[0] && !ng.includes(x)) ng.push(x);
    }
    return ng;
  };
  const ng = chon(v);
  return ng.length >= soLop - 2 ? ng : chon(u);
}

const CHI_TIEU_SO_NGUYEN = new Set(["so_tram", "so_qua_tai"]);

function nhanLop(chiTieu, tu, den, cuoi) {
  const f = (x) => dinhDangChiTieu(chiTieu, x);
  if (CHI_TIEU_SO_NGUYEN.has(chiTieu)) {
    if (cuoi) return den === undefined || den === tu ? `≥ ${f(tu)}` : `${f(tu)} – ${f(den)}`;
    return den - 1 === tu ? f(tu) : `${f(tu)} – ${f(den - 1)}`;
  }
  return cuoi ? `≥ ${f(tu)}` : `${f(tu)} – < ${f(den)}`;
}

function bieuThucMau(chiTieu, nguong) {
  const mau = THANG_MAU_TUAN_TU.slice(THANG_MAU_TUAN_TU.length - (nguong.length + 1));
  const step = ["step", ["get", chiTieu], mau[0]];
  nguong.forEach((n, i) => step.push(n, mau[i + 1]));
  return { bieuThuc: ["case", ["<=", ["get", chiTieu], 0], MAU_GIA_TRI_0, step], mau };
}

function veChuGiai(app) {
  const khung = $("chu-giai-chuyen-de");
  const phan = [];
  const nhom = (tieuDe, dong) => `<div class="lg-block"><div class="lg-title">${esc(tieuDe)}</div>${dong.join("")}</div>`;
  const o = (mau, nhan, vien = false) => `<div class="lg-row"><span class="lg-swatch${vien ? " outline" : ""}" style="background:${mau}"></span>${esc(nhan)}</div>`;

  const lopChuGiai = (chiTieu, fc) => {
    const gt = fc.features.map((f) => f.properties[chiTieu]);
    const nguong = nguongPhanVi(gt);
    const { mau } = bieuThucMau(chiTieu, nguong);
    const dong = [];
    if (gt.some((x) => x <= 0)) dong.push(o(MAU_GIA_TRI_0, "0", true));
    const moc = [Math.min(...gt.filter((x) => x > 0)), ...nguong, Math.max(...gt)];
    mau.forEach((m, i) => {
      const tu = moc[i];
      const den = moc[i + 1];
      if (tu === undefined || !Number.isFinite(tu)) return;
      const cuoi = i === mau.length - 1;
      const nhan = nhanLop(chiTieu, tu, cuoi ? Math.max(...gt) : den, cuoi);
      dong.push(o(m, nhan));
    });
    return dong;
  };

  if (pt.chuyenDe && pt.donVi) phan.push(nhom(`Phường/xã: ${TEN_CHI_TIEU[pt.chuyenDe]}`, lopChuGiai(pt.chuyenDe, pt.donVi)));
  if (pt.cheDoVoronoi === "dien_tich_km2" && pt.voronoi) phan.push(nhom(`Voronoi: ${TEN_CHI_TIEU.dien_tich_km2}`, lopChuGiai("dien_tich_km2", pt.voronoi)));
  if (pt.cheDoVoronoi === "trang_thai") {
    phan.push(nhom("Vùng phục vụ theo trạng thái trạm",
      Object.entries(MAU_TRANG_THAI).map(([k, m]) => o(`${m}55`, TEN_TRANG_THAI[k]))));
  }
  khung.innerHTML = phan.join("");
  khung.hidden = !phan.length;
}

// ---------------------------------------------------------------------------
// Bản đồ chuyên đề (choropleth) theo phường/xã
// ---------------------------------------------------------------------------
async function apDungChuyenDe(app) {
  const { map } = app;
  if (!pt.chuyenDe) {
    datHienThi(map, "don-vi-to", false);
  } else {
    const fc = await taiDonVi(app);
    if (!map.getLayer("don-vi-to")) return;
    const { bieuThuc } = bieuThucMau(pt.chuyenDe, nguongPhanVi(fc.features.map((f) => f.properties[pt.chuyenDe])));
    map.setPaintProperty("don-vi-to", "fill-color", bieuThuc);
    datHienThi(map, "don-vi-to", true);
  }
  capNhatHienThiRanhGioi(app);
  veChuGiai(app);
}

// ---------------------------------------------------------------------------
// Vùng phục vụ Voronoi
// ---------------------------------------------------------------------------
async function apDungVoronoi(app) {
  const { map } = app;
  if (!pt.cheDoVoronoi) {
    ["voronoi-to", "voronoi-vien"].forEach((id) => datHienThi(map, id, false));
    veChuGiai(app);
    return;
  }
  if (!pt.voronoi) {
    try {
      pt.voronoi = await api(`${app.CFG.api}phan-tich/voronoi/`);
      map.getSource("voronoi")?.setData(pt.voronoi);
    } catch (err) {
      thongBao(`Không tính được Voronoi: ${esc(err.message)}`, "loi");
      return;
    }
  }
  if (!map.getLayer("voronoi-to")) return;
  if (pt.cheDoVoronoi === "trang_thai") {
    map.setPaintProperty("voronoi-to", "fill-color", MAU_THEO_TRANG_THAI);
    map.setPaintProperty("voronoi-to", "fill-opacity", 0.22);
  } else {
    const gt = pt.voronoi.features.map((f) => f.properties.dien_tich_km2);
    map.setPaintProperty("voronoi-to", "fill-color", bieuThucMau("dien_tich_km2", nguongPhanVi(gt)).bieuThuc);
    map.setPaintProperty("voronoi-to", "fill-opacity", 0.6);
  }
  ["voronoi-to", "voronoi-vien"].forEach((id) => datHienThi(map, id, true));
  veChuGiai(app);
}

// ---------------------------------------------------------------------------
// Công cụ truy vấn
// ---------------------------------------------------------------------------
function fcVe() {
  const f = [];
  const dinh = pt.dinhVe;
  const duong = pt.viTriChuot ? [...dinh, pt.viTriChuot] : dinh;
  if (duong.length >= 3) f.push({ type: "Feature", geometry: { type: "Polygon", coordinates: [[...duong, duong[0]]] }, properties: {} });
  if (duong.length >= 2) f.push({ type: "Feature", geometry: { type: "LineString", coordinates: [...duong, ...(duong.length >= 3 ? [duong[0]] : [])] }, properties: {} });
  dinh.forEach((c) => f.push({ type: "Feature", geometry: { type: "Point", coordinates: c }, properties: {} }));
  return { type: "FeatureCollection", features: f };
}

function capNhatVe(app) {
  app.map.getSource("pt-ve")?.setData(fcVe());
  $("pt-hoan-tat").disabled = pt.dinhVe.length < 3;
}

function datKetQua(app, { lopPhu = fcRong(), tram = fcRong(), diem = null }) {
  pt.lopPhu = lopPhu;
  pt.tramKetQua = tram;
  pt.diemTruyVan = diem
    ? { type: "FeatureCollection", features: [{ type: "Feature", geometry: { type: "Point", coordinates: diem }, properties: {} }] }
    : fcRong();
  app.map.getSource("pt-phu")?.setData(pt.lopPhu);
  app.map.getSource("pt-tram")?.setData(pt.tramKetQua);
  app.map.getSource("pt-diem")?.setData(pt.diemTruyVan);
}

export function xoaKetQua(app) {
  pt.dinhVe = [];
  pt.viTriChuot = null;
  capNhatVe(app);
  datKetQua(app, {});
  $("ket-qua-phan-tich").hidden = true;
}

function hienKetQua(app, tomTatHtml, fc, moTaDong) {
  $("kq-tom-tat").innerHTML = tomTatHtml;
  $("kq-danh-sach").innerHTML = fc.features.map((f) => `
    <li><button type="button" data-tram="${f.id}">
      <span class="dot" style="background:${MAU_TRANG_THAI[f.properties.trang_thai]}"></span>
      <span class="rl-main"><strong>${esc(f.properties.ten_tram)}</strong>
      <span class="muted small">${esc(f.properties.ma_tram)} · ${esc(TEN_TRANG_THAI[f.properties.trang_thai])} · ${congSuat(f.properties.cong_suat)}</span></span>
      <span class="rl-meta">${moTaDong ? moTaDong(f) : ""}</span>
    </button></li>`).join("");
  $("ket-qua-phan-tich").hidden = false;
}

function tomTatTrangThai(t) {
  const dem = t.theo_trang_thai;
  return `<ul class="mini-stats">${Object.keys(TEN_TRANG_THAI).map((k) =>
    `<li><span class="dot" style="background:${MAU_TRANG_THAI[k]}"></span>${TEN_TRANG_THAI[k]}: <strong>${soVN(dem[k])}</strong></li>`).join("")}
    <li>Tổng công suất: <strong>${congSuat(t.tong_cong_suat)}</strong></li></ul>`;
}

async function timGanNhat(app, lngLat) {
  const k = $("pt-k").value;
  const chiBinhThuong = $("pt-chi-binh-thuong").checked;
  const url = `${app.CFG.api}phan-tich/gan-nhat/?lon=${lngLat.lng}&lat=${lngLat.lat}&k=${k}${chiBinhThuong ? "&trang_thai=NORMAL" : ""}`;
  const d = await api(url);
  const goc = [d.diem.lon, d.diem.lat];
  const noi = d.tram.features.map((f) => ({
    type: "Feature",
    geometry: { type: "LineString", coordinates: [goc, f.geometry.coordinates] },
    properties: { loai: "noi", nhan: khoangCach(f.properties.khoang_cach_m) },
  }));
  datKetQua(app, { lopPhu: { type: "FeatureCollection", features: noi }, tram: d.tram, diem: goc });
  hienKetQua(app,
    `<p>Điểm chọn thuộc <strong>${esc(d.diem.don_vi_hanh_chinh || "ngoài ranh giới Hà Nội")}</strong>.
     ${d.tram.features.length} trạm${chiBinhThuong ? " đang bình thường" : ""} gần nhất
     (khoảng cách trắc địa trên ellipsoid WGS-84):</p>`,
    d.tram, (f) => `${khoangCach(f.properties.khoang_cach_m)}<br><span class="muted small">hướng ${huong(f.properties.phuong_vi)}</span>`);
  app.canKhung([goc, ...d.tram.features.map((f) => f.geometry.coordinates)]);
}

async function timTrongBanKinh(app, lngLat) {
  const r = Number($("pt-r").value);
  const d = await api(`${app.CFG.api}phan-tich/ban-kinh/?lon=${lngLat.lng}&lat=${lngLat.lat}&r=${r}`);
  const goc = [d.diem.lon, d.diem.lat];
  datKetQua(app, {
    lopPhu: { type: "FeatureCollection", features: [{ type: "Feature", geometry: d.vung_dem, properties: { loai: "vung" } }] },
    tram: d.tram, diem: goc,
  });
  hienKetQua(app,
    `<p>Vùng đệm bán kính <strong>${khoangCach(r)}</strong> quanh điểm thuộc
     <strong>${esc(d.diem.don_vi_hanh_chinh || "ngoài ranh giới Hà Nội")}</strong>:
     <strong>${soVN(d.tom_tat.so_tram)}</strong> trạm.</p>${tomTatTrangThai(d.tom_tat)}`,
    d.tram, (f) => khoangCach(f.properties.khoang_cach_m));
  const [[a, b], [c, e]] = khungBao(d.vung_dem);
  app.map.fitBounds([[a, b], [c, e]], { padding: 50, duration: 600 });
}

async function timTrongVung(app) {
  if (pt.dinhVe.length < 3) return;
  const vong = [...pt.dinhVe, pt.dinhVe[0]];
  pt.dinhVe = [];
  pt.viTriChuot = null;
  capNhatVe(app);
  try {
    const d = await api(`${app.CFG.api}phan-tich/trong-vung/`, {
      method: "POST", body: { geometry: { type: "Polygon", coordinates: [vong] } },
    });
    datKetQua(app, {
      lopPhu: { type: "FeatureCollection", features: [{ type: "Feature", geometry: d.vung, properties: { loai: "vung" } }] },
      tram: d.tram,
    });
    hienKetQua(app,
      `<p>Vùng khoanh có diện tích <strong>${soVN(d.dien_tich_km2, 2)} km²</strong>, chứa
       <strong>${soVN(d.tom_tat.so_tram)}</strong> trạm
       (mật độ ${soVN(d.tom_tat.so_tram / (d.dien_tich_km2 || 1) * 100, 1)} trạm/100 km²).</p>${tomTatTrangThai(d.tom_tat)}`,
      d.tram);
  } catch (err) {
    thongBao(`Lỗi phân tích vùng: ${esc(err.message)}`, "loi");
  }
}

/** Xử lý click bản đồ theo chế độ hiện tại. */
export async function xuLyClick(app, e) {
  const cheDo = app.state.cheDo;
  try {
    if (cheDo === "gan-nhat") await timGanNhat(app, e.lngLat);
    else if (cheDo === "ban-kinh") await timTrongBanKinh(app, e.lngLat);
    else if (cheDo === "khoanh-vung") {
      pt.dinhVe.push([e.lngLat.lng, e.lngLat.lat]);
      capNhatVe(app);
    } else if (cheDo === "xem") moPopupVung(app, e);
  } catch (err) {
    thongBao(`Lỗi phân tích: ${esc(err.message)}`, "loi");
  }
}

function moPopupVung(app, e) {
  const { map } = app;
  if (app.coTramTaiDiem(e.point)) return;
  if (["duong-day", "duong-day-ngam"].some((id) => map.getLayer(id) && map.queryRenderedFeatures(e.point, { layers: [id] }).length)) return;
  const lop = ["vung-day-to", "voronoi-to", "don-vi-to"].filter((id) => map.getLayer(id) && map.getLayoutProperty(id, "visibility") === "visible");
  if (!lop.length) return;
  const f = map.queryRenderedFeatures(e.point, { layers: lop })[0];
  if (!f) return;
  const p = f.properties;
  let html;
  if (f.layer.id === "vung-day-to") {
    html = `<div class="popup"><h3>Vùng tập trung trạm số ${esc(p.ma_vung)}</h3>
      <table><tr><th>Diện tích</th><td>${soVN(p.dien_tich_km2, 2)} km²</td></tr>
      <tr><th>Số trạm</th><td>${soVN(p.so_tram)}</td></tr>
      <tr><th>Đang quá tải</th><td>${soVN(p.so_qua_tai)}</td></tr>
      <tr><th>Tổng công suất</th><td>${congSuat(p.tong_cong_suat)}</td></tr></table>
      <p class="muted small">Ranh giới tính từ ảnh mật độ trạm (ô 100 m, Gaussian, Otsu). Đây là nơi dày trạm theo dữ liệu OSM, không phải vùng phụ tải.</p></div>`;
  } else if (f.layer.id === "voronoi-to") {
    html = `<div class="popup"><h3>Vùng phục vụ: ${esc(p.ten_tram)}</h3><div class="ma">${esc(p.ma_tram)}</div>
      <table><tr><th>Trạng thái trạm</th><td>${esc(p.trang_thai_hien_thi)}</td></tr>
      <tr><th>Diện tích vùng</th><td>${soVN(p.dien_tich_km2, 2)} km²</td></tr>
      <tr><th>Công suất trạm</th><td>${congSuat(p.cong_suat)}</td></tr>
      <tr><th>Mật độ công suất</th><td>${soVN(p.mat_do_cong_suat, 1)} kVA/km²</td></tr></table>
      <div class="actions"><a href="#" data-bay-tram="${p.tram_id}">Xem trạm</a></div></div>`;
  } else {
    html = `<div class="popup"><h3>${esc(p.ten)}</h3>
      <table><tr><th>Diện tích</th><td>${soVN(p.dien_tich_km2, 2)} km²</td></tr>
      <tr><th>Số trạm</th><td>${soVN(p.so_tram)}</td></tr>
      <tr><th>Bình thường / Quá tải / Bảo trì</th><td>${p.so_binh_thuong} / ${p.so_qua_tai} / ${p.so_bao_tri}</td></tr>
      <tr><th>Tổng công suất</th><td>${congSuat(p.tong_cong_suat)}</td></tr>
      <tr><th>Mật độ</th><td>${soVN(p.mat_do_tram_100km2, 1)} trạm/100 km²</td></tr></table></div>`;
  }
  const popup = new maplibregl.Popup({ offset: 4, maxWidth: "340px" }).setLngLat(e.lngLat).setHTML(html).addTo(map);
  popup.getElement().querySelector("[data-bay-tram]")?.addEventListener("click", (ev) => {
    ev.preventDefault();
    popup.remove();
    app.bayToiTram(Number(ev.currentTarget.dataset.bayTram));
  });
}

export function khiDoiCheDo(app, cheDo) {
  document.querySelectorAll(".tool").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.tool === cheDo)));
  document.querySelectorAll(".tool-opts").forEach((o) => { o.hidden = o.dataset.opts !== cheDo; });
  if (cheDo !== "khoanh-vung") {
    pt.dinhVe = [];
    pt.viTriChuot = null;
    capNhatVe(app);
  }
}

/** Bay tới một phường/xã và tô viền. */
export async function toiDonVi(app, id) {
  const fc = await taiDonVi(app);
  const f = fc.features.find((x) => x.id === id);
  if (!f) return;
  pt.donViChon = id;
  app.map.setFilter("don-vi-chon", ["==", ["id"], id]);
  app.map.fitBounds(khungBao(f.geometry), { padding: 40, duration: 800 });
}

// ---------------------------------------------------------------------------
// Khởi tạo sự kiện giao diện
// ---------------------------------------------------------------------------
export function khoiTao(app) {
  const { map } = app;

  document.querySelectorAll(".tool").forEach((b) => b.addEventListener("click", () => {
    app.datCheDo(app.state.cheDo === b.dataset.tool ? "xem" : b.dataset.tool);
  }));
  $("pt-xoa").addEventListener("click", () => { xoaKetQua(app); app.datCheDo("xem"); });
  $("pt-hoan-tat").addEventListener("click", () => timTrongVung(app));
  $("pt-huy-ve").addEventListener("click", () => { pt.dinhVe = []; capNhatVe(app); });
  $("pt-r").addEventListener("input", (e) => { $("pt-r-nhan").textContent = khoangCach(Number(e.target.value)); });
  $("kq-danh-sach").addEventListener("click", (e) => {
    const b = e.target.closest("[data-tram]");
    if (b) app.bayToiTram(Number(b.dataset.tram));
  });

  $("chuyen-de").addEventListener("change", (e) => { pt.chuyenDe = e.target.value; apDungChuyenDe(app); });
  $("voronoi").addEventListener("change", (e) => { pt.cheDoVoronoi = e.target.value; apDungVoronoi(app); });

  map.on("mousemove", (e) => {
    if (app.state.cheDo !== "khoanh-vung" || !pt.dinhVe.length) return;
    pt.viTriChuot = [e.lngLat.lng, e.lngLat.lat];
    capNhatVe(app);
  });
  map.on("dblclick", (e) => {
    if (app.state.cheDo !== "khoanh-vung") return;
    e.preventDefault();
    pt.dinhVe.pop(); // lần click thứ hai của cú bấm đúp tạo đỉnh trùng
    timTrongVung(app);
  });

  // Tooltip khi rê chuột trên bản đồ chuyên đề
  map.on("mousemove", "don-vi-to", (e) => {
    if (app.state.cheDo !== "xem" || app.coTramTaiDiem(e.point) || !pt.chuyenDe) return;
    const p = e.features[0].properties;
    app.tooltip.setLngLat(e.lngLat)
      .setHTML(`<strong>${esc(p.ten)}</strong><br>${esc(TEN_CHI_TIEU[pt.chuyenDe])}: <strong>${dinhDangChiTieu(pt.chuyenDe, p[pt.chuyenDe])}</strong>`)
      .addTo(map);
  });
  map.on("mouseleave", "don-vi-to", () => app.tooltip.remove());
}

/** Tham số URL: chuyen_de, voronoi, gan_nhat=lon,lat[,k], ban_kinh=lon,lat,r */
export async function apDungThamSoUrl(app, ts) {
  if (ts.get("chuyen_de")) {
    pt.chuyenDe = ts.get("chuyen_de");
    $("chuyen-de").value = pt.chuyenDe;
    await apDungChuyenDe(app);
  }
  if (ts.get("voronoi")) {
    pt.cheDoVoronoi = ts.get("voronoi");
    $("voronoi").value = pt.cheDoVoronoi;
    await apDungVoronoi(app);
  }
  const gn = (ts.get("gan_nhat") || "").split(",").map(Number);
  if (gn.length >= 2 && gn.every(Number.isFinite)) {
    if (gn[2]) $("pt-k").value = String(gn[2]);
    await timGanNhat(app, { lng: gn[0], lat: gn[1] });
  }
  const bk = (ts.get("ban_kinh") || "").split(",").map(Number);
  if (bk.length === 3 && bk.every(Number.isFinite)) {
    $("pt-r").value = String(bk[2]);
    $("pt-r-nhan").textContent = khoangCach(bk[2]);
    await timTrongBanKinh(app, { lng: bk[0], lat: bk[1] });
  }
  const vung = ts.get("khoanh_vung"); // lon,lat;lon,lat;...
  if (vung) {
    pt.dinhVe = vung.split(";").map((c) => c.split(",").map(Number));
    await timTrongVung(app);
  }
}
