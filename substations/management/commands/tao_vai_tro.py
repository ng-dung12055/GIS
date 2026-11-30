"""Tạo nhóm quyền (vai trò) và tài khoản demo.

Vai trò:
- "Quản trị dữ liệu": toàn quyền thêm/sửa/xóa trạm, lịch sử, ranh giới, đường dây.
- "Nhân viên vận hành": xem và cập nhật trạng thái trạm, ghi lịch sử bảo trì;
  KHÔNG được thêm hoặc xóa trạm.

Tài khoản demo (chỉ dùng cho môi trường học tập):
- vanhanh / vanhanh123  (Nhân viên vận hành)
"""
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

QUYEN = {
    "Quản trị dữ liệu": [
        f"{hanh_dong}_{model}"
        for model in ("trambienap", "lichsubaotri", "donvihanhchinh", "duongday")
        for hanh_dong in ("view", "add", "change", "delete")
    ],
    "Nhân viên vận hành": [
        "view_trambienap", "change_trambienap",
        "view_lichsubaotri", "add_lichsubaotri", "change_lichsubaotri",
        "view_donvihanhchinh", "view_duongday",
    ],
}


class Command(BaseCommand):
    help = "Tạo nhóm quyền và tài khoản demo cho nhân viên vận hành."

    def handle(self, *args, **opts):
        for ten_nhom, ds_quyen in QUYEN.items():
            nhom, _ = Group.objects.get_or_create(name=ten_nhom)
            nhom.permissions.set(
                Permission.objects.filter(content_type__app_label="substations", codename__in=ds_quyen)
            )
            self.stdout.write(f"Nhóm '{ten_nhom}': {nhom.permissions.count()} quyền.")

        ten = os.environ.get("DEMO_VANHANH_USERNAME", "vanhanh")
        mat_khau = os.environ.get("DEMO_VANHANH_PASSWORD", "vanhanh123")
        User = get_user_model()
        user, tao_moi = User.objects.get_or_create(
            username=ten, defaults={"is_staff": True, "first_name": "Nhân viên vận hành"}
        )
        if tao_moi:
            user.set_password(mat_khau)
            user.save()
        user.groups.add(Group.objects.get(name="Nhân viên vận hành"))
        self.stdout.write(self.style.SUCCESS(
            f"Tài khoản demo '{ten}' {'đã tạo' if tao_moi else 'đã tồn tại'}."
        ))
