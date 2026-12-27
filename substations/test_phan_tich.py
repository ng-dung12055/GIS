"""Kiểm thử phân tích không gian, xuất dữ liệu, phân quyền và các lệnh quản trị."""
import datetime as dt
import io
import json
import math
import random
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import MultiPolygon, Polygon
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from .management.commands.mo_phong_van_hanh import buoc_mo_phong
from .models import DonViHanhChinh, DuongDay, LichSuBaoTri, TramBienAp, TrangThai
from .tests import tao_tram

# Độ dài 0,01° kinh tuyến tại vĩ độ 21° trên ellipsoid WGS-84 (m)
# = 0,01 × (111132,92 − 559,82·cos2φ + 1,175·cos4φ)
DO_DAI_001_DO_VI_21 = 0.01 * (111132.92 - 559.82 * math.cos(math.radians(42)) + 1.175 * math.cos(math.radians(84)))


def hop(lon0, lat0, lon1, lat1):
    return MultiPolygon(Polygon.from_bbox((lon0, lat0, lon1, lat1)), srid=4326)


class JsonMixin:
    def get_json(self, url, ma=200):
        res = self.client.get(url, HTTP_ACCEPT="application/json")
        self.assertEqual(res.status_code, ma, res.content[:500])
        return res.json()


class GanNhatTest(JsonMixin, TestCase):
    def setUp(self):
        self.bac = tao_tram("BAC", 105.85, 21.04)                      # 0,01° về phía Bắc
        self.dong = tao_tram("DONG", 105.87, 21.03, TrangThai.OVERLOAD)  # ~2,08 km phía Đông
        self.xa = tao_tram("XA", 106.10, 21.30)

    def test_khoang_cach_trac_dia_va_thu_tu(self):
        d = self.get_json("/api/phan-tich/gan-nhat/?lon=105.85&lat=21.03&k=2")
        f = d["tram"]["features"]
        self.assertEqual([x["properties"]["ma_tram"] for x in f], ["BAC", "DONG"])
        # Khoảng cách tính trên ellipsoid phải khớp công thức độ dài cung kinh tuyến (sai số < 2 m)
        self.assertAlmostEqual(f[0]["properties"]["khoang_cach_m"], DO_DAI_001_DO_VI_21, delta=2)
        self.assertAlmostEqual(f[0]["properties"]["phuong_vi"], 0, delta=0.5)   # hướng Bắc
        self.assertAlmostEqual(f[1]["properties"]["phuong_vi"], 90, delta=0.5)  # hướng Đông

    def test_loc_trang_thai(self):
        d = self.get_json("/api/phan-tich/gan-nhat/?lon=105.87&lat=21.03&k=1&trang_thai=NORMAL")
        self.assertEqual(d["tram"]["features"][0]["properties"]["ma_tram"], "BAC")

    def test_tham_so_sai(self):
        self.get_json("/api/phan-tich/gan-nhat/?lon=200&lat=21", ma=400)
        self.get_json("/api/phan-tich/gan-nhat/?lon=105&lat=21&trang_thai=XYZ", ma=400)
        self.get_json("/api/phan-tich/gan-nhat/?lon=105&lat=21&k=0", ma=400)


class BanKinhTest(JsonMixin, TestCase):
    def test_trong_ban_kinh_va_vung_dem(self):
        tao_tram("GAN", 105.85, 21.04)   # ~1,1 km
        tao_tram("XA", 105.85, 21.06)    # ~3,3 km
        d = self.get_json("/api/phan-tich/ban-kinh/?lon=105.85&lat=21.03&r=2000")
        self.assertEqual([f["properties"]["ma_tram"] for f in d["tram"]["features"]], ["GAN"])
        self.assertEqual(d["tom_tat"]["so_tram"], 1)
        # Diện tích vùng đệm xấp xỉ πr² (đa giác 64 cạnh, sai số < 1%)
        vung = Polygon(*[c for c in d["vung_dem"]["coordinates"]], srid=4326)
        dien_tich = vung.transform(32648, clone=True).area
        self.assertAlmostEqual(dien_tich / (math.pi * 2000 ** 2), 1, delta=0.01)


