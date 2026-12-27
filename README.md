# WebGIS tra cứu và quản lý mạng lưới trạm biến áp Hà Nội

Đồ án môn học GIS: **PostgreSQL/PostGIS + GeoDjango + MapLibre GL JS**.

![Tổng quan](docs/hinh/01-tong-quan.png)

## Chạy nhanh

Yêu cầu: Docker Desktop đang chạy.

```bash
docker compose up --build            # chạy hệ thống
docker compose --profile demo up     # chạy kèm bộ mô phỏng vận hành thời gian thực
```

Lần chạy đầu, container `web` tự động: tạo bảng, tạo tài khoản và nhóm quyền, rồi nạp dữ liệu (103 trạm biến áp, 127 ranh giới hành chính, 403 tuyến đường dây).

| Địa chỉ | Nội dung |
|---|---|
| http://localhost:8000/ | Bản đồ WebGIS |
| http://localhost:8000/admin/ | Trang quản trị |
| http://localhost:8000/api/ | API (trình duyệt được) |

**Tài khoản demo** (đổi trong `.env`, xem `.env.example`):

| Tài khoản | Mật khẩu | Vai trò |
|---|---|---|
| `admin` | `admin123` | Quản trị: thêm / sửa / xóa mọi dữ liệu |
| `vanhanh` | `vanhanh123` | Nhân viên vận hành: chỉ cập nhật trạng thái trạm, ghi lịch sử bảo trì |
| (không đăng nhập) | | Chỉ xem và phân tích |

PostGIS mở ra máy host ở cổng **5433** (tránh trùng PostgreSQL cài sẵn ở 5432). Có thể mở bằng QGIS/DBeaver với `localhost:5433`, CSDL, người dùng và mật khẩu đều là `webgis`.

## Tính năng

**Bản đồ và tra cứu**
- Trạm tô màu theo trạng thái (Bình thường / Quá tải / Đang bảo trì), kích thước theo loại trạm.
- Rê chuột hiện tooltip; bấm vào trạm mở popup gồm thông số, phường/xã, lịch sử bảo trì, liên kết OSM.
- Tìm kiếm không phân biệt dấu theo mã, tên trạm hoặc tên phường/xã.
- Lọc theo trạng thái, loại trạm, công suất, trạm quá hạn bảo trì.
- Các lớp có thể bật/tắt: gom cụm, bản đồ nhiệt (trọng số theo công suất), vòng cảnh báo quá hạn bảo trì (có hoạt hình), đường dây điện theo cấp điện áp, ranh giới phường/xã, vùng tập trung trạm (từ ảnh raster).
- 3 loại bản đồ nền, không cần access token: OpenFreeMap (vector, nhãn tiếng Việt), OpenStreetMap, ảnh vệ tinh Esri.

**Phân tích không gian** (tab *Phân tích*)
- **Trạm gần nhất (KNN)**: khoảng cách trắc địa và hướng; tùy chọn chỉ tìm trạm Bình thường để chuyển tải.
- **Truy vấn trong bán kính**: vùng đệm tính trên `geography`, kèm thống kê trạng thái và công suất.
- **Khoanh vùng tự do**: vẽ đa giác để đếm trạm bên trong, tính diện tích và mật độ.
- **Bản đồ chuyên đề theo 126 phường/xã** (spatial join): số trạm, mật độ, tổng công suất, số trạm quá tải.
- **Vùng phục vụ Voronoi** cắt theo ranh giới Hà Nội, tô theo trạng thái hoặc theo diện tích.

**Quản lý và vận hành**
- Trang quản trị có bản đồ để kéo điểm, sửa trạng thái ngay trên danh sách, sửa hàng loạt, xem lịch sử bảo trì.
- Thêm trạm bằng cách bấm lên bản đồ; sửa nhanh trạng thái ngay trong popup (theo quyền).
- **Cập nhật thời gian thực**: tự tải lại mỗi 10 giây, thông báo trạm đổi trạng thái và đánh dấu viền tím.
- **Thống kê**: KPI, biểu đồ, top phường/xã, bảng trạm quá hạn bảo trì.
- **Xuất dữ liệu** theo bộ lọc hiện tại: GeoJSON, CSV (mở bằng Excel), KML (Google Earth), Shapefile (QGIS/ArcGIS).

### Tham số URL

Trạng thái bản đồ có thể chia sẻ qua đường dẫn, ví dụ:

```
/?tab=phan-tich&gan_nhat=105.8342,21.0278,5
/?tab=phan-tich&ban_kinh=105.85,21.02,3000
/?tab=phan-tich&chuyen_de=mat_do_tram_100km2
/?tab=phan-tich&voronoi=trang_thai
/?tram=TBA-HN-0006           /?nhiet=1&cum=1&nen=satellite&c=105.85,21.03&z=13
```

## API

