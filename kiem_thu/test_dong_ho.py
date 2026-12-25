import http.client
import http.server
import json
import logging
import os
import socket
import tempfile
import threading
import unittest
import urllib.parse

from gioxem.chon_gio import APP as APP_CHON, BAN, BAN_DONG_HO
from gioxem.dong_ho import APP, cai_lai, cau_noi, gia_han
from gioxem.trang import mo_trang
from kiem_thu.test_dich_vu import Nen

NHA = "com.webos.app.home"
HDMI = "com.webos.app.hdmi4"
YOUTUBE = "youtube.leanback.v4"


class CoDongHo(Nen):
    def setUp(self):
        super().setUp()
        self.ghi("ket_noi.json", {"ip": "127.0.0.1", "ips": ["127.0.0.1"], "khoa": "khoa-that"})
        self.ghi("dong_ho.json", {"token": "A" * 32})
        self.dv = self.mo()
        self.dv.dong_ho.gia_han = lambda token: 999
        self.dv.dong_ho.cai_lai = lambda ip: 4

    def mo_dh(self):
        return [m for m in self.gia.da_mo if m[0] == APP]

    def app_hoi(self, ip="127.0.0.1"):
        return self.dv.dong_ho.app_hoi(ip)


class TestKhoiDong(CoDongHo):
    def test_chua_cai_dong_ho_thi_khong_dung_toi(self):
        os.remove(os.path.join(self.thu_muc, "dong_ho.json"))
        self.gia.app = NHA
        self.troi(120)
        self.assertEqual(self.gia.da_mo, [])

    def test_o_man_hinh_chinh_thi_mo_va_chi_cho_cho_hoi(self):
        self.gia.app = NHA
        self.troi(3)
        (_, tham_so), = self.mo_dh()
        self.assertEqual(tham_so, {"url": "http://127.0.0.1:8787/dong-ho?ma=" + self.dv.ma_app})

    def test_tv_goi_tu_dia_chi_thu_hai_thi_nhan_ra_nho_ma(self):
        """TV cắm dây và bắt Wi-Fi cùng lúc: hỏi giờ từ địa chỉ lạ thì đừng mở lại đồng hồ hoài."""
        self.gia.app = NHA
        for _ in range(40):
            self.troi(3)
            self.dv.dong_ho.app_hoi("192.168.1.99", self.dv.ma_app)
        self.assertEqual(len(self.mo_dh()), 1)
        self.assertEqual(self.dv.trang_thai()["dong_ho"], "chay")

    def test_ma_app_giu_nguyen_khi_khoi_dong_lai(self):
        cu = self.dv.ma_app
        self.assertEqual(self.mo().ma_app, cu)

    def test_dang_xem_youtube_thi_khong_ngat_ngang(self):
        self.gia.app = NHA
        self.gia.kieu_dong_ho = "chua_cai"
        self.troi(60)
        self.gia.kieu_dong_ho, self.gia.app = "noi", YOUTUBE
        self.troi(600)
        self.assertIsNone(self.gia.da_ngat)
        self.assertEqual(self.mo_dh(), [])
        self.gia.app = NHA
        self.troi(60)
        self.assertTrue(self.mo_dh())

    def test_app_con_chay_thi_goi_lai_duoc_ca_khi_dang_xem_youtube(self):
        self.gia.app = NHA
        self.troi(3)
        self.app_hoi()
        self.gia.app = YOUTUBE
        self.troi(90)
        self.assertGreaterEqual(len(self.mo_dh()), 2)
        self.assertIsNone(self.gia.da_ngat)

    def test_chuong_trinh_khoi_dong_lai_giua_luc_xem_youtube_thi_khong_ngat(self):
        self.gia.app = YOUTUBE
        self.troi(60)
        self.assertEqual((self.gia.da_ngat, self.mo_dh()), (None, []))

    def test_tv_that_cam_hoi_app_dang_chay_thi_coi_nhu_khong_chay_va_khong_cai_lai(self):
        goi = []
        self.dv.chon.da_cai, self.dv.chon.ban_dong_ho = BAN, BAN_DONG_HO
        self.dv.dong_ho.cai_lai = lambda ip: goi.append(ip) or 0
        self.gia.app, self.gia.cam_hoi_app = YOUTUBE, True
        self.troi(300)
        self.assertEqual((goi, self.mo_dh()), ([], []))

    def test_app_dang_hoi_deu_thi_khong_goi_lai(self):
        self.gia.app = NHA
        self.troi(3)
        for _ in range(20):
            self.app_hoi()
            self.troi(9)
        self.assertEqual(len(self.mo_dh()), 1)

    def test_may_khac_hoi_khong_tinh_la_dong_ho_dang_chay(self):
        self.gia.app = NHA
        self.troi(3)
        for _ in range(10):
            self.app_hoi("192.168.1.99")
            self.troi(9)
        self.assertGreater(len(self.mo_dh()), 1)

    def test_app_bi_xoa_thi_khong_goi_don_dap(self):
        self.gia.app, self.gia.kieu_dong_ho = NHA, "chua_cai"
        so = []
        goc = self.dv.tv.mo_app
        self.dv.tv.mo_app = lambda *a: so.append(1) or goc(*a)
        self.troi(3600, buoc=10)
        self.assertLessEqual(len(so), 7)
        self.assertEqual(self.dv.trang_thai()["dong_ho"], "chua_chay")


    def test_tv_khong_cho_hoi_app_thi_khong_ghi_nhat_ky_lien_tuc(self):
        self.gia.app, self.gia.kieu_dong_ho = NHA, "chua_cai"
        self.troi(30)
        self.gia.app = YOUTUBE
        self.troi(3600, buoc=10)
        self.assertLessEqual(self.gia.hoi_app, 62)


