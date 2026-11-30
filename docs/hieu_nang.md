# Đo hiệu năng chỉ mục không gian GiST

Số điểm thử nghiệm: **200.000** điểm ngẫu nhiên trong khung bao Hà Nội; mỗi truy vấn chạy 5 lần, lấy thời gian trung vị (EXPLAIN ANALYZE).

| Truy vấn | Không chỉ mục (ms) | Kế hoạch | Có chỉ mục GiST (ms) | Kế hoạch | Nhanh hơn |
|---|---:|---|---:|---|---:|
| Lọc theo khung nhìn (bbox, toán tử &&) | 52.90 | Seq Scan | 0.891 | Bitmap Heap Scan | ×59 |
| Trong bán kính 1 km (ST_DWithin trên geography) | 356.95 | Seq Scan | 0.400 | Bitmap Heap Scan | ×892 |
| 5 điểm gần nhất (KNN, toán tử <->) | 126.39 | Seq Scan | 0.147 | Index Scan | ×860 |
| Điểm trong đa giác (ST_Within) | 115.21 | Seq Scan | 4.165 | Bitmap Heap Scan | ×28 |
