# 🎓 CẨM NANG TRÌNH BÀY ĐỒ ÁN GIS & TRẢ LỜI PHẢN BIỆN TRƯỚC GIẢNG VIÊN
**Đề tài:** Quản lý và Phân tích Không gian Mạng lưới Trạm Biến áp Hà Nội trên Jupyter Notebook  
**Giảng viên hướng dẫn:** TS. Đào Nam Anh

---

## 1. Cấu trúc thư mục `jupyter_notebooks/` (Thuần Jupyter 100% — Không có file `.py` ẩn)

Khi trình bày với thầy, bạn chỉ cần mở thư mục `jupyter_notebooks/`. Toàn bộ hệ thống được chia thành **5 file Jupyter Notebook độc lập theo đúng 5 phần của luồng hệ thống** (mỗi cell code chỉ chứa 1 thuật toán và đã được comment giải thích từng dòng):

```text
jupyter_notebooks/
├── 00_CAM_NANG_TRINH_BAY_VA_TRA_LOI_THAY.md                   <-- Tờ cẩm nang này (đọc trước khi trình bày)
│
├── Phan_1_Tien_Xu_Ly_OSM_Va_Mo_Hinh_Vector.ipynb              <-- Bước 1: Làm sạch dữ liệu OSM, Mô hình Vector & Sinh dữ liệu vận hành
├── Phan_2_He_Quy_Chieu_Trac_Dia_Va_Chi_Muc_RTree.ipynb        <-- Bước 2: Đo đạc Trắc địa WGS-84, Chỉ mục R-Tree, Nối không gian & Bộ lọc
├── Phan_3_Phan_Tich_Cuc_Bo_KNN_BanKinh_KhoanhVung.ipynb       <-- Bước 3: Phân tích cục bộ: KNN (<->), Vùng đệm 64 cạnh & Điểm trong Đa giác
├── Phan_4_Quy_Hoach_PhuongXa_Choropleth_Va_Voronoi.ipynb      <-- Bước 4: Quy hoạch TP: Spatial Join 126 Phường/Xã, Phân lớp Quantile & Voronoi
├── Phan_5_Van_Hanh_Markov_Xuat_GIS_Va_Do_Hieu_Nang.ipynb      <-- Bước 5: Đường dây, Xích Markov, Xuất 4 định dạng GIS & Benchmark R-Tree
│
└── ket_qua_xuat_gis/                                          <-- 4 file GIS chuẩn mở được xuất ra khi chạy Phần 5
    ├── tram_bien_ap.geojson
    ├── tram_bien_ap.csv
    ├── tram_bien_ap.kml
    └── tram_bien_ap_shapefile.zip
```

---

## 2. Bảng Tổng hợp Toàn bộ Thuật toán (Đọc nhanh để giải thích cho Thầy)

