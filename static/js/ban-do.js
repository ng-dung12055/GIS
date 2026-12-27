/* WebGIS trạm biến áp - module chính (MapLibre GL JS).
 *
 * Luồng: tải trang -> fetch GeoJSON từ /api/tram/ -> lọc phía client -> nạp vào
 * các source "tram" (điểm) và "tram-cum" (gom cụm) -> lớp circle tô màu theo
 * trang_thai -> tương tác hover / click / tìm kiếm / phân tích không gian.
 */
import {
  BAN_DO_NEN, FONT_DAM, MAU_DUONG_DAY, MAU_THEO_TRANG_THAI, MAU_TRANG_THAI,
  TAT_CA_TRANG_THAI, TEN_LOAI_TRAM, TEN_TRANG_THAI,
} from "./cau-hinh.js";
import {
  api, boDau, congSuat, debounce, esc, khungBao, ngayVN, soVN, thongBao,
} from "./tien-ich.js";
import * as PhanTich from "./phan-tich.js";
import * as ThongKe from "./thong-ke.js";

const CFG = window.WEBGIS_CONFIG;
const URL_PARAMS = new URLSearchParams(location.search);
const $ = (id) => document.getElementById(id);

// ---------------------------------------------------------------------------
// Trạng thái ứng dụng
// ---------------------------------------------------------------------------
const state = {
  tatCa: { type: "FeatureCollection", features: [] }, // toàn bộ trạm từ API
  duongDay: null,
  hienTrangThai: new Set(TAT_CA_TRANG_THAI),
  locLoai: new Set(Object.keys(TEN_LOAI_TRAM)),
  locCongSuat: null, // [min, max] (kVA)
  chiQuaHan: false,
  lop: { cum: false, nhiet: false, quaHan: true, duongDay: true, ranhGioi: false, vungDay: false },
  cheDo: "xem", // xem | gan-nhat | ban-kinh | khoanh-vung | them-tram
  trangThaiTruoc: null, // Map id -> trang_thai, để phát hiện thay đổi thời gian thực
  daCanKhung: false,
};

const nenBanDau = BAN_DO_NEN[URL_PARAMS.get("nen")] ? URL_PARAMS.get("nen") : "vector";
const tamUrl = (URL_PARAMS.get("c") || "").split(",").map(Number);
const map = new maplibregl.Map({
  container: "map",
  style: BAN_DO_NEN[nenBanDau],
  center: tamUrl.length === 2 && tamUrl.every(Number.isFinite) ? tamUrl : CFG.center,
  zoom: Number(URL_PARAMS.get("z")) || CFG.zoom,
  attributionControl: { compact: true },
  preserveDrawingBuffer: URL_PARAMS.has("chup"), // phục vụ chụp ảnh màn hình
});
map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
map.addControl(new maplibregl.FullscreenControl(), "top-right");
map.addControl(new maplibregl.GeolocateControl({ trackUserLocation: false }), "top-right");
map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
document.querySelector(`input[name="basemap"][value="${nenBanDau}"]`).checked = true;

const tooltip = new maplibregl.Popup({
  closeButton: false, closeOnClick: false, offset: 10, className: "tooltip",
});
let popupTram = null;

// Đối tượng dùng chung cho các module con
const app = {
  map, state, CFG, tooltip,
  duLieuDaLoc, moPopupTram, bayToiTram, datCheDo, taiDuLieu,
  timTram: (id) => state.tatCa.features.find((f) => f.id === id),
  coTramTaiDiem: (point) => map.queryRenderedFeatures(point, { layers: LOP_DIEM.filter((l) => map.getLayer(l)) }).length > 0,
};

const LOP_DIEM = ["tram-circle", "cum-diem"];

// ---------------------------------------------------------------------------
// Lọc dữ liệu phía client
// ---------------------------------------------------------------------------
function duLieuDaLoc() {
  const [min, max] = state.locCongSuat || [-Infinity, Infinity];
  return state.tatCa.features.filter((f) => {
    const p = f.properties;
    return state.hienTrangThai.has(p.trang_thai)
      && state.locLoai.has(p.loai_tram)
      && p.cong_suat >= min && p.cong_suat < max
      && (!state.chiQuaHan || p.qua_han_bao_tri);
  });
}

function capNhatNguon() {
  const fc = { type: "FeatureCollection", features: duLieuDaLoc() };
  map.getSource("tram")?.setData(fc);
  map.getSource("tram-cum")?.setData(fc);
  capNhatChuGiai(fc.features);
  ThongKe.capNhat(app);
}

