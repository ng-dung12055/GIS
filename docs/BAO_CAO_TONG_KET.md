# Báo cáo tổng kết đồ án môn học GIS

Ngày 30/11/2026 · Bản Word: [BAO_CAO_TONG_KET.docx](BAO_CAO_TONG_KET.docx)

Đồ án đã hoàn thành một hệ thống WebGIS chạy được bằng một lệnh, quản lý 103 trạm biến áp thật của Hà Nội, có 5 công cụ phân tích không gian và 37 kiểm thử tự động đều đạt.

## Thông tin chung

| Mục | Nội dung |
| --- | --- |
| Môn học | [Tên môn học, ví dụ: Hệ thống Thông tin Địa lý (GIS)] |
| Giảng viên hướng dẫn | TS. Đào Nam Anh |
| Sinh viên thực hiện | [Họ và tên — MSSV — Lớp] |
| Đề tài | Xây dựng hệ thống WebGIS tra cứu và quản lý thông tin mạng lưới trạm biến áp sử dụng GeoDjango và MapLibre GL JS |
| Phạm vi | Thành phố Hà Nội: 3.359 km², 126 phường/xã sau sắp xếp đơn vị hành chính năm 2025 |
| Sản phẩm | Mã nguồn, báo cáo chi tiết ([BAO_CAO.md](BAO_CAO.md)), kịch bản demo, 13 ảnh minh họa |

## Tóm tắt kết quả

Sản phẩm vượt phạm vi đề cương ban đầu (hiển thị, popup, trang quản trị): đã bổ sung phân tích không gian, cập nhật thời gian thực, phân quyền và xuất dữ liệu. Mọi kết quả được kiểm chứng bằng số liệu.

| Chỉ số | Kết quả |
| --- | --- |
| Dữ liệu thật từ OpenStreetMap | 103 trạm (Point), 403 tuyến đường dây dài khoảng 1.348 km (LineString), 127 ranh giới hành chính (MultiPolygon) |
| Công cụ phân tích không gian | 5: trạm gần nhất, bán kính, khoanh vùng, bản đồ chuyên đề theo phường/xã, vùng phục vụ Voronoi |
| Kiểm thử tự động | 37/37 đạt, chạy trên PostGIS thật |
| Độ chính xác đo đạc | Khoảng cách sai số dưới 2 m; diện tích Hà Nội 3.352 km² so với 3.359 km² chính thức (lệch 0,2%) |
| Hiệu năng chỉ mục GiST | Nhanh hơn 28 đến 892 lần trên 200.000 điểm thử nghiệm |
| Thời gian phản hồi API | Dưới 0,25 giây với dữ liệu hiện tại |
| Quy mô mã nguồn | Khoảng 4.500 dòng Python, JavaScript, HTML, CSS |

## Mục tiêu và mức độ hoàn thành

Cả 3 mục tiêu trong đề cương đều hoàn thành; 4 nhóm tính năng bổ sung được thực hiện thêm để thể hiện rõ năng lực phân tích GIS.

| Mục tiêu | Nguồn | Kết quả |
| --- | --- | --- |
| Hiển thị bản đồ nền và phân bố trạm (Point) | Đề cương | Hoàn thành; thêm đường dây (LineString), ranh giới (Polygon), 3 bản đồ nền không cần token |
| Tra cứu thuộc tính bằng Click, Hover | Đề cương | Hoàn thành; popup có lịch sử bảo trì, tên phường/xã; tìm kiếm không dấu |
| Giao diện quản trị thêm/sửa/xóa | Đề cương | Hoàn thành; bản đồ kéo điểm, sửa hàng loạt, thêm trạm ngay trên bản đồ |
| Phân tích không gian | Bổ sung | 5 công cụ, viết bằng SQL PostGIS tường minh |
| Trạng thái theo thời gian thực | Bổ sung | Tự cập nhật 10 giây/lần, thông báo trạm đổi trạng thái, bộ mô phỏng vận hành |
| Phân quyền | Bổ sung | 3 vai trò: khách, nhân viên vận hành, quản trị dữ liệu |
| Thống kê và xuất dữ liệu | Bổ sung | Biểu đồ, bảng quá hạn bảo trì; xuất GeoJSON, CSV, KML, Shapefile |

