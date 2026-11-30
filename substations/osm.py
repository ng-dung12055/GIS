"""Chuyển phần tử OSM (kết quả Overpass `out center tags`) sang dữ liệu trạm biến áp."""
import re

from .models import LoaiTram


def lay_toa_do(phan_tu: dict) -> tuple[float, float] | None:
    """Trả về (kinh độ, vĩ độ).

    - node: có sẵn lat/lon;
    - way/relation (trạm vẽ dạng vùng): dùng tâm `center` do Overpass tính.
    """
    if "lat" in phan_tu and "lon" in phan_tu:
        return phan_tu["lon"], phan_tu["lat"]
    tam = phan_tu.get("center")
    if tam:
        return tam["lon"], tam["lat"]
    return None


def doc_dien_ap_kv(gia_tri: str | None) -> int | None:
    """'110000;22000' -> 110. Lấy cấp điện áp cao nhất, đổi V sang kV."""
    if not gia_tri:
        return None
    so = [int(x) for x in re.findall(r"\d+", gia_tri)]
    if not so:
        return None
    cao_nhat = max(so)
    # OSM ghi theo Volt; vài trạm ghi nhầm theo kV (ví dụ "110")
    return cao_nhat // 1000 if cao_nhat >= 1000 else cao_nhat


def xac_dinh_loai(tags: dict, dien_ap_kv: int | None) -> str:
    loai = tags.get("substation", "")
    if loai == "transmission":
        return LoaiTram.TRANSMISSION
    if loai in {"distribution", "minor_distribution"}:
        return LoaiTram.DISTRIBUTION
    if dien_ap_kv is not None:
        return LoaiTram.TRANSMISSION if dien_ap_kv >= 110 else LoaiTram.DISTRIBUTION
    return LoaiTram.OTHER


def xac_dinh_ten(tags: dict) -> str | None:
    for khoa in ("name:vi", "name", "official_name", "short_name"):
        ten = (tags.get(khoa) or "").strip()
        # Bỏ tên quá ngắn/vô nghĩa (ví dụ "I") do lỗi nhập liệu trên OSM
        if len(ten) >= 3:
            return ten[:150]
    if tags.get("ref"):
        return f"Trạm {tags['ref'].strip()}"[:150]
    return None
