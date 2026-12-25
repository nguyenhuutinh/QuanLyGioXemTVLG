import http.client
import json
import os
import threading
import unittest

from gioxem.chon_gio import APP, BAN, BAN_DONG_HO
from gioxem.dong_ho import APP as APP_DONG_HO
from gioxem.trang import mo_trang
from kiem_thu.test_dong_ho import CoDongHo, HDMI, NHA, YOUTUBE

KIDS = "youtube.leanback.kids.v4"
TV_IP = "127.0.0.1"


class Bang(CoDongHo):
    def setUp(self):
        super().setUp()
        self.ghi("chon_gio.json", {"bat": True, "da_cai": BAN, "dong_ho": BAN_DONG_HO})
        self.dv.dong()
        self.dv = self.mo()
        self.dv.dong_ho.gia_han = lambda token: 999
        self.dv.dong_ho.cai_lai = lambda ip: 4
        self.dv.chon.ngu = lambda giay: None
        self.gia.app = NHA
        self.troi(3)
        self.dv.dong_ho.app_hoi(TV_IP)

    def bang(self):
        return [m for m in self.gia.da_mo if m[0] == APP]

    def phut(self):
        return round(self.dv.trang_thai()["con_lai"] / 60)

    def mo_youtube(self, app=YOUTUBE):
        self.gia.app = app
        self.troi(3)