function capNhatChuGiai(dangHien) {
  // Số đếm theo trạng thái tính trên các bộ lọc khác (không tính bộ lọc trạng thái)
  const [min, max] = state.locCongSuat || [-Infinity, Infinity];
  const dem = Object.fromEntries(TAT_CA_TRANG_THAI.map((k) => [k, 0]));
  state.tatCa.features.forEach(({ properties: p }) => {
    if (state.locLoai.has(p.loai_tram) && p.cong_suat >= min && p.cong_suat < max
      && (!state.chiQuaHan || p.qua_han_bao_tri)) dem[p.trang_thai] += 1;
  });
  TAT_CA_TRANG_THAI.forEach((k) => {
    document.querySelector(`[data-count="${k}"]`).textContent = soVN(dem[k]);
  });
  $("tong-so").textContent = soVN(dangHien.length);
}

// ---------------------------------------------------------------------------
// Các lớp bản đồ (thêm lại mỗi khi đổi bản đồ nền)
// ---------------------------------------------------------------------------
map.on("style.load", themTatCaLop);

const LA_TRUYEN_TAI = ["==", ["get", "loai_tram"], "TRANSMISSION"];
const BAN_KINH_DIEM = [
  "interpolate", ["linear"], ["zoom"],
  8, ["case", LA_TRUYEN_TAI, 4.5, 3],
  12, ["case", LA_TRUYEN_TAI, 8, 5.5],
  16, ["case", LA_TRUYEN_TAI, 14, 9],
];
const SON_DIEM = {
  "circle-color": MAU_THEO_TRANG_THAI,
  "circle-radius": BAN_KINH_DIEM,
  "circle-stroke-color": [
    "case",
    ["boolean", ["feature-state", "hover"], false], "#0f172a",
    ["boolean", ["feature-state", "moi"], false], "#6a4ce2",
    "#ffffff",
  ],
  "circle-stroke-width": [
    "case",
    ["boolean", ["feature-state", "hover"], false], 3,
    ["boolean", ["feature-state", "moi"], false], 4,
    1.5,
  ],
};

function fcRong() { return { type: "FeatureCollection", features: [] }; }

/** Bản đồ nền vector: hiển thị nhãn địa danh tiếng Việt có dấu thay cho tên Latin. */
function vietHoaNhan() {
  if (!map.getSource("openmaptiles")) return;
  map.getStyle().layers.forEach((l) => {
    if (l.type === "symbol" && l.source === "openmaptiles" && l.layout?.["text-field"]
      && !/housenumber|shield|ref/.test(l.id)) {
      map.setLayoutProperty(l.id, "text-field", ["coalesce", ["get", "name:vi"], ["get", "name"]]);
    }
  });
}

