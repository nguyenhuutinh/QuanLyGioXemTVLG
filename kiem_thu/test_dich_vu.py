import http.client
import json
import logging
import os
import socket
import stat
import tempfile
import threading
import unittest
from datetime import datetime

from gioxem.danh_thuc import gui_wol, mac_tu_arp
from gioxem.dich_vu import DichVu, doc_json, ghi_json  # noqa: E402
from gioxem.trang import mo_trang, trong_nha
from gioxem.tv import TV
from kiem_thu.tv_gia import TVGia

logging.disable(logging.CRITICAL)
SANG_T6 = datetime(2026, 12, 25, 9, 0).timestamp()


class Nen(unittest.TestCase):
    def setUp(self):
        self.gia = TVGia()
        self.addCleanup(self.gia.dong)
        self.thu_muc = tempfile.mkdtemp()
        self.ghi("ket_noi.json", {"ip": "127.0.0.1", "khoa": "khoa-that"})
        self.ghi("cau_hinh.json", {"pin": "482913", "cong_web": 0})
        self.t = SANG_T6
        self.dv = self.mo()

    def ghi(self, ten, d):
        with open(os.path.join(self.thu_muc, ten), "w") as f:
            f.write(d if isinstance(d, str) else json.dumps(d))

    def mo(self):
        def tao_tv(ip, khoa):
            return TV(ip, khoa, cong_wss=self.gia.cong_wss, cong_ws=self.gia.cong_ws, cho=1)
        dv = DichVu(self.thu_muc, tao_tv=tao_tv, gio=lambda: self.t)
        self.addCleanup(dv.dong)
        return dv

    def troi(self, giay, buoc=3):
        het = self.t + giay
        while self.t < het:
            self.t += buoc
            self.dv.vong(buoc)


