/* Tab Thống kê: chỉ số tổng hợp, biểu đồ (Chart.js), bảng trạm quá hạn, xuất dữ liệu.
 * Các số liệu tính trên tập trạm sau khi áp dụng bộ lọc ở tab Bản đồ.
 */
import { MAU_TRANG_THAI, TAT_CA_TRANG_THAI, TEN_LOAI_TRAM, TEN_TRANG_THAI } from "./cau-hinh.js";
import { congSuat, esc, soVN, thongBao } from "./tien-ich.js";
import { taiDonVi } from "./phan-tich.js";

const $ = (id) => document.getElementById(id);
const bieuDo = {};
let canVeLai = true;

const MAU_CHU = "#475569";
const MAU_LUOI = "#e2e8f0";
const MAU_COT = "#257de0";

function cauHinhChung() {
  Chart.defaults.font.family = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
  Chart.defaults.font.size = 12;
  Chart.defaults.color = MAU_CHU;
  Chart.defaults.plugins.tooltip.backgroundColor = "#0f172a";
  Chart.defaults.plugins.tooltip.padding = 8;
}

function bang(id, cauHinh) {
  if (bieuDo[id]) {
    bieuDo[id].data = cauHinh.data;
    bieuDo[id].update();
  } else {
    bieuDo[id] = new Chart($(id), cauHinh);
  }
}

const TRUC_NGANG = (tieuDe) => ({
  x: { beginAtZero: true, grid: { color: MAU_LUOI }, border: { display: false },
    ticks: { precision: 0 }, title: { display: Boolean(tieuDe), text: tieuDe } },
  y: { grid: { display: false }, border: { color: MAU_LUOI } },
});

function cotNgang(nhan, giaTri, tieuDe, dinhDangTooltip) {
  return {
    type: "bar",
    data: {
      labels: nhan,
      datasets: [{ data: giaTri, backgroundColor: MAU_COT, borderRadius: 4, borderSkipped: "start", barPercentage: 0.7, categoryPercentage: 0.9 }],
    },
    options: {
      indexAxis: "y", maintainAspectRatio: false, animation: false,
      plugins: { legend: { display: false }, tooltip: { callbacks: { label: dinhDangTooltip } } },
      scales: TRUC_NGANG(tieuDe),
    },
  };
}