class TestBangChon(Bang):
    def test_mo_youtube_thi_hien_bang_kem_cac_muc(self):
        self.mo_youtube()
        self.assertEqual(self.gia.app, APP)
        self.assertEqual(self.bang(), [(APP, {"url": "http://127.0.0.1:8787/chon?ma=" + self.dv.ma_app, "muc": [5, 10, 15], "con": 60})])

    def test_chon_tu_dia_chi_thu_hai_cua_tv(self):
        self.mo_youtube()
        for ma in ("", "sai", "sai-có-dấu"):
            with self.assertRaises(ValueError):
                self.dv.chon.chon("192.168.1.99", 5, ma)
        self.dv.chon.chon("192.168.1.99", 5, self.dv.ma_app)
        self.assertEqual(self.phut(), 5)

    def test_app_khac_thi_khong_hoi(self):
        self.gia.app = HDMI
        self.troi(60)
        self.assertEqual(self.bang(), [])

    def test_chon_xong_thi_quay_lai_youtube_va_tat_dung_gio(self):
        self.mo_youtube()
        self.dv.chon.app_hoi(TV_IP)
        self.dv.chon.chon(TV_IP, 10)
        self.assertTrue(self.dv.co_lenh.is_set())
        self.troi(3)
        self.assertEqual(self.gia.app, YOUTUBE)
        self.assertEqual(self.phut(), 10)
        self.troi(9 * 60)
        self.assertEqual((len(self.bang()), self.gia.lenh_tat), (1, 0))
        self.troi(75)
        self.assertEqual((self.gia.app, self.gia.lenh_tat), (APP, 0))
        self.assertEqual(self.bang()[-1][1]["het"], "phien")
        self.gia.state = "Active Standby"
        self.troi(6)
        self.gia.state, self.gia.app = "Active", NHA
        self.troi(6)
        self.assertEqual(self.phut(), 50)
        self.mo_youtube()
        self.assertEqual((self.gia.app, len(self.bang())), (APP, 3))

    def test_chon_xong_ma_dong_ho_chua_hien_thi_mo_dong_ho_truoc_roi_moi_youtube(self):
        self.dv.chon.ngu = lambda giay: self.goi_ngu.append(giay)
        self.goi_ngu, self.gia.dong_ho_chay, self.dv.dong_ho._hoi_luc = [], False, None
        self.dv.dong_ho._goi_luc = self.t
        self.mo_youtube()
        self.dv.chon.app_hoi(TV_IP)
        self.troi(24)
        self.dv.chon.chon(TV_IP, 5)
        self.troi(3)
        self.assertEqual([a for a, _ in self.gia.da_mo[-2:]], [APP_DONG_HO, YOUTUBE])
        self.assertEqual((self.gia.app, len(self.goi_ngu)), (YOUTUBE, 1))

    def test_dong_ho_dang_hien_thi_vao_thang_youtube(self):
        self.mo_youtube()
        self.dv.dong_ho.app_hoi(TV_IP)
        n = len(self.gia.da_mo)
        self.dv.chon.chon(TV_IP, 5)
        self.troi(3)
        self.assertEqual([a for a, _ in self.gia.da_mo[n:]], [YOUTUBE])

    def test_tv_bat_len_vao_thang_youtube_thi_dong_ho_len_truoc_bang_len_sau(self):
        self.gia.state, self.gia.dong_ho_chay = "Active Standby", False
        self.troi(6)
        n = len(self.gia.da_mo)
        self.gia.state, self.gia.app = "Active", YOUTUBE
        self.troi(3)
        self.assertEqual([a for a, _ in self.gia.da_mo[n:]], [APP_DONG_HO])
        self.troi(3)
        self.assertEqual([a for a, _ in self.gia.da_mo[n:]], [APP_DONG_HO, APP])

    def test_youtube_kids_cung_hoi_va_quay_lai_dung_app(self):
        self.mo_youtube(KIDS)
        self.dv.chon.chon(TV_IP, 5)
        self.troi(3)
        self.assertEqual(self.gia.app, KIDS)

    def test_de_bang_do_thi_khong_tru_gio(self):
        self.mo_youtube()
        self.dv.chon.app_hoi(TV_IP)
        a = self.dv.trang_thai()["con_lai"]
        self.troi(300)
        self.assertEqual(self.dv.trang_thai()["con_lai"], a)
        self.assertFalse(self.dv.dong_ho.app_hoi(TV_IP)["dem"])
        self.assertNotIn(APP, self.dv.luat.theo_app)

    def test_thoat_bang_ma_khong_chon_roi_vao_lai_thi_hoi_lai_mai(self):
        for i in range(8):
            self.dv.dong_ho.app_hoi(TV_IP)
            self.mo_youtube()
            self.dv.chon.app_hoi(TV_IP)
            self.assertEqual(self.gia.app, APP, i)
            self.gia.app = NHA
            self.troi(6)

    def test_phu_huynh_dat_phut_thi_mo_youtube_van_hoi(self):
        self.dv.lenh("dat", 30)
        self.mo_youtube()
        self.assertEqual((self.gia.app, self.bang()[0][1]["con"]), (APP, 30))

    def test_phu_huynh_dat_phut_luc_bang_dang_hien_thi_bang_doi_muc(self):
        self.mo_youtube()
        self.dv.lenh("dat", 8)
        self.troi(3)
        self.assertEqual((self.gia.app, self.dv.chon.app_hoi(TV_IP)), (APP, {"muc": [5, 8], "con": 8}))

    def test_bam_nguoi_lon_luc_bang_dang_hien_thi_vao_youtube_luon(self):
        self.mo_youtube()
        self.dv.lenh("nguoi_lon")
        self.troi(3)
        self.assertEqual(self.gia.app, YOUTUBE)

    def test_nguoi_lon_dang_xem_thi_khong_hoi(self):
        self.dv.lenh("nguoi_lon")
        self.mo_youtube()
        self.assertEqual(self.bang(), [])

    def test_het_gio_trong_ngay_thi_che_chu_khong_hoi(self):
        self.dv.luat.da_xem = 3600
        self.mo_youtube()
        self.assertEqual([m[1]["het"] for m in self.bang()], ["ngay"])

    def test_tat_tinh_nang_tren_trang_thi_thoi_hoi_va_nho(self):
        self.dv.lenh("chon_tat")
        self.mo_youtube()
        self.assertEqual(self.bang(), [])
        self.assertEqual(self.dv.trang_thai()["chon_gio"], "tat")
        self.assertFalse(self.mo().chon.bat)
        self.dv.lenh("chon_bat")
        self.troi(3)
        self.assertEqual(self.gia.app, APP)

    def test_bang_khong_len_duoc_thi_cho_xem_binh_thuong(self):
        self.gia.chon_bi_bo_qua = True
        self.mo_youtube()
        self.troi(120)
        self.assertLessEqual(len(self.bang()), 4)
        self.assertEqual((self.gia.app, self.dv.trang_thai()["chon_gio"]), (YOUTUBE, "hong"))
        a = self.dv.trang_thai()["con_lai"]
        self.troi(60)
        self.assertEqual(self.dv.trang_thai()["con_lai"], a - 60)

    def test_khong_nhan_lua_chon_tu_may_khac_hoac_muc_la(self):
        self.mo_youtube()
        for ip, phut in (("192.168.1.99", 5), (TV_IP, 60), (TV_IP, "5")):
            with self.assertRaises(ValueError):
                self.dv.chon.chon(ip, phut)
        self.assertIsNone(self.dv.luat.phien)

    def test_tat_developer_mode_thi_khong_dung_toi(self):
        os.remove(os.path.join(self.thu_muc, "dong_ho.json"))
        self.mo_youtube()
        self.assertEqual((self.bang(), self.dv.trang_thai()["chon_gio"]), ([], "khong"))