class TestDichVu(Nen):
    def test_han_muc_3_phut_bao_roi_tat_that(self):
        self.ghi("cau_hinh.json", {"pin": "482913", "phut_ngay_thuong": 3})
        self.dv = self.mo()
        self.troi(177)
        self.assertEqual(self.gia.lenh_tat, 0)
        self.assertEqual([b[:10] for b in self.gia.thong_bao], ["Còn 3 phút", "Còn 1 phút"])
        self.troi(18)
        self.assertEqual(self.gia.lenh_tat, 1)
        self.assertIn("Hết giờ", self.gia.thong_bao[-1])

    def test_bat_lai_van_bi_tat_trong_15_giay(self):
        self.ghi("cau_hinh.json", {"pin": "482913", "phut_ngay_thuong": 3})
        self.dv = self.mo()
        self.troi(195)
        self.troi(60)
        self.gia.state = "Active"
        self.troi(15)
        self.assertEqual(self.gia.lenh_tat, 2)

    def test_nhieu_luong_luu_cung_luc_thi_so_gio_khong_hong(self):
        """Trang điều khiển và vòng chạy nền cùng ghi: file luôn đọc được, không sót file tạm."""
        duong, loi = os.path.join(self.thu_muc, "so_gio.json"), []

        def ghi(n):
            try:
                for _ in range(60):
                    ghi_json(duong, {"theo_app": {"app%d" % i: i for i in range(n)}})
                    doc_json(duong)
            except Exception as e:
                loi.append(e)
        cac_luong = [threading.Thread(target=ghi, args=(n,)) for n in (1, 40, 400)]
        for x in cac_luong:
            x.start()
        for x in cac_luong:
            x.join()
        self.assertEqual(loi, [])
        self.assertEqual([x for x in os.listdir(self.thu_muc) if x.endswith(".tam")], [])

    def test_so_xuat_ra_la_ban_sao(self):
        self.troi(6)
        d = self.dv.luat.xuat()
        self.troi(6)
        self.assertNotEqual(d["theo_app"], self.dv.luat.theo_app)

    def test_mac_khoi_dong_lai_khong_duoc_xem_lai_tu_dau(self):
        self.troi(1200)
        self.dv.dong()
        self.dv = self.mo()
        self.assertAlmostEqual(self.dv.trang_thai()["con_lai"], 2400, delta=15)

    def test_mat_dien_dot_ngot_mat_khong_qua_15_giay(self):
        self.troi(1200)
        self.assertAlmostEqual(self.mo().trang_thai()["con_lai"], 2400, delta=15)

    def test_sua_file_cau_hinh_thi_nhan_ngay(self):
        self.troi(60)
        self.ghi("cau_hinh.json", {"pin": "482913", "phut_ngay_thuong": 90})
        self.troi(3)
        self.assertAlmostEqual(self.dv.trang_thai()["con_lai"], 89 * 60, delta=5)

    def test_sua_sai_file_cau_hinh_thi_giu_muc_cu(self):
        for hong in ('{"pin": ', '{"pin":"482913","phut_ngay_thuong":-5}', "[]"):
            self.ghi("cau_hinh.json", hong)
            self.troi(3)
            self.assertAlmostEqual(self.dv.trang_thai()["con_lai"], 3600, delta=15)
            self.assertTrue(self.dv.trang_thai()["loi_cau_hinh"])

    def test_rot_mang_thi_khong_chet_va_khong_tru_gio(self):
        self.troi(30)
        self.gia.im_lang = True
        self.troi(6)
        self.assertEqual(self.dv.trang_thai()["tv"], "khong_thay")
        self.gia.im_lang = False
        self.troi(3)
        self.assertEqual(self.dv.trang_thai()["tv"], "dang_xem")
        self.assertAlmostEqual(self.dv.trang_thai()["con_lai"], 3600 - 33, delta=4)

    def test_mat_ghep_noi_thi_khong_hien_bang_hoi_lien_tuc(self):
        self.gia.key = "khoa-moi"
        self.gia.dong_y = False
        self.troi(45)
        self.assertEqual(self.dv.trang_thai()["tv"], "chua_ghep")
        self.assertLessEqual(self.gia.hien_bang_hoi, 1)

    def test_tat_ngay(self):
        self.dv.lenh("tat")
        self.troi(3)
        self.assertEqual(self.gia.lenh_tat, 1)

    def test_tat_ngay_huy_luon_che_do_nguoi_lon(self):
        self.dv.lenh("nguoi_lon")
        self.dv.lenh("tat")
        self.assertFalse(self.dv.trang_thai()["nguoi_lon_con"])

    def test_them_30_va_nguoi_lon(self):
        self.dv.lenh("them30")
        self.assertEqual(self.dv.trang_thai()["con_lai"], 90 * 60)
        self.troi(3)
        self.assertIn("30 phút", self.gia.thong_bao[0])
        self.dv.lenh("nguoi_lon")
        self.assertEqual(self.dv.trang_thai()["nguoi_lon_con"], 3 * 3600)
        self.dv.lenh("het_nguoi_lon")
        self.assertEqual(self.dv.trang_thai()["nguoi_lon_con"], 0)

    def test_dat_ngay_15_phut(self):
        self.troi(60)
        self.dv.lenh("dat", 15)
        self.assertEqual(self.dv.trang_thai()["con_lai"], 900)
        self.troi(3)
        self.assertEqual([b for b in self.gia.thong_bao if "15" in b], ["Còn 15 phút xem TV."])

    def test_dat_so_phut_vo_ly_thi_tu_choi(self):
        for phut in (0, -5, 601, "15", None, 1.5, True):
            with self.assertRaises(ValueError, msg=repr(phut)):
                self.dv.lenh("dat", phut)
        self.assertEqual(self.dv.trang_thai()["con_lai"], 3600)

    def test_lenh_la(self):
        with self.assertRaises(ValueError):
            self.dv.lenh("xoa_het")

    def test_khoi_dong_lai_luc_tv_tat_van_hien_ten_app(self):
        self.gia.ten_them = {"app.hoc.toan": "Học Toán"}
        for app in ("app.hoc.toan", "com.webos.app.home", "com.webos.app.hdmi4", "youtube.leanback.v4"):
            self.gia.app = app
            self.troi(60)
        self.dv.dong()
        self.dv = self.mo()      # chưa chạy vòng nào, tức là chưa hỏi được TV
        self.assertEqual(sorted(a for a, _ in self.dv.trang_thai()["theo_app"]),
                         ["HDMI4", "Học Toán", "Màn hình chính", "YouTube"])

    def test_ten_app_hien_tren_trang(self):
        self.troi(60)
        self.assertEqual(self.dv.trang_thai()["theo_app"], [["YouTube", 60]])

    def test_file_chi_chu_may_doc_duoc(self):
        self.troi(30)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.thu_muc, "so_gio.json")).st_mode), 0o600)

    def doi_ip(self, ds, **noi):
        """TV cũ ở 127.0.0.9 biến mất; tv thật ở 127.0.0.1; 127.0.0.2 là TV LG khác."""
        khac = TVGia(khoa="khoa-khac", dong_y=False)
        self.addCleanup(khac.dong)
        self.ghi("ket_noi.json", dict({"ip": "127.0.0.9", "khoa": "khoa-that"}, **noi))
        cong = {"127.0.0.1": (self.gia.cong_wss, self.gia.cong_ws), "127.0.0.2": (khac.cong_wss, khac.cong_ws)}
        self.dv = DichVu(self.thu_muc, gio=lambda: self.t,
                         tao_tv=lambda ip, khoa: TV(ip, khoa, *cong.get(ip, (9, 9)), cho=1))
        self.addCleanup(self.dv.dong)
        self.dv.tim = lambda: ds
        return khac

    def test_tv_doi_ip_thi_tu_tim_lai(self):
        self.doi_ip(["127.0.0.2", "127.0.0.1"])
        self.troi(330)
        self.assertEqual(self.dv.trang_thai()["tv"], "dang_xem")
        with open(os.path.join(self.thu_muc, "ket_noi.json")) as f:
            self.assertEqual(json.load(f)["ip"], "127.0.0.1")

    def test_rut_day_mang_thi_chuyen_sang_dia_chi_wifi_da_biet(self):
        self.doi_ip([], ips=["127.0.0.9", "127.0.0.1"])
        self.troi(75)
        self.assertEqual(self.dv.trang_thai()["tv"], "dang_xem")

    def test_khong_lam_phien_tv_lg_khac_trong_nha(self):
        khac = self.doi_ip(["127.0.0.2"])
        self.troi(3600, buoc=10)
        self.assertLessEqual(khac.hien_bang_hoi, 1)

    def test_tv_tat_ca_ngay_thi_do_mang_thua_thoi(self):
        goi = []
        self.dv.tim = lambda: goi.append(1) or []
        self.gia.im_lang = True
        self.dv.tv.cho = 0.02
        self.troi(3600, buoc=6)
        self.assertGreaterEqual(len(goi), 6)
        self.assertLessEqual(len(goi), 12)


