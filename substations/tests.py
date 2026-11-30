"""Kiểm thử tự động. Chạy: docker compose run --rm web python manage.py test"""
import datetime as dt
import json
import random
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.contrib.gis.geos import Point
from django.core.management import call_command
from django.test import TestCase

from .mock import sinh_thuoc_tinh
from .models import LichSuBaoTri, LoaiTram, NguonDuLieu, TramBienAp, TrangThai
from .osm import doc_dien_ap_kv, lay_toa_do, xac_dinh_loai, xac_dinh_ten


def tao_tram(ma, lon, lat, trang_thai=TrangThai.NORMAL, cong_suat=630, ten=None):
    return TramBienAp.objects.create(
        ma_tram=ma, ten_tram=ten or f"Trạm {ma}", cong_suat=cong_suat,
        trang_thai=trang_thai, ngay_bao_tri=dt.date(2026, 1, 1),
        toa_do=Point(lon, lat, srid=4326),
    )


class XuLyDuLieuOSMTest(TestCase):
    def test_doc_dien_ap(self):
        self.assertEqual(doc_dien_ap_kv("500000;220000;110000"), 500)
        self.assertEqual(doc_dien_ap_kv("110"), 110)
        self.assertIsNone(doc_dien_ap_kv(None))
        self.assertIsNone(doc_dien_ap_kv("unknown"))

    def test_lay_toa_do_node_va_way(self):
        self.assertEqual(lay_toa_do({"lat": 21.0, "lon": 105.8}), (105.8, 21.0))
        self.assertEqual(lay_toa_do({"center": {"lat": 21.1, "lon": 105.9}}), (105.9, 21.1))
        self.assertIsNone(lay_toa_do({"type": "relation"}))

    def test_xac_dinh_loai_va_ten(self):
        self.assertEqual(xac_dinh_loai({"substation": "transmission"}, None), LoaiTram.TRANSMISSION)
        self.assertEqual(xac_dinh_loai({}, 22), LoaiTram.DISTRIBUTION)
        self.assertEqual(xac_dinh_loai({}, None), LoaiTram.OTHER)
        self.assertEqual(xac_dinh_ten({"ref": "E1.25"}), "Trạm E1.25")
        self.assertIsNone(xac_dinh_ten({}))

    def test_mock_on_dinh_theo_seed(self):
        hom_nay = dt.date(2026, 6, 1)
        a = sinh_thuoc_tinh(random.Random(1), 110, LoaiTram.TRANSMISSION, hom_nay)
        b = sinh_thuoc_tinh(random.Random(1), 110, LoaiTram.TRANSMISSION, hom_nay)
        self.assertEqual(a, b)
        self.assertGreaterEqual(a["cong_suat"], 25_000)  # trạm 110 kV phải có công suất cỡ MVA


