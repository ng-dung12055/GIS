// Các hàm tiện ích dùng chung.

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

export const soVN = (n, phanLe = 0) =>
  Number(n).toLocaleString("vi-VN", { maximumFractionDigits: phanLe });

export function congSuat(kva) {
  const n = Number(kva);
  if (n >= 1000) return `${soVN(n / 1000, 1)} MVA`;
  return `${soVN(n)} kVA`;
}

export function khoangCach(m) {
  return m >= 1000 ? `${soVN(m / 1000, 2)} km` : `${soVN(m)} m`;
}

export function ngayVN(iso) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-");
  return `${d}/${m}/${y}`;
}

const HUONG = ["Bắc", "Đông Bắc", "Đông", "Đông Nam", "Nam", "Tây Nam", "Tây", "Tây Bắc"];
export function huong(doPhuongVi) {
  if (doPhuongVi == null) return "";
  return HUONG[Math.round(((doPhuongVi % 360) + 360) % 360 / 45) % 8];
}

function layCookie(ten) {
  const m = document.cookie.match(new RegExp(`(?:^|; )${ten}=([^;]*)`));
  return m ? decodeURIComponent(m[1]) : "";
}

/** Gọi API JSON; tự gắn CSRF token cho các yêu cầu ghi. */
export async function api(url, { method = "GET", body } = {}) {
  const res = await fetch(url, {
    method,
    headers: {
      Accept: "application/json",
      ...(body ? { "Content-Type": "application/json" } : {}),
      ...(method !== "GET" ? { "X-CSRFToken": layCookie("csrftoken") } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
    credentials: "same-origin",
  });
  const duLieu = res.status === 204 ? null : await res.json().catch(() => null);
  if (!res.ok) {
    const loi = new Error(moTaLoi(duLieu) || `HTTP ${res.status}`);
    loi.status = res.status;
    loi.chiTiet = duLieu;
    throw loi;
  }
  return duLieu;
}

function moTaLoi(d) {
  if (!d) return "";
  if (typeof d === "string") return d;
  if (d.detail) return d.detail;
  return Object.entries(d.properties || d)
    .map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(", ") : typeof v === "object" ? moTaLoi(v) : v}`)
    .join("; ");
}

/** Thông báo nổi góc bản đồ. loai: info | ok | canh-bao | loi */
export function thongBao(noiDung, loai = "info", thoiGian = 4500) {
  const khung = document.getElementById("toasts");
  const el = document.createElement("div");
  el.className = `toast toast-${loai}`;
  el.innerHTML = noiDung;
  khung.appendChild(el);
  setTimeout(() => el.classList.add("hide"), thoiGian);
  setTimeout(() => el.remove(), thoiGian + 400);
}

export function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

/** Khung bao [minLon, minLat, maxLon, maxLat] của một hình học GeoJSON bất kỳ. */
export function khungBao(geometry) {
  const b = [Infinity, Infinity, -Infinity, -Infinity];
  const duyet = (c) => {
    if (typeof c[0] === "number") {
      b[0] = Math.min(b[0], c[0]); b[1] = Math.min(b[1], c[1]);
      b[2] = Math.max(b[2], c[0]); b[3] = Math.max(b[3], c[1]);
    } else c.forEach(duyet);
  };
  duyet(geometry.coordinates);
  return [[b[0], b[1]], [b[2], b[3]]];
}

/** Bỏ dấu tiếng Việt để tìm kiếm không phân biệt dấu. */
export function boDau(s) {
  return String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/đ/g, "d").replace(/Đ/g, "D").toLowerCase();
}