function themTatCaLop() {
  vietHoaNhan();
  if (map.getSource("tram")) return;
  const fc = { type: "FeatureCollection", features: duLieuDaLoc() };

  // 1. Lớp nền phân tích: bản đồ chuyên đề, Voronoi, ranh giới
  PhanTich.themLopDuoi(app);

  // 2. Đường dây điện (LineString), màu + độ dày theo cấp điện áp
  map.addSource("duong-day", { type: "geojson", data: state.duongDay || fcRong() });
  const dienAp = ["coalesce", ["get", "dien_ap_kv"], 0];
  const mauDay = [
    "case",
    [">=", dienAp, 500], MAU_DUONG_DAY.d500,
    [">=", dienAp, 220], MAU_DUONG_DAY.d220,
    [">", dienAp, 0], MAU_DUONG_DAY.d110,
    MAU_DUONG_DAY.khac,
  ];
  const doDay = (heSo) => [
    "case",
    [">=", dienAp, 500], 2.6 * heSo,
    [">=", dienAp, 220], 1.9 * heSo,
    [">", dienAp, 0], 1.3 * heSo,
    0.8 * heSo,
  ];
  const doDayTheoZoom = ["interpolate", ["linear"], ["zoom"], 9, doDay(1), 15, doDay(2.2)];
  map.addLayer({
    id: "duong-day", type: "line", source: "duong-day",
    filter: ["!=", ["get", "loai"], "cable"],
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": mauDay, "line-width": doDayTheoZoom, "line-opacity": 0.85 },
  });
  map.addLayer({
    id: "duong-day-ngam", type: "line", source: "duong-day",
    filter: ["==", ["get", "loai"], "cable"],
    paint: { "line-color": mauDay, "line-width": doDayTheoZoom, "line-dasharray": [2, 1.5], "line-opacity": 0.85 },
  });

  // 3. Nguồn điểm trạm + nguồn gom cụm
  map.addSource("tram", { type: "geojson", data: fc });
  map.addSource("tram-cum", {
    type: "geojson", data: fc, cluster: true, clusterRadius: 45, clusterMaxZoom: 13,
  });

  // 4. Bản đồ nhiệt: mật độ có trọng số theo công suất
  map.addLayer({
    id: "tram-nhiet", type: "heatmap", source: "tram",
    paint: {
      "heatmap-weight": ["interpolate", ["linear"], ["get", "cong_suat"], 0, 0.15, 2500, 0.4, 63000, 0.75, 500000, 1],
      "heatmap-intensity": ["interpolate", ["linear"], ["zoom"], 8, 1.4, 14, 2.2],
      "heatmap-radius": ["interpolate", ["linear"], ["zoom"], 8, 26, 11, 34, 14, 46],
      "heatmap-opacity": 0.75,
      "heatmap-color": [
        "interpolate", ["linear"], ["heatmap-density"],
        0, "rgba(37,125,224,0)", 0.2, "#b6d5f8", 0.45, "#519ced",
        0.7, "#f2a600", 0.9, "#f47230", 1, "#dc3c3d",
      ],
    },
  });

  // 5. Lớp kết quả phân tích (vùng đệm, đường nối, vùng khoanh)
  PhanTich.themLopKetQua(app);

  // 6. Vòng cảnh báo quá hạn bảo trì (hoạt hình)
  map.addLayer({
    id: "tram-qua-han", type: "circle", source: "tram",
    filter: ["==", ["get", "qua_han_bao_tri"], true],
    paint: {
      "circle-color": "rgba(0,0,0,0)",
      "circle-radius": 10,
      "circle-stroke-color": "#f18a59",
      "circle-stroke-width": 2.5,
    },
  });

  // 7. Điểm trạm (chế độ thường)
  map.addLayer({ id: "tram-circle", type: "circle", source: "tram", paint: SON_DIEM });

  // 8. Gom cụm
  map.addLayer({
    id: "cum-tron", type: "circle", source: "tram-cum", filter: ["has", "point_count"],
    paint: {
      "circle-color": "#1b64be",
      "circle-opacity": 0.85,
      "circle-radius": ["step", ["get", "point_count"], 14, 10, 18, 30, 24],
      "circle-stroke-color": "#ffffff",
      "circle-stroke-width": 2,
    },
  });
  map.addLayer({
    id: "cum-so", type: "symbol", source: "tram-cum", filter: ["has", "point_count"],
    layout: { "text-field": ["get", "point_count_abbreviated"], "text-font": FONT_DAM, "text-size": 12 },
    paint: { "text-color": "#ffffff" },
  });
  map.addLayer({
    id: "cum-diem", type: "circle", source: "tram-cum", filter: ["!", ["has", "point_count"]],
    paint: SON_DIEM,
  });

  // 9. Lớp trên cùng của phân tích (điểm truy vấn, đỉnh đang vẽ)
  PhanTich.themLopTren(app);

  apDungHienThiLop();
}

function datHienThi(id, hien) {
  if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", hien ? "visible" : "none");
}

function apDungHienThiLop() {
  const { cum, nhiet, quaHan, duongDay } = state.lop;
  datHienThi("tram-circle", !cum);
  ["cum-tron", "cum-so", "cum-diem"].forEach((id) => datHienThi(id, cum));
  datHienThi("tram-nhiet", nhiet);
  datHienThi("tram-qua-han", quaHan && !cum);
  datHienThi("duong-day", duongDay);
  datHienThi("duong-day-ngam", duongDay);
  $("chu-giai-duong-day").hidden = !duongDay;
  PhanTich.datRanhGioi(app, state.lop.ranhGioi);
  PhanTich.datVungDay(app, state.lop.vungDay);
}

// Hoạt hình vòng cảnh báo quá hạn (~30 khung hình/giây)
let lanVeTruoc = 0;
function hoatHinh(t) {
  if (t - lanVeTruoc > 33 && map.getLayer("tram-qua-han") && state.lop.quaHan && !state.lop.cum) {
    lanVeTruoc = t;
    const p = (t % 1600) / 1600;
    map.setPaintProperty("tram-qua-han", "circle-radius",
      ["interpolate", ["linear"], ["zoom"], 8, 5 + p * 9, 14, 10 + p * 16]);
    map.setPaintProperty("tram-qua-han", "circle-stroke-opacity", 1 - p);
  }
  requestAnimationFrame(hoatHinh);
}
requestAnimationFrame(hoatHinh);