## Công nghệ và kiến trúc hệ thống

Hệ thống theo mô hình 3 lớp, toàn bộ mã nguồn mở: PostgreSQL 16 + PostGIS 3.4, GeoDjango 5.2 (Python 3.12, GDAL 3.10) và MapLibre GL JS 5. Cả hệ thống khởi động bằng một lệnh `docker compose up --build`.

![Sơ đồ kiến trúc hệ thống](hinh/00-so-do-kien-truc.png)

Trình duyệt chỉ trao đổi JSON với API; mọi phép phân tích không gian chạy trong PostGIS qua `spatial.py`, nên dùng được chỉ mục GiST.

## Dữ liệu sử dụng và xử lý

Vị trí và hình học là dữ liệu thật từ OpenStreetMap (giấy phép ODbL); thông số vận hành là dữ liệu mô phỏng vì dữ liệu lưới điện thật không công khai.

| Dữ liệu | Nguồn | Số lượng | Xử lý chính |
| --- | --- | --- | --- |
| Trạm biến áp | OSM power=substation, qua Overpass API | 103 trạm | Trạm vẽ dạng vùng được lấy tâm làm điểm; chuẩn hóa cấp điện áp; lọc tên lỗi |
| Đường dây điện | OSM power=line, minor_line, cable | 403 tuyến | Chiều dài đo bằng ST_Length trên geography |
| Ranh giới hành chính | OSM admin_level 4 và 6 | 1 thành phố, 126 phường/xã | Ghép đa giác bằng GDAL ogr2ogr, sửa hình học lỗi bằng ST_MakeValid |
| Thông số vận hành | Sinh ngẫu nhiên có seed cố định | 103 trạm, 265 bản ghi bảo trì | Công suất theo cấp điện áp; tỉ lệ trạng thái 75/15/10% |

Hệ quy chiếu lưu trữ là WGS-84 (EPSG:4326). Mọi phép đo khoảng cách, diện tích thực hiện trên kiểu geography (ellipsoid) hoặc sau khi chiếu sang UTM 48N (EPSG:32648).

## Chức năng đã xây dựng

Giao diện chia 3 tab (Bản đồ, Phân tích, Thống kê) và một trang quản trị riêng.

- **Bản đồ và tra cứu:** trạm tô màu theo trạng thái (Bình thường, Quá tải, Đang bảo trì); tooltip khi rê chuột; popup thông tin và lịch sử bảo trì; tìm kiếm không dấu theo mã, tên trạm hoặc phường/xã.
- **Lớp hiển thị:** gom cụm, bản đồ nhiệt theo công suất, vòng cảnh báo trạm quá hạn bảo trì, đường dây theo cấp điện áp, ranh giới phường/xã; 3 bản đồ nền với nhãn tiếng Việt.
- **Lọc dữ liệu:** theo trạng thái, loại trạm, công suất, trạm quá hạn bảo trì.
- **Quản lý dữ liệu:** thêm trạm bằng cách bấm lên bản đồ; sửa nhanh trạng thái trong popup; trang quản trị có bản đồ kéo điểm và thao tác hàng loạt.
- **Thời gian thực:** tự tải lại 10 giây/lần, thông báo và đánh dấu viền tím các trạm vừa đổi trạng thái.
- **Thống kê:** KPI, biểu đồ theo trạng thái và loại trạm, top 10 phường/xã, bảng trạm quá hạn bảo trì.
- **Xuất dữ liệu:** GeoJSON, CSV, KML, Shapefile, theo đúng bộ lọc đang áp dụng.
- **Phân quyền:** khách chỉ xem và phân tích; nhân viên vận hành sửa được trạng thái; quản trị viên toàn quyền.
- **Chia sẻ trạng thái bản đồ qua URL:** ví dụ mở sẵn kết quả tìm trạm gần nhất hoặc bản đồ chuyên đề.

## Phân tích không gian tiêu biểu

Năm công cụ trả lời các câu hỏi vận hành lưới điện mà bảng tính thông thường không trả lời được.