class TestManChe(Bang):
    def het_gio(self, app=HDMI):
        self.gia.app = app
        self.dv.luat.da_xem = 3600 + self.dv.luat.thuong
        self.troi(3)

    def hien(self):
        """Màn che lên hình thì nó hỏi Mac mini ngay."""
        return self.dv.chon.app_hoi(TV_IP)

    def test_app_nao_cung_bi_che_va_tv_khong_tat(self):
        self.het_gio()
        self.assertEqual(self.gia.app, APP)
        self.assertEqual(self.hien()["het"], "ngay")
        self.troi(14 * 60)
        self.assertEqual((self.gia.app, self.gia.lenh_tat, len(self.bang())), (APP, 0, 1))
        self.assertNotIn("Hết giờ", " ".join(self.gia.thong_bao))

    def test_thoat_ra_thi_nhip_sau_che_lai(self):
        self.het_gio()
        for app in (NHA, YOUTUBE, NHA, "netflix"):
            self.hien()
            self.gia.app = app
            self.troi(3)
            self.assertEqual(self.gia.app, APP, app)

    def test_phu_huynh_cho_them_gio_thi_ve_lai_app_dang_xem(self):
        for lenh in (("them30",), ("dat", 20), ("nguoi_lon",)):
            self.het_gio(HDMI)
            self.hien()
            self.gia.app = NHA            # con bấm Home trước khi được thêm giờ
            self.troi(3)
            self.hien()
            self.dv.lenh(*lenh)
            self.troi(3)
            self.assertEqual(self.gia.app, HDMI, lenh)
            self.dv.lenh("het_nguoi_lon")

    def test_con_giua_phien_youtube_ma_duoc_them_gio_thi_ve_thang_youtube(self):
        self.mo_youtube()
        self.dv.chon.chon(TV_IP, 5)
        self.troi(303)
        self.assertEqual(self.hien()["het"], "phien")
        self.dv.lenh("them30")
        self.troi(3)
        self.assertEqual((self.gia.app, self.phut()), (YOUTUBE, 30))

    def test_het_so_phut_da_chon_thi_bam_chon_tiep_ra_bang_chon(self):
        self.mo_youtube()
        self.dv.chon.chon(TV_IP, 5)
        self.troi(303)
        d = self.hien()
        self.assertEqual((d["het"], d["phut"]), ("phien", 5))
        self.dv.chon.chon_tiep(TV_IP)
        self.troi(3)
        self.assertEqual((self.gia.app, "het" in self.hien()), (APP, False))
        self.dv.chon.chon(TV_IP, 10)
        self.troi(3)
        self.assertEqual((self.gia.app, self.phut()), (YOUTUBE, 10))

    def test_chi_tv_moi_bam_chon_tiep_duoc(self):
        self.mo_youtube()
        self.dv.chon.chon(TV_IP, 5)
        self.dv.luat.phien = 0
        with self.assertRaises(ValueError):
            self.dv.chon.chon_tiep("192.168.1.99")

    def test_man_che_khong_len_duoc_thi_tat_tv(self):
        self.gia.chon_bi_bo_qua = True
        self.het_gio()
        self.troi(60)
        self.assertEqual(self.gia.lenh_tat, 1)

    def test_app_bi_xoa_hoac_mat_developer_mode_thi_tat_tv(self):
        self.gia.chon_da_cai = False
        self.het_gio()
        self.troi(21)
        self.assertEqual(self.gia.lenh_tat, 1)
        os.remove(os.path.join(self.thu_muc, "dong_ho.json"))
        self.gia.state = "Active"
        self.troi(21)
        self.assertEqual(self.gia.lenh_tat, 2)

    def test_che_15_phut_khong_ai_lam_gi_thi_tat(self):
        self.het_gio()
        self.hien()
        self.troi(15 * 60 + 15)
        self.assertEqual(self.gia.lenh_tat, 1)
        self.gia.state, self.gia.app = "Active", NHA
        self.troi(6)
        self.assertEqual((self.gia.app, self.gia.lenh_tat), (APP, 1), "bật lại thì che tiếp, tính 15 phút mới")

    def test_bao_ve_man_hinh_che_len_van_tat_sau_15_phut(self):
        self.het_gio()
        self.hien()
        self.troi(120)
        self.gia.state = "Screen Saver"
        self.troi(13 * 60 + 15)
        self.assertEqual(self.gia.lenh_tat, 1)

    def test_thoi_bat_chon_phut_thi_man_che_van_chay(self):
        self.dv.lenh("chon_tat")
        self.het_gio(YOUTUBE)
        self.assertEqual((self.gia.app, self.gia.lenh_tat), (APP, 0))
        self.hien()
        self.dv.lenh("dat", 10)
        self.troi(3)
        self.assertEqual(self.gia.app, YOUTUBE)

    def test_dong_ho_goc_an_khi_dang_che(self):
        self.het_gio()
        self.troi(3)
        self.assertFalse(self.dv.dong_ho.app_hoi(TV_IP)["hien"])


