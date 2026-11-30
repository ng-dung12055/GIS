from django.conf import settings
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie

from .models import LoaiTram, TrangThai


@ensure_csrf_cookie
def map_view(request):
    """Trang bản đồ chính. Dữ liệu được MapLibre tải qua các API trong /api/."""
    u = request.user
    return render(request, "map.html", {
        "map_center": list(settings.MAP_DEFAULT_CENTER),
        "map_zoom": settings.MAP_DEFAULT_ZOOM,
        "trang_thai_choices": TrangThai.choices,
        "loai_tram_choices": LoaiTram.choices,
        "chu_ky_bao_tri": settings.CHU_KY_BAO_TRI_NGAY,
        "quyen_them": u.has_perm("substations.add_trambienap"),
        "quyen_sua": u.has_perm("substations.change_trambienap"),
    })