// ---------------------------------------------------------------------------
// Tải dữ liệu
// ---------------------------------------------------------------------------
async function taiDuLieu({ imLang = false } = {}) {
  const nut = $("btn-tai-lai");
  nut.disabled = true;
  try {
    const duLieu = await api(`${CFG.api}tram/`);
    const coThayDoi = phatHienThayDoi(duLieu);
    state.tatCa = duLieu;
    capNhatNguon();
    if (coThayDoi) PhanTich.khiDuLieuDoi(app);
    $("cap-nhat").textContent = `Cập nhật lúc ${new Date().toLocaleTimeString("vi-VN")}`;
    if (!state.daCanKhung && duLieu.features.length) {
      state.daCanKhung = true;
      if (!URL_PARAMS.has("c")) canKhung(duLieu.features.map((f) => f.geometry.coordinates), 0);
    }
  } catch (err) {
    console.error(err);
    if (!imLang) thongBao(`Lỗi tải dữ liệu: ${esc(err.message)}`, "loi");
    $("cap-nhat").textContent = `Lỗi tải dữ liệu: ${err.message}`;
  } finally {
    nut.disabled = false;
  }
}

async function taiDuongDay() {
  if (state.duongDay) return;
  try {
    state.duongDay = await api(`${CFG.api}duong-day/`);
    map.getSource("duong-day")?.setData(state.duongDay);
  } catch (err) {
    console.warn("Không tải được đường dây", err);
  }
}

function canKhung(toaDo, thoiGian = 600) {
  if (!toaDo.length) return;
  const b = new maplibregl.LngLatBounds();
  toaDo.forEach((c) => b.extend(c));
  map.fitBounds(b, { padding: 50, maxZoom: 15, duration: thoiGian });
}
app.canKhung = canKhung;

// ---------------------------------------------------------------------------
// Thời gian thực: phát hiện trạm đổi trạng thái giữa hai lần tải
// ---------------------------------------------------------------------------
function phatHienThayDoi(moi) {
  const truoc = state.trangThaiTruoc;
  state.trangThaiTruoc = new Map(moi.features.map((f) => [f.id, f.properties.trang_thai]));
  if (!truoc) return false;
  const doi = moi.features.filter((f) => truoc.has(f.id) && truoc.get(f.id) !== f.properties.trang_thai);
  const coThemBot = moi.features.length !== truoc.size || moi.features.some((f) => !truoc.has(f.id));
  doi.slice(0, 5).forEach((f) => {
    const p = f.properties;
    const loai = p.trang_thai === "OVERLOAD" ? "loi" : p.trang_thai === "MAINTENANCE" ? "canh-bao" : "ok";
    thongBao(
      `<a href="#" data-tram="${f.id}"><strong>${esc(p.ma_tram)}</strong></a> ${esc(p.ten_tram)}<br>`
      + `${esc(TEN_TRANG_THAI[truoc.get(f.id)])} → <strong>${esc(TEN_TRANG_THAI[p.trang_thai])}</strong>`,
      loai, 8000
    );
  });
  if (doi.length > 5) thongBao(`… và ${doi.length - 5} trạm khác thay đổi trạng thái.`);
  // Đánh dấu viền tím trong 10 giây
  doi.forEach((f) => {
    ["tram", "tram-cum"].forEach((s) => map.getSource(s) && map.setFeatureState({ source: s, id: f.id }, { moi: true }));
    setTimeout(() => {
      ["tram", "tram-cum"].forEach((s) => map.getSource(s) && map.setFeatureState({ source: s, id: f.id }, { moi: false }));
    }, 10000);
  });
  return doi.length > 0 || coThemBot;
}

$("toasts").addEventListener("click", (e) => {
  const a = e.target.closest("[data-tram]");
  if (!a) return;
  e.preventDefault();
  bayToiTram(Number(a.dataset.tram));
});

let hengio = null;
$("tu-dong-cap-nhat").addEventListener("change", (e) => {
  clearInterval(hengio);
  if (e.target.checked) {
    hengio = setInterval(() => taiDuLieu({ imLang: true }), 10000);
    thongBao("Đã bật tự động cập nhật mỗi 10 giây.", "ok");
  }
});
$("btn-tai-lai").addEventListener("click", () => taiDuLieu());

// ---------------------------------------------------------------------------
// Tương tác: hover & click điểm trạm
// ---------------------------------------------------------------------------
let dangHover = null; // {source, id}
function boHover() {
  if (dangHover) map.setFeatureState(dangHover, { hover: false });
  dangHover = null;
}

LOP_DIEM.forEach((lop) => {
  map.on("mousemove", lop, (e) => {
    if (state.cheDo !== "xem") return;
    const f = e.features[0];
    map.getCanvas().style.cursor = "pointer";
    if (!dangHover || dangHover.id !== f.id || dangHover.source !== f.source) {
      boHover();
      dangHover = { source: f.source, id: f.id };
      map.setFeatureState(dangHover, { hover: true });
    }
    tooltip.setLngLat(f.geometry.coordinates)
      .setHTML(`<strong>${esc(f.properties.ten_tram)}</strong><br><span class="muted">${esc(TEN_TRANG_THAI[f.properties.trang_thai])} · ${congSuat(f.properties.cong_suat)}</span>`)
      .addTo(map);
  });
  map.on("mouseleave", lop, () => {
    if (state.cheDo === "xem") map.getCanvas().style.cursor = "";
    boHover();
    tooltip.remove();
  });
  map.on("click", lop, (e) => {
    if (state.cheDo !== "xem") return;
    const f = app.timTram(e.features[0].id) || e.features[0];
    moPopupTram(f);
  });
});