class TestBatTV(Nen):
    def setUp(self):
        super().setUp()
        self.goi = []
        self.dv.gui_wol = lambda macs, ip: self.goi.append((sorted(macs), ip))

    def tat_tv(self):
        self.troi(3)
        self.gia.state = "Active Standby"
        self.troi(3)

    def test_hoc_dia_chi_mang_luc_tv_bat_va_nho_qua_lan_khoi_dong(self):
        self.troi(3)
        with open(os.path.join(self.thu_muc, "ket_noi.json")) as f:
            self.assertEqual(json.load(f)["macs"], ["aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02"])

    def test_bam_bat_thi_gui_tin_hieu_cho_toi_khi_tv_len(self):
        self.tat_tv()
        self.dv.lenh("bat")
        self.assertEqual(self.dv.trang_thai()["dang_bat"], "dang_bat")
        self.troi(9)
        self.assertEqual(self.goi[0], (["aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02"], "127.0.0.1"))
        self.gia.state = "Active"
        self.troi(3)
        n = len(self.goi)
        self.assertEqual(self.dv.trang_thai()["dang_bat"], "")
        self.troi(30)
        self.assertEqual(len(self.goi), n)

    def test_tv_khong_len_thi_bao_chu_khong_gui_mai(self):
        self.tat_tv()
        self.dv.lenh("bat")
        self.troi(120)
        self.assertEqual(self.dv.trang_thai()["dang_bat"], "khong_len")
        n = len(self.goi)
        self.assertLessEqual(n, 22)
        self.troi(60)
        self.assertEqual(len(self.goi), n)

    def test_dang_het_gio_thi_khong_bat(self):
        self.ghi("cau_hinh.json", {"pin": "482913", "phut_ngay_thuong": 1})
        self.troi(90)
        self.troi(30)
        with self.assertRaises(ValueError) as e:
            self.dv.lenh("bat")
        self.assertIn("Hết giờ", str(e.exception))
        self.dv.lenh("dat", 15)
        self.dv.lenh("bat")

    def test_chua_biet_dia_chi_thi_noi_ro(self):
        with self.assertRaises(ValueError) as e:
            self.dv.lenh("bat")
        self.assertIn("remote", str(e.exception))

    def test_bam_tat_thi_thoi_danh_thuc(self):
        self.tat_tv()
        self.dv.lenh("bat")
        self.assertEqual(len(self.goi), 1, "phải gửi ngay lúc bấm, không chờ vòng sau")
        self.dv.lenh("tat")
        self.troi(9)
        self.assertEqual(len(self.goi), 1)

    def test_bam_tat_luc_tv_da_tat_thi_bat_len_khong_bi_tat_lai(self):
        self.tat_tv()
        self.dv.lenh("tat")
        self.troi(6)
        self.dv.lenh("bat")
        self.gia.state = "Active"
        self.troi(9)
        self.assertEqual(self.dv.trang_thai()["tv"], "dang_xem")

    def test_man_hinh_cho_thi_trang_van_de_nut_tat(self):
        self.troi(3)
        self.assertTrue(self.dv.trang_thai()["tv_bat"])
        self.gia.state = "Screen Saver"
        self.troi(3)
        self.assertTrue(self.dv.trang_thai()["tv_bat"])
        self.gia.state = "Active Standby"
        self.troi(3)
        self.assertFalse(self.dv.trang_thai()["tv_bat"])


