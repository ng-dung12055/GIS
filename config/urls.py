from django.contrib import admin
from django.urls import include, path

from substations.views import map_view

admin.site.site_header = "Quản trị WebGIS Trạm biến áp"
admin.site.site_title = "WebGIS Trạm biến áp"
admin.site.index_title = "Quản lý dữ liệu"

urlpatterns = [
    path("", map_view, name="map"),
    path("admin/", admin.site.urls),
    path("api/", include("substations.api.urls")),
]