| Phần / Notebook | Tên Thuật Toán | Thuật toán hoạt động như thế nào? (Bản chất) | Giải quyết phần nào của bài toán? |
|---|---|---|---|
| **Phần 1**<br>(Cell 1.2) | **1. Quy tâm hình học đa giác**<br>*(Polygon Centroid Reduction)* | Trên OSM, 98/103 trạm biến áp vẽ dạng vùng đa giác (`way`), chỉ có 5 trạm là điểm (`node`). Thuật toán lấy tọa độ trực tiếp với `node`, và tính trọng tâm hình học $(x_c, y_c) = \frac{1}{6A}\sum(x_i+x_{i+1})(x_i y_{i+1}-x_{i+1}y_i)$ đối với `way`. | Đồng nhất toàn bộ 103 trạm biến áp về cùng một kiểu **Điểm (`Point`, SRID 4326)** để chạy được thuật toán tìm trạm gần nhất (KNN) và làm tâm sinh đa giác Voronoi. |
| **Phần 1**<br>(Cell 1.3) | **2. Trích xuất Regex & Cây quyết định phân loại trạm**<br>*(Regex & Rule-based Decision Tree)* | Dùng Regex `\d+` tách chuỗi đa cấp điện áp (`"500000;220000"`), lấy $\max$, nếu $\ge 1000$ thì chia $1000$ đổi Volt $\rightarrow$ kV. Sau đó dùng cây luật: ưu tiên thẻ `substation`, nếu khuyết thì suy diễn từ ngưỡng $\ge 110\text{ kV} \rightarrow \text{Truyền tải}$, $< 110\text{ kV} \rightarrow \text{Phân phối}$, thiếu cả hai $\rightarrow \text{Khác}$. Lọc bỏ tên lỗi $< 3$ ký tự (như `"I"`). | Xử lý dữ liệu mở OSM bị hỗn tạp đơn vị (ghi lẫn Volt và kV), thiếu thẻ phân loại trạm và nhiễu tên trạm. |
| **Phần 1**<br>(Cell 1.4) | **3. Sửa lỗi Topology đa giác phẳng**<br>*(`ST_MakeValid` / Planar Graph Repair)* | Kiểm tra `geom.is_valid`. Nếu đa giác có cạnh tự cắt nhau (hình "nơ bướm"), thuật toán tìm giao điểm tự cắt, chèn đỉnh mới để phân rã thành đồ thị phẳng và gom các chu trình kín thành `MultiPolygon` hợp lệ chuẩn OGC. | Chuẩn hóa 127 ranh giới hành chính (1 Thành phố + 126 Phường/Xã), ngăn lỗi sập chương trình (`TopologyException`) khi cắt vùng Voronoi hay nối không gian. |
| **Phần 1**<br>(Cell 1.5) | **4. Sinh dữ liệu bằng PRNG tất định có ràng buộc miền kỹ thuật**<br>*(Seeded PRNG & Domain Sampling)* | Sắp xếp cố định danh sách OSM theo `(type, id)` rồi dùng bộ sinh Mersenne Twister `random.Random(seed=42)`. Lấy mẫu công suất có điều kiện theo cấp điện áp ($220/500\text{ kV} \rightarrow 250–750\text{ MVA}$; $110\text{ kV} \rightarrow 25–126\text{ MVA}$) và lấy mẫu trạng thái theo trọng số xác suất $(75\%, 15\%, 10\%)$. | Giải quyết bài toán bảo mật dữ liệu ngành điện (không công khai tải thực tế), vẫn đảm bảo hợp lý kỹ thuật điện và **tái lập 100% số liệu** trên mọi máy. |
| **Phần 2**<br>(Cell 2.1) | **5. Đo đạc Trắc địa trên mặt cong Ellipsoid WGS-84**<br>*(Karney's Geodesic Algorithm)* | Giải bài toán trắc địa ngược (`GEOD.inv`) và thuận (`GEOD.fwd`) trên mặt cầu dẹt Ellipsoid WGS-84 ($a = 6.378.137\text{ m}, f = 1/298,257$) để tính đường trắc địa ngắn nhất (mét), góc phương vị $[0^\circ, 360^\circ)$ và diện tích mặt cầu ($\text{km}^2$). | Khắc phục sai số khi tính Euclid trực tiếp trên đơn vị "độ" (tại Hà Nội $\varphi \approx 21^\circ\text{N}$, $1^\circ$ kinh độ dài $104\text{ km} \neq 1^\circ$ vĩ độ dài $110,7\text{ km}$). Đảm bảo sai số khoảng cách $< 2\text{ m}$. |
| **Phần 2**<br>(Cell 2.2) | **6. Chỉ mục Không gian R-Tree & Lọc 2 Pha**<br>*(`STRtree` / PostGIS `GiST` — Filter & Refine)* | Bọc mỗi đối tượng hình học trong **Hình chữ nhật bao nhỏ nhất (MBR)** và gom nhóm phân cấp thành cây cân bằng R-Tree. Khi truy vấn: **Pha 1 (Filter)** cắt bỏ các nhánh có MBR không giao nhau trong $O(\log N)$ (từ 126 phường/xã lọc còn 1–3 ứng viên); **Pha 2 (Refine)** mới kiểm tra hình học chính xác trên 1–3 ứng viên đó. | Giảm độ phức tạp truy vấn không gian từ quét toàn bảng $O(N)$ xuống $O(\log N)$, tăng tốc từ hàng chục đến hàng trăm lần. |
| **Phần 2**<br>(Cell 2.2 & 2.3) | **7. Nối Không gian Điểm – Vùng động**<br>*(Dynamic Spatial Join `ST_Contains`)* | Không lưu cột khóa ngoại `phuong_xa_id` cứng trong bảng trạm; dùng cây chỉ mục `rtree_phuong_xa` kết hợp thuật toán **Bắn tia (Ray-Casting)** kiểm tra vị từ `ST_Contains(ranh_gioi, toa_do)` ngay khi truy vấn. | Tự động xác định Phường/Xã cho 103/103 trạm biến áp và cho bất kỳ điểm sự cố nào; khi dời vị trí trạm không bao giờ bị lệch dữ liệu hành chính. |
| **Phần 2**<br>(Cell 2.3) | **8. Tìm kiếm không dấu `Unicode NFD` & Lọc cắt khung nhìn `BBox &&`** | Phân rã chuỗi tiếng Việt sang chuẩn `Unicode NFD` (tách chữ cái gốc và dấu thanh thuộc nhóm `Mn: \u0300-\u036f`), xóa dấu và đổi `đ -> d`. Kết hợp lọc hộp bao khung nhìn trên R-Tree và lọc giao (`AND`) các thuộc tính. | Giúp người vận hành gõ không dấu (`"thuong tin"`, `"dong da"`) vẫn tìm đúng trạm hoặc phường/xã, lọc nhanh trạm quá hạn bảo trì ($>365$ ngày). |
| **Phần 3**<br>(Cell 3.1) | **9. Tìm $K$ Trạm gần nhất (KNN `<->`) & Lượng tử hóa 8 Hướng Phương vị (`ST_Azimuth`)** | Duyệt cây R-Tree theo chiến lược Nhánh – Cận (Branch-and-Bound) tìm $K$ trạm gần điểm sự cố nhất; tính khoảng cách trắc địa và góc phương vị $\theta \in [0^\circ, 360^\circ)$, rồi lượng tử hóa vào 8 quạt hướng la bàn (mỗi quạt rộng $45^\circ$: $\lfloor(\theta + 22.5^\circ)/45^\circ\rfloor \bmod 8$). | **Điều độ ứng cứu sự cố:** Tìm ngay 5 trạm (hoặc 5 trạm đang Bình thường) gần vị trí mất điện nhất kèm khoảng cách và hướng di chuyển để chuyển tải. |
| **Phần 3**<br>(Cell 3.2) | **10. Truy vấn Bán kính (`ST_DWithin`) & Dựng Vùng đệm Trắc địa 64 cạnh (`ST_Buffer`)** | Giải bài toán trắc địa thuận bắn $N = 64$ tia phương vị (`quad_segs=16`, góc bước $5,625^\circ$) đi ra quãng đường $R$ mét trên Ellipsoid WGS-84 để dựng đa giác vùng đệm tròn thực sự trên mặt đất; dùng R-Tree lọc các trạm có khoảng cách $\le R$. | **Đánh giá năng lực cấp điện cục bộ:** Thống kê trong bán kính $3\text{ km}$ quanh một phụ tải trọng điểm có bao nhiêu trạm, tổng công suất bao nhiêu MVA, bao nhiêu trạm quá tải. |
| **Phần 3**<br>(Cell 3.3) | **11. Khoanh vùng Đa giác tự do (`Point-in-Polygon ST_Within` & `ST_MakeValid`)** | Tự động sửa đa giác nếu người dùng vẽ cạnh cắt chéo nhau (`make_valid`), lọc MBR trên R-Tree rồi dùng thuật toán **Bắn tia (Ray-Casting)**: tia bắn từ điểm trạm cắt biên đa giác **số lẻ lần** là nằm trong vùng, **số chẵn lần** là nằm ngoài vùng. | Khảo sát số lượng trạm, diện tích ($\text{km}^2$) và mật độ trạm ($\text{trạm}/100\text{ km}^2$) trong bất kỳ khu vực quy hoạch nào người dùng tự vẽ. |
| **Phần 4**<br>(Cell 4.1) | **12. Gom nhóm 126 Phường/Xã (`LEFT JOIN ST_Contains`), Điểm nhãn nội vùng (`ST_PointOnSurface`) & Đơn giản hóa Douglas-Peucker** | Dùng `LEFT JOIN` để giữ cả 64 phường/xã có $0$ trạm; dùng `representative_point()` (`ST_PointOnSurface`) cắt ngang đa giác đảm bảo 100% nhãn nằm trong đa giác lõm; dùng Douglas-Peucker lược bỏ đỉnh biên lệch $< 20\text{ m}$ bảo toàn topology. | Tổng hợp số trạm, mật độ trạm/$100\text{ km}^2$ và tổng công suất cho toàn bộ 126 Phường/Xã Hà Nội (phát hiện 62 phường có trạm, 64 phường ngoại thành chưa có dữ liệu OSM). |
| **Phần 4**<br>(Cell 4.2) | **13. Phân lớp Thích nghi theo Phân vị có tách lớp 0**<br>*(Zero-inflated Adaptive Quantile)* | Tách riêng các phường/xã có giá trị $= 0$ thành lớp màu xám `#f1f1f1`. Với các giá trị $> 0$, chia theo **Phân vị (Quantile)** thành 5 bậc màu tuần tự (mỗi bậc chứa số phường/xã tương đương), tự chuyển sang tập `unique` nếu trùng ngưỡng. | Vẽ Bản đồ chuyên đề (Choropleth Map) rõ nét, khắc phục hiện tượng dữ liệu tập trung quá dày ở lõi đô thị (Đống Đa $145,5\text{ trạm}/100\text{ km}^2$). |
| **Phần 4**<br>(Cell 4.3) | **14. Phân vùng phục vụ bằng Đa giác Voronoi từ Đối ngẫu Tam giác đạc Delaunay có Cắt biên** | (1) Dựng lưới tam giác Delaunay $O(N \log N)$ từ 103 tâm trạm; (2) Nối tâm các đường tròn ngoại tiếp tam giác kề nhau tạo các cạnh trung trực của đa giác Voronoi; (3) Lấy giao `ST_Intersection` cắt theo biên giới Hà Nội; (4) Tính mật độ công suất $\text{kVA/km}^2$. | **Phân chia vùng phục vụ lý thuyết:** Chia kín $3.353,9\text{ km}^2$ Hà Nội thành 103 vùng phục vụ không chồng lấn, phát hiện các trạm ngoại thành phải gánh vùng quá rộng (tới $338\text{ km}^2$). |
| **Phần 5**<br>(Cell 5.1–5.4) | **15. Đo chiều dài Đường dây (`ST_Length`), Xích Markov rời rạc (`DTMC`), Xuất 4 định dạng GIS & Benchmark R-Tree** | Tính tổng chiều dài trắc địa 403 tuyến đường dây ($1.348,21\text{ km}$); mô phỏng đổi trạng thái trạm theo ma trận Markov $3 \times 3$ kèm trigger bảo trì; xuất `GeoJSON`, `CSV+BOM+WKT`, `KML (aabbggrr)`, `Shapefile (<=10 ký tự)`; kiểm chứng công thức Helmholtz & đo tốc độ R-Tree trên $50.000$ điểm. | Hoàn thiện luồng vận hành, liên thông dữ liệu với QGIS/Excel/Google Earth và chứng minh định lượng độ chính xác & hiệu năng chỉ mục không gian. |

---

## 3. Top 7 Câu hỏi Thầy hay hỏi xoáy & Câu trả lời ngắn gọn, đúng bản chất

1. **Câu hỏi 1: *"Tại sao lưu tọa độ ở hệ WGS-84 (EPSG:4326) mà khi tính khoảng cách, diện tích lại không tính trực tiếp trên tọa độ đó?"***
   * **Trả lời:** Vì `EPSG:4326` là hệ tọa độ địa lý cầu, đơn vị là **độ ($^\circ$)** chứ không phải mét. Do các đường kinh tuyến hội tụ về hai cực nên độ dài $1^\circ$ kinh độ co lại theo $\cos(\text{vĩ độ})$. Tại Hà Nội ($\varphi \approx 21^\circ\text{N}$), $1^\circ$ vĩ độ dài $\approx 110,7\text{ km}$ nhưng $1^\circ$ kinh độ chỉ dài $\approx 104,0\text{ km}$ (chênh nhau $6,5\%$, đã chứng minh trực tiếp ở **Phần 2 - Cell 2.1**). Vì vậy khi đo khoảng cách/diện tích, em phải giải bài toán trắc địa trên mặt cầu dẹt **Ellipsoid WGS-84** (kiểu `geography` trong PostGIS / `pyproj.Geod`) hoặc chiếu sang hệ phẳng **UTM Zone 48N (`EPSG:32648`)**.

2. **Câu hỏi 2: *"Cây chỉ mục không gian R-Tree (GiST) hoạt động như thế nào để tăng tốc truy vấn?"***
   * **Trả lời:** R-Tree không lưu trực tiếp đa giác phức tạp vào nút cây mà bọc mỗi đối tượng bằng một **Hình chữ nhật bao nhỏ nhất (MBR - Minimum Bounding Rectangle)** rồi gom các MBR gần nhau vào các nút cha theo cây cân bằng. Khi truy vấn, nó chạy **2 pha (Filter & Refine)** như em đã minh họa ở **Phần 2 - Cell 2.2**:
     * **Pha 1 (Filter):** Duyệt cây chỉ bằng phép so sánh tọa độ hộp bao MBR, loại bỏ ngay các nhánh không giao nhau trong thời gian $O(\log N)$ (ví dụ từ 126 phường/xã lọc thô chỉ còn 1–2 ứng viên).
     * **Pha 2 (Refine):** Chỉ chạy thuật toán hình học nặng (như Ray-Casting `ST_Contains`) trên 1–2 ứng viên đó.

3. **Câu hỏi 3: *"Làm sao thuật toán biết một điểm trạm biến áp nằm trong hay nằm ngoài một đa giác Phường/Xã (`ST_Contains` / `ST_Within`)?"***
   * **Trả lời:** Sau khi qua bước lọc hộp bao R-Tree, thuật toán kiểm tra Điểm trong Đa giác dùng phương pháp **Bắn tia (Ray-Casting)**: từ điểm trạm bắn một nửa đường thẳng về một phía bất kỳ và đếm số lần tia đó cắt các cạnh biên của đa giác. Nếu cắt **số lẻ lần** ($1, 3, 5\dots$) thì điểm nằm **bên trong** đa giác; nếu cắt **số chẵn lần** ($0, 2, 4\dots$) thì điểm nằm **bên ngoài** đa giác.

4. **Câu hỏi 4: *"Tại sao không lưu luôn cột `phuong_xa_id` vào bảng Trạm biến áp mà lại nối không gian `ST_Contains` mỗi khi truy vấn?"***
   * **Trả lời:** Vì trong GIS, vị trí hình học là nguồn sự thật duy nhất (Single Source of Truth). Nếu lưu cứng khóa ngoại `phuong_xa_id`, khi người quản trị cập nhật lại tọa độ trạm hoặc khi ranh giới hành chính thay đổi (như đợt sắp xếp 126 phường/xã năm 2025), dữ liệu thuộc tính sẽ bị lệch với vị trí thực trên bản đồ. Tính động bằng `ST_Contains` qua chỉ mục R-Tree vừa nhanh (chỉ mất vài phần nghìn giây), vừa đảm bảo luôn chính xác 100%.

5. **Câu hỏi 5: *"Ở Phần 4, tại sao đặt nhãn tên Phường/Xã lại dùng `ST_PointOnSurface` (`representative_point`) mà không dùng trọng tâm `ST_Centroid`?"***
   * **Trả lời:** Vì trọng tâm hình học `ST_Centroid` là trung bình cộng tọa độ nên chỉ đảm bảo nằm bên trong với **đa giác lồi**. Còn thực tế nhiều phường/xã của Hà Nội có hình chữ C, chữ U hoặc chạy dọc bờ sông (đa giác lõm), khiến `ST_Centroid` bị rơi ra ngoài biên giới phường đó (nhãn tên phường này nhảy sang nằm đè lên phường khác). Thuật toán `ST_PointOnSurface` cắt ngang đa giác và lấy trung điểm đoạn giao dài nhất nên **đảm bảo 100% điểm đặt nhãn nằm bên trong đa giác**.

6. **Câu hỏi 6: *"Đa giác Voronoi được dựng bằng thuật toán gì và có ý nghĩa gì trong bài toán trạm biến áp?"***
   * **Trả lời:** Đa giác Voronoi được dựng từ **đồ thị đối ngẫu của lưới Tam giác đạc Delaunay (Delaunay Triangulation)** với độ phức tạp $O(N \log N)$ (**Phần 4 - Cell 4.3**): nối các trạm lân cận thành các tam giác Delaunay sao cho đường tròn ngoại tiếp mỗi tam giác không chứa trạm nào khác, sau đó nối **tâm các đường tròn ngoại tiếp** của các tam giác chung cạnh để tạo thành các cạnh trung trực của ô Voronoi, rồi cắt (`ST_Intersection`) theo biên giới Hà Nội. Mỗi ô Voronoi biểu diễn **vùng phục vụ lý thuyết** gồm mọi vị trí địa lý gần trạm đó nhất, giúp tính được diện tích phục vụ ($\text{km}^2$) và mật độ công suất ($\text{kVA/km}^2$).

7. **Câu hỏi 7: *"Làm sao em biết kết quả tính khoảng cách và diện tích trong bài của em là đúng?"***
   * **Trả lời:** Em đã thực hiện **4 phép kiểm chứng chéo độc lập** ở **Phần 5 - Cell 5.4**:
     1. So sánh khoảng cách $0,01^\circ$ kinh tuyến tại vĩ độ $21^\circ\text{N}$ với **công thức chuỗi Helmholtz** lý thuyết ($1.107,18\text{ m}$), sai số chỉ $< 0,01\text{ m}$.
     2. So sánh diện tích đa giác vùng đệm 64 cạnh bán kính $R=3\text{ km}$ ($28,229\text{ km}^2$) với công thức hình tròn $\pi R^2$ ($28,274\text{ km}^2$), sai số chỉ $0,16\%$.
     3. So sánh diện tích ranh giới Hà Nội khi chiếu sang hệ phẳng **UTM Zone 48N (`EPSG:32648`)** ($3.352\text{ km}^2$) với số liệu công bố chính thức ($3.359\text{ km}^2$), chỉ lệch $0,2\%$.
     4. Kiểm chứng tổng diện tích 103 vùng Voronoi ($3.353,9\text{ km}^2$) bằng đúng diện tích toàn Thành phố Hà Nội (phân hoạch kín, không chồng lấn, không bỏ sót).