// Bấm vào cụm -> phóng to vào cụm
map.on("click", "cum-tron", async (e) => {
  const f = e.features[0];
  const zoom = await map.getSource("tram-cum").getClusterExpansionZoom(f.properties.cluster_id);
  map.easeTo({ center: f.geometry.coordinates, zoom });
});
map.on("mouseenter", "cum-tron", () => { map.getCanvas().style.cursor = "pointer"; });
map.on("mouseleave", "cum-tron", () => { map.getCanvas().style.cursor = ""; });

// Bấm vào đường dây
["duong-day", "duong-day-ngam"].forEach((lop) => {
  map.on("click", lop, (e) => {
    if (state.cheDo !== "xem" || app.coTramTaiDiem(e.point)) return;
    const p = e.features[0].properties;
    new maplibregl.Popup({ offset: 6 }).setLngLat(e.lngLat).setHTML(`
      <div class="popup"><h3>${esc(p.ten || "Đường dây chưa đặt tên")}</h3>
      <table><tr><th>Loại</th><td>${esc(p.loai_hien_thi)}</td></tr>
      <tr><th>Điện áp</th><td>${p.dien_ap_kv ? `${p.dien_ap_kv} kV` : "Chưa rõ"}</td></tr>
      <tr><th>OSM</th><td><a href="https://www.openstreetmap.org/${esc(p.osm_id)}" target="_blank" rel="noopener">${esc(p.osm_id)}</a></td></tr></table></div>`)
      .addTo(map);
  });
  map.on("mouseenter", lop, () => { if (state.cheDo === "xem") map.getCanvas().style.cursor = "pointer"; });
  map.on("mouseleave", lop, () => { if (state.cheDo === "xem") map.getCanvas().style.cursor = ""; });
});

