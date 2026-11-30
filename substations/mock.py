"""Sinh dữ liệu thuộc tính mô phỏng (mock data) cho trạm biến áp.

Vị trí trạm là dữ liệu thật từ OpenStreetMap; các thông số vận hành (công suất,
trạng thái, ngày bảo trì) không công khai nên được sinh ngẫu nhiên có kiểm soát:
- dùng random.Random(seed) để mỗi lần chạy với cùng seed cho cùng kết quả;
- công suất phụ thuộc cấp điện áp để giữ tính hợp lý về mặt kỹ thuật.
"""
import datetime as dt
import random

from .models import LoaiTram, TrangThai

# Gam công suất máy biến áp thường gặp (kVA)
CONG_SUAT_220KV_TRO_LEN = [250_000, 375_000, 500_000, 750_000]
CONG_SUAT_110KV = [25_000, 40_000, 63_000, 80_000, 126_000]
CONG_SUAT_TRUNG_THE = [5_000, 10_000, 16_000, 25_000]  # 22-35 kV
CONG_SUAT_PHAN_PHOI = [160, 250, 400, 560, 630, 750, 1_000, 1_250, 1_600, 2_000, 2_500]

TY_LE_TRANG_THAI = [
    (TrangThai.NORMAL, 0.75),
    (TrangThai.OVERLOAD, 0.15),
    (TrangThai.MAINTENANCE, 0.10),
]

NOI_DUNG_BAO_TRI = [
    "Kiểm tra định kỳ máy biến áp",
    "Thay dầu cách điện",
    "Vệ sinh sứ cách điện",
    "Kiểm tra hệ thống tiếp địa",
    "Đo nhiệt độ mối nối bằng camera nhiệt",
    "Thay thế aptomat tổng",
    "Bảo dưỡng hệ thống làm mát",
    "Thí nghiệm định kỳ thiết bị",
]
DON_VI_BAO_TRI = ["Đội QLVH số 1", "Đội QLVH số 2", "Đội QLVH số 3", "Xưởng thí nghiệm điện"]


def chon_cong_suat(rng: random.Random, dien_ap_kv: int | None, loai: str) -> int:
    if dien_ap_kv and dien_ap_kv >= 220:
        return rng.choice(CONG_SUAT_220KV_TRO_LEN)
    if dien_ap_kv and dien_ap_kv >= 110:
        return rng.choice(CONG_SUAT_110KV)
    if dien_ap_kv and dien_ap_kv >= 22 and loai != LoaiTram.DISTRIBUTION:
        return rng.choice(CONG_SUAT_TRUNG_THE)
    if loai == LoaiTram.TRANSMISSION:
        return rng.choice(CONG_SUAT_110KV)
    return rng.choice(CONG_SUAT_PHAN_PHOI)


def chon_trang_thai(rng: random.Random) -> str:
    gia_tri, trong_so = zip(*TY_LE_TRANG_THAI)
    return rng.choices(gia_tri, weights=trong_so, k=1)[0]


def sinh_thuoc_tinh(
    rng: random.Random, dien_ap_kv: int | None, loai: str, hom_nay: dt.date | None = None
) -> dict:
    """Trả về dict các thuộc tính phi không gian cho một trạm."""
    hom_nay = hom_nay or dt.date.today()
    trang_thai = chon_trang_thai(rng)
    if trang_thai == TrangThai.MAINTENANCE:
        # Trạm đang bảo trì: lần bảo trì gần nhất là vài ngày gần đây
        ngay_bao_tri = hom_nay - dt.timedelta(days=rng.randint(0, 7))
    else:
        ngay_bao_tri = hom_nay - dt.timedelta(days=rng.randint(15, 450))
    return {
        "cong_suat": chon_cong_suat(rng, dien_ap_kv, loai),
        "trang_thai": trang_thai,
        "ngay_bao_tri": ngay_bao_tri,
    }


def sinh_lich_su_bao_tri(rng: random.Random, ngay_gan_nhat: dt.date) -> list[dict]:
    """Sinh 1-4 bản ghi bảo trì, bản ghi mới nhất trùng ngày bảo trì gần nhất."""
    ban_ghi = []
    ngay = ngay_gan_nhat
    for _ in range(rng.randint(1, 4)):
        ban_ghi.append({
            "ngay": ngay,
            "noi_dung": rng.choice(NOI_DUNG_BAO_TRI),
            "nguoi_thuc_hien": rng.choice(DON_VI_BAO_TRI),
        })
        ngay = ngay - dt.timedelta(days=rng.randint(90, 365))
    return ban_ghi
