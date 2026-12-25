"""Chạy chương trình thật (tiến trình riêng, đồng hồ thật) với TV giả lập ở đúng cổng 3001/3000."""
import contextlib
import io
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

from kiem_thu.tv_gia import CO_IP_THU_HAI, TVGia

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cho(dieu_kien, giay):
    han = time.monotonic() + giay
    while time.monotonic() < han:
        if dieu_kien():
            return True
        time.sleep(0.1)
    return False


class TestChay(unittest.TestCase):
    def setUp(self):
        self.gia = TVGia(cong=(3001, 3000))
        self.addCleanup(self.gia.dong)
        self.goc = os.path.join(tempfile.mkdtemp(), "GioXemTV")
        shutil.copytree(GOC, self.goc, ignore=shutil.ignore_patterns("du_lieu", "kiem_thu", "__pycache__"))
        self.dl = os.path.join(self.goc, "du_lieu")

    def lenh(self, *a, **k):
        return subprocess.run([sys.executable, os.path.join(self.goc, "chay.py"), *a], timeout=60,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, **k)

    def json(self, ten, sua=None):
        p = os.path.join(self.dl, ten)
        with open(p) as f:
            d = json.load(f)
        if sua:
            d.update(sua)
            with open(p, "w") as f:
                json.dump(d, f)
        return d

    def nen(self):
        p = subprocess.Popen([sys.executable, os.path.join(self.goc, "chay.py"), "chay"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.poll() is None and p.kill(), p.wait(), p.stderr.close()))
        return p

    def test_tu_cai_dat_toi_tat_tv_va_khoi_dong_lai(self):
        r = self.lenh("chuan-bi")
        self.assertEqual(r.returncode, 0, r.stdout)
        pin = self.json("cau_hinh.json")["pin"]
        self.assertRegex(pin, r"^\d{6}$")
        self.assertNotIn(pin, r.stdout)
        self.assertEqual(os.stat(self.dl).st_mode & 0o777, 0o700)

        r = self.lenh("ghep", "127.0.0.1")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("OLED55TEST", r.stdout)
        self.assertNotIn("khoa-that", r.stdout)
        self.assertEqual(self.json("ket_noi.json")["khoa"], "khoa-that")
        self.assertEqual(self.json("ket_noi.json")["ips"], ["127.0.0.1"])
        with open(os.path.join(self.dl, "chan_doan.log")) as f:
            self.assertNotIn("khoa-that", f.read())
        self.assertEqual(self.gia.hien_bang_hoi, 1)

        # cài lại lần nữa: giữ PIN, không hỏi ghép lại
        self.lenh("chuan-bi")
        self.assertEqual(self.lenh("ghep").returncode, 0)
        self.assertEqual(self.json("cau_hinh.json")["pin"], pin)
        self.assertEqual(self.gia.hien_bang_hoi, 1)

        self.json("cau_hinh.json", {"phut_ngay_thuong": 0.2, "phut_cuoi_tuan": 0.2,
                                    "gio_bat_dau": "00:00", "gio_ket_thuc": "23:59"})
        p = self.nen()
        self.assertTrue(cho(lambda: self.gia.lenh_tat == 1, 12 + 15), "phải tắt trong 15 giây sau 12 giây")
        self.assertIn("Hết giờ", self.gia.thong_bao[-1])

        self.gia.state = "Active"
        self.assertTrue(cho(lambda: self.gia.lenh_tat == 2, 15), "bật lại phải bị tắt trong 15 giây")

        p.kill()
        p.wait()
        self.gia.state = "Active"
        self.nen()
        self.assertTrue(cho(lambda: self.gia.lenh_tat == 3, 18), "Mac khởi động lại vẫn phải nhớ đã hết giờ")

        r = self.lenh("kiem-tra")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_dung_em_khi_nhan_sigterm(self):
        self.lenh("chuan-bi")
        self.lenh("ghep", "127.0.0.1")
        p = self.nen()
        self.assertTrue(cho(lambda: os.path.exists(os.path.join(self.dl, "so_gio.json")), 20))
        p.send_signal(signal.SIGTERM)
        self.assertEqual(p.wait(10), 0)

    def test_co_ban_moi_thi_tu_dung_de_launchd_mo_lai(self):
        self.lenh("chuan-bi")
        self.lenh("ghep", "127.0.0.1")
        env = dict(os.environ, GIOXEM_CHO_BAN_MOI="2")
        p = subprocess.Popen([sys.executable, os.path.join(self.goc, "chay.py"), "chay"], env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.addCleanup(lambda: (p.poll() is None and p.kill(), p.wait(), p.stderr.close()))
        self.assertTrue(cho(lambda: os.path.exists(os.path.join(self.dl, "so_gio.json")), 20))
        luat = os.path.join(self.goc, "gioxem", "luat.py")
        with open(luat) as f:
            tot = f.read()
        with open(luat, "w") as f:
            f.write(tot + "\ndef hong(:\n")         # bản chép dở hoặc hỏng: không được dừng
        time.sleep(9)
        self.assertIsNone(p.poll())
        with open(luat, "w") as f:
            f.write(tot + "\n# bản mới\n")
        self.assertTrue(cho(lambda: p.poll() is not None, 15))
        self.assertEqual(p.returncode, 0)

    def test_tu_choi_ghep_thi_bao_loi_va_khong_luu(self):
        self.gia.dong_y = False
        self.lenh("chuan-bi")
        r = self.lenh("ghep", "127.0.0.1")
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("Traceback", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.dl, "ket_noi.json")))

    def test_luu_ma_developer_mode(self):
        self.lenh("chuan-bi")
        for vao, mong in (("[Info] x\n" + "Ab1" * 12 + "\n", "Ab1" * 12), ("cat: no such file\n", None)):
            r = self.lenh("luu-dong-ho", "/a/bin/npx", input=vao, env=dict(os.environ, https_proxy="http://127.0.0.1:9"))
            self.assertEqual(r.returncode, 0, r.stdout)
            self.assertEqual(self.json("dong_ho.json"), {"token": mong, "npx": "/a/bin/npx"})
            self.assertNotIn("Ab1Ab1", r.stdout)
            self.assertNotIn("Traceback", r.stdout)
        self.assertEqual(os.stat(os.path.join(self.dl, "dong_ho.json")).st_mode & 0o777, 0o600)

    def test_cho_dong_ho_hien_len(self):
        self.gia.app = "com.webos.app.home"
        self.lenh("chuan-bi")
        self.lenh("ghep", "127.0.0.1")
        self.json("cau_hinh.json", {"gio_bat_dau": "00:00", "gio_ket_thuc": "23:59"})
        self.lenh("luu-dong-ho", input="x", env=dict(os.environ, https_proxy="http://127.0.0.1:9"))
        self.nen()
        cong = self.json("cau_hinh.json")["cong_web"]
        self.assertTrue(cho(lambda: self.gia.da_mo, 20))
        self.assertEqual(self.gia.da_mo[0][1]["url"],
                         "http://127.0.0.1:%d/dong-ho?ma=%s" % (cong, self.json("ma_app.json")["ma"]))
        with urllib.request.urlopen(self.gia.da_mo[0][1]["url"]) as tl:      # app trên TV hỏi
            self.assertTrue(json.load(tl)["hien"])
        r = self.lenh("xem-dong-ho")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_cong_web_ban_thi_chon_cong_khac(self):
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("0.0.0.0", 8787))
            s.listen()
            self.lenh("chuan-bi")
        self.assertNotEqual(self.json("cau_hinh.json")["cong_web"], 8787)