function noiDungPopup(f) {
  const p = f.properties;
  const [lon, lat] = f.geometry.coordinates;
  const dong = [
    ["Trạng thái", `<span class="badge badge-${String(p.trang_thai).toLowerCase()}">${esc(p.trang_thai_hien_thi)}</span>`],
    ["Loại trạm", esc(p.loai_tram_hien_thi)],
    ["Điện áp", p.dien_ap_kv ? `${p.dien_ap_kv} kV` : "Chưa rõ"],
    ["Công suất", `${soVN(p.cong_suat)} kVA${p.cong_suat >= 1000 ? ` (${congSuat(p.cong_suat)})` : ""}`],
    ["Bảo trì gần nhất", `${ngayVN(p.ngay_bao_tri)} <span class="muted">(${soVN(p.so_ngay_tu_bao_tri)} ngày trước)</span>`
      + (p.qua_han_bao_tri ? ` <span class="badge badge-qua-han">⚠ Quá hạn</span>` : "")],
    ["Phường/xã", esc(p.don_vi_hanh_chinh || "—")],
    ["Tọa độ", `${lat.toFixed(5)}, ${lon.toFixed(5)}`],
  ];
  const lienKet = [];
  if (CFG.adminUrl) lienKet.push(`<a href="${CFG.adminUrl}${f.id}/change/">Sửa chi tiết</a>`);
  if (p.osm_id) lienKet.push(`<a href="https://www.openstreetmap.org/${esc(p.osm_id)}" target="_blank" rel="noopener">Xem trên OSM</a>`);
  const suaNhanh = CFG.quyenSua ? `
    <div class="quick-edit">
      <select aria-label="Trạng thái mới">${TAT_CA_TRANG_THAI.map((k) =>
        `<option value="${k}" ${k === p.trang_thai ? "selected" : ""}>${TEN_TRANG_THAI[k]}</option>`).join("")}
      </select>
      <button type="button" class="btn btn-sm btn-primary" data-luu-trang-thai="${f.id}">Cập nhật trạng thái</button>
    </div>` : "";
  return `
    <div class="popup">
      <h3>${esc(p.ten_tram)}</h3>
      <div class="ma">${esc(p.ma_tram)}</div>
      <table>${dong.map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`).join("")}</table>
      ${suaNhanh}
      <div class="history"><span class="muted small">Đang tải lịch sử bảo trì…</span></div>
      ${lienKet.length ? `<div class="actions">${lienKet.join(" · ")}</div>` : ""}
    </div>`;
}

async function moPopupTram(f) {
  tooltip.remove();
  popupTram?.remove();
  popupTram = new maplibregl.Popup({ offset: 12, maxWidth: "360px" })
    .setLngLat(f.geometry.coordinates)
    .setHTML(noiDungPopup(f))
    .addTo(map);
  const el = popupTram.getElement();

  el.querySelector("[data-luu-trang-thai]")?.addEventListener("click", async (ev) => {
    const nut = ev.currentTarget;
    const moi = el.querySelector(".quick-edit select").value;
    nut.disabled = true;
    try {
      await api(`${CFG.api}tram/${f.id}/`, { method: "PATCH", body: { trang_thai: moi } });
      thongBao(`Đã cập nhật <strong>${esc(f.properties.ma_tram)}</strong> → ${esc(TEN_TRANG_THAI[moi])}`, "ok");
      await taiDuLieu();
      const capNhat = app.timTram(f.id);
      if (capNhat) moPopupTram(capNhat);
    } catch (err) {
      thongBao(`Không cập nhật được: ${esc(err.message)}`, "loi");
      nut.disabled = false;
    }
  });

  try {
    const chiTiet = await api(`${CFG.api}tram/${f.id}/`);
    const ds = chiTiet.properties.lich_su_bao_tri || [];
    const khung = el.querySelector(".history");
    if (khung) {
      khung.innerHTML = ds.length
        ? `<h4>Lịch sử bảo trì</h4><ul>${ds.map((ls) =>
          `<li>${ngayVN(ls.ngay)}: ${esc(ls.noi_dung)}${ls.nguoi_thuc_hien ? ` <span class="muted">(${esc(ls.nguoi_thuc_hien)})</span>` : ""}</li>`).join("")}</ul>`
        : "";
    }
  } catch (err) {
    console.warn("Không tải được lịch sử bảo trì", err);
  }
}

function bayToiTram(id) {
  const f = app.timTram(id);
  if (!f) return;
  // offset: đặt trạm thấp hơn tâm bản đồ để popup (mở phía trên điểm) không bị che
  const h = map.getContainer().clientHeight;
  map.flyTo({ center: f.geometry.coordinates, zoom: Math.max(map.getZoom(), 14), duration: 900, offset: [0, Math.min(200, h * 0.25)] });
  map.once("moveend", () => moPopupTram(f));
}

// ---------------------------------------------------------------------------
// Bảng điều khiển: tab, chú giải, bộ lọc, lớp, bản đồ nền
// ---------------------------------------------------------------------------
function moTab(ten) {
  document.querySelectorAll(".tab").forEach((t) => t.setAttribute("aria-selected", String(t.dataset.tab === ten)));
  document.querySelectorAll(".tab-panel").forEach((p) => { p.hidden = p.id !== `tab-${ten}`; });
  if (ten === "thong-ke") ThongKe.hien(app);
}
document.querySelector(".tabs").addEventListener("click", (e) => {
  const t = e.target.closest(".tab");
  if (t) moTab(t.dataset.tab);
});

$("legend").addEventListener("click", (e) => {
  const nut = e.target.closest(".legend-item");
  if (!nut) return;
  const k = nut.dataset.status;
  if (state.hienTrangThai.has(k)) state.hienTrangThai.delete(k); else state.hienTrangThai.add(k);
  nut.setAttribute("aria-pressed", String(state.hienTrangThai.has(k)));
  capNhatNguon();
});

$("loc-loai").addEventListener("change", (e) => {
  if (e.target.checked) state.locLoai.add(e.target.value); else state.locLoai.delete(e.target.value);
  capNhatNguon();
});
$("loc-cong-suat").addEventListener("change", (e) => {
  const v = e.target.value;
  state.locCongSuat = v ? v.split("-").map((x, i) => (x === "" ? (i ? Infinity : -Infinity) : Number(x))) : null;
  capNhatNguon();
});
$("loc-qua-han").addEventListener("change", (e) => { state.chiQuaHan = e.target.checked; capNhatNguon(); });

const NUT_LOP = { "lop-cum": "cum", "lop-nhiet": "nhiet", "lop-qua-han": "quaHan", "lop-duong-day": "duongDay", "lop-ranh-gioi": "ranhGioi", "lop-vung-day": "vungDay" };
Object.entries(NUT_LOP).forEach(([id, khoa]) => {
  $(id).checked = state.lop[khoa];
  $(id).addEventListener("change", (e) => {
    state.lop[khoa] = e.target.checked;
    if (khoa === "duongDay" && e.target.checked) taiDuongDay();
    apDungHienThiLop();
  });
});

$("basemaps").addEventListener("change", (e) => {
  if (e.target.name === "basemap") map.setStyle(BAN_DO_NEN[e.target.value]);
});

// ---------------------------------------------------------------------------
// Chế độ tương tác (xem / công cụ phân tích / thêm trạm)
// ---------------------------------------------------------------------------
const MO_TA_CHE_DO = {
  "gan-nhat": "Bấm một điểm trên bản đồ để tìm các trạm gần nhất",
  "ban-kinh": "Bấm tâm vùng đệm trên bản đồ",
  "khoanh-vung": "Bấm để thêm đỉnh đa giác · bấm đúp để hoàn tất",
  "them-tram": "Bấm vị trí đặt trạm mới trên bản đồ",
};

function datCheDo(cheDo) {
  state.cheDo = cheDo;
  const banner = $("banner-che-do");
  banner.hidden = cheDo === "xem";
  banner.innerHTML = cheDo === "xem" ? "" : `${MO_TA_CHE_DO[cheDo]} <kbd>Esc</kbd> để thoát`;
  map.getCanvas().style.cursor = cheDo === "xem" ? "" : "crosshair";
  if (cheDo === "khoanh-vung") map.doubleClickZoom.disable(); else map.doubleClickZoom.enable();
  boHover();
  tooltip.remove();
  PhanTich.khiDoiCheDo(app, cheDo);
}

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && state.cheDo !== "xem") datCheDo("xem");
});

map.on("click", (e) => {
  if (state.cheDo === "them-tram") { moHopThemTram(e.lngLat); return; }
  PhanTich.xuLyClick(app, e);
});

// ---------------------------------------------------------------------------
// Thêm trạm mới bằng cách bấm trên bản đồ (cần quyền add_trambienap)
// ---------------------------------------------------------------------------
const hopThem = $("hop-them-tram");
let viTriMoi = null;
if (CFG.quyenThem && hopThem) {
  $("btn-them-tram").addEventListener("click", () => {
    datCheDo(state.cheDo === "them-tram" ? "xem" : "them-tram");
  });
  $("btn-huy-them").addEventListener("click", () => hopThem.close());
  $("form-them-tram").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const p = Object.fromEntries(fd.entries());
    p.cong_suat = Number(p.cong_suat);
    p.dien_ap_kv = p.dien_ap_kv ? Number(p.dien_ap_kv) : null;
    const loi = $("loi-them-tram");
    loi.hidden = true;
    try {
      const moi = await api(`${CFG.api}tram/`, {
        method: "POST",
        body: { type: "Feature", geometry: { type: "Point", coordinates: [viTriMoi.lng, viTriMoi.lat] }, properties: p },
      });
      hopThem.close();
      datCheDo("xem");
      thongBao(`Đã thêm trạm <strong>${esc(p.ma_tram)}</strong>.`, "ok");
      await taiDuLieu();
      bayToiTram(moi.id);
    } catch (err) {
      loi.textContent = err.message;
      loi.hidden = false;
    }
  });
}

function maTramTiepTheo() {
  const so = state.tatCa.features
    .map((f) => /^TBA-HN-(\d+)$/.exec(f.properties.ma_tram))
    .filter(Boolean).map((m) => Number(m[1]));
  return `TBA-HN-${String((so.length ? Math.max(...so) : 0) + 1).padStart(4, "0")}`;
}

function moHopThemTram(lngLat) {
  viTriMoi = lngLat;
  const f = $("form-them-tram");
  f.reset();
  f.ma_tram.value = maTramTiepTheo();
  f.ngay_bao_tri.value = new Date().toISOString().slice(0, 10);
  $("them-toa-do").textContent = `Vị trí: ${lngLat.lat.toFixed(5)}, ${lngLat.lng.toFixed(5)} (WGS-84)`;
  $("loi-them-tram").hidden = true;
  hopThem.showModal();
}

// ---------------------------------------------------------------------------
// Tìm kiếm trạm và phường/xã (không phân biệt dấu)
// ---------------------------------------------------------------------------
const oTim = $("o-tim-kiem");
const dsTim = $("ket-qua-tim");
let ketQuaTim = [];
let chonTim = -1;

async function timKiem() {
  const q = boDau(oTim.value.trim());
  if (q.length < 2) { dsTim.hidden = true; return; }
  const tram = state.tatCa.features
    .filter((f) => boDau(`${f.properties.ma_tram} ${f.properties.ten_tram}`).includes(q))
    .slice(0, 6)
    .map((f) => ({ loai: "tram", id: f.id, nhan: f.properties.ten_tram, phu: `${f.properties.ma_tram} · ${TEN_TRANG_THAI[f.properties.trang_thai]}`, mau: MAU_TRANG_THAI[f.properties.trang_thai] }));
  const donVi = (await PhanTich.taiDonVi(app)).features
    .filter((f) => boDau(f.properties.ten).includes(q))
    .slice(0, 4)
    .map((f) => ({ loai: "don-vi", id: f.id, nhan: f.properties.ten, phu: `${soVN(f.properties.so_tram)} trạm · ${soVN(f.properties.dien_tich_km2, 1)} km²` }));
  ketQuaTim = [...tram, ...donVi];
  chonTim = -1;
  dsTim.innerHTML = ketQuaTim.length
    ? ketQuaTim.map((r, i) => `<li role="option" data-i="${i}">
        <span class="sr-icon">${r.loai === "tram" ? `<span class="dot" style="background:${r.mau}"></span>` : "▭"}</span>
        <span><strong>${esc(r.nhan)}</strong><br><span class="muted small">${esc(r.phu)}</span></span></li>`).join("")
    : `<li class="empty">Không tìm thấy kết quả</li>`;
  dsTim.hidden = false;
}

function chonKetQua(i) {
  const r = ketQuaTim[i];
  if (!r) return;
  dsTim.hidden = true;
  oTim.value = r.nhan;
  if (r.loai === "tram") bayToiTram(r.id);
  else PhanTich.toiDonVi(app, r.id);
}

oTim.addEventListener("input", debounce(timKiem, 200));
oTim.addEventListener("keydown", (e) => {
  const items = [...dsTim.querySelectorAll("li[data-i]")];
  if (e.key === "ArrowDown" || e.key === "ArrowUp") {
    e.preventDefault();
    chonTim = Math.max(0, Math.min(items.length - 1, chonTim + (e.key === "ArrowDown" ? 1 : -1)));
    items.forEach((li, i) => li.classList.toggle("active", i === chonTim));
  } else if (e.key === "Enter") {
    chonKetQua(chonTim >= 0 ? chonTim : 0);
  } else if (e.key === "Escape") {
    dsTim.hidden = true;
  }
});
dsTim.addEventListener("mousedown", (e) => {
  const li = e.target.closest("li[data-i]");
  if (li) chonKetQua(Number(li.dataset.i));
});
oTim.addEventListener("blur", () => setTimeout(() => { dsTim.hidden = true; }, 150));

// ---------------------------------------------------------------------------
// Khởi động + áp dụng tham số URL (chia sẻ trạng thái bản đồ, chụp ảnh báo cáo)
//   ?nen=osm|satellite  &tab=phan-tich|thong-ke  &chuyen_de=so_tram  &voronoi=trang_thai
//   &cum=1 &nhiet=1 &ranh_gioi=1 &vung_day=1 &duong_day=0 &gan_nhat=lon,lat[,k] &ban_kinh=lon,lat,r
//   &tram=<mã trạm> &c=lon,lat &z=zoom
// ---------------------------------------------------------------------------
async function apDungThamSoUrl() {
  const bat = (k) => URL_PARAMS.get(k) === "1";
  const lopUrl = { cum: "cum", nhiet: "nhiet", ranh_gioi: "ranhGioi", duong_day: "duongDay", qua_han: "quaHan", vung_day: "vungDay" };
  let doiLop = false;
  Object.entries(lopUrl).forEach(([k, khoa]) => {
    if (URL_PARAMS.has(k)) { state.lop[khoa] = bat(k); doiLop = true; }
  });
  if (doiLop) {
    Object.entries(NUT_LOP).forEach(([id, khoa]) => { $(id).checked = state.lop[khoa]; });
    apDungHienThiLop();
  }
  if (URL_PARAMS.get("tab")) moTab(URL_PARAMS.get("tab"));
  await PhanTich.apDungThamSoUrl(app, URL_PARAMS);
  const ma = URL_PARAMS.get("tram");
  if (ma) {
    const f = state.tatCa.features.find((x) => x.properties.ma_tram === ma);
    if (f) bayToiTram(f.id);
  }
}

PhanTich.khoiTao(app);
ThongKe.khoiTao(app);
window.webgis = app; // hỗ trợ gỡ lỗi / kiểm thử giao diện tự động

(async () => {
  // Chỉ cần style (để có source/lớp), không chờ toàn bộ ô bản đồ nền tải xong.
  // Dữ liệu về trước style vẫn an toàn: themTatCaLop() đọc từ state khi tạo source.
  await Promise.race([
    new Promise((ok) => (map.isStyleLoaded() ? ok() : map.once("style.load", ok))),
    new Promise((ok) => setTimeout(ok, 5000)),
  ]);
  await taiDuLieu();
  if (state.lop.duongDay) taiDuongDay();
  await apDungThamSoUrl();
  document.body.dataset.sanSang = "1"; // tín hiệu cho công cụ chụp ảnh
})();
