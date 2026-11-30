"""Mô hình dữ liệu không gian của hệ thống.

- Dữ liệu không gian (hình học) lưu trong các trường PointField / MultiPolygonField,
  hệ quy chiếu WGS-84 (SRID 4326).
- Dữ liệu phi không gian (thuộc tính) lưu trong các cột thông thường.
- GeoDjango tự tạo chỉ mục không gian GiST cho mọi trường hình học
  (spatial_index=True mặc định) để tăng tốc truy vấn không gian.
"""
import datetime as dt

from django.conf import settings
from django.contrib.gis.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone


class TrangThai(models.TextChoices):
    NORMAL = "NORMAL", "Bình thường"
    OVERLOAD = "OVERLOAD", "Quá tải"
    MAINTENANCE = "MAINTENANCE", "Đang bảo trì"


class LoaiTram(models.TextChoices):
    TRANSMISSION = "TRANSMISSION", "Truyền tải"
    DISTRIBUTION = "DISTRIBUTION", "Phân phối"
    OTHER = "OTHER", "Khác / chưa rõ"


class NguonDuLieu(models.TextChoices):
    OSM = "OSM", "OpenStreetMap"
    MANUAL = "MANUAL", "Nhập thủ công"


class TramBienAp(models.Model):
    ma_tram = models.CharField("Mã trạm", max_length=50, unique=True)
    ten_tram = models.CharField("Tên trạm", max_length=150)
    loai_tram = models.CharField(
        "Loại trạm", max_length=20, choices=LoaiTram.choices, default=LoaiTram.OTHER
    )
    dien_ap_kv = models.PositiveIntegerField(
        "Cấp điện áp cao nhất (kV)", null=True, blank=True
    )
    cong_suat = models.IntegerField(
        "Công suất (kVA)", validators=[MinValueValidator(0)], help_text="Đơn vị: kVA"
    )
    trang_thai = models.CharField(
        "Trạng thái", max_length=20, choices=TrangThai.choices, default=TrangThai.NORMAL
    )
    ngay_bao_tri = models.DateField("Ngày bảo trì gần nhất")

    # Trường dữ liệu không gian lưu tọa độ (kinh độ, vĩ độ) theo WGS-84
    toa_do = models.PointField("Tọa độ", srid=4326)

    # Truy vết nguồn gốc dữ liệu
    nguon_du_lieu = models.CharField(
        "Nguồn dữ liệu", max_length=10, choices=NguonDuLieu.choices, default=NguonDuLieu.MANUAL
    )
    osm_id = models.CharField(
        "OSM ID", max_length=30, unique=True, null=True, blank=True,
        help_text="Dạng <loại>/<id>, ví dụ way/123456",
    )
    ngay_tao = models.DateTimeField("Ngày tạo", auto_now_add=True)
    ngay_cap_nhat = models.DateTimeField("Cập nhật lần cuối", auto_now=True)

    class Meta:
        verbose_name = "Trạm biến áp"
        verbose_name_plural = "Trạm biến áp"
        ordering = ["ma_tram"]
        indexes = [models.Index(fields=["trang_thai"])]

    def __str__(self):
        return f"{self.ma_tram} - {self.ten_tram}"

    @property
    def so_ngay_tu_bao_tri(self) -> int:
        return (timezone.localdate() - self.ngay_bao_tri).days

    @property
    def qua_han_bao_tri(self) -> bool:
        """Quá chu kỳ bảo trì định kỳ (mặc định 365 ngày) mà chưa bảo trì lại."""
        return self.so_ngay_tu_bao_tri > settings.CHU_KY_BAO_TRI_NGAY

    @property
    def han_bao_tri(self) -> dt.date:
        return self.ngay_bao_tri + dt.timedelta(days=settings.CHU_KY_BAO_TRI_NGAY)


class LichSuBaoTri(models.Model):
    tram = models.ForeignKey(
        TramBienAp, on_delete=models.CASCADE, related_name="lich_su_bao_tri",
        verbose_name="Trạm biến áp",
    )
    ngay = models.DateField("Ngày thực hiện")
    noi_dung = models.CharField("Nội dung", max_length=255)
    nguoi_thuc_hien = models.CharField("Đơn vị / người thực hiện", max_length=100, blank=True)

    class Meta:
        verbose_name = "Lịch sử bảo trì"
        verbose_name_plural = "Lịch sử bảo trì"
        ordering = ["-ngay"]

    def __str__(self):
        return f"{self.tram.ma_tram} - {self.ngay:%d/%m/%Y}"


class DonViHanhChinh(models.Model):
    """Ranh giới hành chính (vùng - Polygon), phục vụ thống kê/ phân tích không gian."""

    ten = models.CharField("Tên đơn vị", max_length=150)
    cap_hanh_chinh = models.PositiveSmallIntegerField(
        "Cấp hành chính (OSM admin_level)", help_text="4: tỉnh/thành, 8: phường/xã"
    )
    osm_id = models.CharField("OSM ID", max_length=30, unique=True, null=True, blank=True)
    ranh_gioi = models.MultiPolygonField("Ranh giới", srid=4326)

    class Meta:
        verbose_name = "Đơn vị hành chính"
        verbose_name_plural = "Đơn vị hành chính"
        ordering = ["cap_hanh_chinh", "ten"]

    def __str__(self):
        return self.ten


class LoaiDuongDay(models.TextChoices):
    LINE = "line", "Đường dây trên không"
    MINOR_LINE = "minor_line", "Đường dây trung/hạ thế"
    CABLE = "cable", "Cáp ngầm"


class DuongDay(models.Model):
    """Tuyến đường dây điện (đối tượng dạng đường - LineString) từ OpenStreetMap."""

    ten = models.CharField("Tên tuyến", max_length=200, blank=True)
    loai = models.CharField("Loại", max_length=20, choices=LoaiDuongDay.choices)
    dien_ap_kv = models.PositiveIntegerField("Cấp điện áp cao nhất (kV)", null=True, blank=True)
    osm_id = models.CharField("OSM ID", max_length=30, unique=True)
    tuyen = models.LineStringField("Tuyến", srid=4326)

    class Meta:
        verbose_name = "Đường dây điện"
        verbose_name_plural = "Đường dây điện"
        ordering = ["-dien_ap_kv", "ten"]

    def __str__(self):
        return self.ten or self.osm_id
