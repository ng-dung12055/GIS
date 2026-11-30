# BÁO CÁO ĐỒ ÁN MÔN HỌC

**Môn học:** [Tên môn học — ví dụ: Hệ thống Thông tin Địa lý (GIS)]
**Giảng viên hướng dẫn:** TS. Đào Nam Anh
**Sinh viên thực hiện:** [Họ và tên — MSSV — Lớp]

**Đề tài:** Xây dựng hệ thống WebGIS tra cứu và quản lý thông tin mạng lưới trạm biến áp sử dụng GeoDjango và MapLibre GL JS

---

## Mục lục

1. [Mở đầu](#1-mở-đầu)
2. [Cơ sở lý thuyết và công nghệ áp dụng](#2-cơ-sở-lý-thuyết-và-công-nghệ-áp-dụng)
3. [Thiết kế dữ liệu](#3-thiết-kế-dữ-liệu)
4. [Kiến trúc và luồng hoạt động của hệ thống](#4-kiến-trúc-và-luồng-hoạt-động-của-hệ-thống)
5. [Chức năng và phân tích không gian](#5-chức-năng-và-phân-tích-không-gian)
6. [Kiểm thử và đánh giá](#6-kiểm-thử-và-đánh-giá)
7. [Thách thức và giải pháp](#7-thách-thức-và-giải-pháp)
8. [Kết luận và hướng phát triển](#8-kết-luận-và-hướng-phát-triển)
9. [Tài liệu tham khảo](#9-tài-liệu-tham-khảo)

---

## 1. MỞ ĐẦU

### 1.1. Đặt vấn đề

Trong công tác quản lý mạng lưới điện năng hiện đại, việc số hóa vị trí và trạng thái vận hành của các trạm biến áp là vô cùng cấp thiết. Thay vì quản lý dữ liệu trên các bảng tính Excel rời rạc hoặc bản đồ giấy tĩnh, một hệ thống Bản đồ số trên nền Web (WebGIS) cho phép người dùng trực quan hóa không gian, truy vấn trạng thái trạm điện theo thời gian thực và hỗ trợ ra quyết định bảo trì nhanh chóng.

Ngoài hiển thị, bài toán quản lý lưới điện còn có nhiều câu hỏi mang bản chất **không gian**: *Trạm nào gần sự cố nhất để chuyển tải? Trong bán kính 3 km quanh một khu vực có bao nhiêu trạm đang quá tải? Phường/xã nào chưa có trạm? Mỗi trạm "phục vụ" vùng nào?* Đây là những câu hỏi mà bảng tính thông thường không trả lời được, nhưng hệ thống GIS giải quyết trực tiếp.

### 1.2. Mục tiêu dự án

Xây dựng một ứng dụng WebGIS hoàn chỉnh cho phép:

- Hiển thị bản đồ nền và phân bố không gian của các trạm biến áp (dạng điểm - Point), đường dây điện (dạng đường - LineString) và ranh giới hành chính (dạng vùng - Polygon).
- Tra cứu thông tin thuộc tính của trạm (công suất, trạng thái vận hành, ngày bảo trì) thông qua thao tác tương tác trực tiếp (Click, Hover) trên bản đồ.
- Cung cấp giao diện quản trị (Admin) để cập nhật, thêm mới và xóa dữ liệu trạm biến áp, có phân quyền theo vai trò.
- Cung cấp các công cụ **phân tích không gian**: tìm trạm gần nhất, truy vấn theo bán kính, khoanh vùng, thống kê theo đơn vị hành chính, vùng phục vụ Voronoi.
- Cập nhật trạng thái theo thời gian thực và xuất dữ liệu ra các định dạng GIS chuẩn.

### 1.3. Phạm vi

- **Không gian:** địa bàn Thành phố Hà Nội (3.359 km², 126 phường/xã sau sắp xếp đơn vị hành chính năm 2025).
- **Dữ liệu:** 103 trạm biến áp và 403 tuyến đường dây lấy từ OpenStreetMap; thông số vận hành là dữ liệu mô phỏng.
- **Người dùng:** khách (xem, phân tích), nhân viên vận hành (cập nhật trạng thái), quản trị viên (toàn quyền).

---

## 2. CƠ SỞ LÝ THUYẾT VÀ CÔNG NGHỆ ÁP DỤNG

### 2.1. Cơ sở lý thuyết GIS

**Mô hình dữ liệu Vector.** Hệ thống sử dụng cả ba kiểu đối tượng hình học cơ bản theo chuẩn OGC Simple Features:

| Kiểu | Đối tượng trong hệ thống | Bảng |
|---|---|---|
| Điểm (Point) | Trạm biến áp | `TramBienAp.toa_do` |
| Đường (LineString) | Tuyến đường dây điện | `DuongDay.tuyen` |
| Vùng (MultiPolygon) | Thành phố, phường/xã | `DonViHanhChinh.ranh_gioi` |

**Dữ liệu không gian và phi không gian.** Mỗi bản ghi tách bạch phần hình học (tọa độ) và các thuộc tính (tên, công suất, trạng thái…). Khi trao đổi với frontend, hai phần này được đóng gói thành `geometry` và `properties` của một GeoJSON Feature.

**Hệ quy chiếu.**
- Lưu trữ và hiển thị: **WGS-84 (EPSG:4326)**, hệ tọa độ địa lý (kinh độ, vĩ độ), chuẩn của OSM, GPS và các thư viện bản đồ web.
- Đo đạc: tọa độ địa lý có đơn vị là *độ*. Một độ kinh tuyến tại Hà Nội dài khoảng 104 km, trong khi một độ vĩ tuyến dài khoảng 110,7 km, nên tính khoảng cách hay diện tích trực tiếp trên "độ" sẽ sai. Hệ thống xử lý theo hai cách:
  1. Dùng kiểu **`geography`** của PostGIS: phép đo thực hiện trên ellipsoid WGS-84, cho kết quả bằng mét (khoảng cách trắc địa).
  2. Chiếu sang hệ tọa độ phẳng **UTM vùng 48N (EPSG:32648)**, phù hợp với Việt Nam (VN-2000 cũng dùng phép chiếu UTM/TM với kinh tuyến trục riêng).

  *Kiểm chứng:* diện tích ranh giới Hà Nội tính sau khi chiếu UTM 48N là **3.352 km²**, so với số liệu chính thức khoảng 3.359 km² (sai lệch 0,2%, chủ yếu do mức độ chi tiết của ranh giới OSM).

**Quan hệ không gian (topology).** Các truy vấn dùng các vị từ theo mô hình DE-9IM: `ST_Contains`, `ST_Within` (điểm trong vùng), `ST_Intersects`, `ST_DWithin` (trong khoảng cách).

**Chỉ mục không gian.** PostGIS dùng chỉ mục **GiST** (cài đặt cây R-tree): mỗi đối tượng được đại diện bởi hình chữ nhật bao nhỏ nhất (MBR). Truy vấn lọc thô theo MBR trên cây trước, rồi mới tính chính xác trên các ứng viên. Nhờ đó độ phức tạp giảm từ O(n) (quét toàn bảng) xuống khoảng O(log n). Hệ thống tạo chỉ mục trên cả `toa_do` (geometry) và biểu thức `toa_do::geography`.

**Tìm láng giềng gần nhất (KNN).** Toán tử `<->` của PostGIS kết hợp chỉ mục GiST để duyệt cây theo khoảng cách tăng dần, trả về K đối tượng gần nhất mà không phải tính khoảng cách tới mọi điểm.

**Đa giác Voronoi (Thiessen).** Với tập điểm trạm, mỗi đa giác Voronoi chứa các vị trí gần trạm đó hơn mọi trạm khác. Trong quy hoạch lưới điện, đây là xấp xỉ đầu tiên cho *vùng phục vụ* của trạm.

**Bản đồ chuyên đề (choropleth) và phân lớp.** Mỗi vùng hành chính được tô màu theo một chỉ tiêu thống kê. Hệ thống dùng thang màu tuần tự một sắc độ (nhạt → đậm), lớp giá trị 0 tách riêng. Phân lớp theo phân vị (quantile); với dữ liệu đếm có ít giá trị phân biệt, mỗi giá trị là một lớp.

### 2.2. Ngăn xếp công nghệ

Hệ thống theo mô hình 3 lớp (Client - Server - Database), toàn bộ mã nguồn mở:

| Lớp | Công nghệ | Vai trò |
|---|---|---|
| Cơ sở dữ liệu | **PostgreSQL 16 + PostGIS 3.4** | Lưu trữ hình học, chỉ mục GiST, hàm không gian |
| Backend | **GeoDjango 5.2** (Python 3.12), Django REST Framework, `djangorestframework-gis`, `django-filter` | ORM không gian, API GeoJSON, trang quản trị có bản đồ |
| Thư viện không gian | GDAL 3.10, GEOS, PROJ | Đọc/ghi định dạng GIS, phép toán hình học, chuyển hệ tọa độ |
| Frontend | **MapLibre GL JS 5** (WebGL), Chart.js 4 | Hiển thị bản đồ vector, tương tác, biểu đồ |
| Bản đồ nền | OpenFreeMap (vector), OpenStreetMap, Esri World Imagery | Không cần access token |
| Triển khai | Docker Compose | Đồng bộ môi trường, chạy bằng một lệnh |

**Lý do chọn MapLibre:** bảo đảm tính mở hoàn toàn (giấy phép BSD), không yêu cầu access token và không bị giới hạn lượt tải như Mapbox GL JS từ phiên bản 2, phù hợp với môi trường học thuật. Cú pháp gần như giữ nguyên so với Mapbox GL JS v1.

---

## 3. THIẾT KẾ DỮ LIỆU

### 3.1. Nguồn dữ liệu

Do tính chất bảo mật của dữ liệu lưới điện quốc gia, dự án kết hợp dữ liệu mở với dữ liệu mô phỏng:

| Dữ liệu | Nguồn | Số lượng | Kiểu hình học |
|---|---|---|---|
| Trạm biến áp | OSM `power=substation` (Overpass API) | 103 trạm (98 vẽ dạng vùng, 5 dạng điểm) | Point |
| Đường dây điện | OSM `power=line/minor_line/cable` | 403 tuyến, khoảng 1.348 km | LineString |
| Ranh giới hành chính | OSM `boundary=administrative`, admin_level 4 và 6 | 1 thành phố + 126 phường/xã | MultiPolygon |
| Thuộc tính vận hành | Sinh ngẫu nhiên có kiểm soát (seed cố định) | Công suất, trạng thái, ngày bảo trì, 265 bản ghi lịch sử | — |

**Truy vấn Overpass** (trích `data/q_substations.overpassql`):

```
[out:json][timeout:120];
area["ISO3166-2"="VN-HN"]->.hn;
nwr["power"="substation"](area.hn);
out center tags;
```

**Tiền xử lý:**
- Phần lớn trạm được vẽ trên OSM dạng vùng (way). Hệ thống dùng tâm (`out center`) làm tọa độ điểm.
- Cấp điện áp được chuẩn hóa từ thẻ `voltage` (ví dụ `500000;220000;110000` → 500 kV). Loại trạm suy ra từ thẻ `substation` hoặc từ cấp điện áp.
- Ranh giới hành chính trên OSM là các *relation* gồm nhiều đoạn *way*. Hệ thống ghép thành MultiPolygon bằng driver OSM của GDAL (`ogr2ogr`). Hình học không hợp lệ được sửa bằng `ST_MakeValid`.
- Dữ liệu ranh giới đã phản ánh đợt sắp xếp đơn vị hành chính năm 2025 (bỏ cấp quận/huyện, Hà Nội còn 126 phường/xã ở `admin_level=6`).

**Sinh dữ liệu mô phỏng** (`substations/mock.py`): bộ sinh dùng `random.Random(seed)` để kết quả lặp lại được.
- Công suất phụ thuộc cấp điện áp để bảo đảm hợp lý kỹ thuật: trạm 500/220 kV từ 250–750 MVA, trạm 110 kV từ 25–126 MVA, trạm phân phối từ 160–2.500 kVA.
- Trạng thái theo tỉ lệ 75% Bình thường, 15% Quá tải, 10% Đang bảo trì.
- Chu kỳ bảo trì định kỳ là 365 ngày; trạm quá chu kỳ được cảnh báo.

### 3.2. Sơ đồ thực thể - liên kết

```mermaid
erDiagram
    TramBienAp ||--o{ LichSuBaoTri : "có"
    DonViHanhChinh ||..o{ TramBienAp : "ST_Contains (nối không gian)"
    TramBienAp {
        bigint id PK
        varchar ma_tram UK
        varchar ten_tram
        varchar loai_tram "TRANSMISSION | DISTRIBUTION | OTHER"
        int dien_ap_kv
        int cong_suat "kVA"
        varchar trang_thai "NORMAL | OVERLOAD | MAINTENANCE"
        date ngay_bao_tri
        geometry toa_do "Point, SRID 4326"
        varchar nguon_du_lieu "OSM | MANUAL"
        varchar osm_id UK
    }
    LichSuBaoTri {
        bigint id PK
        bigint tram_id FK
        date ngay
        varchar noi_dung
        varchar nguoi_thuc_hien
    }
    DonViHanhChinh {
        bigint id PK
        varchar ten
        smallint cap_hanh_chinh "4: tỉnh/thành, 6: phường/xã"
        varchar osm_id UK
        geometry ranh_gioi "MultiPolygon, SRID 4326"
    }
    DuongDay {
        bigint id PK
        varchar ten
        varchar loai "line | minor_line | cable"
        int dien_ap_kv
        varchar osm_id UK
        geometry tuyen "LineString, SRID 4326"
    }
```

Quan hệ giữa trạm và phường/xã **không lưu bằng khóa ngoại** mà được tính bằng phép nối không gian (`ST_Contains`) khi truy vấn. Nhờ vậy khi trạm được di chuyển hoặc ranh giới thay đổi, kết quả luôn đúng mà không cần đồng bộ dữ liệu.

### 3.3. Mô hình dữ liệu (GeoDjango)

Trích `substations/models.py`, mở rộng từ thiết kế ban đầu:

```python
from django.contrib.gis.db import models

class TramBienAp(models.Model):
    ma_tram = models.CharField("Mã trạm", max_length=50, unique=True)
    ten_tram = models.CharField("Tên trạm", max_length=150)
    loai_tram = models.CharField(max_length=20, choices=LoaiTram.choices)
    dien_ap_kv = models.PositiveIntegerField(null=True, blank=True)
    cong_suat = models.IntegerField(help_text="Đơn vị: kVA")
    trang_thai = models.CharField(max_length=20, choices=TrangThai.choices)
    ngay_bao_tri = models.DateField()
    # Trường dữ liệu không gian lưu tọa độ
    toa_do = models.PointField(srid=4326)
    nguon_du_lieu = models.CharField(max_length=10, choices=NguonDuLieu.choices)
    osm_id = models.CharField(max_length=30, unique=True, null=True, blank=True)

    @property
    def qua_han_bao_tri(self):
        return self.so_ngay_tu_bao_tri > settings.CHU_KY_BAO_TRI_NGAY
```

### 3.4. Chỉ mục

| Chỉ mục | Loại | Phục vụ |
|---|---|---|
| `toa_do` | GiST (tự tạo bởi GeoDjango) | Lọc theo khung nhìn, `ST_Within`, `ST_Contains`, KNN trên geometry |
| `(toa_do::geography)` | GiST trên biểu thức (migration `0002`) | `ST_DWithin` và KNN tính theo mét |
| `ranh_gioi`, `tuyen` | GiST | Nối không gian, lọc khung nhìn |
| `trang_thai` | B-tree | Lọc thuộc tính |

---

## 4. KIẾN TRÚC VÀ LUỒNG HOẠT ĐỘNG CỦA HỆ THỐNG

### 4.1. Kiến trúc tổng thể

```mermaid
flowchart LR
    subgraph Client["Trình duyệt"]
        UI["Giao diện<br/>map.html"]
        ML["MapLibre GL JS<br/>(WebGL)"]
        CJ["Chart.js"]
    end
    subgraph Server["Container web — GeoDjango"]
        V["View trang bản đồ"]
        API["REST API<br/>(DRF + rest_framework_gis)"]
        SP["spatial.py<br/>(SQL PostGIS)"]
        ADM["Trang quản trị<br/>(GISModelAdmin)"]
        CMD["Lệnh quản trị<br/>import / mô phỏng / đo hiệu năng"]
    end
    subgraph DB["Container db"]
        PG[("PostgreSQL 16<br/>+ PostGIS 3.4")]
    end
    NEN["Bản đồ nền<br/>OpenFreeMap / OSM / Esri"]
    OSM["OpenStreetMap<br/>(Overpass API)"]

    UI --> ML & CJ
    ML -- "fetch JSON" --> API
    UI --> V
    API --> SP --> PG
    API --> PG
    ADM --> PG
    CMD --> PG
    ML -- "tile" --> NEN
    OSM -. "dữ liệu nguồn (một lần)" .-> CMD
```

### 4.2. Luồng xử lý một yêu cầu

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant B as Trình duyệt (MapLibre)
    participant D as GeoDjango API
    participant P as PostGIS
    U->>B: Truy cập trang web
    B->>D: GET /
    D-->>B: HTML + JS (MapLibre)
    B->>D: GET /api/tram/ (fetch)
    D->>P: SELECT ... + nối không gian với phường/xã
    P-->>D: Bản ghi (geometry + thuộc tính)
    D-->>B: GeoJSON FeatureCollection
    B->>B: Tô màu theo trang_thai (biểu thức match)
    U->>B: Bấm lên bản đồ (công cụ "Trạm gần nhất")
    B->>D: GET /api/phan-tich/gan-nhat/?lon&lat&k
    D->>P: ORDER BY toa_do::geography <-> điểm LIMIT k
    P-->>D: id, khoảng cách (m), phương vị
    D-->>B: GeoJSON + khoảng cách
    B-->>U: Vẽ đường nối, danh sách kết quả
```

1. **Yêu cầu trang:** trình duyệt tải khung HTML, thư viện MapLibre và các module JS.
2. **Gọi dữ liệu:** MapLibre gửi yêu cầu (Fetch) tới API GeoDjango.
3. **Xử lý backend:** GeoDjango truy vấn PostGIS, gắn tên phường/xã bằng phép nối không gian, rồi tuần tự hóa thành GeoJSON (`GeoFeatureModelSerializer`).
4. **Hiển thị:** MapLibre nạp GeoJSON vào source và tô màu theo `trang_thai` bằng biểu thức `match`: xanh lá là Bình thường, đỏ là Quá tải, vàng là Đang bảo trì. Màu luôn đi kèm nhãn chữ trong chú giải và popup.
5. **Tương tác:** bấm vào điểm sẽ mở popup từ `properties` của Feature, đồng thời tải thêm lịch sử bảo trì từ API chi tiết.

### 4.3. Danh sách API

| Phương thức | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/api/tram/` | FeatureCollection trạm; lọc `trang_thai`, `loai_tram`, `cong_suat_min/max`, `q`, `qua_han`, `in_bbox` |
| GET | `/api/tram/<id>/` | Chi tiết trạm + lịch sử bảo trì |
| POST / PATCH / DELETE | `/api/tram/…` | Ghi dữ liệu (kiểm tra quyền) |
| GET | `/api/tram/thong-ke/` | Thống kê theo trạng thái, loại trạm |
| GET | `/api/tram/xuat/?dinh_dang=` | Xuất GeoJSON / CSV / KML / Shapefile |
| GET | `/api/duong-day/` | Đường dây điện |
| GET | `/api/phan-tich/gan-nhat/` | K trạm gần nhất |
| GET | `/api/phan-tich/ban-kinh/` | Trạm trong bán kính + vùng đệm |
| POST | `/api/phan-tich/trong-vung/` | Trạm trong đa giác |
| GET | `/api/phan-tich/theo-don-vi/` | Thống kê theo phường/xã |
| GET | `/api/phan-tich/voronoi/` | Vùng phục vụ Voronoi |

### 4.4. Phân quyền

| Vai trò | Xem / phân tích | Cập nhật trạng thái, ghi lịch sử bảo trì | Thêm / xóa trạm |
|---|:---:|:---:|:---:|
| Khách | ✔ | ✘ | ✘ |
| Nhân viên vận hành | ✔ | ✔ | ✘ |
| Quản trị dữ liệu | ✔ | ✔ | ✔ |

Quyền được kiểm tra ở API (`DjangoModelPermissionsOrAnonReadOnly`). Giao diện cũng chỉ hiện các nút tương ứng với quyền của người dùng.

---

## 5. CHỨC NĂNG VÀ PHÂN TÍCH KHÔNG GIAN

### 5.1. Bản đồ tra cứu

![Tổng quan hệ thống](hinh/01-tong-quan.png)
*Hình 1. Giao diện chính: trạm tô màu theo trạng thái, đường dây theo cấp điện áp, vòng cam cảnh báo trạm quá hạn bảo trì.*

- Chú giải trạng thái có đếm số trạm, bấm để bật/tắt từng nhóm.
- Bộ lọc theo loại trạm, công suất và trạm quá hạn bảo trì.
- Các lớp bật/tắt được: gom cụm, bản đồ nhiệt, cảnh báo quá hạn, đường dây, ranh giới phường/xã.
- Ba bản đồ nền, nhãn địa danh tiếng Việt.
- Tìm kiếm không phân biệt dấu theo mã, tên trạm hoặc tên phường/xã.

![Popup thông tin trạm](hinh/02-popup-tram.png)
*Hình 2. Popup thông tin trạm 500 kV Thường Tín: thông số, phường/xã (tính bằng nối không gian), lịch sử bảo trì và ô sửa nhanh trạng thái dành cho người có quyền.*

### 5.2. Tìm trạm gần nhất (KNN)

**Bài toán:** khi xảy ra sự cố tại một vị trí, cần biết các trạm gần nhất, đặc biệt là trạm đang vận hành bình thường để chuyển tải.

```sql
WITH q AS (SELECT ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography AS g)
SELECT t.id,
       ST_Distance(t.toa_do::geography, q.g)         AS khoang_cach_m,
       degrees(ST_Azimuth(q.g, t.toa_do::geography)) AS phuong_vi
FROM substations_trambienap t, q
WHERE t.trang_thai = ANY(:trang_thai)          -- tùy chọn
ORDER BY t.toa_do::geography <-> q.g           -- KNN, dùng chỉ mục GiST
LIMIT :k;
```

**Kết quả mẫu:** với điểm tại (21,0278; 105,8342), hệ thống xác định điểm này thuộc *Phường Ô Chợ Dừa*. Trạm gần nhất cách 427 m (hướng Tây Bắc), trạm thứ năm (*Trạm biến áp Cửa Nam*) cách 939 m.

![Trạm gần nhất](hinh/03-tram-gan-nhat.png)
*Hình 3. Năm trạm gần nhất, kèm khoảng cách trắc địa và hướng.*

### 5.3. Truy vấn trong bán kính (vùng đệm)

```sql
SELECT t.id, ST_Distance(t.toa_do::geography, q.g) AS khoang_cach_m
FROM substations_trambienap t, q
WHERE ST_DWithin(t.toa_do::geography, q.g, :r)   -- r tính bằng mét
ORDER BY khoang_cach_m;
-- Vùng đệm để vẽ: ST_Buffer(q.g, :r, 'quad_segs=16')::geometry
```

**Kết quả mẫu:** vùng đệm 3 km quanh Phường Cửa Nam chứa 16 trạm (12 bình thường, 3 quá tải, 1 bảo trì), tổng công suất 219,6 MVA.

![Truy vấn bán kính](hinh/04-ban-kinh.png)
*Hình 4. Vùng đệm bán kính 3 km và thống kê các trạm bên trong.*

### 5.4. Khoanh vùng tự do (point-in-polygon)

Người dùng vẽ đa giác trực tiếp trên bản đồ. Server kiểm tra tính hợp lệ: đa giác tự cắt được sửa bằng `ST_MakeValid`. Sau đó server đếm trạm bằng `ST_Within` và tính diện tích bằng `ST_Area(geography)`.

![Khoanh vùng](hinh/05-khoanh-vung.png)
*Hình 5. Vùng khoanh khoảng 25 km² ở trung tâm Hà Nội chứa 15 trạm.*

### 5.5. Bản đồ chuyên đề theo phường/xã (spatial join)

```sql
SELECT d.ten,
       ST_Area(d.ranh_gioi::geography) / 1e6                    AS dien_tich_km2,
       COUNT(t.id)                                              AS so_tram,
       COUNT(t.id) FILTER (WHERE t.trang_thai = 'OVERLOAD')     AS so_qua_tai,
       COALESCE(SUM(t.cong_suat), 0)                            AS tong_cong_suat
FROM substations_donvihanhchinh d
LEFT JOIN substations_trambienap t ON ST_Contains(d.ranh_gioi, t.toa_do)
WHERE d.cap_hanh_chinh = 6
GROUP BY d.id;
```

Chỉ tiêu có thể chọn: số trạm, mật độ trạm (trạm/100 km²), tổng công suất, số trạm quá tải.

**Nhận xét từ kết quả:**
- Chỉ **62/126 phường/xã có trạm** (theo dữ liệu OSM). 64 phường/xã còn lại, tổng khoảng 1.923 km², chủ yếu ở ngoại thành, không có trạm nào được ghi nhận.
- Xã Đông Anh có nhiều trạm nhất (8 trạm). Mật độ cao nhất thuộc khu lõi đô thị: Phường Đống Đa 145,5; Ba Đình 136,1; Cửa Nam 120,4 trạm/100 km².
- Phân bố này phản ánh đúng thực tế mật độ phụ tải đô thị, nhưng cũng cho thấy dữ liệu OSM ở ngoại thành còn thiếu.

![Bản đồ chuyên đề](hinh/06-chuyen-de-phuong-xa.png)
*Hình 6. Bản đồ chuyên đề số trạm theo phường/xã.*

### 5.6. Vùng phục vụ Voronoi

```sql
WITH hn AS (SELECT ST_SimplifyPreserveTopology(ST_Union(ranh_gioi), 0.0005) AS g
            FROM substations_donvihanhchinh WHERE cap_hanh_chinh = 4),
     diem AS (SELECT ST_Collect(toa_do) AS g FROM substations_trambienap),
     o AS (SELECT (ST_Dump(ST_VoronoiPolygons(diem.g, 0.0, ST_Expand(hn.g, 0.1)))).geom AS g
           FROM diem, hn)
SELECT t.id, ST_Intersection(o.g, hn.g) AS vung,
       ST_Area(ST_Intersection(o.g, hn.g)::geography) / 1e6 AS dien_tich_km2
FROM o JOIN substations_trambienap t ON ST_Intersects(o.g, t.toa_do)
CROSS JOIN hn;
```

**Kết quả:** 103 vùng phục vụ, tổng diện tích 3.353,9 km², khớp với diện tích thành phố. Như vậy các vùng phủ kín và không chồng lấn. Diện tích trung vị 11,4 km²/trạm. Vùng nhỏ nhất 0,1 km² nằm ở lõi đô thị; vùng lớn nhất 338 km² thuộc trạm TBA-HN-0079 ở ngoại thành. Chỉ số *mật độ công suất* (kVA/km²) của mỗi vùng giúp phát hiện trạm phải "gánh" một khu vực quá rộng so với công suất.

![Voronoi](hinh/07-voronoi.png)
*Hình 7. Vùng phục vụ Voronoi tô theo trạng thái trạm.*

### 5.7. Các lớp hiển thị khác

| Bản đồ nhiệt | Gom cụm |
|---|---|
| ![Nhiệt](hinh/08-ban-do-nhiet.png) | ![Cụm](hinh/08b-gom-cum.png) |

*Hình 8. Bản đồ nhiệt mật độ có trọng số theo công suất (trái) và gom cụm điểm (phải).*

### 5.8. Đường dây điện

403 tuyến đường dây được hiển thị theo cấp điện áp. Màu sắc và độ dày nét cùng mã hóa điện áp, cáp ngầm vẽ nét đứt. Chiều dài thống kê bằng `ST_Length(geography)`:

| Cấp điện áp | Số tuyến | Chiều dài (km) |
|---|---:|---:|
| 500 kV | 73 | 216,5 |
| 220 kV | 65 | 488,1 |
| 110 kV | 209 | 553,9 |
| Chưa rõ | 56 | 89,8 |

### 5.9. Cập nhật thời gian thực

Lệnh `mo_phong_van_hanh` mô phỏng hệ thống SCADA: cứ 8 giây đổi trạng thái 2 trạm theo xích Markov đơn giản. Khi trạm hoàn tất bảo trì, lệnh tự ghi lịch sử. Frontend tải lại dữ liệu mỗi 10 giây, so sánh với lần trước, hiện thông báo và viền tím trên các trạm vừa đổi trạng thái. Các lớp phân tích đang dùng số liệu trạm cũng được làm mới.

![Thời gian thực](hinh/09-thoi-gian-thuc.png)
*Hình 9. Thông báo trạm đổi trạng thái theo thời gian thực.*

### 5.10. Thống kê và xuất dữ liệu

![Thống kê](hinh/10-thong-ke.png)
*Hình 10. Tab thống kê: KPI, phân bố trạng thái, loại trạm, top 10 phường/xã, danh sách trạm quá hạn bảo trì.*

Dữ liệu (theo bộ lọc hiện tại) xuất được ra **GeoJSON**, **CSV** (có cột WKT, mở được bằng Excel), **KML** (Google Earth, màu theo trạng thái) và **Shapefile** (chuyển đổi bằng GDAL `ogr2ogr`, mã hóa UTF-8).

### 5.11. Trang quản trị

| Danh sách trạm | Sửa trạm (kéo điểm trên bản đồ) |
|---|---|
| ![Admin](hinh/11-admin-danh-sach.png) | ![Sửa](hinh/12-admin-sua-tram.png) |

*Hình 11. Trang quản trị: lọc, tìm kiếm, sửa trạng thái trên danh sách, thao tác hàng loạt; form sửa có bản đồ OpenLayers để đặt lại vị trí.*

---

## 6. KIỂM THỬ VÀ ĐÁNH GIÁ

### 6.1. Kiểm thử tự động

37 kiểm thử (`python manage.py test`) chạy trên CSDL PostGIS thật, **đều đạt**:

| Nhóm | Nội dung kiểm thử |
|---|---|
| Xử lý dữ liệu OSM | Chuẩn hóa điện áp, lấy tâm của way, xác định loại trạm, import lặp lại không ghi đè dữ liệu vận hành |
| API | Định dạng GeoJSON, lọc thuộc tính, lọc khung nhìn, thống kê |
| **Độ chính xác trắc địa** | Khoảng cách KNN so với công thức độ dài cung kinh tuyến tại vĩ độ 21° (sai số < 2 m); phương vị Bắc/Đông; diện tích vùng đệm so với πr² (sai số < 1%) |
| Phân tích không gian | Point-in-polygon, đa giác tự cắt, nối không gian theo phường/xã, Voronoi phủ kín ranh giới và mỗi vùng chứa đúng trạm của nó |
| Xuất dữ liệu | GeoJSON theo bộ lọc, CSV, KML hợp lệ, Shapefile đủ `.shp/.shx/.dbf/.prj` |
| Phân quyền | Khách không được ghi; nhân viên vận hành được sửa trạng thái nhưng không được thêm/xóa |
| Lệnh quản trị | Mô phỏng vận hành, nhập đường dây (kiểm tra chiều dài), đo hiệu năng |

Ngoài ra, giao diện được kiểm thử bằng trình duyệt headless (Chrome DevTools Protocol): mô phỏng thao tác bấm và vẽ đa giác, thêm trạm, sửa trạng thái, tìm kiếm, và kiểm tra không có lỗi JavaScript.

### 6.2. Kiểm chứng dữ liệu

| Kiểm chứng | Kết quả |
|---|---|
| Diện tích Hà Nội (UTM 48N) so với số liệu chính thức | 3.352 so với 3.359 km² (lệch 0,2%) |
| Số trạm nằm trong ranh giới thành phố | 103/103 |
| Tổng số trạm đếm theo 126 phường/xã | 103 (không trùng, không sót) |
| Tổng diện tích 103 vùng Voronoi | 3.353,9 km², bằng diện tích thành phố |

### 6.3. Hiệu năng chỉ mục không gian

Lệnh `do_hieu_nang` sinh **200.000 điểm** ngẫu nhiên trong khung bao Hà Nội và chạy cùng bộ truy vấn trước/sau khi tạo chỉ mục GiST (thời gian trung vị của 5 lần chạy, đo bằng `EXPLAIN ANALYZE`):

| Truy vấn | Không chỉ mục (ms) | Kế hoạch | Có GiST (ms) | Kế hoạch | Nhanh hơn |
|---|---:|---|---:|---|---:|
| Lọc theo khung nhìn (`&&`) | 52,90 | Seq Scan | 0,891 | Bitmap Heap Scan | ×59 |
| Trong bán kính 1 km (`ST_DWithin` geography) | 356,95 | Seq Scan | 0,400 | Bitmap Heap Scan | ×892 |
| 5 điểm gần nhất (KNN `<->`) | 126,39 | Seq Scan | 0,147 | Index Scan | ×860 |
| Điểm trong đa giác (`ST_Within`) | 115,21 | Seq Scan | 4,165 | Bitmap Heap Scan | ×28 |

**Nhận xét:** chỉ mục GiST giúp truy vấn nhanh hơn từ 28 đến gần 900 lần. Truy vấn `ST_DWithin` trên geography hưởng lợi nhiều nhất nhờ chỉ mục trên biểu thức `toa_do::geography`; không có chỉ mục này, PostGIS phải tính khoảng cách trắc địa cho toàn bộ 200.000 điểm. Với 103 trạm hiện tại, mọi API đều phản hồi dưới 0,25 giây.

---

## 7. THÁCH THỨC VÀ GIẢI PHÁP

| Thách thức | Giải pháp |
|---|---|
| Cài thư viện lõi GDAL/GEOS cho GeoDjango trên Windows thường lỗi | Chạy toàn bộ hệ thống trong **Docker** (Debian, GDAL 3.10). Chọn GDAL ≥ 3.9 theo khuyến nghị bảo mật của Django |
| Mapbox GL JS bản mới yêu cầu access token và tính phí | Dùng **MapLibre GL JS** (giấy phép BSD) và bản đồ nền OpenFreeMap không cần token |
| Máy chủ Overpass thường quá tải (lỗi 502/504) | Thử lại qua nhiều máy chủ dự phòng; lưu sẵn dữ liệu nguồn trong `data/` để chạy offline |
| Ranh giới OSM là tập đoạn rời; driver OSM của GDAL đòi thứ tự node → way → relation | Sắp xếp lại tệp `.osm` và sửa câu truy vấn; ghép polygon bằng `ogr2ogr`; sửa hình học bằng `make_valid` |
| Sắp xếp đơn vị hành chính năm 2025 (bỏ cấp huyện) | Dùng ranh giới 126 phường/xã mới (`admin_level=6`) |
| Đo khoảng cách/diện tích trên tọa độ "độ" bị sai | Dùng kiểu **geography** và phép chiếu **UTM 48N**; kiểm chứng bằng kiểm thử tự động |
| Truy vấn geography không dùng được chỉ mục geometry | Tạo **chỉ mục GiST trên biểu thức** `(toa_do::geography)` |
| Chất lượng dữ liệu OSM: 41 trạm thiếu thẻ điện áp, nhiều trạm không tên, có tên lỗi (ví dụ "I") | Lọc tên < 3 ký tự, đặt tên theo mã, xếp loại "Khác / chưa rõ" thay vì phỏng đoán; nêu rõ trong hạn chế |
| Cổng 5432 đã bị PostgreSQL cài sẵn chiếm | Ánh xạ PostGIS ra cổng 5433 |

---

## 8. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

### 8.1. Kết quả đạt được

Dự án đã ứng dụng các lý thuyết Toán học bản đồ (hệ quy chiếu, phép chiếu, đo đạc trắc địa) và Cấu trúc dữ liệu không gian (mô hình vector, chỉ mục R-tree/GiST, quan hệ topology) để phát triển một hệ thống WebGIS chạy thực tế:

- Quản lý đủ ba kiểu đối tượng hình học: điểm (trạm), đường (đường dây), vùng (ranh giới), với dữ liệu thật của Hà Nội.
- Có 5 công cụ phân tích không gian: KNN, vùng đệm, point-in-polygon, nối không gian và bản đồ chuyên đề, Voronoi.
- Có quản trị phân quyền, cập nhật thời gian thực, xuất 4 định dạng GIS chuẩn.
- Độ chính xác và hiệu năng được kiểm chứng định lượng bằng 37 kiểm thử tự động và thí nghiệm đo chỉ mục.

### 8.2. Hạn chế

- Thông số vận hành là dữ liệu mô phỏng; dữ liệu OSM ở ngoại thành chưa đầy đủ (64/126 phường/xã chưa có trạm được ghi nhận).
- Vùng Voronoi chỉ xét khoảng cách Euclid, chưa tính theo mạng lưới đường dây thực tế hay công suất trạm.
- Máy chủ phát triển (`runserver`) chưa phù hợp để triển khai thật.

### 8.3. Hướng phát triển

- **Phân tích mạng lưới (topology):** dựng đồ thị trạm–đường dây (pgRouting / PostGIS Topology) để truy vết nguồn cấp, xác định khu vực mất điện khi một trạm sự cố.
- **Voronoi có trọng số** theo công suất trạm, hoặc vùng phục vụ theo mạng đường dây.
- **Vector tiles** (`ST_AsMVT`) để hiển thị hàng trăm nghìn trạm phân phối.
- Kết nối dữ liệu đo thật (SCADA/IoT) qua WebSocket thay cho mô phỏng.
- Triển khai thực tế với Gunicorn + Nginx, HTTPS.

---

## 9. TÀI LIỆU THAM KHẢO

1. Django Software Foundation. *GeoDjango documentation*. https://docs.djangoproject.com/en/5.2/ref/contrib/gis/
2. PostGIS Project. *PostGIS 3.4 Manual*. https://postgis.net/docs/
3. MapLibre. *MapLibre GL JS documentation*. https://maplibre.org/maplibre-gl-js/docs/
4. OpenStreetMap Wiki. *Power networks / Tag:power=substation*. https://wiki.openstreetmap.org/wiki/Tag:power%3Dsubstation
5. OpenStreetMap Wiki. *Overpass API*. https://wiki.openstreetmap.org/wiki/Overpass_API
6. GDAL. *OSM — OpenStreetMap XML and PBF driver*. https://gdal.org/drivers/vector/osm.html
7. Open Geospatial Consortium. *Simple Feature Access — Part 1: Common Architecture*.
8. Guttman, A. (1984). *R-trees: A Dynamic Index Structure for Spatial Searching*. ACM SIGMOD.
9. Okabe, A., Boots, B., Sugihara, K., Chiu, S. N. (2000). *Spatial Tessellations: Concepts and Applications of Voronoi Diagrams*. Wiley.
10. Django REST Framework GIS. https://github.com/openwisp/django-rest-framework-gis

---

*Phụ lục: mã nguồn đầy đủ, hướng dẫn cài đặt và kịch bản demo nằm trong thư mục dự án (`README.md`, `docs/KICH_BAN_DEMO.md`).*