class TestTuCai(Bang):
    def test_file_ban_cu_thi_chi_cai_de_bang_chon_khong_dung_dong_ho(self):
        self.ghi("chon_gio.json", {"bat": True, "da_cai": "2"})
        chon = self.mo().chon
        self.assertEqual(chon.can_cai_de(), [APP])
        chon.cai_xong()
        self.assertEqual((chon.can_cai_de(), self.mo().chon.can_cai_de()), ([], []))

    def cai(self, ma):
        self.duoc_cai = threading.Event()

        def cai_lai(ip):
            self.goi.append(ip)
            self.duoc_cai.wait(5)
            self.gia.chon_da_cai = ma == 0
            return ma
        self.goi, self.dv.dong_ho.cai_lai = [], cai_lai

    def test_chua_cai_thi_tu_cai_roi_moi_hoi(self):
        self.gia.chon_da_cai = False
        self.dv.chon.da_cai = ""
        self.cai(0)
        self.mo_youtube()
        self.assertEqual(self.bang(), [])
        self.duoc_cai.set()
        self.dv.dong_ho.cho_cai_lai()
        self.troi(3)
        self.assertEqual((len(self.goi), self.gia.app), (1, APP))
        self.assertEqual(self.mo().chon.da_cai, BAN)

    def test_con_xoa_app_thi_cai_lai(self):
        self.gia.chon_da_cai = False
        self.cai(0)
        self.mo_youtube()
        self.troi(3)
        self.duoc_cai.set()
        self.dv.dong_ho.cho_cai_lai()
        self.troi(3)
        self.assertEqual((len(self.goi), self.gia.app), (1, APP))

    def test_lan_dau_truc_trac_thi_mot_phut_sau_thu_lai(self):
        self.gia.chon_da_cai = False
        self.dv.chon.da_cai = ""
        self.cai(4)
        self.duoc_cai.set()
        self.troi(3)
        self.dv.dong_ho.cho_cai_lai()
        self.cai(0)
        self.duoc_cai.set()
        self.troi(66)
        self.dv.dong_ho.cho_cai_lai()
        self.mo_youtube()
        self.assertEqual((len(self.goi), self.gia.app), (1, APP))

    def test_cai_khong_duoc_thi_van_xem_va_khong_thu_don_dap(self):
        self.gia.chon_da_cai = False
        self.dv.chon.da_cai = ""
        self.cai(4)
        self.duoc_cai.set()
        self.mo_youtube()
        for _ in range(80):
            self.dv.dong_ho.cho_cai_lai()
            self.troi(30)
        self.assertLessEqual(len(self.goi), 10)
        self.assertEqual((self.gia.app, self.dv.trang_thai()["chon_gio"]), (YOUTUBE, "chua_cai"))


