"""Các phép phân tích không gian (viết bằng SQL PostGIS tường minh để dễ trình bày).

Quy ước hệ quy chiếu:
- Dữ liệu lưu ở WGS-84 (EPSG:4326, đơn vị độ).
- Mọi phép đo khoảng cách/diện tích được thực hiện trên kiểu `geography`
  (tính trên ellipsoid WGS-84, đơn vị mét), tránh sai số khi đo bằng "độ".
- Bảng trạm có chỉ mục GiST trên cả `toa_do` (geometry) và `toa_do::geography`.
"""
import json
from pathlib import Path

from django.conf import settings
from django.db import connection

from .models import DonViHanhChinh, DuongDay, TramBienAp

T = TramBienAp._meta.db_table
D = DonViHanhChinh._meta.db_table
L = DuongDay._meta.db_table

# Dung sai đơn giản hóa ranh giới khi trả về client (~20 m), giảm dung lượng GeoJSON
DUNG_SAI_DON_GIAN_HOA = 0.0002


class ThieuDuLieuRanhGioi(Exception):
    pass


def _truy_van(sql: str, params: list) -> list[dict]:
    with connection.cursor() as c:
        c.execute(sql, params)
        cot = [x[0] for x in c.description]
        return [dict(zip(cot, dong)) for dong in c.fetchall()]


def _dieu_kien_trang_thai(trang_thai, bi_danh="t"):
    if not trang_thai:
        return "", []
    return f" AND {bi_danh}.trang_thai = ANY(%s)", [list(trang_thai)]


# ---------------------------------------------------------------------------
# 1. Tìm K trạm gần nhất (K-Nearest Neighbours)
# ---------------------------------------------------------------------------
SQL_GAN_NHAT = """
WITH q AS (SELECT ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography AS g)
SELECT t.id,
       ST_Distance(t.toa_do::geography, q.g)                 AS khoang_cach_m,
       degrees(ST_Azimuth(q.g, t.toa_do::geography))         AS phuong_vi
FROM {T} t, q
WHERE TRUE {dk}
ORDER BY t.toa_do::geography <-> q.g      -- toán tử KNN, dùng chỉ mục GiST
LIMIT %s
"""


def tram_gan_nhat(lon: float, lat: float, k: int = 5, trang_thai=None) -> list[dict]:
    dk, p = _dieu_kien_trang_thai(trang_thai)
    return _truy_van(SQL_GAN_NHAT.format(T=T, dk=dk), [lon, lat, *p, k])


# ---------------------------------------------------------------------------
# 2. Truy vấn trong bán kính (vùng đệm - buffer)
# ---------------------------------------------------------------------------
SQL_BAN_KINH = """
WITH q AS (SELECT ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography AS g)
SELECT t.id, ST_Distance(t.toa_do::geography, q.g) AS khoang_cach_m
FROM {T} t, q
WHERE ST_DWithin(t.toa_do::geography, q.g, %s) {dk}
ORDER BY khoang_cach_m
"""

SQL_VUNG_DEM = """
SELECT ST_AsGeoJSON(
         ST_Buffer(ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography, %s, 'quad_segs=16')::geometry,
         6) AS geom
"""


def tram_trong_ban_kinh(lon: float, lat: float, ban_kinh_m: float, trang_thai=None):
    dk, p = _dieu_kien_trang_thai(trang_thai)
    ket_qua = _truy_van(SQL_BAN_KINH.format(T=T, dk=dk), [lon, lat, ban_kinh_m, *p])
    vung_dem = _truy_van(SQL_VUNG_DEM, [lon, lat, ban_kinh_m])[0]["geom"]
    return ket_qua, vung_dem


# ---------------------------------------------------------------------------
# 3. Trạm nằm trong vùng người dùng khoanh (point-in-polygon)
# ---------------------------------------------------------------------------
SQL_TRONG_VUNG = """
WITH v AS (SELECT ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326) AS g)
SELECT t.id FROM {T} t, v
WHERE ST_Within(t.toa_do, v.g) {dk}
ORDER BY t.ma_tram
"""

SQL_DIEN_TICH = "SELECT ST_Area(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)::geography) / 1e6 AS km2"


def tram_trong_vung(geojson: str, trang_thai=None):
    dk, p = _dieu_kien_trang_thai(trang_thai)
    ket_qua = _truy_van(SQL_TRONG_VUNG.format(T=T, dk=dk), [geojson, *p])
    dien_tich = _truy_van(SQL_DIEN_TICH, [geojson])[0]["km2"]
    return ket_qua, dien_tich


# ---------------------------------------------------------------------------
# 4. Thống kê theo đơn vị hành chính (spatial join: point-in-polygon + GROUP BY)
# ---------------------------------------------------------------------------
SQL_THEO_DON_VI = """
SELECT d.id, d.ten, d.osm_id,
       ST_AsGeoJSON(ST_SimplifyPreserveTopology(d.ranh_gioi, %s), 6)     AS geom,
       ST_X(ST_PointOnSurface(d.ranh_gioi))                               AS nhan_lon,
       ST_Y(ST_PointOnSurface(d.ranh_gioi))                               AS nhan_lat,
       ST_Area(d.ranh_gioi::geography) / 1e6                              AS dien_tich_km2,
       COUNT(t.id)                                                        AS so_tram,
       COUNT(t.id) FILTER (WHERE t.trang_thai = 'NORMAL')                 AS so_binh_thuong,
       COUNT(t.id) FILTER (WHERE t.trang_thai = 'OVERLOAD')               AS so_qua_tai,
       COUNT(t.id) FILTER (WHERE t.trang_thai = 'MAINTENANCE')            AS so_bao_tri,
       COALESCE(SUM(t.cong_suat), 0)                                      AS tong_cong_suat
FROM {D} d
LEFT JOIN {T} t ON ST_Contains(d.ranh_gioi, t.toa_do)
WHERE d.cap_hanh_chinh = %s
GROUP BY d.id
ORDER BY d.ten
"""