class TrongVungTest(TestCase):
    URL = "/api/phan-tich/trong-vung/"

    def post(self, body, ma=200):
        res = self.client.post(self.URL, body, content_type="application/json")
        self.assertEqual(res.status_code, ma, res.content[:500])
        return res.json()

    def test_diem_trong_da_giac(self):
        tao_tram("TRONG", 105.85, 21.03)
        tao_tram("NGOAI", 105.95, 21.03)
        d = self.post({"geometry": json.loads(Polygon.from_bbox((105.80, 21.00, 105.90, 21.06)).json)})
        self.assertEqual([f["properties"]["ma_tram"] for f in d["tram"]["features"]], ["TRONG"])
        self.assertGreater(d["dien_tich_km2"], 60)  # ~10,4 km × 6,7 km

    def test_da_giac_tu_cat_duoc_sua(self):
        # Hình "nơ bướm" tự cắt -> make_valid thay vì lỗi 500
        no_buom = {"type": "Polygon", "coordinates": [[[105.8, 21.0], [105.9, 21.1], [105.9, 21.0], [105.8, 21.1], [105.8, 21.0]]]}
        self.post({"geometry": no_buom})

    def test_hinh_khong_hop_le(self):
        self.post({"geometry": {"type": "Point", "coordinates": [105.8, 21.0]}}, ma=400)
        self.post({"geometry": {"type": "Polygon", "coordinates": "abc"}}, ma=400)


class TheoDonViVaVoronoiTest(JsonMixin, TestCase):
    def setUp(self):
        DonViHanhChinh.objects.create(ten="Thành phố Thử", cap_hanh_chinh=4, osm_id="r/1",
                                      ranh_gioi=hop(105.80, 21.00, 105.90, 21.10))
        DonViHanhChinh.objects.create(ten="Phường Tây", cap_hanh_chinh=6, osm_id="r/2",
                                      ranh_gioi=hop(105.80, 21.00, 105.85, 21.10))
        DonViHanhChinh.objects.create(ten="Phường Đông", cap_hanh_chinh=6, osm_id="r/3",
                                      ranh_gioi=hop(105.85, 21.00, 105.90, 21.10))
        tao_tram("T1", 105.82, 21.03, TrangThai.OVERLOAD, 1000)
        tao_tram("T2", 105.83, 21.07, TrangThai.NORMAL, 500)
        tao_tram("D1", 105.88, 21.05, TrangThai.NORMAL, 250)

    def test_thong_ke_theo_don_vi(self):
        d = self.get_json("/api/phan-tich/theo-don-vi/")
        p = {f["properties"]["ten"]: f["properties"] for f in d["features"]}
        self.assertEqual((p["Phường Tây"]["so_tram"], p["Phường Tây"]["so_qua_tai"], p["Phường Tây"]["tong_cong_suat"]), (2, 1, 1500))
        self.assertEqual(p["Phường Đông"]["so_tram"], 1)
        self.assertGreater(p["Phường Tây"]["dien_tich_km2"], 50)
        self.assertIn(d["features"][0]["geometry"]["type"], ("Polygon", "MultiPolygon"))

    def test_ten_phuong_trong_api_tram(self):
        d = self.get_json("/api/tram/")
        self.assertEqual({f["properties"]["ma_tram"]: f["properties"]["don_vi_hanh_chinh"] for f in d["features"]},
                         {"T1": "Phường Tây", "T2": "Phường Tây", "D1": "Phường Đông"})

    def test_voronoi_phu_kin_ranh_gioi(self):
        d = self.get_json("/api/phan-tich/voronoi/")
        self.assertEqual(len(d["features"]), 3)
        tong = sum(f["properties"]["dien_tich_km2"] for f in d["features"])
        thanh_pho = DonViHanhChinh.objects.get(cap_hanh_chinh=4).ranh_gioi.transform(32648, clone=True).area / 1e6
        self.assertAlmostEqual(tong / thanh_pho, 1, delta=0.01)
        # Mỗi vùng chứa đúng trạm sinh ra nó
        for f in d["features"]:
            tram = TramBienAp.objects.get(id=f["properties"]["tram_id"])
            from django.contrib.gis.geos import GEOSGeometry
            self.assertTrue(GEOSGeometry(json.dumps(f["geometry"])).contains(tram.toa_do))

    def test_voronoi_khi_thieu_ranh_gioi(self):
        DonViHanhChinh.objects.filter(cap_hanh_chinh=4).delete()
        self.get_json("/api/phan-tich/voronoi/", ma=409)


