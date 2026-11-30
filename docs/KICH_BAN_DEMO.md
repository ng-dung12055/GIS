# Kịch bản demo (7–10 phút)

## Chuẩn bị (trước giờ trình bày)

```bash
docker compose --profile demo up -d       # web + db + bộ mô phỏng thời gian thực
docker compose exec web python manage.py import_osm --reset   # dữ liệu sạch, đúng số liệu trong báo cáo
```

- Mở sẵn 2 tab: http://localhost:8000/ (chưa đăng nhập) và http://localhost:8000/admin/.
- Kiểm tra mạng (bản đồ nền tải từ Internet). Nếu mạng yếu, chọn nền "OpenStreetMap".
- Dừng bộ mô phỏng trước khi đến bước 6 nếu muốn số liệu đứng yên: `docker compose stop simulator`.

## Trình tự

| # | Thời lượng | Thao tác | Ý chính cần nói |
|---|---|---|---|
| 1 | 1′ | Mở trang chủ, giới thiệu bố cục | 3 lớp Client–Server–DB; dữ liệu thật từ OSM: 103 trạm, 403 đường dây, 126 phường/xã |
| 2 | 1′ | Rê chuột và bấm một trạm (ví dụ gõ "thuong tin" vào ô tìm kiếm) | Popup lấy từ `properties` của GeoJSON; phường/xã được tính bằng `ST_Contains`, không lưu sẵn |
| 3 | 1′ | Tắt/bật trạng thái ở chú giải, lọc công suất, bật Gom cụm, Bản đồ nhiệt, đổi nền vệ tinh | Biểu thức `match` tô màu; bản đồ nhiệt có trọng số theo công suất |
| 4 | 2′ | Tab **Phân tích**: (a) *Trạm gần nhất*, bấm vào Hồ Gươm, rồi bật "chỉ trạm Bình thường"; (b) *Trong bán kính* 3 km; (c) *Khoanh vùng* bằng vài cú bấm rồi bấm đúp | KNN `<->` dùng chỉ mục GiST; khoảng cách trắc địa trên ellipsoid WGS-84 (kiểu geography), không đo bằng "độ" |
| 5 | 1′30″ | Bản đồ chuyên đề "Mật độ trạm"; sau đó Voronoi "theo diện tích", bấm vào một vùng lớn ở ngoại thành | Spatial join + GROUP BY; Voronoi phủ kín đúng diện tích Hà Nội (3.354 km²), mật độ công suất kVA/km² |
| 6 | 1′ | Đăng nhập `vanhanh / vanhanh123`, bật "Tự động cập nhật", đổi trạng thái trong popup | Phân quyền: vận hành sửa được trạng thái nhưng không thêm/xóa; thông báo thời gian thực từ bộ mô phỏng |
| 7 | 1′ | Đăng nhập `admin`: bấm "Thêm trạm trên bản đồ", đặt trạm mới; vào admin kéo điểm trên bản đồ | CRUD có hình học; mã trạm tự sinh; phường/xã tự xác định |
| 8 | 30″ | Tab **Thống kê**: biểu đồ, bảng quá hạn; bấm *Shapefile* rồi mở bằng QGIS (nếu có) | Xuất 4 định dạng chuẩn bằng GDAL |
| 9 | 30″ | Mở `docs/hieu_nang.md` hoặc slide bảng hiệu năng | GiST nhanh hơn 28–890 lần trên 200.000 điểm; 37 kiểm thử tự động |

## Câu hỏi có thể gặp

**Vì sao lưu SRID 4326 mà không lưu VN-2000?**
4326 là chuẩn của OSM, GPS và thư viện web, nên không cần chuyển đổi khi hiển thị. Khi đo đạc, hệ thống dùng geography (ellipsoid) hoặc chiếu sang UTM 48N, nên vẫn chính xác. Kiểm chứng: diện tích Hà Nội lệch 0,2% so với số liệu chính thức.

**Geometry khác geography thế nào?**
Geometry tính trên mặt phẳng, theo đơn vị của hệ tọa độ (ở đây là độ). Geography tính trên ellipsoid, đơn vị là mét, chính xác hơn nhưng tốn chi phí hơn. Vì vậy hệ thống tạo thêm chỉ mục GiST trên biểu thức `toa_do::geography`.

**KNN hoạt động thế nào?**
Toán tử `<->` duyệt cây R-tree (GiST) theo khoảng cách tăng dần, dừng khi đủ K kết quả. Không phải tính khoảng cách tới mọi điểm (kế hoạch thực thi là *Index Scan*).

**Vì sao chỉ 62/126 phường/xã có trạm?**
OSM chủ yếu ghi nhận trạm truyền tải 110–500 kV. Trạm phân phối 22/0,4 kV (hàng chục nghìn trạm) hầu như chưa được vẽ, và dữ liệu lưới điện thật không công khai. Đây là hạn chế đã nêu trong báo cáo.

**Voronoi có ý nghĩa gì với lưới điện?**
Đây là xấp xỉ vùng phục vụ theo nguyên tắc "trạm gần nhất". Thực tế còn phụ thuộc vào đường dây và công suất, nên hướng phát triển là Voronoi có trọng số hoặc phân tích theo mạng (pgRouting).

**Dữ liệu ranh giới lấy thế nào?**
Trên OSM, ranh giới là relation gồm nhiều way. Hệ thống dùng driver OSM của GDAL (`ogr2ogr`) để ghép thành MultiPolygon, rồi `ST_MakeValid` để sửa hình học lỗi.