class TestTuCaiLai(CoDongHo):
    def setUp(self):
        super().setUp()
        self.gia.app, self.gia.kieu_dong_ho = NHA, "chua_cai"
        self.goi = []

    def cai(self, ma, thanh_cong=False):
        def cai_lai(ip):
            self.goi.append(ip)
            if thanh_cong:
                self.gia.kieu_dong_ho = "noi"
            return ma
        self.dv.dong_ho.cai_lai = cai_lai

    def troi_va_cho(self, giay, buoc=3):
        het = self.t + giay
        while self.t < het:
            self.troi(buoc, buoc)
            self.dv.dong_ho.cho_cai_lai()

    def test_con_xoa_app_thi_tu_cai_lai_roi_mo_len(self):
        for kieu in ("chua_cai", "chua_cai_kieu_2"):
            with self.subTest(kieu):
                self.goi.clear()
                self.gia.kieu_dong_ho, self.t = kieu, self.t + 7200
                self.cai(0, thanh_cong=True)
                n = len(self.mo_dh())
                self.troi_va_cho(30)
                self.assertEqual(self.goi, ["127.0.0.1"])
                self.assertGreater(len(self.mo_dh()), n)

    def test_developer_mode_tat_thi_bao_va_khong_thu_don_dap(self):
        self.ghi("cau_hinh.json", {"pin": "482913", "phut_ngay_thuong": 1000})      # để TV không bị tắt giữa bài
        self.cai(3)
        self.troi_va_cho(4 * 3600, buoc=30)
        self.assertIn(len(self.goi), (4, 5))
        self.assertEqual(self.dv.trang_thai()["dong_ho"], "mat_dev")

    def test_truc_trac_thi_thu_lai_moi_phut_vai_lan_roi_thua_ra(self):
        self.cai(4)
        self.troi_va_cho(25 * 60, buoc=15)
        self.assertIn(len(self.goi), (7, 8))
        self.assertEqual(self.dv.trang_thai()["dong_ho"], "chua_chay")

    def test_app_hien_lai_thi_het_bao_mat_dev(self):
        self.cai(3)
        self.troi_va_cho(30)
        self.app_hoi()
        self.assertEqual(self.dv.trang_thai()["dong_ho"], "chay")

    def test_tv_rot_mang_thi_khong_cai(self):
        self.cai(0)
        self.gia.im_lang = True
        self.troi_va_cho(60, buoc=6)
        self.assertEqual(self.goi, [])

    def test_mo_hoai_khong_thay_app_len_tieng_thi_kiem_lai(self):
        self.gia.kieu_dong_ho = "noi"
        self.cai(0)
        self.troi_va_cho(240)
        self.assertEqual(len(self.goi), 1)

    def test_cai_lai_no_loi_thi_viec_dem_gio_van_chay(self):
        def no(ip):
            raise OSError("mất npx")
        self.dv.dong_ho.cai_lai = no
        self.troi_va_cho(60)
        self.assertEqual(self.dv.luat.da_xem, 60)