class TestTinHieuDanhThuc(unittest.TestCase):
    def test_goi_tin_dung_dang(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(("127.0.0.1", 0))
        s.settimeout(2)
        self.addCleanup(s.close)
        gui_wol(["aa:bb:cc:00:00:01"], dich=[s.getsockname()])
        self.assertEqual(s.recv(200), b"\xff" * 6 + bytes.fromhex("aabbcc000001") * 16)

    def test_doc_bang_arp_cua_mac_bi_bo_so_0(self):
        text = "? (192.168.1.50) at a:bb:c:0:0:1 on en0 ifscope [ethernet]\n"
        self.assertEqual(mac_tu_arp(text), "0a:bb:0c:00:00:01")
        self.assertIsNone(mac_tu_arp("? (192.168.1.50) at (incomplete) on en0 ifscope [ethernet]"))
        self.assertIsNone(mac_tu_arp("192.168.1.50 (192.168.1.50) -- no entry"))

    def test_mang_loi_thi_khong_chet(self):
        gui_wol(["aa:bb:cc:00:00:01"], dich=[("255.255.255.255.1", 9)])


class TestTrang(Nen):
    def setUp(self):
        super().setUp()
        self.sv = mo_trang(self.dv, ("127.0.0.1", 0))
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()
        self.addCleanup(self.sv.server_close)
        self.addCleanup(self.sv.shutdown)

    def goi(self, cach, duong, than=None, cookie=None, tin=True):
        c = http.client.HTTPConnection(*self.sv.server_address, timeout=5)
        dau = {"Content-Type": "application/json"}
        if tin:
            dau["X-Gio-Xem"] = "1"
        if cookie:
            dau["Cookie"] = cookie
        c.request(cach, duong, json.dumps(than) if than is not None else None, dau)
        r = c.getresponse()
        text = r.read().decode()
        c.close()
        return r.status, text, (r.getheader("Set-Cookie") or "")

    def vao(self):
        ma, _, ck = self.goi("POST", "/vao", {"pin": "482913"})
        self.assertEqual(ma, 200)
        self.assertIn("HttpOnly", ck)
        self.assertIn("SameSite=Strict", ck)
        return ck.split(";")[0]

    def test_khong_co_pin_thi_khong_lam_duoc_gi(self):
        self.assertEqual(self.goi("GET", "/trang-thai")[0], 401)
        self.assertEqual(self.goi("POST", "/lenh", {"lenh": "them30"})[0], 401)
        self.assertEqual(self.goi("GET", "/trang-thai", cookie="gioxem=99999999999.abc")[0], 401)
        self.assertEqual(self.dv.trang_thai()["con_lai"], 3600)

    def test_dung_pin_thi_bam_duoc(self):
        ck = self.vao()
        ma, text, _ = self.goi("POST", "/lenh", {"lenh": "them30"}, ck)
        self.assertEqual((ma, json.loads(text)["con_lai"]), (200, 5400))

    def test_dat_ngay_qua_trang(self):
        ck = self.vao()
        ma, text, _ = self.goi("POST", "/lenh", {"lenh": "dat", "phut": 15}, ck)
        self.assertEqual((ma, json.loads(text)["con_lai"]), (200, 900))
        self.assertEqual(self.goi("POST", "/lenh", {"lenh": "dat", "phut": 9999}, ck)[0], 400)
        self.assertEqual(self.goi("POST", "/lenh", {"lenh": "dat"}, ck)[0], 400)

    def test_con_do_pin_5_lan_thi_bi_khoa(self):
        for _ in range(5):
            self.assertEqual(self.goi("POST", "/vao", {"pin": "000000"})[0], 403)
        self.assertEqual(self.goi("POST", "/vao", {"pin": "482913"})[0], 429)
        self.t += 601
        self.assertEqual(self.goi("POST", "/vao", {"pin": "482913"})[0], 200)

    def test_doi_pin_thi_may_cu_phai_nhap_lai(self):
        ck = self.vao()
        self.ghi("cau_hinh.json", {"pin": "111222"})
        self.troi(3)
        self.assertEqual(self.goi("GET", "/trang-thai", cookie=ck)[0], 401)

    def test_trang_web_khac_khong_gui_lenh_ho_duoc(self):
        ck = self.vao()
        self.assertEqual(self.goi("POST", "/lenh", {"lenh": "them30"}, ck, tin=False)[0], 403)

    def test_khong_lo_pin(self):
        ck = self.vao()
        for duong in ("/", "/trang-thai"):
            text = self.goi("GET", duong, cookie=ck)[1]
            self.assertNotIn("482913", text)
            self.assertNotIn("khoa-that", text)

    def test_du_lieu_rac_khong_lam_chet(self):
        ck = self.vao()
        for than in ([], {"lenh": 5}, {"lenh": "xoa"}, "x"):
            self.assertEqual(self.goi("POST", "/lenh", than, ck)[0], 400)
        self.assertEqual(self.goi("POST", "/vao", {"pin": 482913})[0], 403)
        self.assertEqual(self.goi("GET", "/khong-co")[0], 404)
        self.assertEqual(self.goi("GET", "/../cau_hinh.json")[0], 404)

    def test_chi_nhan_may_trong_nha(self):
        for ip in ("192.168.1.5", "10.0.0.2", "127.0.0.1", "::ffff:192.168.1.5", "fe80::1%en0"):
            self.assertTrue(trong_nha(ip), ip)
        for ip in ("8.8.8.8", "2001:4860::8888", "rac"):
            self.assertFalse(trong_nha(ip), ip)


if __name__ == "__main__":
    unittest.main()
