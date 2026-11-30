"""Nhập vị trí trạm biến áp từ file Overpass JSON (OpenStreetMap).

Ví dụ:
    python manage.py import_osm                      # nhập/cập nhật từ file mặc định
    python manage.py import_osm --if-empty           # chỉ nhập khi CSDL chưa có trạm
    python manage.py import_osm --reset --seed 7     # xóa trạm OSM cũ rồi nhập lại

Trạm mới được gán thuộc tính mô phỏng (xem substations/mock.py). Trạm đã có
(trùng osm_id) chỉ được cập nhật vị trí/tên/điện áp, giữ nguyên thuộc tính vận hành.
"""
import json
import random
from pathlib import Path

from django.conf import settings
from django.contrib.gis.geos import Point
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from substations.mock import sinh_lich_su_bao_tri, sinh_thuoc_tinh
from substations.models import LichSuBaoTri, NguonDuLieu, TramBienAp
from substations.osm import doc_dien_ap_kv, lay_toa_do, xac_dinh_loai, xac_dinh_ten

FILE_MAC_DINH = Path(settings.BASE_DIR) / "data" / "hanoi_substations_osm.json"


class Command(BaseCommand):
    help = "Nhập trạm biến áp (power=substation) từ file Overpass JSON."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(FILE_MAC_DINH), help="Đường dẫn file Overpass JSON")
        parser.add_argument("--seed", type=int, default=42, help="Seed sinh dữ liệu mô phỏng")
        parser.add_argument("--if-empty", action="store_true", help="Bỏ qua nếu đã có dữ liệu trạm")
        parser.add_argument("--reset", action="store_true", help="Xóa các trạm nguồn OSM trước khi nhập")

    def handle(self, *args, **opts):
        if opts["if_empty"] and TramBienAp.objects.exists():
            self.stdout.write("Đã có dữ liệu trạm, bỏ qua import (--if-empty).")
            return

        duong_dan = Path(opts["file"])
        if not duong_dan.exists():
            raise CommandError(f"Không tìm thấy file dữ liệu: {duong_dan}")
        with duong_dan.open(encoding="utf-8") as f:
            phan_tu = json.load(f).get("elements", [])

        rng = random.Random(opts["seed"])
        # Sắp xếp để mã trạm ổn định giữa các lần chạy
        phan_tu.sort(key=lambda e: (e["type"], e["id"]))

        with transaction.atomic():
            if opts["reset"]:
                so_xoa, _ = TramBienAp.objects.filter(nguon_du_lieu=NguonDuLieu.OSM).delete()
                self.stdout.write(f"Đã xóa {so_xoa} bản ghi cũ.")
            tao_moi, cap_nhat, bo_qua = self._nhap(phan_tu, rng)

        self.stdout.write(self.style.SUCCESS(
            f"Import xong: {tao_moi} trạm mới, {cap_nhat} trạm cập nhật, {bo_qua} phần tử bỏ qua."
        ))

    def _nhap(self, phan_tu, rng):
        tao_moi = cap_nhat = bo_qua = 0
        hien_co = {t.osm_id: t for t in TramBienAp.objects.exclude(osm_id=None)}
        so_thu_tu = self._so_thu_tu_tiep_theo()

        for e in phan_tu:
            toa_do = lay_toa_do(e)
            if toa_do is None:
                bo_qua += 1
                continue
            tags = e.get("tags", {})
            osm_id = f"{e['type']}/{e['id']}"
            dien_ap = doc_dien_ap_kv(tags.get("voltage"))
            loai = xac_dinh_loai(tags, dien_ap)
            diem = Point(*toa_do, srid=4326)
            ten = xac_dinh_ten(tags)

            tram = hien_co.get(osm_id)
            if tram:
                tram.toa_do = diem
                tram.dien_ap_kv = dien_ap
                tram.loai_tram = loai
                if ten:
                    tram.ten_tram = ten
                tram.save()
                cap_nhat += 1
                continue

            ma_tram = f"TBA-HN-{so_thu_tu:04d}"
            so_thu_tu += 1
            thuoc_tinh = sinh_thuoc_tinh(rng, dien_ap, loai)
            tram = TramBienAp.objects.create(
                ma_tram=ma_tram,
                ten_tram=ten or f"Trạm biến áp {ma_tram}",
                loai_tram=loai,
                dien_ap_kv=dien_ap,
                toa_do=diem,
                nguon_du_lieu=NguonDuLieu.OSM,
                osm_id=osm_id,
                **thuoc_tinh,
            )
            LichSuBaoTri.objects.bulk_create(
                LichSuBaoTri(tram=tram, **ls)
                for ls in sinh_lich_su_bao_tri(rng, thuoc_tinh["ngay_bao_tri"])
            )
            tao_moi += 1
        return tao_moi, cap_nhat, bo_qua

    @staticmethod
    def _so_thu_tu_tiep_theo() -> int:
        cuoi = (
            TramBienAp.objects.filter(ma_tram__startswith="TBA-HN-")
            .order_by("-ma_tram").values_list("ma_tram", flat=True).first()
        )
        return int(cuoi.rsplit("-", 1)[1]) + 1 if cuoi else 1
