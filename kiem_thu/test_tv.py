import gc
import logging
import os
import socket
import threading
import time
import unittest

from gioxem.tv import ChuaGhepNoi, KhongThayTV, TV, hoi_ssdp, loc_tv_lg, quet_mang
from kiem_thu.tv_gia import CO_IP_THU_HAI, TVGia


class CoTV(unittest.TestCase):
    tuy_chon = {}

    def setUp(self):
        self.gia = TVGia(**self.tuy_chon)
        self.addCleanup(self.gia.dong)

    def tv(self, khoa="khoa-that"):
        t = TV("127.0.0.1", khoa, cong_wss=self.gia.cong_wss, cong_ws=self.gia.cong_ws, cho=1.5)
        self.addCleanup(t.dong)
        return t


class TestGhepNoi(CoTV):
    def test_ghep_lan_dau_nhan_duoc_khoa(self):
        t = self.tv(khoa=None)
        t.ket_noi(cho_ghep=True)
        self.assertEqual(t.khoa, "khoa-that")
        self.assertEqual(self.gia.hien_bang_hoi, 1)

    def test_nguoi_dung_tu_choi_tren_tv(self):
        self.gia.dong_y = False
        with self.assertRaises(ChuaGhepNoi):
            self.tv(khoa=None).ket_noi(cho_ghep=True)

    def test_chay_nen_mat_khoa_thi_bao_loi_ro(self):
        with self.assertRaises(ChuaGhepNoi):
            self.tv(khoa="khoa-cu").ket_noi()

    def test_firmware_cu_van_nhan_chu_ky(self):
        self.gia.tu_choi_chu_ky = False
        t = self.tv()
        t.ket_noi()
        self.assertEqual(t.trang_thai(), (True, "youtube.leanback.v4"))


class TestKhongTraLoiChao(CoTV):
    """webOS 25: lờ lời chào, và chỉ cho đăng ký sau khi đã hỏi thông tin máy."""
    tuy_chon = {"tra_loi_chao": False, "can_hoi_may": True}

    def test_van_ghep_duoc(self):
        t = self.tv(khoa=None)
        t.ket_noi(cho_ghep=True)
        self.assertEqual(t.khoa, "khoa-that")

    def test_lan_noi_sau_khong_cho_loi_chao_nua(self):
        t = self.tv()
        t.ket_noi()
        dau = time.monotonic()
        t.ket_noi()
        self.assertLess(time.monotonic() - dau, 0.7)


class TestDongSau403(CoTV):
    tuy_chon = {"tu_choi_chu_ky": False, "dong_sau_403": True}

    def test_tv_ngat_ket_noi_sau_khi_tu_choi_thi_noi_lai(self):
        t = self.tv()
        t.ket_noi()
        self.assertTrue(t.trang_thai()[0])


class TestTLSCu(CoTV):
    tuy_chon = {"cipher": "AES256-GCM-SHA384"}

    def test_tv_chi_nhan_ma_hoa_kieu_cu(self):
        t = self.tv()
        t.ket_noi()
        self.assertTrue(t.trang_thai()[0])


class TestDieuKhien(CoTV):
    def test_dang_xem(self):
        self.assertEqual(self.tv().trang_thai(), (True, "youtube.leanback.v4"))

    def test_cac_trang_thai_khong_tinh_la_dang_xem(self):
        t = self.tv()
        for s in ("Active Standby", "Suspend", "Power Off", "Screen Off", "Screen Saver"):
            self.gia.state = s
            self.assertFalse(t.trang_thai()[0], s)

    def test_dang_tat_do_thi_coi_nhu_tat(self):
        self.gia.processing = "Request Power Off"
        self.assertFalse(self.tv().trang_thai()[0])

    def test_sap_vao_bao_ve_man_hinh_van_la_dang_xem(self):
        self.gia.processing = "Request Screen Saver"
        self.assertTrue(self.tv().trang_thai()[0])

    def test_khong_doc_duoc_nguon_thi_dua_vao_app(self):
        self.gia.loi_nguon = True
        t = self.tv()
        self.assertTrue(t.trang_thai()[0])
        self.gia.app = ""
        self.assertFalse(t.trang_thai()[0])

    def test_hien_thong_bao(self):
        self.tv().bao("Còn 5 phút xem TV.")
        self.assertEqual(self.gia.thong_bao, ["Còn 5 phút xem TV."])

    def test_tat_tv(self):
        self.assertTrue(self.tv().tat())
        self.assertEqual(self.gia.lenh_tat, 1)

    def test_tv_dang_tat_thi_khong_gui_lenh_tat_keo_no_bat_len(self):
        self.gia.state = "Active Standby"
        self.assertFalse(self.tv().tat())
        self.assertEqual(self.gia.lenh_tat, 0)

    def test_dang_o_man_hinh_cho_van_tat_duoc(self):
        t = self.tv()
        for s in ("Screen Saver", "Screen Off"):
            self.gia.state = s
            self.assertTrue(t.tat(), s)
        self.assertEqual(self.gia.lenh_tat, 2)

    def test_ten_app(self):
        t = self.tv()
        t.trang_thai()
        self.assertEqual(t.ten_app("youtube.leanback.v4"), "YouTube")
        self.assertEqual(t.ten_app("com.webos.app.hdmi1"), "HDMI1")
        self.assertEqual(t.ten_app("app.la"), "app.la")

    def test_ten_may(self):
        self.assertEqual(self.tv().ten_may(), "OLED55TEST")


