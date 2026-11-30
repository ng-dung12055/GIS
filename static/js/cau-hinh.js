// Cấu hình hiển thị dùng chung.

// Màu trạng thái (bảng màu "status" chuẩn: tốt / cảnh báo / nghiêm trọng).
// Luôn đi kèm nhãn chữ, không dùng màu đơn thuần để truyền đạt ý nghĩa.
export const MAU_TRANG_THAI = {
  NORMAL: "#0aac23",
  OVERLOAD: "#dc3c3d",
  MAINTENANCE: "#fbb315",
};
export const TEN_TRANG_THAI = {
  NORMAL: "Bình thường",
  OVERLOAD: "Quá tải",
  MAINTENANCE: "Đang bảo trì",
};
export const TAT_CA_TRANG_THAI = Object.keys(MAU_TRANG_THAI);

export const TEN_LOAI_TRAM = {
  TRANSMISSION: "Truyền tải",
  DISTRIBUTION: "Phân phối",
  OTHER: "Khác / chưa rõ",
};

// Biểu thức MapLibre: thuộc tính trang_thai -> màu
export const MAU_THEO_TRANG_THAI = [
  "match", ["get", "trang_thai"],
  "NORMAL", MAU_TRANG_THAI.NORMAL,
  "OVERLOAD", MAU_TRANG_THAI.OVERLOAD,
  "MAINTENANCE", MAU_TRANG_THAI.MAINTENANCE,
  "#64748b",
];

// Đường dây: 3 màu phân loại (đã kiểm định phân biệt được với người mù màu)
// + độ dày nét tăng theo cấp điện áp (mã hóa thứ cấp).
export const MAU_DUONG_DAY = { d500: "#f47230", d220: "#257de0", d110: "#00b894", khac: "#94a3b8" };

// Thang màu tuần tự (một sắc độ xanh, nhạt -> đậm) cho bản đồ chuyên đề
export const THANG_MAU_TUAN_TU = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"];
export const MAU_GIA_TRI_0 = "#f1f1f1";

// Màu lớp kết quả phân tích (trung tính, tách biệt với màu trạng thái)
export const MAU_PHAN_TICH = "#6a4ce2";

const FONT_GLYPHS = "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf";
export const FONT_CHU = ["Noto Sans Regular"];
export const FONT_DAM = ["Noto Sans Bold"];

function rasterStyle(tiles, attribution) {
  return {
    version: 8,
    glyphs: FONT_GLYPHS,
    sources: { nen: { type: "raster", tiles, tileSize: 256, attribution, maxzoom: 19 } },
    layers: [{ id: "nen", type: "raster", source: "nen" }],
  };
}

export const BAN_DO_NEN = {
  // OpenFreeMap: bản đồ vector mở, không cần access token
  vector: "https://tiles.openfreemap.org/styles/liberty",
  osm: rasterStyle(
    ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
    "© <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors"
  ),
  satellite: rasterStyle(
    ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
    "Ảnh vệ tinh © Esri, Maxar, Earthstar Geographics"
  ),
};
