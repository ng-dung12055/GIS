"""Nhập tuyến đường dây điện (power=line/minor_line/cable) từ file Overpass JSON (`out geom`).

Ví dụ:
    python manage.py import_duong_day
    python manage.py import_duong_day --if-empty
"""
import json
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import LineString
from django.core.management.base import BaseCommand
from django.db import transaction

from substations.models import DuongDay, LoaiDuongDay
from substations.osm import doc_dien_ap_kv

FILE_MAC_DINH = Path(settings.BASE_DIR) / "data" / "hanoi_power_lines_osm.json"


class Command(BaseCommand):
    help = "Nhập đường dây điện từ file Overpass JSON."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(FILE_MAC_DINH))
        parser.add_argument("--if-empty", action="store_true")

    def handle(self, *args, **opts):
        if opts["if_empty"] and DuongDay.objects.exists():
            self.stdout.write("Đã có dữ liệu đường dây, bỏ qua (--if-empty).")
            return
        duong_dan = Path(opts["file"])
        if not duong_dan.exists():
            self.stdout.write(self.style.WARNING(f"Không có file {duong_dan}, bỏ qua."))
            return
        phan_tu = json.loads(duong_dan.read_text(encoding="utf-8")).get("elements", [])

        so_luong = bo_qua = 0
        with transaction.atomic():
            for e in phan_tu:
                tags = e.get("tags", {})
                loai = tags.get("power")
                dinh = e.get("geometry") or []
                if e.get("type") != "way" or loai not in LoaiDuongDay.values or len(dinh) < 2:
                    bo_qua += 1
                    continue
                DuongDay.objects.update_or_create(
                    osm_id=f"way/{e['id']}",
                    defaults={
                        "ten": (tags.get("name") or tags.get("ref") or "")[:200],
                        "loai": loai,
                        "dien_ap_kv": doc_dien_ap_kv(tags.get("voltage")),
                        "tuyen": LineString([(p["lon"], p["lat"]) for p in dinh], srid=4326),
                    },
                )
                so_luong += 1
        self.stdout.write(self.style.SUCCESS(f"Đã nhập {so_luong} tuyến đường dây, bỏ qua {bo_qua}."))