class TestMatKetNoi(CoTV):
    def test_tv_khong_tra_loi_thi_bao_khong_thay_dung_han(self):
        t = self.tv()
        t.ket_noi()
        self.gia.im_lang = True
        dau = time.monotonic()
        with self.assertRaises(KhongThayTV):
            t.trang_thai()
        self.assertLess(time.monotonic() - dau, 4)
        self.gia.im_lang = False
        self.assertTrue(t.trang_thai()[0])

    def test_khong_co_gi_o_dia_chi_do(self):
        s = socket.create_server(("127.0.0.1", 0))
        cong = s.getsockname()[1]
        s.close()
        with self.assertRaises(KhongThayTV):
            TV("127.0.0.1", "k", cong_wss=cong, cong_ws=cong, cho=1).ket_noi()


    @unittest.skipUnless(os.path.isdir("/proc/self/fd"), "chỉ đếm được trên Linux")
    def test_chay_lau_ngay_khong_ro_ri_ket_noi(self):
        t = self.tv()
        t.cho = 0.1
        for im in (True, False):
            self.gia.im_lang = im
            dau = None
            for i in range(25):
                try:
                    t.trang_thai()
                    t.dong()
                except KhongThayTV:
                    pass
                if i == 4:
                    gc.collect()
                    dau = len(os.listdir("/proc/self/fd"))
            gc.collect()
            self.assertLessEqual(len(os.listdir("/proc/self/fd")), dau + 3)


class TestTimTV(unittest.TestCase):
    def test_tim_qua_ssdp(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.bind(("127.0.0.1", 0))
        self.addCleanup(s.close)

        def dap():
            _, ai = s.recvfrom(2000)
            s.sendto(b"HTTP/1.1 200 OK\r\nUSN: uuid:abc-123::urn:lge-com:service:webos-second-screen:1\r\n"
                     b"DLNADeviceName.lge.com: %5bLG%5d%20webOS%20TV\r\n\r\n", ai)
        threading.Thread(target=dap, daemon=True).start()
        self.assertEqual(hoi_ssdp(cho=0.6, dich=s.getsockname()),
                         ["127.0.0.1"])

    def may(self, **k):
        gia = TVGia(cong=(3001, 3000), **k)
        self.addCleanup(gia.dong)
        return gia

    @unittest.skipUnless(CO_IP_THU_HAI, "máy không có 127.0.0.2")
    def test_chi_giu_tv_lg(self):
        self.may(ip="127.0.0.1", la_tv=False)
        self.may(ip="127.0.0.2", tra_loi_chao=False)
        self.may(ip="127.0.0.3")
        self.assertEqual(loc_tv_lg(quet_mang(dau="127.0.0")), ["127.0.0.2", "127.0.0.3"])

    def test_khong_may_nao_xung_ten_thi_giu_het_de_thu(self):
        self.may(ip="127.0.0.1", la_tv=False)
        self.assertEqual(loc_tv_lg(["127.0.0.1", "127.0.0.9"]), ["127.0.0.1"])

    def test_nhat_ky_khong_lo_khoa(self):
        self.may()
        logging.disable(logging.NOTSET)
        t = TV("127.0.0.1", "khoa-that")
        self.addCleanup(t.dong)
        with self.assertLogs("gioxem.tv", "DEBUG") as nk:
            t.trang_thai()
        text = "\n".join(nk.output)
        self.assertIn("registered", text)
        self.assertNotIn("khoa-that", text)

    def test_khong_ai_tra_loi(self):
        self.assertEqual(hoi_ssdp(cho=0.3, dich=("127.0.0.1", 9)), [])


if __name__ == "__main__":
    unittest.main()
