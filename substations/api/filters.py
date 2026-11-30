import datetime as dt

import django_filters
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from substations.models import LoaiTram, TramBienAp, TrangThai


class TramBienApFilter(django_filters.FilterSet):
    """Bộ lọc thuộc tính.

    ?trang_thai=NORMAL,OVERLOAD   ?loai_tram=TRANSMISSION
    ?cong_suat_min=1000&cong_suat_max=5000   ?q=<mã hoặc tên>
    """

    trang_thai = django_filters.MultipleChoiceFilter(
        choices=TrangThai.choices, method="loc_danh_sach"
    )
    loai_tram = django_filters.MultipleChoiceFilter(
        choices=LoaiTram.choices, method="loc_danh_sach"
    )
    cong_suat_min = django_filters.NumberFilter(field_name="cong_suat", lookup_expr="gte")
    cong_suat_max = django_filters.NumberFilter(field_name="cong_suat", lookup_expr="lte")
    q = django_filters.CharFilter(method="tim_kiem", label="Tìm theo mã/tên")
    qua_han = django_filters.BooleanFilter(method="loc_qua_han", label="Quá hạn bảo trì")

    class Meta:
        model = TramBienAp
        fields = ["trang_thai", "loai_tram", "cong_suat_min", "cong_suat_max", "q", "qua_han"]

    def loc_qua_han(self, queryset, name, value):
        if value is None:
            return queryset
        moc = timezone.localdate() - dt.timedelta(days=settings.CHU_KY_BAO_TRI_NGAY)
        return queryset.filter(ngay_bao_tri__lt=moc) if value else queryset.filter(ngay_bao_tri__gte=moc)

    def __init__(self, data=None, *args, **kwargs):
        # Cho phép truyền dạng "A,B" bên cạnh dạng lặp tham số ?x=A&x=B
        if data is not None:
            data = data.copy()
            for khoa in ("trang_thai", "loai_tram"):
                gia_tri = [v for chuoi in data.getlist(khoa) for v in chuoi.split(",") if v]
                if gia_tri:
                    data.setlist(khoa, gia_tri)
        super().__init__(data, *args, **kwargs)

    def loc_danh_sach(self, queryset, name, value):
        return queryset.filter(**{f"{name}__in": value}) if value else queryset

    def tim_kiem(self, queryset, name, value):
        return queryset.filter(Q(ma_tram__icontains=value) | Q(ten_tram__icontains=value))
