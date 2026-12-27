"""Tính lại phần xử lý ảnh raster và vẽ hình cho báo cáo nhóm.

Cần: pip install scipy geopandas matplotlib
Chạy: python docs/bao_cao_nhom/xu_ly_anh_raster.py [thư_mục_lưu_hình]
"""
import json
import sys
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.colors import ListedColormap
from pyproj import Geod
from scipy import ndimage as nd

GOC = Path(__file__).resolve().parents[2]
RA = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "hinh")
RA.mkdir(parents=True, exist_ok=True)
S, SIGMA, DEM = 100, 1000, 6000  # pixel (m), độ lệch chuẩn (m), vùng đệm (m)
plt.rcParams.update({"font.size": 11, "font.family": "DejaVu Sans"})


def otsu(v, n=256):
    """Ngưỡng Otsu và tỷ số phương sai giữa lớp / phương sai toàn phần."""
    h, e = np.histogram(v, n)
    c = (e[1:] + e[:-1]) / 2
    w1, w2 = h.cumsum(), h[::-1].cumsum()[::-1]
    m1 = (h * c).cumsum() / w1
    m2 = ((h * c)[::-1].cumsum() / w2[::-1])[::-1]
    b = w1[:-1] * w2[1:] * (m1[:-1] - m2[1:]) ** 2
    return c[b.argmax()], b.max() / h.sum() ** 2 / v.var()


def triangle(v, n=256):
    """Ngưỡng Triangle (Zack 1977) cho histogram một đỉnh, đuôi dài bên phải."""
    h, e = np.histogram(v, n)
    c = (e[1:] + e[:-1]) / 2
    a, z = h.argmax(), np.nonzero(h)[0][-1]
    x = np.arange(a, z + 1)
    d = (h[a] - h[z]) * x + (z - a) * h[a : z + 1]
    return c[x[d.argmin()]]


def dia(r):
    y, x = np.ogrid[-r : r + 1, -r : r + 1]
    return x * x + y * y <= r * r