class TestGhepNhieuDiaChi(unittest.TestCase):
    def setUp(self):
        import chay
        self.chay, self.dl = chay, tempfile.mkdtemp()
        cu = chay.DU_LIEU, chay.tim_ip
        chay.DU_LIEU = self.dl
        self.addCleanup(lambda: (setattr(chay, "DU_LIEU", cu[0]), setattr(chay, "tim_ip", cu[1])))

    def may(self, ip, **k):
        g = TVGia(cong=(3001, 3000), ip=ip, tra_loi_chao=False, can_hoi_may=True, **k)
        self.addCleanup(g.dong)
        return g

    def ghep(self, *ds):
        self.chay.tim_ip = lambda: list(ds)
        ra = io.StringIO()
        with contextlib.redirect_stdout(ra):
            self.chay.ghep()
        with open(os.path.join(self.dl, "ket_noi.json")) as f:
            return json.load(f), ra.getvalue()

    @unittest.skipUnless(CO_IP_THU_HAI, "máy không có 127.0.0.2")
    def test_mot_tv_hai_dia_chi_thi_khong_hoi_va_chi_ghep_mot_lan(self):
        a, b = self.may("127.0.0.1"), self.may("127.0.0.2")
        noi, ra = self.ghep("127.0.0.1", "127.0.0.2")
        self.assertEqual(noi["ips"], ["127.0.0.1", "127.0.0.2"])
        self.assertEqual((a.hien_bang_hoi, b.hien_bang_hoi), (1, 0))
        self.assertIn("127.0.0.2 cũng là TV này", ra)

    @unittest.skipUnless(CO_IP_THU_HAI, "máy không có 127.0.0.2")
    def test_ghep_xong_ma_tv_khong_cho_hien_thong_bao_thi_khong_ghep_lung_tung(self):
        a = self.may("127.0.0.1")
        b = self.may("127.0.0.2", khoa="khac")
        a.cam_bao = True
        noi, ra = self.ghep("127.0.0.1", "127.0.0.2")
        self.assertEqual((noi["ip"], b.hien_bang_hoi), ("127.0.0.1", 1))
        self.assertIn("không hiện được thông báo", ra)

    @unittest.skipUnless(CO_IP_THU_HAI, "máy không có 127.0.0.2")
    def test_may_dau_bi_tu_choi_thi_thu_may_ke(self):
        self.may("127.0.0.1", khoa="khac", dong_y=False)
        self.may("127.0.0.2")
        noi, _ = self.ghep("127.0.0.1", "127.0.0.2")
        self.assertEqual((noi["ip"], noi["ips"]), ("127.0.0.2", ["127.0.0.2"]))


if __name__ == "__main__":
    unittest.main()
