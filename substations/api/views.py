import json
import subprocess

from django.contrib.gis.gdal import GDALException
from django.contrib.gis.geos import GEOSException, GEOSGeometry
from django.db.models import Count, OuterRef, Subquery, Sum
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_gis.filters import InBBoxFilter

from substations import spatial
from substations.models import DonViHanhChinh, DuongDay, LoaiTram, TramBienAp, TrangThai

from . import export
from .filters import TramBienApFilter
from .serializers import (
    BanKinhSerializer,
    DuongDayGeoSerializer,
    GanNhatSerializer,
    TramBienApChiTietSerializer,
    TramBienApGeoSerializer,
    TrongVungSerializer,
)


def tram_kem_don_vi(qs):
    """Phép nối không gian khi truy vấn: gắn tên phường/xã chứa trạm (ST_Contains)."""
    don_vi = DonViHanhChinh.objects.filter(
        cap_hanh_chinh=6, ranh_gioi__contains=OuterRef("toa_do")
    ).values("ten")[:1]
    return qs.annotate(don_vi_hanh_chinh=Subquery(don_vi))


class TramBienApViewSet(viewsets.ModelViewSet):
    """API trạm biến áp, trả về GeoJSON.

    GET    /api/tram/                -> FeatureCollection (lọc thuộc tính, ?in_bbox=)
    GET    /api/tram/<id>/           -> Feature chi tiết (kèm lịch sử bảo trì)
    GET    /api/tram/thong-ke/       -> thống kê theo trạng thái / loại trạm
    GET    /api/tram/xuat/?dinh_dang=geojson|csv|kml|shp -> tải file (theo bộ lọc hiện tại)
    POST/PUT/PATCH/DELETE            -> cần đăng nhập và có quyền tương ứng
    """

    queryset = TramBienAp.objects.all()
    filter_backends = [DjangoFilterBackend, InBBoxFilter]
    filterset_class = TramBienApFilter
    # ?in_bbox=minLon,minLat,maxLon,maxLat -> lọc theo khung nhìn bản đồ (dùng chỉ mục GiST)
    bbox_filter_field = "toa_do"
    bbox_filter_include_overlapping = True
    pagination_class = None

    def get_serializer_class(self):
        if self.action == "retrieve":
            return TramBienApChiTietSerializer
        return TramBienApGeoSerializer

    def get_queryset(self):
        qs = tram_kem_don_vi(super().get_queryset())
        if self.action == "retrieve":
            qs = qs.prefetch_related("lich_su_bao_tri")
        return qs

    @action(detail=False, methods=["get"], url_path="thong-ke")
    def thong_ke(self, request):
        qs = self.filter_queryset(TramBienAp.objects.all())

        def nhom(truong, lua_chon):
            dem = {
                r[truong]: r for r in qs.values(truong).annotate(
                    so_luong=Count("id"), tong_cong_suat=Sum("cong_suat"))
            }
            return [
                {"ma": gia_tri, "ten": nhan,
                 "so_luong": dem.get(gia_tri, {}).get("so_luong", 0),
                 "tong_cong_suat": dem.get(gia_tri, {}).get("tong_cong_suat") or 0}
                for gia_tri, nhan in lua_chon
            ]

        qua_han = sum(1 for t in qs.only("ngay_bao_tri") if t.qua_han_bao_tri)
        return Response({
            "tong_so": qs.count(),
            "tong_cong_suat": qs.aggregate(s=Sum("cong_suat"))["s"] or 0,
            "qua_han_bao_tri": qua_han,
            "theo_trang_thai": nhom("trang_thai", TrangThai.choices),
            "theo_loai_tram": nhom("loai_tram", LoaiTram.choices),
        })

    @action(detail=False, methods=["get"], url_path="xuat")
    def xuat(self, request):
        dinh_dang = request.query_params.get("dinh_dang", "geojson").lower()
        ham = export.DINH_DANG.get(dinh_dang)
        if ham is None:
            raise ValidationError({"dinh_dang": f"Chỉ hỗ trợ: {', '.join(export.DINH_DANG)}"})
        if dinh_dang == "shp" and not export.ogr2ogr_san_sang():
            return Response({"detail": "Máy chủ chưa cài GDAL (ogr2ogr)."},
                            status=status.HTTP_501_NOT_IMPLEMENTED)
        qs = self.filter_queryset(self.get_queryset())
        fc = TramBienApGeoSerializer(qs, many=True).data
        try:
            return ham(fc)
        except subprocess.CalledProcessError as exc:
            return Response({"detail": f"Lỗi chuyển đổi: {exc.stderr.decode(errors='ignore')}"},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DuongDayViewSet(viewsets.ReadOnlyModelViewSet):
    """GET /api/duong-day/ -> FeatureCollection tuyến đường dây (LineString)."""

    queryset = DuongDay.objects.all()
    serializer_class = DuongDayGeoSerializer
    pagination_class = None
    filter_backends = [InBBoxFilter]
    bbox_filter_field = "tuyen"
    bbox_filter_include_overlapping = True

    @action(detail=False, methods=["get"], url_path="thong-ke")
    def thong_ke(self, request):
        return Response(spatial.chieu_dai_duong_day())


# ---------------------------------------------------------------------------
# API phân tích không gian
# ---------------------------------------------------------------------------
def _fc_tram(ket_qua: list[dict], thuoc_tinh_them: tuple[str, ...] = ()) -> dict:
    """Chuyển danh sách {id, ...} từ truy vấn SQL thành FeatureCollection, giữ thứ tự."""
    ids = [r["id"] for r in ket_qua]
    theo_id = {t.id: t for t in tram_kem_don_vi(TramBienAp.objects.filter(id__in=ids))}
    features = []
    for r in ket_qua:
        tram = theo_id.get(r["id"])
        if tram is None:
            continue
        f = TramBienApGeoSerializer(tram).data
        for k in thuoc_tinh_them:
            gia_tri = r.get(k)
            f["properties"][k] = round(gia_tri, 2) if isinstance(gia_tri, float) else gia_tri
        features.append(f)
    return {"type": "FeatureCollection", "features": features}


def _tom_tat(fc: dict) -> dict:
    dem = {k: 0 for k in TrangThai.values}
    tong = 0
    for f in fc["features"]:
        dem[f["properties"]["trang_thai"]] += 1
        tong += f["properties"]["cong_suat"]
    return {"so_tram": len(fc["features"]), "theo_trang_thai": dem, "tong_cong_suat": tong}


class PhanTichAPIView(APIView):
    # Các API phân tích chỉ đọc dữ liệu -> cho phép mọi người dùng
    permission_classes = [AllowAny]

    def tham_so(self, lop_serializer, du_lieu):
        s = lop_serializer(data=du_lieu)
        s.is_valid(raise_exception=True)
        return s.validated_data


class GanNhatAPIView(PhanTichAPIView):
    """GET /api/phan-tich/gan-nhat/?lon=&lat=&k=5[&trang_thai=NORMAL]"""

    def get(self, request):
        p = self.tham_so(GanNhatSerializer, request.query_params)
        ket_qua = spatial.tram_gan_nhat(p["lon"], p["lat"], p["k"], p.get("trang_thai"))
        return Response({
            "diem": {"lon": p["lon"], "lat": p["lat"],
                     "don_vi_hanh_chinh": spatial.don_vi_tai_diem(p["lon"], p["lat"])},
            "tram": _fc_tram(ket_qua, ("khoang_cach_m", "phuong_vi")),
        })


class BanKinhAPIView(PhanTichAPIView):
    """GET /api/phan-tich/ban-kinh/?lon=&lat=&r=<mét>[&trang_thai=]"""

    def get(self, request):
        p = self.tham_so(BanKinhSerializer, request.query_params)
        ket_qua, vung_dem = spatial.tram_trong_ban_kinh(
            p["lon"], p["lat"], p["r"], p.get("trang_thai"))
        fc = _fc_tram(ket_qua, ("khoang_cach_m",))
        return Response({
            "diem": {"lon": p["lon"], "lat": p["lat"],
                     "don_vi_hanh_chinh": spatial.don_vi_tai_diem(p["lon"], p["lat"])},
            "ban_kinh_m": p["r"],
            "vung_dem": json.loads(vung_dem),
            "tram": fc,
            "tom_tat": _tom_tat(fc),
        })


class TrongVungAPIView(PhanTichAPIView):
    """POST /api/phan-tich/trong-vung/  body: {"geometry": <GeoJSON Polygon>, "trang_thai": [...]}"""

    def post(self, request):
        p = self.tham_so(TrongVungSerializer, request.data)
        try:
            hinh = GEOSGeometry(json.dumps(p["geometry"]), srid=4326)
        except (GEOSException, GDALException, ValueError, TypeError) as exc:
            raise ValidationError({"geometry": f"GeoJSON không hợp lệ: {exc}"})
        if hinh.geom_type not in ("Polygon", "MultiPolygon"):
            raise ValidationError({"geometry": "Chỉ chấp nhận Polygon hoặc MultiPolygon."})
        if not hinh.valid:
            hinh = hinh.make_valid()  # ví dụ người dùng vẽ đa giác tự cắt
        ket_qua, dien_tich = spatial.tram_trong_vung(hinh.json, p.get("trang_thai") or None)
        fc = _fc_tram(ket_qua)
        return Response({
            "vung": json.loads(hinh.json),
            "dien_tich_km2": round(dien_tich, 3),
            "tram": fc,
            "tom_tat": _tom_tat(fc),
        })


class TheoDonViAPIView(PhanTichAPIView):
    """GET /api/phan-tich/theo-don-vi/ -> FeatureCollection phường/xã kèm số liệu thống kê."""

    def get(self, request):
        features = []
        for r in spatial.thong_ke_theo_don_vi():
            hinh = json.loads(r.pop("geom"))
            features.append({"type": "Feature", "id": r["id"], "geometry": hinh, "properties": r})
        return Response({"type": "FeatureCollection", "features": features})


class VoronoiAPIView(PhanTichAPIView):
    """GET /api/phan-tich/voronoi/[?trang_thai=NORMAL] -> vùng phục vụ của từng trạm."""

    def get(self, request):
        trang_thai = [v for v in request.query_params.get("trang_thai", "").split(",") if v]
        if set(trang_thai) - set(TrangThai.values):
            raise ValidationError({"trang_thai": "Trạng thái không hợp lệ."})
        try:
            o = spatial.vung_phuc_vu_voronoi(trang_thai or None)
        except spatial.ThieuDuLieuRanhGioi as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        tram = {t.id: t for t in TramBienAp.objects.filter(id__in=[r["id"] for r in o])}
        features = []
        for r in o:
            t = tram[r["id"]]
            dt = r["dien_tich_km2"]
            features.append({
                "type": "Feature", "id": t.id, "geometry": json.loads(r["geom"]),
                "properties": {
                    "tram_id": t.id, "ma_tram": t.ma_tram, "ten_tram": t.ten_tram,
                    "trang_thai": t.trang_thai, "trang_thai_hien_thi": t.get_trang_thai_display(),
                    "cong_suat": t.cong_suat,
                    "dien_tich_km2": round(dt, 2),
                    # mật độ công suất trên vùng phục vụ (kVA/km²)
                    "mat_do_cong_suat": round(t.cong_suat / dt, 1) if dt else None,
                },
            })
        return Response({"type": "FeatureCollection", "features": features})


class VungTapTrungAPIView(PhanTichAPIView):
    """GET /api/phan-tich/vung-tap-trung/ -> vùng dày trạm, kết quả xử lý ảnh raster."""

    def get(self, request):
        try:
            return Response(spatial.vung_tap_trung())
        except FileNotFoundError:
            return Response({"detail": "Chưa có tệp data/vung_tap_trung.geojson."},
                            status=status.HTTP_409_CONFLICT)
