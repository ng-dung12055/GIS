"""Đo hiệu năng truy vấn không gian khi CÓ và KHÔNG CÓ chỉ mục GiST.

Sinh N điểm ngẫu nhiên trong khung bao Hà Nội vào một bảng tạm, chạy cùng một bộ
truy vấn bằng EXPLAIN (ANALYZE) trước và sau khi tạo chỉ mục, rồi ghi kết quả
ra bảng Markdown (docs/hieu_nang.md) để đưa vào báo cáo.

Ví dụ:
    python manage.py do_hieu_nang                 # 200.000 điểm
    python manage.py do_hieu_nang --so-diem 50000 --khong-ghi-file
"""
import json
import statistics
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection, transaction

# Tâm Hoàn Kiếm, dùng cho các truy vấn mẫu
LON, LAT = 105.8525, 21.0287

TRUY_VAN = [
    (
        "Lọc theo khung nhìn (bbox, toán tử &&)",
        "SELECT count(*) FROM bench WHERE g && ST_MakeEnvelope(105.82, 21.00, 105.88, 21.05, 4326)",
    ),
    (
        "Trong bán kính 1 km (ST_DWithin trên geography)",
        f"SELECT count(*) FROM bench WHERE ST_DWithin(g::geography, "
        f"ST_SetSRID(ST_MakePoint({LON}, {LAT}), 4326)::geography, 1000)",
    ),
    (
        "5 điểm gần nhất (KNN, toán tử <->)",
        f"SELECT id FROM bench ORDER BY g <-> ST_SetSRID(ST_MakePoint({LON}, {LAT}), 4326) LIMIT 5",
    ),
    (
        "Điểm trong đa giác (ST_Within)",
        "SELECT count(*) FROM bench WHERE ST_Within(g, ST_GeomFromText("
        "'POLYGON((105.80 21.00, 105.86 20.99, 105.88 21.04, 105.83 21.06, 105.80 21.00))', 4326))",
    ),
]


def _do(cursor, sql: str, so_lan: int) -> tuple[float, str]:
    """Trả về (thời gian thực thi trung vị - ms, kiểu quét của nút đọc bảng)."""
    thoi_gian, kieu = [], ""
    for _ in range(so_lan):
        cursor.execute(f"EXPLAIN (ANALYZE, FORMAT JSON) {sql}")
        ke_hoach = cursor.fetchone()[0]
        if isinstance(ke_hoach, str):
            ke_hoach = json.loads(ke_hoach)
        thoi_gian.append(ke_hoach[0]["Execution Time"])
        kieu = _kieu_quet(ke_hoach[0]["Plan"])
    return statistics.median(thoi_gian), kieu


def _so(x: int) -> str:
    """Định dạng số kiểu Việt Nam: 200000 -> 200.000"""
    return f"{x:,}".replace(",", ".")


def _kieu_quet(nut: dict) -> str:
    if nut.get("Relation Name") == "bench":
        return nut["Node Type"]
    for con in nut.get("Plans", []):
        kq = _kieu_quet(con)
        if kq:
            return kq
    return ""


class Command(BaseCommand):
    help = "Đo hiệu năng truy vấn không gian có/không có chỉ mục GiST."

    def add_arguments(self, parser):
        parser.add_argument("--so-diem", type=int, default=200_000)
        parser.add_argument("--so-lan", type=int, default=5, help="Số lần chạy mỗi truy vấn")
        parser.add_argument("--khong-ghi-file", action="store_true")

    def handle(self, *args, **opts):
        n, so_lan = opts["so_diem"], opts["so_lan"]
        ket_qua = []
        with transaction.atomic(), connection.cursor() as c:
            c.execute("CREATE TEMP TABLE bench (id serial PRIMARY KEY, g geometry(Point, 4326)) ON COMMIT DROP")
            c.execute(
                "INSERT INTO bench (g) SELECT ST_SetSRID(ST_MakePoint("
                "105.29 + random() * 0.82, 20.56 + random() * 0.84), 4326) FROM generate_series(1, %s)",
                [n],
            )
            c.execute("ANALYZE bench")
            khong_chi_muc = [_do(c, sql, so_lan) for _, sql in TRUY_VAN]

            c.execute("CREATE INDEX bench_g_idx ON bench USING GIST (g)")
            c.execute("CREATE INDEX bench_geog_idx ON bench USING GIST ((g::geography))")
            c.execute("ANALYZE bench")
            co_chi_muc = [_do(c, sql, so_lan) for _, sql in TRUY_VAN]

            for (ten, _), (t0, k0), (t1, k1) in zip(TRUY_VAN, khong_chi_muc, co_chi_muc):
                ket_qua.append((ten, t0, k0, t1, k1, t0 / t1 if t1 else float("inf")))

        dong = [
            f"Số điểm thử nghiệm: **{_so(n)}** điểm ngẫu nhiên trong khung bao Hà Nội; "
            f"mỗi truy vấn chạy {so_lan} lần, lấy thời gian trung vị (EXPLAIN ANALYZE).",
            "",
            "| Truy vấn | Không chỉ mục (ms) | Kế hoạch | Có chỉ mục GiST (ms) | Kế hoạch | Nhanh hơn |",
            "|---|---:|---|---:|---|---:|",
        ]
        for ten, t0, k0, t1, k1, x in ket_qua:
            dong.append(f"| {ten} | {t0:.2f} | {k0} | {t1:.3f} | {k1} | ×{_so(round(x))} |")
        bang = "\n".join(dong)
        self.stdout.write(bang)

        if not opts["khong_ghi_file"]:
            tep = Path(settings.BASE_DIR) / "docs" / "hieu_nang.md"
            tep.parent.mkdir(exist_ok=True)
            tep.write_text("# Đo hiệu năng chỉ mục không gian GiST\n\n" + bang + "\n", encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Đã ghi {tep}"))