| Công cụ | Câu hỏi trả lời | Kỹ thuật PostGIS | Kết quả mẫu |
| --- | --- | --- | --- |
| Trạm gần nhất (KNN) | Trạm nào gần sự cố nhất để chuyển tải? | Toán tử `<->` + chỉ mục GiST, ST_Distance, ST_Azimuth | Điểm ở Phường Ô Chợ Dừa: trạm gần nhất cách 427 m, hướng Tây Bắc |
| Trong bán kính | Quanh khu vực có bao nhiêu trạm, bao nhiêu quá tải? | ST_DWithin, ST_Buffer trên geography | Bán kính 3 km quanh Phường Cửa Nam: 16 trạm, 3 quá tải, 219,6 MVA |
| Khoanh vùng | Trong vùng tôi vẽ có những trạm nào? | ST_Within, ST_MakeValid, ST_Area | Vùng 25 km² ở trung tâm: 15 trạm |
| Bản đồ chuyên đề theo phường/xã | Phường/xã nào dày, nào thiếu trạm? | Nối không gian ST_Contains + GROUP BY | 62/126 phường/xã có trạm; mật độ cao nhất ở Đống Đa (145,5 trạm/100 km²) |
| Vùng phục vụ Voronoi | Mỗi trạm phục vụ khu vực nào, rộng bao nhiêu? | ST_VoronoiPolygons, ST_Intersection | 103 vùng, trung vị 11,4 km²; vùng lớn nhất 338 km² ở ngoại thành |

Nhận xét: trạm tập trung ở lõi đô thị; 64 phường/xã ngoại thành (khoảng 1.923 km²) chưa có trạm nào trên OSM. Điều này phản ánh mật độ phụ tải và cả mức độ thiếu dữ liệu OSM ở ngoại thành.

## Kiểm thử, kiểm chứng và hiệu năng

37/37 kiểm thử tự động đạt, và các phép kiểm chứng chéo cho thấy dữ liệu, phép đo đều nhất quán.

**Kiểm thử tự động** bao phủ xử lý dữ liệu OSM, API, độ chính xác trắc địa, 5 phép phân tích, 4 định dạng xuất, phân quyền và các lệnh quản trị. Giao diện được kiểm tra thêm bằng trình duyệt headless với thao tác bấm, vẽ đa giác, thêm trạm và tìm kiếm thật.

| Kiểm chứng | Kết quả |
| --- | --- |
| Khoảng cách KNN so với công thức độ dài cung kinh tuyến tại vĩ độ 21° | Sai số dưới 2 m |
| Diện tích vùng đệm so với πr² | Sai số dưới 1% |
| Diện tích Hà Nội (UTM 48N) so với số liệu chính thức | 3.352 so với 3.359 km² (lệch 0,2%) |
| Trạm nằm trong ranh giới thành phố | 103/103 |
| Tổng diện tích 103 vùng Voronoi | 3.353,9 km², bằng diện tích thành phố |

**Hiệu năng chỉ mục GiST** (200.000 điểm ngẫu nhiên, trung vị 5 lần chạy, đo bằng EXPLAIN ANALYZE):

| Truy vấn | Không chỉ mục (ms) | Có GiST (ms) | Nhanh hơn |
| --- | --- | --- | --- |
| Trong bán kính 1 km (ST_DWithin geography) | 356,95 | 0,400 | ×892 |
| 5 điểm gần nhất (KNN) | 126,39 | 0,147 | ×860 |
| Lọc theo khung nhìn (&&) | 52,90 | 0,891 | ×59 |
| Điểm trong đa giác (ST_Within) | 115,21 | 4,165 | ×28 |

## Khó khăn gặp phải và cách giải quyết

Phần lớn khó khăn nằm ở môi trường cài đặt và ở chất lượng, định dạng dữ liệu mở, không phải ở phần lập trình.

