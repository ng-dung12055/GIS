from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("tram", views.TramBienApViewSet, basename="tram")
router.register("duong-day", views.DuongDayViewSet, basename="duong-day")

urlpatterns = router.urls + [
    path("phan-tich/gan-nhat/", views.GanNhatAPIView.as_view(), name="phan-tich-gan-nhat"),
    path("phan-tich/ban-kinh/", views.BanKinhAPIView.as_view(), name="phan-tich-ban-kinh"),
    path("phan-tich/trong-vung/", views.TrongVungAPIView.as_view(), name="phan-tich-trong-vung"),
    path("phan-tich/theo-don-vi/", views.TheoDonViAPIView.as_view(), name="phan-tich-theo-don-vi"),
    path("phan-tich/voronoi/", views.VoronoiAPIView.as_view(), name="phan-tich-voronoi"),
    path("phan-tich/vung-tap-trung/", views.VungTapTrungAPIView.as_view(), name="phan-tich-vung-tap-trung"),
]
