from django.contrib import admin, messages
from django.contrib.gis.admin import GISModelAdmin
from django.utils import timezone
from django.utils.html import format_html

from .models import DonViHanhChinh, DuongDay, LichSuBaoTri, TramBienAp, TrangThai

MAU_TRANG_THAI = {
    TrangThai.NORMAL: "#16a34a",
    TrangThai.OVERLOAD: "#dc2626",
    TrangThai.MAINTENANCE: "#ca8a04",
}

# Widget bản đồ trong trang quản trị: căn giữa Hà Nội
BAN_DO_HA_NOI = {"attrs": {"default_lon": 105.8342, "default_lat": 21.0278, "default_zoom": 11}}


class LichSuBaoTriInline(admin.TabularInline):
    model = LichSuBaoTri
    extra = 0


@admin.register(TramBienAp)
class TramBienApAdmin(GISModelAdmin):
    gis_widget_kwargs = BAN_DO_HA_NOI
    list_display = (
        "ma_tram", "ten_tram", "loai_tram", "dien_ap_kv", "cong_suat",
        "trang_thai_mau", "trang_thai", "ngay_bao_tri", "nguon_du_lieu",
    )
    list_display_links = ("ma_tram", "ten_tram")
    list_editable = ("trang_thai",)
    list_filter = ("trang_thai", "loai_tram", "nguon_du_lieu", "dien_ap_kv")
    search_fields = ("ma_tram", "ten_tram", "osm_id")
    list_per_page = 50
    readonly_fields = ("nguon_du_lieu", "osm_id", "ngay_tao", "ngay_cap_nhat")
    inlines = [LichSuBaoTriInline]
    actions = ["danh_dau_binh_thuong", "danh_dau_bao_tri"]
    fieldsets = (
        ("Thông tin chung", {"fields": ("ma_tram", "ten_tram", "loai_tram", "dien_ap_kv")}),
        ("Vận hành", {"fields": ("cong_suat", "trang_thai", "ngay_bao_tri")}),
        ("Vị trí (kéo/ đặt điểm trên bản đồ)", {"fields": ("toa_do",)}),
        ("Nguồn dữ liệu", {
            "classes": ("collapse",),
            "fields": ("nguon_du_lieu", "osm_id", "ngay_tao", "ngay_cap_nhat"),
        }),
    )

    @admin.display(description="", ordering="trang_thai")
    def trang_thai_mau(self, obj):
        return format_html(
            '<span title="{}" style="display:inline-block;width:12px;height:12px;'
            'border-radius:50%;background:{}"></span>',
            obj.get_trang_thai_display(), MAU_TRANG_THAI.get(obj.trang_thai, "#888"),
        )

    @admin.action(description="Đánh dấu: Bình thường")
    def danh_dau_binh_thuong(self, request, queryset):
        n = queryset.update(trang_thai=TrangThai.NORMAL)
        self.message_user(request, f"Đã cập nhật {n} trạm.", messages.SUCCESS)

    @admin.action(description="Đánh dấu: Đang bảo trì (ngày bảo trì = hôm nay)")
    def danh_dau_bao_tri(self, request, queryset):
        n = queryset.update(trang_thai=TrangThai.MAINTENANCE, ngay_bao_tri=timezone.localdate())
        self.message_user(request, f"Đã cập nhật {n} trạm.", messages.SUCCESS)


@admin.register(LichSuBaoTri)
class LichSuBaoTriAdmin(admin.ModelAdmin):
    list_display = ("tram", "ngay", "noi_dung", "nguoi_thuc_hien")
    list_filter = ("ngay",)
    search_fields = ("tram__ma_tram", "tram__ten_tram", "noi_dung")
    autocomplete_fields = ("tram",)


@admin.register(DonViHanhChinh)
class DonViHanhChinhAdmin(GISModelAdmin):
    gis_widget_kwargs = BAN_DO_HA_NOI
    list_display = ("ten", "cap_hanh_chinh", "osm_id")
    list_filter = ("cap_hanh_chinh",)
    search_fields = ("ten",)


@admin.register(DuongDay)
class DuongDayAdmin(GISModelAdmin):
    gis_widget_kwargs = BAN_DO_HA_NOI
    list_display = ("osm_id", "ten", "loai", "dien_ap_kv")
    list_filter = ("loai", "dien_ap_kv")
    search_fields = ("ten", "osm_id")
