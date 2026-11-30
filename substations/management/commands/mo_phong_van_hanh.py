"""Mô phỏng vận hành thời gian thực: định kỳ thay đổi trạng thái một vài trạm.

Dùng để trình diễn tính năng "cập nhật thời gian thực" trên bản đồ.

Ví dụ:
    python manage.py mo_phong_van_hanh                    # chạy liên tục, 10 giây/lần
    python manage.py mo_phong_van_hanh --chu-ky 5 --so-vong 3

Hoặc chạy cùng Docker: docker compose --profile demo up
"""
import random
import time

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from substations.mock import DON_VI_BAO_TRI
from substations.models import LichSuBaoTri, TramBienAp, TrangThai

# Xác suất chuyển trạng thái (xích Markov đơn giản)
CHUYEN_TRANG_THAI = {
    TrangThai.NORMAL: [(TrangThai.OVERLOAD, 0.7), (TrangThai.MAINTENANCE, 0.3)],
    TrangThai.OVERLOAD: [(TrangThai.NORMAL, 0.6), (TrangThai.MAINTENANCE, 0.4)],
    TrangThai.MAINTENANCE: [(TrangThai.NORMAL, 1.0)],
}


def buoc_mo_phong(rng: random.Random, so_tram: int) -> list[tuple[TramBienAp, str, str]]:
    """Đổi trạng thái `so_tram` trạm ngẫu nhiên. Trả về [(trạm, cũ, mới)]."""
    ids = list(TramBienAp.objects.values_list("id", flat=True))
    if not ids:
        return []
    thay_doi = []
    hom_nay = timezone.localdate()
    with transaction.atomic():
        for tram in TramBienAp.objects.filter(id__in=rng.sample(ids, min(so_tram, len(ids)))):
            cu = tram.trang_thai
            dich, trong_so = zip(*CHUYEN_TRANG_THAI[TrangThai(cu)])
            moi = rng.choices(dich, weights=trong_so, k=1)[0]
            tram.trang_thai = moi
            truong = ["trang_thai", "ngay_cap_nhat"]
            if cu == TrangThai.MAINTENANCE and moi == TrangThai.NORMAL:
                # Hoàn tất bảo trì -> ghi lịch sử, cập nhật ngày bảo trì
                tram.ngay_bao_tri = hom_nay
                truong.append("ngay_bao_tri")
                LichSuBaoTri.objects.create(
                    tram=tram, ngay=hom_nay, noi_dung="Hoàn tất bảo trì (mô phỏng)",
                    nguoi_thuc_hien=rng.choice(DON_VI_BAO_TRI),
                )
            tram.save(update_fields=truong)
            thay_doi.append((tram, cu, moi))
    return thay_doi


class Command(BaseCommand):
    help = "Mô phỏng thay đổi trạng thái vận hành theo thời gian thực."

    def add_arguments(self, parser):
        parser.add_argument("--chu-ky", type=float, default=10, help="Số giây giữa hai lần cập nhật")
        parser.add_argument("--so-tram", type=int, default=2, help="Số trạm thay đổi mỗi lần")
        parser.add_argument("--so-vong", type=int, default=0, help="Số vòng (0 = chạy mãi)")
        parser.add_argument("--seed", type=int, default=None)

    def handle(self, *args, **opts):
        rng = random.Random(opts["seed"])
        vong = 0
        self.stdout.write(f"Bắt đầu mô phỏng, chu kỳ {opts['chu_ky']} giây. Ctrl+C để dừng.")
        try:
            while opts["so_vong"] == 0 or vong < opts["so_vong"]:
                for tram, cu, moi in buoc_mo_phong(rng, opts["so_tram"]):
                    self.stdout.write(
                        f"[{timezone.localtime():%H:%M:%S}] {tram.ma_tram}: "
                        f"{TrangThai(cu).label} -> {TrangThai(moi).label}"
                    )
                vong += 1
                if opts["so_vong"] == 0 or vong < opts["so_vong"]:
                    time.sleep(opts["chu_ky"])
        except KeyboardInterrupt:
            self.stdout.write("Đã dừng mô phỏng.")