def thong_ke_theo_don_vi(cap_hanh_chinh: int = 6) -> list[dict]:
    dong = _truy_van(
        SQL_THEO_DON_VI.format(T=T, D=D), [DUNG_SAI_DON_GIAN_HOA, cap_hanh_chinh]
    )
    for r in dong:
        dt = r["dien_tich_km2"] or 0
        r["mat_do_tram_100km2"] = round(r["so_tram"] / dt * 100, 2) if dt else 0
        r["dien_tich_km2"] = round(dt, 2)
    return dong


def don_vi_tai_diem(lon: float, lat: float) -> str | None:
    """Điểm (lon, lat) thuộc phường/xã nào (reverse geocoding bằng ST_Contains)."""
    dong = _truy_van(
        f"SELECT ten FROM {D} WHERE cap_hanh_chinh = 6 AND "
        "ST_Contains(ranh_gioi, ST_SetSRID(ST_MakePoint(%s, %s), 4326)) LIMIT 1",
        [lon, lat],
    )
    return dong[0]["ten"] if dong else None


# ---------------------------------------------------------------------------
# 5. Vùng phục vụ (đa giác Voronoi / Thiessen), cắt theo ranh giới Hà Nội
# ---------------------------------------------------------------------------
SQL_VORONOI = """
WITH hn AS (
    SELECT ST_SimplifyPreserveTopology(ST_Union(ranh_gioi), 0.0005) AS g
    FROM {D} WHERE cap_hanh_chinh = 4
),
diem AS (SELECT ST_Collect(t.toa_do) AS g FROM {T} t WHERE TRUE {dk}),
o AS (
    SELECT (ST_Dump(ST_VoronoiPolygons(diem.g, 0.0, ST_Expand(hn.g, 0.1)))).geom AS g
    FROM diem, hn
    WHERE hn.g IS NOT NULL AND diem.g IS NOT NULL
),
cat AS (
    SELECT DISTINCT ON (t.id) t.id, ST_Intersection(o.g, hn.g) AS g
    FROM o
    JOIN {T} t ON ST_Intersects(o.g, t.toa_do) {dk}
    CROSS JOIN hn
    ORDER BY t.id
)
SELECT id, ST_AsGeoJSON(g, 6) AS geom, ST_Area(g::geography) / 1e6 AS dien_tich_km2
FROM cat
WHERE NOT ST_IsEmpty(g)
"""


def vung_phuc_vu_voronoi(trang_thai=None) -> list[dict]:
    if not DonViHanhChinh.objects.filter(cap_hanh_chinh=4).exists():
        raise ThieuDuLieuRanhGioi("Chưa nạp ranh giới Thành phố (admin_level 4).")
    dk, p = _dieu_kien_trang_thai(trang_thai)
    # Điều kiện trạng thái xuất hiện 2 lần (tập điểm sinh Voronoi và phép nối)
    return _truy_van(SQL_VORONOI.format(T=T, D=D, dk=dk), [*p, *p])


# ---------------------------------------------------------------------------
# 6. Thống kê chiều dài đường dây theo cấp điện áp (ST_Length trên geography)
# ---------------------------------------------------------------------------
SQL_CHIEU_DAI_DUONG_DAY = f"""
SELECT COALESCE(dien_ap_kv, 0) AS dien_ap_kv, loai, COUNT(*) AS so_tuyen,
       SUM(ST_Length(tuyen::geography)) / 1000 AS chieu_dai_km
FROM {L}
GROUP BY 1, 2
ORDER BY 1 DESC, 2
"""


def chieu_dai_duong_day() -> list[dict]:
    dong = _truy_van(SQL_CHIEU_DAI_DUONG_DAY, [])
    for r in dong:
        r["chieu_dai_km"] = round(r["chieu_dai_km"] or 0, 2)
    return dong


# ---------------------------------------------------------------------------
# 7. Vùng tập trung trạm (kết quả xử lý ảnh raster)
# ---------------------------------------------------------------------------
# Ranh giới vùng được tính sẵn bởi docs/bao_cao_nhom/xu_ly_anh_raster.py:
# lưới đếm 100 m -> Gaussian -> Otsu -> hình thái học -> vector hóa.
# Số trạm, số trạm quá tải và công suất được đếm trực tiếp trong PostGIS.
FILE_VUNG_TAP_TRUNG = Path(settings.BASE_DIR) / "data" / "vung_tap_trung.geojson"

SQL_VUNG_TAP_TRUNG = """
SELECT COUNT(*)                                          AS so_tram,
       COUNT(*) FILTER (WHERE t.trang_thai = 'OVERLOAD') AS so_qua_tai,
       COALESCE(SUM(t.cong_suat), 0)                     AS tong_cong_suat
FROM {T} t
WHERE ST_Within(t.toa_do, ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326))
"""


def vung_tap_trung() -> dict:
    fc = json.loads(FILE_VUNG_TAP_TRUNG.read_text(encoding="utf-8"))
    for f in fc["features"]:
        f["id"] = f["properties"]["ma_vung"]
        so_lieu = _truy_van(SQL_VUNG_TAP_TRUNG.format(T=T), [json.dumps(f["geometry"])])[0]
        f["properties"].update(so_lieu)
    return fc
