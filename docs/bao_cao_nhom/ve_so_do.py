"""Vẽ sơ đồ kiến trúc (Hình 2.1) và sơ đồ CSDL (Hình 2.2) cho báo cáo nhóm."""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

RA = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "hinh")
RA.mkdir(parents=True, exist_ok=True)


def khung(w, h):
    f, a = plt.subplots(figsize=(w, h))
    a.set(xlim=(0, 100), ylim=(0, 100))
    a.axis("off")
    return f, a


def hop(a, x, y, w, h, ten, dong, nen="#eff6ff", vien="#1e4e79", cd=8.0, co=10.5):
    a.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1", fc=nen, ec=vien, lw=1.4))
    a.text(x + w / 2, y + h - 2.6, ten, ha="center", va="top", fontsize=co + 1, fontweight="bold")
    a.text(x + w / 2, y + h - cd, "\n".join(dong), ha="center", va="top", fontsize=co, linespacing=1.45)


def mui(a, p, q, chu="", kieu="-|>", net="-", lech=(0, 1.8)):
    a.annotate("", q, p, arrowprops=dict(arrowstyle=kieu, color="#334155", lw=1.4, ls=net))
    if chu:
        a.text((p[0] + q[0]) / 2 + lech[0], (p[1] + q[1]) / 2 + lech[1], chu, ha="center", va="bottom", fontsize=9.5)


XANH = dict(nen="#f0fdf4", vien="#15803d")
f, a = khung(12, 7.4)
hop(a, 2, 85, 96, 13, "Dữ liệu OpenStreetMap lưu trong data/", ["103 trạm, 403 đường dây, 127 ranh giới (WGS 84, EPSG:4326)"])
hop(a, 2, 52, 26, 23, "Nhập và chuẩn hóa", ["osm.py, mock.py", "lệnh import_*"])
hop(a, 2, 18, 26, 23, "PostgreSQL/PostGIS", ["Trạm, lịch sử bảo trì,", "ranh giới, đường dây", "Chỉ mục GiST"])
hop(a, 38, 18, 26, 23, "Django và API", ["views, serializers, filters", "spatial.py", "Trả về GeoJSON"])
hop(a, 74, 18, 24, 23, "Trình duyệt", ["MapLibre GL JS", "Chart.js", "Năm module JavaScript"])
hop(a, 38, 52, 26, 23, "Xử lý ảnh raster", ["UTM 48N, Gaussian,", "Otsu, hình thái học,", "biến đổi khoảng cách"], **XANH)
hop(a, 74, 52, 24, 23, "Sản phẩm ảnh", ["5 GeoTIFF", "GeoJSON, CSV, JSON"], **XANH)
mui(a, (15, 85), (15, 75))
mui(a, (51, 85), (51, 75))
mui(a, (15, 52), (15, 41))
mui(a, (28, 29.5), (38, 29.5), "SQL", "<|-|>")
mui(a, (64, 29.5), (74, 29.5), "JSON", "<|-|>")
mui(a, (64, 63.5), (74, 63.5))
a.plot([86, 86, 51], [52, 46.5, 46.5], color="#15803d", lw=1.4)
mui(a, (51, 46.8), (51, 41))
a.text(68.5, 47, "6 vùng tập trung trạm (GeoJSON)", ha="center", va="bottom", fontsize=9.5)
a.text(50, 9, "Khung xanh lá: nhánh xử lý ảnh, tính trước; kết quả 6 vùng được đưa lên web qua API", ha="center", fontsize=10.5, style="italic")
f.savefig(RA / "hinh_2_1.png", dpi=200, bbox_inches="tight", facecolor="white")

f, a = khung(12, 7)


def bang(x, y, w, h, ten, cot):
    a.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="square,pad=0", fc="white", ec="#1e4e79", lw=1.4))
    a.add_patch(FancyBboxPatch((x, y + h - 7), w, 7, boxstyle="square,pad=0", fc="#1e4e79", ec="#1e4e79", lw=1.4))
    a.text(x + w / 2, y + h - 3.5, ten, ha="center", va="center", color="white", fontweight="bold", fontsize=11.5)
    for i, (c, k) in enumerate(cot):
        yy = y + h - 11 - i * 5.2
        a.text(x + 1.5, yy, c, va="center", fontsize=10.5, fontweight="bold" if "toa_do" in c or "tuyen" in c or "ranh_gioi" in c else None)
        a.text(x + w - 1.5, yy, k, va="center", ha="right", fontsize=9.5, color="#475569")


bang(2, 30, 38, 67, "TramBienAp", [("id", "khóa chính"), ("ma_tram", "duy nhất"), ("ten_tram", "chuỗi"), ("loai_tram", "lựa chọn"),
     ("dien_ap_kv", "số, cho phép trống"), ("cong_suat", "kVA"), ("trang_thai", "lựa chọn"), ("ngay_bao_tri", "ngày"), ("toa_do", "Point, 4326"),
     ("nguon_du_lieu", "OSM / nhập tay"), ("osm_id", "duy nhất")])
bang(62, 64, 36, 32, "LichSuBaoTri", [("id", "khóa chính"), ("tram_id", "khóa ngoại"), ("ngay", "ngày"), ("noi_dung", "chuỗi")])
bang(62, 25, 36, 32, "DonViHanhChinh", [("id", "khóa chính"), ("ten", "chuỗi"), ("cap_hanh_chinh", "4 hoặc 6"), ("ranh_gioi", "MultiPolygon, 4326")])
bang(2, 0, 38, 26, "DuongDay", [("loai, dien_ap_kv", "loại, cấp điện áp"), ("osm_id", "duy nhất"), ("tuyen", "LineString, 4326")])
mui(a, (40, 80), (62, 80), "1 — n", "-")
mui(a, (40, 45), (62, 45), "ST_Contains", "-", "--")
a.text(51, 42.5, "(tính khi truy vấn)", ha="center", va="top", fontsize=9.5, style="italic")
f.savefig(RA / "hinh_2_2.png", dpi=200, bbox_inches="tight", facecolor="white")