| Khó khăn | Cách giải quyết |
| --- | --- |
| Cài GDAL/GEOS cho GeoDjango trên Windows dễ lỗi | Chạy toàn bộ trong Docker (Debian, GDAL 3.10), khởi động bằng một lệnh |
| Mapbox GL JS bản mới cần token và tính phí | Dùng MapLibre GL JS và bản đồ nền OpenFreeMap, không cần token |
| Máy chủ Overpass thường quá tải (lỗi 502/504) | Thử lại qua nhiều máy chủ dự phòng; lưu sẵn dữ liệu nguồn để chạy không cần mạng |
| Ranh giới OSM là các đoạn rời, sai thứ tự với yêu cầu của GDAL | Sắp xếp lại tệp, ghép đa giác bằng ogr2ogr, sửa hình học lỗi |
| Sắp xếp đơn vị hành chính 2025 (bỏ cấp huyện) | Dùng ranh giới 126 phường/xã mới |
| Đo trên tọa độ "độ" cho kết quả sai | Dùng kiểu geography và phép chiếu UTM 48N; kiểm chứng bằng kiểm thử |
| Truy vấn geography không dùng được chỉ mục geometry | Tạo chỉ mục GiST trên biểu thức toa_do::geography |
| Dữ liệu OSM thiếu: 41 trạm không có điện áp, nhiều trạm không tên | Đặt tên theo mã, xếp loại "Khác / chưa rõ" thay vì phỏng đoán |

## Bài học kinh nghiệm

Bài học lớn nhất: trong GIS, "chạy được" chưa đủ, kết quả phải được kiểm chứng bằng số liệu độc lập.

1. **Hệ quy chiếu quyết định độ đúng.** Lưu WGS-84 là thuận tiện, nhưng mọi phép đo phải chuyển sang geography hoặc hệ phẳng phù hợp.
2. **Chỉ mục không gian là bắt buộc.** Cùng một truy vấn, có hay không có GiST chênh nhau tới gần 900 lần; chỉ mục phải khớp với biểu thức truy vấn.
3. **Quan hệ không gian nên tính khi truy vấn.** Phường/xã của trạm lấy bằng ST_Contains nên luôn đúng khi trạm bị di chuyển.
4. **Dữ liệu mở cần làm sạch và ghi rõ hạn chế.** Không phỏng đoán giá trị thiếu; ghi nguồn và thời điểm lấy dữ liệu.
5. **Đóng gói môi trường từ đầu.** Docker giúp hệ thống chạy giống nhau trên mọi máy, tránh lỗi thư viện không gian.
6. **Trình bày bản đồ cũng là một kỹ năng.** Màu trạng thái luôn kèm nhãn chữ; thang màu một sắc độ cho bản đồ chuyên đề; phân lớp phải phù hợp với dạng dữ liệu.

## Hạn chế và hướng phát triển

Hạn chế chính là dữ liệu: thông số vận hành là mô phỏng, và OSM chủ yếu chỉ có trạm truyền tải 110–500 kV.

**Hạn chế**

- Thiếu trạm phân phối 22/0,4 kV; 64/126 phường/xã chưa có trạm trên OSM.
- Vùng Voronoi chỉ xét khoảng cách, chưa tính theo đường dây thực tế hay công suất trạm.
- Máy chủ phát triển (runserver) chưa phù hợp để triển khai thật.

**Hướng phát triển**

- Phân tích mạng lưới (pgRouting, PostGIS Topology) để truy vết nguồn cấp và xác định khu vực mất điện khi một trạm sự cố.
- Voronoi có trọng số theo công suất trạm.
- Vector tiles (ST_AsMVT) để hiển thị hàng trăm nghìn trạm phân phối.
- Kết nối dữ liệu đo thật (SCADA, IoT) qua WebSocket thay cho mô phỏng.
- Triển khai với Gunicorn, Nginx và HTTPS.

## Kết luận

Đồ án đã đạt và vượt mục tiêu đề ra: một hệ thống WebGIS hoàn chỉnh, mã nguồn mở, trên dữ liệu thật của Hà Nội. Hệ thống vận dụng trực tiếp các kiến thức cốt lõi của môn học: mô hình vector (điểm, đường, vùng), hệ quy chiếu và phép chiếu, đo đạc trắc địa, quan hệ topology, chỉ mục không gian và bản đồ chuyên đề.

Kết quả được kiểm chứng định lượng bằng 37 kiểm thử tự động và thí nghiệm đo hiệu năng. Nền tảng này có thể mở rộng sang phân tích mạng lưới điện và kết nối dữ liệu vận hành thật.