| Phương thức | Đường dẫn | Mô tả |
|---|---|---|
| GET | `/api/tram/` | FeatureCollection trạm. Lọc: `trang_thai`, `loai_tram`, `cong_suat_min`, `cong_suat_max`, `q`, `qua_han`, `in_bbox` |
| GET | `/api/tram/<id>/` | Chi tiết kèm lịch sử bảo trì |
| GET | `/api/tram/thong-ke/` | Thống kê theo trạng thái và loại trạm |
| GET | `/api/tram/xuat/?dinh_dang=geojson\|csv\|kml\|shp` | Tải dữ liệu theo bộ lọc |
| POST/PATCH/DELETE | `/api/tram/…` | Ghi dữ liệu (cần quyền) |
| GET | `/api/duong-day/` , `/api/duong-day/thong-ke/` | Đường dây (LineString), chiều dài theo cấp điện áp |
| GET | `/api/phan-tich/gan-nhat/?lon=&lat=&k=&trang_thai=` | K trạm gần nhất |
| GET | `/api/phan-tich/ban-kinh/?lon=&lat=&r=` | Trạm trong bán kính r (mét) và vùng đệm |
| POST | `/api/phan-tich/trong-vung/` | Trạm trong đa giác `{"geometry": <GeoJSON Polygon>}` |
| GET | `/api/phan-tich/theo-don-vi/` | Thống kê theo phường/xã (polygon) |
| GET | `/api/phan-tich/voronoi/` | Vùng phục vụ Voronoi |
| GET | `/api/phan-tich/vung-tap-trung/` | Sáu vùng tập trung trạm (kết quả xử lý ảnh raster), kèm số trạm hiện tại |

## Lệnh quản trị

```bash
docker compose exec web python manage.py test                    # 39 kiểm thử tự động
docker compose exec web python manage.py import_osm --reset      # nạp lại trạm từ OSM (seed cố định)
docker compose exec web python manage.py seed_mock --seed 2026   # sinh lại thuộc tính mô phỏng
docker compose exec web python manage.py import_boundaries       # nạp ranh giới hành chính
docker compose exec web python manage.py import_duong_day        # nạp đường dây điện
docker compose exec web python manage.py tao_vai_tro             # tạo nhóm quyền và tài khoản vận hành
docker compose exec web python manage.py mo_phong_van_hanh       # mô phỏng thời gian thực (Ctrl+C dừng)
docker compose exec web python manage.py do_hieu_nang            # đo hiệu năng chỉ mục GiST -> docs/hieu_nang.md
```

## Cấu trúc thư mục

```
config/                  cấu hình Django
substations/
  models.py              TramBienAp (Point), DuongDay (LineString), DonViHanhChinh (MultiPolygon), LichSuBaoTri
  spatial.py             các phép phân tích không gian (SQL PostGIS)
  api/                   serializer GeoJSON, bộ lọc, view, xuất dữ liệu
  admin.py               trang quản trị có bản đồ
  osm.py, mock.py        xử lý dữ liệu OSM, sinh thuộc tính mô phỏng
  management/commands/   lệnh nạp dữ liệu, mô phỏng, đo hiệu năng, phân quyền
  tests.py, test_phan_tich.py
templates/map.html       trang bản đồ
static/js/               ban-do.js (chính), phan-tich.js, thong-ke.js, cau-hinh.js, tien-ich.js
data/                    dữ liệu nguồn OSM và câu truy vấn Overpass
docs/                    báo cáo, kịch bản demo, hình ảnh, kết quả đo hiệu năng
```

## Dữ liệu

Nguồn: © OpenStreetMap contributors, giấy phép ODbL. Thông số vận hành (công suất, trạng thái, bảo trì) là **dữ liệu mô phỏng** phục vụ học tập.

| Tệp | Nội dung | Cách lấy |
|---|---|---|
| `hanoi_substations_osm.json` | 103 trạm (`power=substation`) | `q_substations.overpassql`, Overpass `out center` |
| `hanoi_boundaries.osm` → `.geojson` | 1 thành phố + 126 phường/xã (sau sắp xếp 2025) | `q_boundaries.overpassql`, ghép polygon bằng GDAL `ogr2ogr` |
| `hanoi_power_lines_osm.json` | 403 tuyến đường dây | `q_power_lines.overpassql`, Overpass `out geom` |

Tải lại một tệp (khi Overpass báo 502 thì thử lại sau ít phút):

```bash
curl -A "gis-course-project" --data-urlencode "data@data/q_substations.overpassql" \
  -o data/hanoi_substations_osm.json https://overpass-api.de/api/interpreter
```

Chuyển ranh giới `.osm` sang GeoJSON:

```bash
docker compose exec web sh -c "cd data && ogr2ogr --config OSM_USE_CUSTOM_INDEXING NO \
  -f GeoJSON -lco RFC7946=YES -lco COORDINATE_PRECISION=6 -select name,admin_level,osm_id \
  -where \"boundary='administrative' AND admin_level IN ('4','6')\" \
  hanoi_boundaries.geojson hanoi_boundaries.osm multipolygons"
```

## Tài liệu

- [docs/BAO_CAO.md](docs/BAO_CAO.md): báo cáo đồ án (chi tiết)
- [docs/BAO_CAO_TONG_KET.md](docs/BAO_CAO_TONG_KET.md) / [.docx](docs/BAO_CAO_TONG_KET.docx): báo cáo tổng kết
- [docs/KICH_BAN_DEMO.md](docs/KICH_BAN_DEMO.md): kịch bản trình bày, demo
- [docs/hieu_nang.md](docs/hieu_nang.md): kết quả đo hiệu năng chỉ mục không gian