class TestLenhCaiLai(unittest.TestCase):
    """Chạy cai_lai_dong_ho.sh thật với công cụ LG giả."""
    def setUp(self):
        self.tam = tempfile.mkdtemp()
        self.npx = os.path.join(self.tam, "bin", "npx")
        os.mkdir(os.path.dirname(self.npx))
        self.nk = os.path.join(self.tam, "goi.log")
        self.ds = os.path.join(self.tam, "ds")
        open(self.ds, "w").close()
        with open(self.npx, "w") as f:
            f.write('#!/bin/bash\nshift 3\necho "$HOME|$*" >> "%s"\ncase "$*" in *" -l") cat "%s";; esac\n'
                    % (self.nk, self.ds))
        os.chmod(self.npx, 0o755)

    def ssh(self):
        s = socket.create_server(("127.0.0.1", 9922))
        self.addCleanup(s.close)

    def test_app_mat_thi_cai(self):
        self.ssh()
        self.assertEqual(cai_lai("127.0.0.1", self.npx), 0)
        with open(self.nk) as f:
            goi = f.read()
        self.assertRegex(goi, r"ares-setup-device -m gioxemtv -i host=127\.0\.0\.1 -i port=(?!9922)\d+\n")
        self.assertRegex(goi.splitlines()[-1], r"ares-setup-device -m gioxemtv -i host=127\.0\.0\.1 -i port=9922$")
        self.assertIn("ares-install -d gioxemtv dong_ho_tv.ipk", goi)
        self.assertIn("ares-install -d gioxemtv chon_gio_tv.ipk", goi)
        self.assertFalse(goi.startswith("|"), "phải có HOME để tìm khoá của TV")

    def test_app_con_thi_thoi(self):
        self.ssh()
        with open(self.ds, "w") as f:
            f.write("com.khac\n" + APP + "\n" + APP_CHON + "\n")
        self.assertEqual(cai_lai("127.0.0.1", self.npx), 0)
        with open(self.nk) as f:
            self.assertNotIn(".ipk", f.read())

    def test_co_ban_moi_thi_chi_cai_de_app_do(self):
        self.ssh()
        with open(self.ds, "w") as f:
            f.write(APP + "\n" + APP_CHON + "\n")
        self.assertEqual(cai_lai("127.0.0.1", self.npx, [APP_CHON]), 0)
        with open(self.nk) as f:
            goi = f.read()
        self.assertIn("ares-install -d gioxemtv chon_gio_tv.ipk", goi)
        self.assertNotIn("dong_ho_tv.ipk", goi, "cài đè đồng hồ thì cái đang hiện bị mất")

    def test_developer_mode_tat(self):
        self.assertEqual(cai_lai("127.0.0.1", self.npx), 3)
        self.assertFalse(os.path.exists(self.nk))

    def test_cau_noi_chuyen_du_hai_chieu_roi_dong(self):
        tv = socket.create_server(("127.0.0.1", 0))
        self.addCleanup(tv.close)

        def tra():
            c, _ = tv.accept()
            with c:
                du = b""
                while len(du) < 300000:
                    du += c.recv(65536)
                c.sendall(du[::-1])
        threading.Thread(target=tra, daemon=True).start()
        gui = os.urandom(300000)
        with cau_noi(tv.getsockname()) as cong:
            with socket.create_connection(("127.0.0.1", cong), 5) as s:
                s.sendall(gui)
                nhan = b""
                while True:
                    b = s.recv(65536)
                    if not b:
                        break
                    nhan += b
        self.assertEqual(nhan, gui[::-1])
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", cong), 1)

    def test_mat_node_thi_bao_loi_ro(self):
        self.ssh()
        with self.assertRaises(ValueError):
            cai_lai("127.0.0.1", "/khong/co/npx")


class TestKhongCheManHinh(CoDongHo):
    def test_ngat_hdmi_thi_mo_lai_hdmi(self):
        self.gia.app, self.gia.kieu_dong_ho = HDMI, "chiem"
        self.troi(12)
        self.assertEqual(self.gia.app, HDMI)
        self.assertEqual(self.gia.da_dong, [])

    def test_van_che_man_hinh_thi_dong_app_va_thoi_trong_ngay(self):
        self.gia.app, self.gia.kieu_dong_ho = HDMI, "chiem_mai"
        self.troi(21)
        self.assertEqual(self.gia.da_dong, [APP])
        self.gia.state = "Active Standby"
        self.troi(60)
        self.gia.state, self.gia.app = "Active", NHA
        n = len(self.mo_dh())
        self.troi(600)
        self.assertEqual(len(self.mo_dh()), n)
        self.assertEqual(self.dv.trang_thai()["dong_ho"], "hong")

    def test_gio_xem_khong_ghi_cho_app_dong_ho(self):
        self.gia.app, self.gia.kieu_dong_ho = HDMI, "chiem"
        self.troi(12)
        self.assertEqual([a for a, _ in self.dv.trang_thai()["theo_app"]], ["HDMI4"])

    def test_dong_ho_hong_khong_anh_huong_viec_tat_tv(self):
        self.ghi("cau_hinh.json", {"pin": "482913", "phut_ngay_thuong": 3})
        self.dv = self.mo()

        def no(*a):
            raise RuntimeError("bất ngờ")
        self.dv.dong_ho.nhip = no
        self.troi(195)
        self.assertEqual(self.gia.lenh_tat, 1)