class TestDuongMang(Bang):
    def setUp(self):
        super().setUp()
        sv = mo_trang(self.dv, ("127.0.0.1", 0))
        threading.Thread(target=sv.serve_forever, daemon=True).start()
        self.addCleanup(sv.server_close)
        self.addCleanup(sv.shutdown)
        self.cong = sv.server_address[1]

    def goi(self, cach, than=None, hoi=""):
        c = http.client.HTTPConnection("127.0.0.1", self.cong, timeout=5)
        self.addCleanup(c.close)
        c.request(cach, "/chon" + hoi, than, {"Content-Type": "text/plain"} if than else {})
        r = c.getresponse()
        return r.status, json.loads(r.read() or b"{}"), r.getheader("Access-Control-Allow-Origin")

    def test_bang_hoi_muc_roi_gui_lua_chon(self):
        self.mo_youtube()
        self.assertEqual(self.goi("GET"), (200, {"muc": [5, 10, 15], "con": 60}, "*"))
        self.assertEqual(self.goi("POST", '{"phut": 10}')[::2], (200, "*"))
        self.assertEqual(self.dv.luat.phien, 600)

    def test_tv_goi_tu_dia_chi_la_kem_ma_trong_duong_dan(self):
        self.mo_youtube()
        self.dv.noi["ips"] = ["192.168.1.50"]
        self.assertEqual(self.goi("POST", '{"phut": 10}')[0], 400)
        self.assertEqual(self.goi("POST", '{"phut": 10}', "?ma=sai")[0], 400)
        self.assertEqual(self.goi("POST", '{"phut": 10}', "?ma=" + self.dv.ma_app)[0], 200)
        self.assertEqual(self.dv.luat.phien, 600)

    def test_bam_chon_tiep_tren_man_che(self):
        self.mo_youtube()
        self.dv.chon.chon(TV_IP, 5)
        self.dv.luat.phien = 0
        self.assertEqual(self.goi("GET")[1]["het"], "phien")
        ma, d, _ = self.goi("POST", '{"tiep": 1}')
        self.assertEqual((ma, d), (200, {"muc": [5, 10, 15], "con": 60}))

    def test_lua_chon_sai_thi_tu_choi(self):
        self.mo_youtube()
        for than in ('{"phut": 60}', '{"phut": null}', "x", "[]"):
            ma, _, goc = self.goi("POST", than)
            self.assertEqual((ma, goc), (400, "*"), than)
        self.assertIsNone(self.dv.luat.phien)


if __name__ == "__main__":
    unittest.main()