class ImportOSMTest(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = Path(self.tmp.name) / "osm.json"
        self.file.write_text(json.dumps({"elements": [
            {"type": "node", "id": 1, "lat": 21.02, "lon": 105.85,
             "tags": {"power": "substation", "name": "Trạm A", "voltage": "110000"}},
            {"type": "way", "id": 2, "center": {"lat": 21.05, "lon": 105.80},
             "tags": {"power": "substation", "substation": "minor_distribution"}},
            {"type": "relation", "id": 3, "tags": {"power": "substation"}},  # không có tọa độ
        ]}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_import_va_import_lai(self):
        call_command("import_osm", file=str(self.file), stdout=open(self.tmp.name + "/log", "w"))
        self.assertEqual(TramBienAp.objects.count(), 2)
        a = TramBienAp.objects.get(osm_id="node/1")
        self.assertEqual(a.ten_tram, "Trạm A")
        self.assertEqual(a.dien_ap_kv, 110)
        self.assertEqual(a.nguon_du_lieu, NguonDuLieu.OSM)
        self.assertAlmostEqual(a.toa_do.x, 105.85)
        self.assertTrue(LichSuBaoTri.objects.filter(tram=a).exists())

        # Người quản trị sửa trạng thái -> import lại không được ghi đè thuộc tính vận hành
        a.trang_thai = TrangThai.OVERLOAD
        a.save()
        call_command("import_osm", file=str(self.file), stdout=open(self.tmp.name + "/log", "w"))
        self.assertEqual(TramBienAp.objects.count(), 2)
        a.refresh_from_db()
        self.assertEqual(a.trang_thai, TrangThai.OVERLOAD)

    def test_if_empty(self):
        tao_tram("X-1", 105.8, 21.0)
        call_command("import_osm", file=str(self.file), if_empty=True, stdout=open(self.tmp.name + "/log", "w"))
        self.assertEqual(TramBienAp.objects.count(), 1)


class ImportRanhGioiTest(TestCase):
    def test_import_polygon_thanh_multipolygon(self):
        from .models import DonViHanhChinh

        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "b.geojson"
            f.write_text(json.dumps({"type": "FeatureCollection", "features": [{
                "type": "Feature",
                "properties": {"name": "Phường Thử", "admin_level": "6", "osm_id": "99"},
                "geometry": {"type": "Polygon", "coordinates": [[
                    [105.8, 21.0], [105.9, 21.0], [105.9, 21.1], [105.8, 21.1], [105.8, 21.0]
                ]]},
            }]}), encoding="utf-8")
            call_command("import_boundaries", file=str(f), stdout=open(Path(tmp) / "log", "w"))

        dv = DonViHanhChinh.objects.get(osm_id="relation/99")
        self.assertEqual(dv.ranh_gioi.geom_type, "MultiPolygon")
        tao_tram("T-IN", 105.85, 21.05)
        tao_tram("T-OUT", 106.2, 21.05)
        # Truy vấn không gian: trạm nằm trong ranh giới (ST_Within)
        trong = TramBienAp.objects.filter(toa_do__within=dv.ranh_gioi)
        self.assertEqual([t.ma_tram for t in trong], ["T-IN"])


class APITest(TestCase):
    URL = "/api/tram/"

    def setUp(self):
        tao_tram("T-1", 105.85, 21.03, TrangThai.NORMAL, 630, "Trạm Hoàn Kiếm")
        tao_tram("T-2", 105.78, 21.00, TrangThai.OVERLOAD, 63_000, "Trạm 110kV Hà Đông")
        tao_tram("T-3", 105.95, 21.10, TrangThai.MAINTENANCE, 250)

    def get(self, url):
        res = self.client.get(url, HTTP_ACCEPT="application/json")
        self.assertEqual(res.status_code, 200)
        return res.json()

    def test_tra_ve_geojson(self):
        d = self.get(self.URL)
        self.assertEqual(d["type"], "FeatureCollection")
        self.assertEqual(len(d["features"]), 3)
        f = d["features"][0]
        self.assertEqual(f["geometry"]["type"], "Point")
        self.assertEqual(f["geometry"]["coordinates"], [105.85, 21.03])
        self.assertEqual(f["properties"]["trang_thai_hien_thi"], "Bình thường")

    def test_loc_thuoc_tinh(self):
        self.assertEqual(len(self.get(self.URL + "?trang_thai=OVERLOAD,MAINTENANCE")["features"]), 2)
        self.assertEqual(len(self.get(self.URL + "?cong_suat_min=1000")["features"]), 1)
        self.assertEqual(len(self.get(self.URL + "?q=hà đông")["features"]), 1)

    def test_loc_khung_nhin_bbox(self):
        d = self.get(self.URL + "?in_bbox=105.80,21.01,105.90,21.05")
        self.assertEqual([f["properties"]["ma_tram"] for f in d["features"]], ["T-1"])

    def test_thong_ke(self):
        d = self.get(self.URL + "thong-ke/")
        self.assertEqual(d["tong_so"], 3)
        self.assertEqual({r["ma"]: r["so_luong"] for r in d["theo_trang_thai"]},
                         {"NORMAL": 1, "OVERLOAD": 1, "MAINTENANCE": 1})

    def test_khach_khong_duoc_ghi(self):
        res = self.client.post(self.URL, {}, content_type="application/json")
        self.assertEqual(res.status_code, 403)

    def test_quan_tri_tao_tram_bang_geojson(self):
        admin = get_user_model().objects.create_superuser("qt", password="matkhau123")
        self.client.force_login(admin)
        res = self.client.post(self.URL, {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [105.83, 21.02]},
            "properties": {"ma_tram": "T-NEW", "ten_tram": "Trạm mới", "cong_suat": 400,
                           "trang_thai": "NORMAL", "ngay_bao_tri": "2026-11-01"},
        }, content_type="application/json")
        self.assertEqual(res.status_code, 201, res.content)
        self.assertEqual(TramBienAp.objects.get(ma_tram="T-NEW").toa_do.srid, 4326)


class TrangBanDoTest(TestCase):
    def test_trang_chu(self):
        res = self.client.get("/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "maplibre-gl")