class VungTapTrungTest(JsonMixin, TestCase):
    URL = "/api/phan-tich/vung-tap-trung/"

    def test_khop_bao_cao(self):
        """Nạp 103 trạm thật: 6 vùng, 116,25 km², chứa 58 trạm như trong báo cáo."""
        call_command("import_osm", stdout=io.StringIO())
        p = [f["properties"] for f in self.get_json(self.URL)["features"]]
        self.assertEqual([x["so_tram"] for x in p], [2, 8, 19, 25, 2, 2])
        self.assertAlmostEqual(sum(x["dien_tich_km2"] for x in p), 116.25, places=2)

    def test_dem_theo_du_lieu_hien_tai(self):
        # Chưa có trạm nào -> 0; thêm một trạm quá tải vào vùng 4 -> đếm được ngay
        self.assertEqual(sum(f["properties"]["so_tram"] for f in self.get_json(self.URL)["features"]), 0)
        tao_tram("V-4", 105.8387, 21.0282, TrangThai.OVERLOAD, 500)
        vung = {f["id"]: f["properties"] for f in self.get_json(self.URL)["features"]}
        self.assertEqual((vung[4]["so_tram"], vung[4]["so_qua_tai"], vung[4]["tong_cong_suat"]), (1, 1, 500))


class XuatDuLieuTest(TestCase):
    def setUp(self):
        tao_tram("X-1", 105.85, 21.03, TrangThai.NORMAL, 630, "Trạm Hoàn Kiếm")
        tao_tram("X-2", 105.80, 21.00, TrangThai.OVERLOAD)

    def tai(self, dinh_dang, them=""):
        res = self.client.get(f"/api/tram/xuat/?dinh_dang={dinh_dang}{them}")
        self.assertEqual(res.status_code, 200, res.content[:300])
        self.assertIn("attachment", res["Content-Disposition"])
        return res.content

    def test_geojson_theo_bo_loc(self):
        d = json.loads(self.tai("geojson", "&trang_thai=OVERLOAD"))
        self.assertEqual([f["properties"]["ma_tram"] for f in d["features"]], ["X-2"])

    def test_csv(self):
        noi_dung = self.tai("csv").decode("utf-8-sig")
        self.assertIn("Mã trạm", noi_dung.splitlines()[0])
        self.assertIn("POINT(105.85 21.03)", noi_dung)
        self.assertIn("Trạm Hoàn Kiếm", noi_dung)

    def test_kml(self):
        goc = ElementTree.fromstring(self.tai("kml"))
        self.assertEqual(len(goc.findall(".//{http://www.opengis.net/kml/2.2}Placemark")), 2)

    def test_shapefile(self):
        z = zipfile.ZipFile(io.BytesIO(self.tai("shp")))
        duoi = {Path(n).suffix for n in z.namelist()}
        self.assertTrue({".shp", ".shx", ".dbf", ".prj"} <= duoi)

    def test_dinh_dang_sai(self):
        self.assertEqual(self.client.get("/api/tram/xuat/?dinh_dang=pdf").status_code, 400)


