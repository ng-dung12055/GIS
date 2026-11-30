from rest_framework import serializers
from rest_framework_gis.serializers import GeoFeatureModelSerializer

from substations.models import DuongDay, LichSuBaoTri, TramBienAp


class LichSuBaoTriSerializer(serializers.ModelSerializer):
    class Meta:
        model = LichSuBaoTri
        fields = ["ngay", "noi_dung", "nguoi_thuc_hien"]


class TramBienApGeoSerializer(GeoFeatureModelSerializer):
    """Tuần tự hóa trạm thành GeoJSON Feature.

    geometry   <- toa_do (Point, WGS-84)
    properties <- các thuộc tính phi không gian (+ một số trường dẫn xuất)
    """

    loai_tram_hien_thi = serializers.CharField(source="get_loai_tram_display", read_only=True)
    trang_thai_hien_thi = serializers.CharField(source="get_trang_thai_display", read_only=True)
    so_ngay_tu_bao_tri = serializers.IntegerField(read_only=True)
    qua_han_bao_tri = serializers.BooleanField(read_only=True)
    # Kết quả phép nối không gian (trạm nằm trong phường/xã nào), xem views.get_queryset
    don_vi_hanh_chinh = serializers.CharField(read_only=True, default=None)

    class Meta:
        model = TramBienAp
        geo_field = "toa_do"
        fields = [
            "id", "ma_tram", "ten_tram",
            "loai_tram", "loai_tram_hien_thi", "dien_ap_kv",
            "cong_suat", "trang_thai", "trang_thai_hien_thi",
            "ngay_bao_tri", "so_ngay_tu_bao_tri", "qua_han_bao_tri",
            "don_vi_hanh_chinh", "nguon_du_lieu", "osm_id",
        ]
        read_only_fields = ["nguon_du_lieu", "osm_id"]


class TramBienApChiTietSerializer(TramBienApGeoSerializer):
    """Bản chi tiết: kèm lịch sử bảo trì (dùng cho GET /api/tram/<id>/)."""

    lich_su_bao_tri = LichSuBaoTriSerializer(many=True, read_only=True)

    class Meta(TramBienApGeoSerializer.Meta):
        fields = TramBienApGeoSerializer.Meta.fields + ["lich_su_bao_tri", "ngay_cap_nhat"]


class DuongDayGeoSerializer(GeoFeatureModelSerializer):
    loai_hien_thi = serializers.CharField(source="get_loai_display", read_only=True)

    class Meta:
        model = DuongDay
        geo_field = "tuyen"
        fields = ["id", "ten", "loai", "loai_hien_thi", "dien_ap_kv", "osm_id"]


# ---------- Tham số đầu vào của các API phân tích ----------
class DiemSerializer(serializers.Serializer):
    lon = serializers.FloatField(min_value=-180, max_value=180)
    lat = serializers.FloatField(min_value=-90, max_value=90)
    trang_thai = serializers.CharField(required=False, allow_blank=True)

    def validate_trang_thai(self, value):
        from substations.models import TrangThai

        ds = [v for v in value.split(",") if v]
        sai = set(ds) - set(TrangThai.values)
        if sai:
            raise serializers.ValidationError(f"Trạng thái không hợp lệ: {', '.join(sorted(sai))}")
        return ds


class GanNhatSerializer(DiemSerializer):
    k = serializers.IntegerField(min_value=1, max_value=50, default=5)


class BanKinhSerializer(DiemSerializer):
    r = serializers.FloatField(min_value=1, max_value=50_000, help_text="Bán kính (mét)")


class TrongVungSerializer(serializers.Serializer):
    geometry = serializers.JSONField()
    trang_thai = serializers.ListField(
        child=serializers.CharField(), required=False, default=list
    )
