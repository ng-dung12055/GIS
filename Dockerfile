# Image Python + thư viện không gian lõi (GDAL/GEOS/PROJ) cho GeoDjango.
# Chạy trong Linux container để tránh lỗi cài GDAL trên Windows.
# Debian trixie -> GDAL 3.10 (Django khuyến nghị GDAL >= 3.9 vì lý do bảo mật)
FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends binutils libproj-dev gdal-bin libgeos-dev \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8000