class BaoTriVaPhanQuyenTest(JsonMixin, TestCase):
    def setUp(self):
        call_command("tao_vai_tro", stdout=io.StringIO())
        self.tram = tao_tram("Q-1", 105.85, 21.03)
        self.tram.ngay_bao_tri = timezone.localdate() - dt.timedelta(days=400)
        self.tram.save()
        tao_tram("Q-2", 105.86, 21.03).__class__.objects.filter(ma_tram="Q-2").update(
            ngay_bao_tri=timezone.localdate() - dt.timedelta(days=10))

    def test_qua_han_bao_tri(self):
        d = self.get_json("/api/tram/?qua_han=true")
        self.assertEqual([f["properties"]["ma_tram"] for f in d["features"]], ["Q-1"])
        self.assertTrue(d["features"][0]["properties"]["qua_han_bao_tri"])
        self.assertEqual(d["features"][0]["properties"]["so_ngay_tu_bao_tri"], 400)
        self.assertEqual(self.get_json("/api/tram/thong-ke/")["qua_han_bao_tri"], 1)

    def test_nhan_vien_van_hanh(self):
        self.client.login(username="vanhanh", password="vanhanh123")
        url = f"/api/tram/{self.tram.id}/"
        res = self.client.patch(url, {"trang_thai": "OVERLOAD"}, content_type="application/json")
        self.assertEqual(res.status_code, 200, res.content)
        self.tram.refresh_from_db()
        self.assertEqual(self.tram.trang_thai, TrangThai.OVERLOAD)
        # Không được thêm / xóa trạm
        self.assertEqual(self.client.delete(url).status_code, 403)
        moi = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [105.8, 21.0]},
               "properties": {"ma_tram": "N", "ten_tram": "N", "cong_suat": 1, "trang_thai": "NORMAL", "ngay_bao_tri": "2026-01-01"}}
        self.assertEqual(self.client.post("/api/tram/", moi, content_type="application/json").status_code, 403)
        # Giao diện: có sửa nhanh nhưng không có nút thêm trạm
        trang = self.client.get("/").content.decode()
        self.assertIn("quyenSua: true", trang)
        self.assertNotIn('id="btn-them-tram"', trang)

    def test_khach_khong_duoc_sua(self):
        res = self.client.patch(f"/api/tram/{self.tram.id}/", {"trang_thai": "OVERLOAD"}, content_type="application/json")
        self.assertEqual(res.status_code, 403)

    def test_quan_tri_thay_nut_them(self):
        get_user_model().objects.create_superuser("qt", password="matkhau123")
        self.client.login(username="qt", password="matkhau123")
        self.assertIn('id="btn-them-tram"', self.client.get("/").content.decode())


class LenhQuanTriTest(TestCase):
    def test_mo_phong_van_hanh(self):
        bao_tri = tao_tram("M-1", 105.85, 21.03, TrangThai.MAINTENANCE)
        thay_doi = buoc_mo_phong(random.Random(0), 1)
        self.assertEqual(len(thay_doi), 1)
        _, cu, moi = thay_doi[0]
        self.assertEqual((cu, moi), (TrangThai.MAINTENANCE, TrangThai.NORMAL))
        bao_tri.refresh_from_db()
        self.assertEqual(bao_tri.ngay_bao_tri, timezone.localdate())
        self.assertTrue(LichSuBaoTri.objects.filter(tram=bao_tri).exists())

    def test_import_duong_day(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "l.json"
            f.write_text(json.dumps({"elements": [
                {"type": "way", "id": 1, "tags": {"power": "line", "voltage": "220000", "name": "Tuyến A"},
                 "geometry": [{"lat": 21.0, "lon": 105.8}, {"lat": 21.0, "lon": 105.81}]},
                {"type": "way", "id": 2, "tags": {"power": "tower"}, "geometry": []},
            ]}), encoding="utf-8")
            call_command("import_duong_day", file=str(f), stdout=io.StringIO())
        d = DuongDay.objects.get()
        self.assertEqual((d.ten, d.dien_ap_kv, d.tuyen.num_points), ("Tuyến A", 220, 2))
        km = self.client.get("/api/duong-day/thong-ke/", HTTP_ACCEPT="application/json").json()[0]["chieu_dai_km"]
        self.assertAlmostEqual(km, 1.04, delta=0.01)  # 0,01° kinh độ tại vĩ độ 21° ≈ 1,04 km

    def test_do_hieu_nang(self):
        out = io.StringIO()
        call_command("do_hieu_nang", so_diem=2000, so_lan=1, khong_ghi_file=True, stdout=out)
        self.assertIn("| Truy vấn |", out.getvalue())
        self.assertIn("KNN", out.getvalue())