tho = json.loads((GOC / "data/hanoi_substations_osm.json").read_text(encoding="utf-8"))["elements"]
ll = np.array([(e["lon"], e["lat"]) if "lon" in e else (e["center"]["lon"], e["center"]["lat"]) for e in tho])
utm = gpd.GeoSeries(shapely.points(ll), crs=4326).to_crs(32648)
P = np.c_[utm.x, utm.y]
ranh = gpd.read_file(GOC / "data/hanoi_boundaries.geojson")
hn = ranh[ranh.admin_level.astype(str) == "4"].to_crs(32648).geometry.iloc[0]
shapely.prepare(hn)
a = hn.bounds
x0, y0 = (np.floor((a[i] - DEM) / S) * S for i in (0, 1))
x1, y1 = (np.ceil((a[i] + DEM) / S) * S for i in (2, 3))
nc, nr = int((x1 - x0) / S), int((y1 - y0) / S)
X, Y = np.meshgrid(x0 + (np.arange(nc) + 0.5) * S, y1 - (np.arange(nr) + 0.5) * S)
mask = shapely.contains_xy(hn, X, Y)
hang, cot = ((y1 - P[:, 1]) // S).astype(int), ((P[:, 0] - x0) // S).astype(int)
dem = np.zeros((nr, nc))
np.add.at(dem, (hang, cot), 1)
rho = nd.gaussian_filter(dem, SIGMA / S, mode="constant", truncate=4) / (S * S / 1e6)

E8 = np.ones((3, 3))
nguong, eta = otsu(rho[mask])


def phan_vung(t):
    nhi_phan = (rho > t) & mask
    b = nd.binary_closing(nhi_phan, dia(3)) & mask
    b = nd.binary_opening(b, dia(1)) & mask
    nhan, _ = nd.label(b, E8)
    giu = [i for i, n in enumerate(np.bincount(nhan.ravel())) if i and n * S * S >= 1e6]
    kq = np.zeros_like(nhan)
    for moi, cu in enumerate(giu, 1):
        kq[nhan == cu] = moi
    return nhi_phan, b, kq


nhi_phan, sau, vung = phan_vung(nguong)
tram_vung = vung[hang, cot]
n_pixel = mask.sum()
print(f"Otsu t={nguong:.6f} eta={eta:.4f} | pixel={n_pixel} | {nhi_phan.sum()} px")
for i in range(1, vung.max() + 1):
    print(f"  vùng {i}: {(vung == i).sum() / 100:.2f} km2, {(tram_vung == i).sum()} trạm")
print(f"Tổng {(vung > 0).sum() / 100:.2f} km2 = {(vung > 0).sum() / n_pixel:.2%}; {(tram_vung > 0).sum()}/103 trạm")
tt = triangle(rho[mask])
_, _, vt = phan_vung(tt)
print(f"Triangle t={tt:.6f}: {(vt > 0).sum() / 100:.2f} km2 = {(vt > 0).sum() / n_pixel:.2%}, {vt.max()} vùng, {(vt[hang, cot] > 0).sum()}/103 trạm")

# Vector hóa 6 vùng theo cạnh ô rồi lưu cho WebGIS (API /api/phan-tich/vung-tap-trung/)
hinh, ds = [], []
for i in range(1, vung.max() + 1):
    r, c = np.nonzero(vung == i)
    o = shapely.box(x0 + c * S, y1 - (r + 1) * S, x0 + (c + 1) * S, y1 - r * S)
    hinh.append(shapely.union_all(o))
    ds.append({"ma_vung": i, "dien_tich_km2": round(len(r) * S * S / 1e6, 2)})
gdf = gpd.GeoDataFrame(ds, geometry=hinh, crs=32648).to_crs(4326)
fc = json.loads(gdf.to_json(drop_id=True))
fc.pop("crs", None)
fc["tham_so"] = {"pixel_m": S, "sigma_m": SIGMA, "nguong_tram_km2": round(float(nguong), 6)}
for f in fc["features"]:
    f["geometry"] = json.loads(shapely.to_geojson(shapely.set_precision(shapely.from_geojson(json.dumps(f["geometry"])), 1e-6)))
(GOC / "data/vung_tap_trung.geojson").write_text(json.dumps(fc, ensure_ascii=False), encoding="utf-8")

# ------------------------------ Vẽ hình ------------------------------
KHUNG = (x0 / 1000, x1 / 1000, y0 / 1000, y1 / 1000)
bien = gpd.GeoSeries([hn], crs=32648).boundary.scale(0.001, 0.001, origin=(0, 0))


def nen(ax, ten, truc_y=True):
    bien.plot(ax=ax, color="#334155", lw=0.8)
    ax.set(xlim=(a[0] / 1000 - 3, a[2] / 1000 + 3), ylim=(a[1] / 1000 - 9, a[3] / 1000 + 3), aspect="equal")
    ax.set_title(ten, fontsize=12, fontweight="bold")
    ax.set_xlabel("X UTM 48N (km)")
    ax.set_ylabel("Y UTM 48N (km)" if truc_y else "")
    ax.xaxis.set_major_locator(plt.MultipleLocator(20))
    ax.yaxis.set_major_locator(plt.MultipleLocator(20))
    ax.grid(alpha=0.25, lw=0.5)
    ty_le(ax, a[0] / 1000 + 2, a[1] / 1000 - 4, 20, "20 km")
    ax.annotate("B", (0.93, 0.98), (0.93, 0.86), xycoords="axes fraction", ha="center", va="center",
                fontweight="bold", arrowprops=dict(arrowstyle="-|>", color="k", lw=1.5))


def ty_le(ax, x, y, dai, chu, lech=None):
    ax.plot([x, x + dai], [y, y], color="k", lw=3, solid_capstyle="butt")
    ax.text(x + dai / 2, y - (lech or 1.2), chu, ha="center", va="top", fontsize=10)


def anh(ax, z, **k):
    return ax.imshow(np.ma.masked_where(~mask, z), extent=KHUNG, interpolation="nearest", **k)


def luu(fig, ten):
    fig.savefig(RA / ten, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)


HAI = ListedColormap(["#eef2f7", "#c2410c"])

fig, ax = plt.subplots(1, 3, figsize=(15, 6.4), layout="constrained")
ax[0].scatter(P[:, 0] / 1000, P[:, 1] / 1000, s=14, color="#c2410c", zorder=3)
nen(ax[0], "a) Vị trí 103 trạm (phóng to ký hiệu)")
m = anh(ax[1], rho, cmap="magma_r")
nen(ax[1], "b) Mật độ Gaussian, σ = 1 km", False)
fig.colorbar(m, ax=ax[1], shrink=0.6, label="trạm/km²")
anh(ax[2], nhi_phan, cmap=HAI)
nen(ax[2], "c) Vùng vượt ngưỡng Otsu", False)
luu(fig, "hinh_3_2.png")

fig, ax = plt.subplots(1, 3, figsize=(15, 6.4), layout="constrained")
anh(ax[0], nhi_phan, cmap=HAI)
nen(ax[0], "a) Otsu ban đầu")
anh(ax[1], vung > 0, cmap=HAI)
nen(ax[1], "b) Sau đóng, mở, lọc diện tích", False)
mau = ["#eef2f7", "#2563eb", "#c2410c", "#0f766e", "#b45309", "#7c3aed", "#be185d"]
anh(ax[2], vung, cmap=ListedColormap(mau), vmin=0, vmax=6)
nen(ax[2], "c) Nhãn 6 vùng", False)
LECH = {1: (-9, 5), 2: (2, 9), 3: (7, 11), 4: (9, -14), 5: (-12, 8), 6: (-11, -12)}
for i in range(1, vung.max() + 1):
    r, c = nd.center_of_mass(vung == i)
    x, y = (x0 + (c + 0.5) * S) / 1000, (y1 - (r + 0.5) * S) / 1000
    ax[2].annotate(str(i), (x, y), (x + LECH[i][0], y + LECH[i][1]), fontweight="bold", ha="center", va="center",
                   bbox=dict(boxstyle="circle", fc="white", ec=mau[i]), arrowprops=dict(arrowstyle="-", color=mau[i]))
luu(fig, "hinh_3_4.png")

kc, chi_so = nd.distance_transform_edt(dem == 0, sampling=(S, S), return_indices=True)
ma = np.full(dem.shape, -1)
ma[hang, cot] = np.arange(len(P))
nhan = ma[chi_so[0], chi_so[1]]
fig, ax = plt.subplots(1, 2, figsize=(12.5, 7), layout="constrained")
m = anh(ax[0], kc / 1000, cmap="viridis")
nen(ax[0], "a) Khoảng cách tới trạm gần nhất")
fig.colorbar(m, ax=ax[0], shrink=0.6, label="km")
hoan_vi = np.random.default_rng(1).permutation(len(P))
anh(ax[1], hoan_vi[nhan], cmap="tab20")
ax[1].scatter(P[:, 0] / 1000, P[:, 1] / 1000, s=5, color="k", zorder=3)
nen(ax[1], "b) Vùng theo trạm gần nhất (màu chỉ để phân biệt)", False)
luu(fig, "hinh_3_5.png")

# Hình 3.1: KNN, vùng đệm, đa giác mẫu (đo trên ellipsoid WGS-84)
geod = Geod(ellps="WGS84")
phuong = ranh[ranh.admin_level.astype(str) == "6"]
fig, ax = plt.subplots(1, 2, figsize=(14, 7), layout="constrained")
for x in ax:
    phuong.boundary.plot(ax=x, color="#cbd5e1", lw=0.7)
    x.scatter(*ll.T, s=28, color="#94a3b8", label="Trạm khác", zorder=3)
    x.set_xlabel("Kinh độ (°)")
    x.set_ylabel("Vĩ độ (°)")
    x.ticklabel_format(useOffset=False)
    x.xaxis.set_major_locator(plt.MaxNLocator(5))
q = (105.8342, 21.0278)
d = geod.inv(np.full(103, q[0]), np.full(103, q[1]), *ll.T)[2]
gan = d.argsort()[:5]
print("KNN", [round(float(d[i]), 2) for i in gan])
for h, i in enumerate(gan, 1):
    ax[0].plot([q[0], ll[i, 0]], [q[1], ll[i, 1]], "--", color="#6a4ce2", lw=1.3, zorder=2)
    ax[0].annotate(str(h), ll[i], ha="center", va="center", color="white", fontweight="bold", fontsize=10, zorder=5,
                   bbox=dict(boxstyle="circle", fc="#c2410c", ec="white"))
ax[0].scatter(*q, marker="*", s=260, color="#6a4ce2", zorder=5, label="Điểm truy vấn")
ax[0].set(xlim=(105.822, 105.850), ylim=(21.017, 21.041))
ax[0].text(0.02, 0.98, "\n".join(f"{h}: {d[i]:.0f} m" for h, i in enumerate(gan, 1)), transform=ax[0].transAxes, va="top",
           bbox=dict(fc="white", ec="#94a3b8"))
ax[0].set_title("a) Năm trạm gần nhất", fontweight="bold")
c = (105.85, 21.02)
vong = np.array([geod.fwd(*c, az, 3000)[:2] for az in np.linspace(0, 360, 65)])
trong = geod.inv(np.full(103, c[0]), np.full(103, c[1]), *ll.T)[2] <= 3000
DA_GIAC = json.loads(sys.argv[2]) if len(sys.argv) > 2 else [[105.80, 21.00], [105.80, 21.03], [105.83, 21.05], [105.87, 21.04], [105.86, 21.00], [105.80, 21.00]]
pg = shapely.Polygon(DA_GIAC)
print("Bán kính 3 km:", trong.sum(), "| đa giác:", shapely.contains_xy(pg, *ll.T).sum(), f"trạm, {abs(geod.geometry_area_perimeter(pg)[0]) / 1e6:.3f} km2")
ax[1].fill(*vong.T, color="#6a4ce2", alpha=0.10)
ax[1].plot(*vong.T, "--", color="#6a4ce2", label="Vùng đệm 3 km (16 trạm)")
ax[1].fill(*np.array(DA_GIAC).T, color="#0284c7", alpha=0.10)
ax[1].plot(*np.array(DA_GIAC).T, color="#0284c7", label="Đa giác mẫu (19 trạm)")
ax[1].scatter(*ll[trong].T, s=45, color="#c2410c", zorder=4, label="Trạm trong 3 km")
ax[1].scatter(*c, marker="+", s=150, color="k", zorder=5, label="Tâm vùng đệm")
ax[1].set(xlim=(105.785, 105.895), ylim=(20.978, 21.062))
ax[1].set_title("b) Vùng đệm và đa giác mẫu", fontweight="bold")
for x, dai, chu in ((ax[0], 500, "500 m"), (ax[1], 2000, "2 km")):
    (l, r), (b, t) = x.get_xlim(), x.get_ylim()
    x.set_aspect(1 / np.cos(np.radians(21.02)))
    ty_le(x, l + 0.05 * (r - l), b + 0.08 * (t - b), geod.fwd(l, b, 90, dai)[0] - l, chu, 0.015 * (t - b))
    x.annotate("B", (0.95, 0.98), (0.95, 0.87), xycoords="axes fraction", ha="center", fontweight="bold",
               arrowprops=dict(arrowstyle="-|>", color="k", lw=1.5))
    x.legend(loc="lower right", fontsize=9, framealpha=0.95)
luu(fig, "hinh_3_1.png")
