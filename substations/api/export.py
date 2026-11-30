"""Xuất dữ liệu trạm ra các định dạng GIS phổ biến: GeoJSON, CSV, KML, Shapefile."""
import csv
import io
import json
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from django.http import HttpResponse
from django.utils import timezone

# Màu KML viết theo thứ tự aabbggrr
MAU_KML = {"NORMAL": "ff4aa316", "OVERLOAD": "ff2626dc", "MAINTENANCE": "ff08b3ea"}

COT = [
    ("ma_tram", "Mã trạm"), ("ten_tram", "Tên trạm"), ("loai_tram_hien_thi", "Loại trạm"),
    ("dien_ap_kv", "Điện áp (kV)"), ("cong_suat", "Công suất (kVA)"),
    ("trang_thai_hien_thi", "Trạng thái"), ("ngay_bao_tri", "Ngày bảo trì"),
    ("don_vi_hanh_chinh", "Phường/xã"), ("osm_id", "OSM ID"),
]

# Shapefile giới hạn tên trường 10 ký tự
COT_SHP = {
    "ma_tram": "ma_tram", "ten_tram": "ten_tram", "loai_tram": "loai_tram",
    "dien_ap_kv": "dien_ap_kv", "cong_suat": "cs_kva", "trang_thai": "trang_thai",
    "ngay_bao_tri": "ngay_bt", "don_vi_hanh_chinh": "phuong_xa", "osm_id": "osm_id",
}


def _ten_file(duoi: str) -> str:
    return f"tram_bien_ap_{timezone.localtime():%Y%m%d_%H%M}.{duoi}"


def _tai_ve(noi_dung, content_type: str, duoi: str) -> HttpResponse:
    res = HttpResponse(noi_dung, content_type=content_type)
    res["Content-Disposition"] = f'attachment; filename="{_ten_file(duoi)}"'
    return res


def xuat_geojson(fc: dict) -> HttpResponse:
    return _tai_ve(
        json.dumps(fc, ensure_ascii=False, indent=1), "application/geo+json; charset=utf-8", "geojson"
    )


def xuat_csv(fc: dict) -> HttpResponse:
    buf = io.StringIO()
    buf.write("﻿")  # BOM để Excel đọc đúng tiếng Việt
    w = csv.writer(buf)
    w.writerow([nhan for _, nhan in COT] + ["Kinh độ", "Vĩ độ", "WKT"])
    for f in fc["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        w.writerow([p.get(k) if p.get(k) is not None else "" for k, _ in COT]
                   + [lon, lat, f"POINT({lon} {lat})"])
    return _tai_ve(buf.getvalue(), "text/csv; charset=utf-8", "csv")


def xuat_kml(fc: dict) -> HttpResponse:
    kieu = "".join(
        f'<Style id="{k}"><IconStyle><color>{mau}</color><scale>0.9</scale>'
        "<Icon><href>http://maps.google.com/mapfiles/kml/shapes/placemark_circle.png</href></Icon>"
        "</IconStyle></Style>"
        for k, mau in MAU_KML.items()
    )
    diem = []
    for f in fc["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"]
        du_lieu = "".join(
            f'<Data name="{k}"><displayName>{escape(nhan)}</displayName>'
            f"<value>{escape(str(p.get(k) if p.get(k) is not None else ''))}</value></Data>"
            for k, nhan in COT
        )
        diem.append(
            f"<Placemark><name>{escape(p['ten_tram'])}</name>"
            f"<styleUrl>#{p['trang_thai']}</styleUrl>"
            f"<ExtendedData>{du_lieu}</ExtendedData>"
            f"<Point><coordinates>{lon},{lat},0</coordinates></Point></Placemark>"
        )
    kml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
        "<name>Trạm biến áp Hà Nội</name>" + kieu + "".join(diem) + "</Document></kml>"
    )
    return _tai_ve(kml, "application/vnd.google-earth.kml+xml; charset=utf-8", "kml")


def ogr2ogr_san_sang() -> bool:
    return shutil.which("ogr2ogr") is not None


def xuat_shapefile(fc: dict) -> HttpResponse:
    """Chuyển GeoJSON -> ESRI Shapefile bằng GDAL (ogr2ogr), nén .zip."""
    rut_gon = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": f["geometry"],
             "properties": {moi: f["properties"].get(cu) for cu, moi in COT_SHP.items()}}
            for f in fc["features"]
        ],
    }
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "vao.geojson").write_text(json.dumps(rut_gon, ensure_ascii=False), encoding="utf-8")
        subprocess.run(
            ["ogr2ogr", "-f", "ESRI Shapefile", str(tmp / "tram_bien_ap.shp"),
             str(tmp / "vao.geojson"), "-lco", "ENCODING=UTF-8", "-nln", "tram_bien_ap"],
            check=True, capture_output=True, timeout=60,
        )
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for tep in sorted(tmp.glob("tram_bien_ap.*")):
                z.write(tep, tep.name)
    return _tai_ve(buf.getvalue(), "application/zip", "zip")


DINH_DANG = {
    "geojson": xuat_geojson,
    "csv": xuat_csv,
    "kml": xuat_kml,
    "shp": xuat_shapefile,
}
