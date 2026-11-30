"""Tạo tài khoản quản trị từ biến môi trường DJANGO_SUPERUSER_* nếu chưa tồn tại."""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Tạo superuser mặc định (dùng cho môi trường phát triển/demo)."

    def handle(self, *args, **opts):
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        if not username or not password:
            self.stdout.write("Chưa đặt DJANGO_SUPERUSER_USERNAME/PASSWORD, bỏ qua.")
            return
        User = get_user_model()
        if User.objects.filter(username=username).exists():
            self.stdout.write(f"Tài khoản '{username}' đã tồn tại.")
            return
        User.objects.create_superuser(
            username=username, password=password,
            email=os.environ.get("DJANGO_SUPERUSER_EMAIL", ""),
        )
        self.stdout.write(self.style.SUCCESS(f"Đã tạo tài khoản quản trị '{username}'."))