class TestSoHien(CoDongHo):
    def test_so_giay_con_lai(self):
        self.troi(60)
        self.assertEqual(self.app_hoi(), {"con": 3540, "dem": True, "hien": True})

    def test_nguoi_lon_xem_thi_an(self):
        self.troi(3)
        self.dv.lenh("nguoi_lon")
        self.troi(3)
        self.assertFalse(self.app_hoi()["hien"])

    def test_trang_hoi_khong_can_pin_va_khong_lo_gi_khac(self):
        sv = mo_trang(self.dv, ("127.0.0.1", 0))
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        self.addCleanup(sv.server_close)
        self.addCleanup(sv.shutdown)
        c = http.client.HTTPConnection(*sv.server_address, timeout=5)
        c.request("GET", "/dong-ho")
        r = c.getresponse()
        self.assertEqual(set(json.loads(r.read())), {"con", "dem", "hien"})
        self.assertEqual(r.getheader("Access-Control-Allow-Origin"), "*")
        c.close()


class TestGiaHan(unittest.TestCase):
    def may_chu(self, con, reset_duoc=True):
        goi, tt = [], {"con": con}

        class LG(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                u = urllib.parse.urlparse(self.path)
                goi.append(u.path.rsplit("/", 1)[1])
                if "Reset" in u.path and reset_duoc:
                    tt["con"] = "999:59:59"
                d = {"result": "success", "errorCode": "200", "errorMsg": tt["con"]} if tt["con"] else \
                    {"result": "fail", "errorCode": "500", "errorMsg": "invalid"}
                b = json.dumps(d).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
        sv = http.server.HTTPServer(("127.0.0.1", 0), LG)
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        self.addCleanup(sv.server_close)
        self.addCleanup(sv.shutdown)
        return "http://127.0.0.1:%d/secure/" % sv.server_address[1], goi

    def test_con_it_thi_gia_han(self):
        goc, goi = self.may_chu("120:10:00")
        self.assertEqual(gia_han("T" * 32, goc), 999)
        self.assertEqual(goi, ["CheckDevModeSession.dev", "ResetDevModeSession.dev", "CheckDevModeSession.dev"])

    def test_con_nhieu_thi_thoi(self):
        goc, goi = self.may_chu("980:00:00")
        self.assertEqual(gia_han("T" * 32, goc), 980)
        self.assertEqual(len(goi), 1)

    def test_loi_thi_khong_lo_token(self):
        goc, _ = self.may_chu("")
        with self.assertRaises(ValueError) as e:
            gia_han("T" * 32, goc)
        self.assertNotIn("TTTT", str(e.exception))
        with self.assertRaises(ValueError) as e:
            gia_han("T" * 32, "http://127.0.0.1:9/secure/")
        self.assertNotIn("TTTT", str(e.exception))


class TestGiaHanHangNgay(CoDongHo):
    def test_moi_ngay_mot_lan_va_bao_so_gio_con(self):
        goi = []
        self.dv.dong_ho.gia_han = lambda token: goi.append(token) or 999
        self.gia.app = NHA
        self.troi(2 * 86400, buoc=600)
        self.dv.dong_ho.cho_gia_han()
        self.assertIn(len(goi), (2, 3))
        self.assertEqual(self.dv.trang_thai()["dev_con"], 999)

    def test_gia_han_loi_thi_thu_lai_sau_mot_gio_va_ghi_nhat_ky(self):
        goi = []

        def loi(token):
            goi.append(1)
            raise ValueError("LG trả lời: invalid")
        self.dv.dong_ho.gia_han = loi
        logging.disable(logging.NOTSET)
        with self.assertLogs("gioxem", "WARNING") as nk:
            self.troi(4 * 3600, buoc=300)
            self.dv.dong_ho.cho_gia_han()
        logging.disable(logging.CRITICAL)
        self.assertIn(len(goi), (4, 5))
        self.assertNotIn("A" * 32, "\n".join(nk.output))


if __name__ == "__main__":
    unittest.main()