async function ve(app) {
  if (typeof Chart === "undefined") return;
  const ds = app.duLieuDaLoc();

  // --- Chỉ số tổng hợp ---
  const tongCs = ds.reduce((s, f) => s + f.properties.cong_suat, 0);
  const quaTai = ds.filter((f) => f.properties.trang_thai === "OVERLOAD").length;
  const quaHan = ds.filter((f) => f.properties.qua_han_bao_tri);
  $("kpis").innerHTML = [
    ["Số trạm", soVN(ds.length), ""],
    ["Tổng công suất", congSuat(tongCs), ""],
    ["Đang quá tải", soVN(quaTai), ds.length ? `${soVN((quaTai / ds.length) * 100, 1)}% số trạm` : ""],
    ["Quá hạn bảo trì", soVN(quaHan.length), `chu kỳ ${app.CFG.chuKyBaoTri} ngày`],
  ].map(([nhan, gt, phu]) => `<div class="kpi"><div class="kpi-label">${nhan}</div><div class="kpi-value">${gt}</div><div class="kpi-sub">${phu}</div></div>`).join("");

  // --- Biểu đồ vành khuyên theo trạng thái ---
  const demTT = TAT_CA_TRANG_THAI.map((k) => ds.filter((f) => f.properties.trang_thai === k).length);
  bang("bd-trang-thai", {
    type: "doughnut",
    data: {
      labels: TAT_CA_TRANG_THAI.map((k) => TEN_TRANG_THAI[k]),
      datasets: [{
        data: demTT, backgroundColor: TAT_CA_TRANG_THAI.map((k) => MAU_TRANG_THAI[k]),
        borderColor: "#ffffff", borderWidth: 2, hoverOffset: 6,
      }],
    },
    options: {
      maintainAspectRatio: false, cutout: "62%", animation: false,
      plugins: {
        legend: {
          position: "right",
          labels: {
            usePointStyle: true, pointStyle: "circle", padding: 12,
            // Nhãn chú giải kèm số lượng: nhận diện không phụ thuộc vào màu
            generateLabels: (c) => c.data.labels.map((l, i) => ({
              text: `${l}: ${soVN(c.data.datasets[0].data[i])}`,
              fillStyle: c.data.datasets[0].backgroundColor[i], strokeStyle: "#fff",
              fontColor: MAU_CHU, hidden: false, index: i, pointStyle: "circle",
            })),
          },
          onClick: null,
        },
        tooltip: { callbacks: { label: (c) => ` ${c.label}: ${soVN(c.parsed)} trạm (${soVN((c.parsed / (ds.length || 1)) * 100, 1)}%)` } },
      },
    },
  });

  // --- Cột ngang theo loại trạm ---
  const loai = Object.keys(TEN_LOAI_TRAM);
  bang("bd-loai", cotNgang(
    loai.map((k) => TEN_LOAI_TRAM[k]),
    loai.map((k) => ds.filter((f) => f.properties.loai_tram === k).length),
    "Số trạm",
    (c) => ` ${soVN(c.parsed.x)} trạm`,
  ));

  // --- Top 10 phường/xã (spatial join phía máy chủ) ---
  const donVi = await taiDonVi(app);
  const top = [...donVi.features].sort((a, b) => b.properties.so_tram - a.properties.so_tram).slice(0, 10);
  bang("bd-don-vi", cotNgang(
    top.map((f) => f.properties.ten.replace(/^(Phường|Xã) /, "")),
    top.map((f) => f.properties.so_tram),
    "Số trạm (tất cả trạng thái)",
    (c) => ` ${soVN(c.parsed.x)} trạm · ${congSuat(top[c.dataIndex].properties.tong_cong_suat)}`,
  ));

  // --- Bảng trạm quá hạn bảo trì ---
  const dsQuaHan = [...quaHan].sort((a, b) => b.properties.so_ngay_tu_bao_tri - a.properties.so_ngay_tu_bao_tri);
  $("bang-qua-han").querySelector("tbody").innerHTML = dsQuaHan.length
    ? dsQuaHan.map((f) => `<tr data-tram="${f.id}" tabindex="0">
        <td><strong>${esc(f.properties.ma_tram)}</strong><br><span class="muted small">${esc(f.properties.ten_tram)}</span></td>
        <td class="num">${soVN(f.properties.so_ngay_tu_bao_tri)}</td></tr>`).join("")
    : `<tr><td colspan="2" class="muted">Không có trạm quá hạn.</td></tr>`;
}

function tabDangMo() {
  return !$("tab-thong-ke").hidden;
}

/** Gọi khi dữ liệu / bộ lọc thay đổi. */
export function capNhat(app) {
  canVeLai = true;
  if (tabDangMo()) { canVeLai = false; ve(app); }
}

/** Gọi khi người dùng mở tab Thống kê. */
export function hien(app) {
  if (canVeLai || !bieuDo["bd-trang-thai"]) { canVeLai = false; ve(app); }
}

function thamSoLoc(app) {
  const s = app.state;
  const q = new URLSearchParams();
  if (s.hienTrangThai.size < TAT_CA_TRANG_THAI.length) q.set("trang_thai", [...s.hienTrangThai].join(","));
  if (s.locLoai.size < Object.keys(TEN_LOAI_TRAM).length) q.set("loai_tram", [...s.locLoai].join(","));
  if (s.locCongSuat) {
    const [min, max] = s.locCongSuat;
    if (Number.isFinite(min)) q.set("cong_suat_min", min);
    if (Number.isFinite(max)) q.set("cong_suat_max", max - 1);
  }
  if (s.chiQuaHan) q.set("qua_han", "true");
  return q;
}

export function khoiTao(app) {
  if (typeof Chart !== "undefined") cauHinhChung();
  $("bang-qua-han").addEventListener("click", (e) => {
    const tr = e.target.closest("tr[data-tram]");
    if (tr) app.bayToiTram(Number(tr.dataset.tram));
  });
  $("bang-qua-han").addEventListener("keydown", (e) => {
    const tr = e.target.closest("tr[data-tram]");
    if (tr && e.key === "Enter") app.bayToiTram(Number(tr.dataset.tram));
  });
  $("xuat").addEventListener("click", (e) => {
    const nut = e.target.closest("[data-dinh-dang]");
    if (!nut) return;
    if (!app.duLieuDaLoc().length) {
      thongBao("Không có trạm nào thỏa bộ lọc hiện tại để xuất.", "canh-bao");
      return;
    }
    const q = thamSoLoc(app);
    q.set("dinh_dang", nut.dataset.dinhDang);
    window.location.href = `${app.CFG.api}tram/xuat/?${q}`;
  });
}
