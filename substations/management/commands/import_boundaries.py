"""Nhập ranh giới hành chính Hà Nội (GeoJSON) vào bảng DonViHanhChinh.

File GeoJSON được tạo từ dữ liệu OSM bằng GDAL (xem README, mục "Dữ liệu"):
  - admin_level 4: Thành phố Hà Nội
  - admin_level 6: 126 phường/xã (sau sắp xếp đơn vị hành chính 2025)

Ví dụ:
    python manage.py import_boundaries
    python manage.py import_boundaries --if-empty
"""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import GEOSGeometry, MultiPolygon
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from substations.models import DonViHanhChinh

FILE_MAC_DINH = Path(settings.BASE_DIR) / "data" / "hanoi_boundaries.geojson"


def thanh_multipolygon(geom: GEOSGeometry) -> MultiPolygon:
    if not geom.valid:
        geom = geom.make_valid()  # sửa vòng tự cắt... (ST_MakeValid)
    if geom.geom_type == "Polygon":
        return MultiPolygon(geom, srid=geom.srid)
    if geom.geom_type == "MultiPolygon":
        return geom
    # make_valid có thể trả GeometryCollection: chỉ giữ phần vùng
    vung = [g for g in geom if g.geom_type in ("Polygon", "MultiPolygon")]
    da_giac = [p for g in vung for p in (g if g.geom_type == "MultiPolygon" else [g])]
    return MultiPolygon(*da_giac, srid=geom.srid)


class Command(BaseCommand):
    help = "Nhập ranh giới hành chính từ file GeoJSON."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(FILE_MAC_DINH))
        parser.add_argument("--if-empty", action="store_true", help="Bỏ qua nếu đã có dữ liệu")

    def handle(self, *args, **opts):
        if opts["if_empty"] and DonViHanhChinh.objects.exists():
            self.stdout.write("Đã có dữ liệu ranh giới, bỏ qua (--if-empty).")
            return
        duong_dan = Path(opts["file"])
        if not duong_dan.exists():
            self.stdout.write(self.style.WARNING(f"Không có file {duong_dan}, bỏ qua."))
            return
        try:
            features = json.loads(duong_dan.read_text(encoding="utf-8"))["features"]
        except (ValueError, KeyError) as exc:
            raise CommandError(f"File GeoJSON không hợp lệ: {exc}") from exc

        so_luong = 0
        with transaction.atomic():
            for f in features:
                p = f["properties"]
                geom = GEOSGeometry(json.dumps(f["geometry"]), srid=4326)
                DonViHanhChinh.objects.update_or_create(
                    osm_id=f"relation/{p['osm_id']}",
                    defaults={
                        "ten": p["name"],
                        "cap_hanh_chinh": int(p["admin_level"]),
                        "ranh_gioi": thanh_multipolygon(geom),
                    },
                )
                so_luong += 1
        self.stdout.write(self.style.SUCCESS(f"Đã nhập {so_luong} đơn vị hành chính."))
