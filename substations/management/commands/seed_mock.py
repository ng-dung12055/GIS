"""Sinh lại thuộc tính mô phỏng (công suất, trạng thái, ngày bảo trì, lịch sử) cho mọi trạm.

Ví dụ:
    python manage.py seed_mock            # seed mặc định 42
    python manage.py seed_mock --seed 2026
"""
import random

from django.core.management.base import BaseCommand
from django.db import transaction

from substations.mock import sinh_lich_su_bao_tri, sinh_thuoc_tinh
from substations.models import LichSuBaoTri, TramBienAp


class Command(BaseCommand):
    help = "Sinh lại dữ liệu thuộc tính mô phỏng cho toàn bộ trạm biến áp."

    def add_arguments(self, parser):
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **opts):
        rng = random.Random(opts["seed"])
        with transaction.atomic():
            LichSuBaoTri.objects.all().delete()
            tram_list = list(TramBienAp.objects.order_by("ma_tram"))
            lich_su = []
            for tram in tram_list:
                for khoa, gia_tri in sinh_thuoc_tinh(rng, tram.dien_ap_kv, tram.loai_tram).items():
                    setattr(tram, khoa, gia_tri)
                lich_su.extend(
                    LichSuBaoTri(tram=tram, **ls)
                    for ls in sinh_lich_su_bao_tri(rng, tram.ngay_bao_tri)
                )
            TramBienAp.objects.bulk_update(tram_list, ["cong_suat", "trang_thai", "ngay_bao_tri"])
            LichSuBaoTri.objects.bulk_create(lich_su)
        self.stdout.write(self.style.SUCCESS(
            f"Đã sinh lại thuộc tính cho {len(tram_list)} trạm, {len(lich_su)} bản ghi bảo trì."
        ))
