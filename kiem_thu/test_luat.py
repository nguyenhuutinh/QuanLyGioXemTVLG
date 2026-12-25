import unittest
from datetime import datetime

from gioxem.luat import CauHinh, Luat

PHUT = 60


def luc(text):
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S").timestamp()


# 2026-12-25 là thứ Sáu, 2026-12-26 là thứ Bảy
SANG_T6 = luc("2026-12-25 09:00:00")
SANG_T7 = luc("2026-12-26 09:00:00")


def xem(luat, bat_dau, giay, buoc=3, bat=True, app="youtube"):
    """Cho thời gian trôi, trả về (danh sách (giây, việc), mốc cuối)."""
    viec = []
    t = bat_dau
    while t < bat_dau + giay:
        t += buoc
        for v in luat.nhip(t, buoc, bat, app if bat else None):
            viec.append((round(t - bat_dau), v))
    return viec, t


def loai(viec, ten):
    return [(s, v) for s, v in viec if v[0] == ten]


class TestHanMuc(unittest.TestCase):
    def test_ngay_thuong_60_phut_cuoi_tuan_120_phut(self):
        self.assertEqual(Luat(CauHinh()).con_lai(SANG_T6), 60 * PHUT)
        self.assertEqual(Luat(CauHinh()).con_lai(SANG_T7), 120 * PHUT)

    def test_chi_tru_gio_khi_tv_bat(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 10 * PHUT)
        _, t = xem(l, t, 30 * PHUT, bat=False)
        self.assertEqual(l.con_lai(t), 50 * PHUT)

    def test_cong_don_theo_tung_app(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 6 * PHUT, app="youtube")
        _, t = xem(l, t, 3 * PHUT, app="hdmi")
        self.assertEqual(l.theo_app, {"youtube": 6 * PHUT, "hdmi": 3 * PHUT})

    def test_het_60_phut_thi_tat_trong_15_giay(self):
        l = Luat(CauHinh())
        viec, _ = xem(l, SANG_T6, 61 * PHUT)
        tat = loai(viec, "tat")
        self.assertTrue(tat)
        self.assertGreaterEqual(tat[0][0], 60 * PHUT)
        self.assertLessEqual(tat[0][0], 60 * PHUT + 15)

    def test_bao_het_gio_truoc_khi_tat(self):
        l = Luat(CauHinh())
        viec, _ = xem(l, SANG_T6, 61 * PHUT)
        i_tat = next(i for i, (_, v) in enumerate(viec) if v[0] == "tat")
        self.assertEqual(viec[i_tat - 1][1][0], "bao")
        self.assertIn("Hết giờ", viec[i_tat - 1][1][1])

    def test_bat_lai_van_bi_tat(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 61 * PHUT)
        _, t = xem(l, t, 5 * PHUT, bat=False)
        viec, _ = xem(l, t, 15)
        self.assertTrue(loai(viec, "tat"))

    def test_con_bat_thi_tat_tiep_nhung_khong_don_dap(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 61 * PHUT)
        viec, _ = xem(l, t, 60)
        self.assertGreaterEqual(len(loai(viec, "tat")), 3)
        self.assertLessEqual(len(loai(viec, "tat")), 7)

    def test_mac_ngu_day_khong_bi_cong_don_ca_khoang_ngu(self):
        l = Luat(CauHinh())
        l.nhip(SANG_T6, 3600, True, "youtube")
        self.assertLessEqual(l.da_xem, 15)

    def test_qua_nua_dem_thi_tinh_lai(self):
        l = Luat(CauHinh())
        _, _ = xem(l, SANG_T6, 30 * PHUT)
        self.assertEqual(l.con_lai(SANG_T7), 120 * PHUT)
        self.assertEqual(l.theo_app, {})


class TestKhungGio(unittest.TestCase):
    def test_truoc_7h_va_sau_20h30_khong_cho_xem(self):
        for gio in ("06:59:00", "20:30:00", "23:10:00"):
            l = Luat(CauHinh())
            viec, _ = xem(l, luc("2026-12-25 " + gio), 15)
            self.assertTrue(loai(viec, "tat"), gio)

    def test_trong_khung_gio_thi_cho_xem(self):
        for gio in ("07:00:00", "20:00:00"):
            l = Luat(CauHinh())
            viec, _ = xem(l, luc("2026-12-25 " + gio), 15)
            self.assertFalse(loai(viec, "tat"), gio)

    def test_gan_20h30_thi_con_lai_tinh_theo_khung_gio(self):
        self.assertEqual(Luat(CauHinh()).con_lai(luc("2026-12-25 20:20:00")), 10 * PHUT)

    def test_loi_nhan_noi_dung_ly_do(self):
        l = Luat(CauHinh())
        viec, _ = xem(l, luc("2026-12-25 21:00:00"), 15)
        self.assertIn("07:00", loai(viec, "bao")[0][1][1])


class TestCanhBao(unittest.TestCase):
    def test_bao_moc_10_5_1_phut_moi_moc_mot_lan(self):
        l = Luat(CauHinh())
        viec, _ = xem(l, SANG_T6, 60 * PHUT - 3)
        moc = [(s, v[1]) for s, v in loai(viec, "bao")]
        self.assertEqual([s // 60 for s, _ in moc], [50, 55, 59])
        self.assertIn("10 phút", moc[0][1])
        self.assertIn("5 phút", moc[1][1])
        self.assertIn("1 phút", moc[2][1])

    def test_han_muc_3_phut_bao_dung_so_phut_that(self):
        l = Luat(CauHinh(ngay_thuong=3))
        viec, _ = xem(l, SANG_T6, 170)
        bao = [v[1] for _, v in loai(viec, "bao")]
        self.assertEqual(len(bao), 2)
        self.assertIn("3 phút", bao[0])
        self.assertIn("1 phút", bao[1])

    def test_sau_khi_cong_gio_thi_bao_lai(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 56 * PHUT)
        l.them_gio(t, 30)
        viec, _ = xem(l, t, 34 * PHUT - 6)
        self.assertEqual(len(loai(viec, "bao")), 3)


class TestThemGio(unittest.TestCase):
    def test_them_30_phut_khi_con_gio(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 20 * PHUT)
        l.them_gio(t, 30)
        self.assertEqual(l.con_lai(t), 70 * PHUT)

    def test_them_30_phut_khi_da_het_duoc_dung_30_phut(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 61 * PHUT)
        l.them_gio(t, 30)
        self.assertEqual(l.con_lai(t), 30 * PHUT)

    def test_them_30_phut_sau_20h30_van_xem_duoc(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 21:00:00")
        l.them_gio(t, 30)
        self.assertEqual(l.con_lai(t), 30 * PHUT)
        viec, t = xem(l, t, 29 * PHUT)
        self.assertFalse(loai(viec, "tat"))
        viec, t = xem(l, t, 2 * PHUT)
        self.assertTrue(loai(viec, "tat"))

    def test_them_gio_buoi_sang_som_khong_mo_luon_toi_toi(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 06:00:00")
        l.them_gio(t, 30)
        self.assertEqual(l.con_lai(t), 30 * PHUT)
        self.assertEqual(l.con_lai(luc("2026-12-25 06:45:00")), 0)

    def test_them_gio_vat_qua_7h_sang_khong_bi_ngat_giua_chung(self):
        l = Luat(CauHinh())
        l.them_gio(luc("2026-12-25 06:50:00"), 30)
        self.assertGreater(l.con_lai(luc("2026-12-25 07:05:00")), 0)
        self.assertGreater(l.con_lai(luc("2026-12-25 07:30:00")), 0)

    def test_gio_thuong_khong_mang_sang_hom_sau(self):
        l = Luat(CauHinh())
        l.them_gio(SANG_T6, 30)
        self.assertEqual(l.con_lai(SANG_T7), 120 * PHUT)


class TestDatNgay(unittest.TestCase):
    def test_dat_15_phut_thi_con_dung_15_phut_du_truoc_do_con_nhieu_hay_it(self):
        for da_xem in (0, 20 * PHUT, 61 * PHUT):
            l = Luat(CauHinh())
            _, t = xem(l, SANG_T6, da_xem)
            l.dat_con(t, 15)
            self.assertEqual(l.con_lai(t), 15 * PHUT)
            viec, _ = xem(l, t, 15 * PHUT + 15)
            tat = loai(viec, "tat")
            self.assertGreaterEqual(tat[0][0], 15 * PHUT)

    def test_ngoai_khung_gio_van_dat_duoc(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 21:00:00")
        l.dat_con(t, 15)
        self.assertEqual(l.con_lai(t), 15 * PHUT)
        viec, _ = xem(l, t, 14 * PHUT)
        self.assertFalse(loai(viec, "tat"))

    def test_gan_het_khung_gio_van_du_so_phut_da_dat(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 20:25:00")
        l.dat_con(t, 30)
        self.assertEqual(l.con_lai(t), 30 * PHUT)

    def test_dat_lai_ngan_hon_thi_bo_phan_gio_mo_them_truoc_do(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 21:00:00")
        l.dat_con(t, 60)
        l.dat_con(t, 10)
        self.assertEqual(l.con_lai(t), 10 * PHUT)

    def test_dang_che_do_nguoi_lon_thi_quay_ve_tinh_gio(self):
        l = Luat(CauHinh())
        l.nguoi_lon(SANG_T6, True)
        l.dat_con(SANG_T6, 15)
        self.assertFalse(l.dang_nguoi_lon(SANG_T6))

    def test_khong_bao_lai_moc_da_qua(self):
        l = Luat(CauHinh(canh_bao=(20, 10, 5, 1)))
        l.dat_con(SANG_T6, 15)
        viec, _ = xem(l, SANG_T6, 4 * PHUT)
        self.assertEqual(loai(viec, "bao"), [])

    def test_hom_sau_ve_muc_binh_thuong(self):
        l = Luat(CauHinh())
        l.dat_con(SANG_T6, 15)
        self.assertEqual(l.con_lai(SANG_T7), 120 * PHUT)

    def test_khoi_dong_lai_van_nho(self):
        l = Luat(CauHinh())
        l.dat_con(SANG_T6, 15)
        self.assertEqual(Luat(CauHinh(), l.xuat()).con_lai(SANG_T6), 15 * PHUT)


class TestNguoiLon(unittest.TestCase):
    def test_khong_tru_gio_va_khong_tat(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 21:00:00")
        l.nguoi_lon(t, True)
        viec, t = xem(l, t, 60 * PHUT)
        self.assertEqual(viec, [])
        self.assertEqual(l.da_xem, 0)

    def test_tu_het_sau_3_tieng(self):
        l = Luat(CauHinh())
        t = luc("2026-12-25 21:00:00")
        l.nguoi_lon(t, True)
        viec, _ = xem(l, t, 3 * 3600 + 30)
        self.assertGreaterEqual(loai(viec, "tat")[0][0], 3 * 3600)

    def test_tat_tv_10_phut_thi_tu_het(self):
        l = Luat(CauHinh())
        l.nguoi_lon(SANG_T6, True)
        _, t = xem(l, SANG_T6, 5 * PHUT)
        _, t = xem(l, t, 9 * PHUT, bat=False)
        self.assertTrue(l.dang_nguoi_lon(t))
        _, t = xem(l, t, 2 * PHUT, bat=False)
        self.assertFalse(l.dang_nguoi_lon(t))

    def test_bam_tat_che_do(self):
        l = Luat(CauHinh())
        l.nguoi_lon(SANG_T6, True)
        l.nguoi_lon(SANG_T6 + 5, False)
        self.assertFalse(l.dang_nguoi_lon(SANG_T6 + 6))


class TestLuuTru(unittest.TestCase):
    def test_khoi_dong_lai_van_nho_so_phut_da_xem(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 40 * PHUT)
        l.them_gio(t, 30)
        l2 = Luat(CauHinh(), l.xuat())
        self.assertEqual(l2.con_lai(t), l.con_lai(t))
        self.assertEqual(l2.theo_app, l.theo_app)

    def test_file_luu_hong_thi_bat_dau_lai_thay_vi_chet(self):
        for hong in (None, {}, {"ngay": 5}, {"da_xem": "abc"}, []):
            self.assertEqual(Luat(CauHinh(), hong).con_lai(SANG_T6), 60 * PHUT)


class TestPhienDaChon(unittest.TestCase):
    """Con chọn 5/10/15 phút trước khi xem YouTube."""

    def test_chon_10_phut_thi_dung_10_phut_tat_va_khong_dung_vao_phan_con_lai_cua_ngay(self):
        l = Luat(CauHinh())
        _, t = xem(l, SANG_T6, 5 * PHUT)
        l.chon(t, 10)
        self.assertEqual(l.con_lai(t), 10 * PHUT)
        viec, t2 = xem(l, t, 11 * PHUT)
        self.assertEqual(loai(viec, "bao")[-1], (600, ("bao", "Hết số phút con đã chọn. TV sắp tắt.")))
        self.assertEqual(loai(viec, "tat")[0], (606, ("tat", "hết phiên đã chọn")))
        xem(l, t2, 3, bat=False)
        self.assertIsNone(l.phien)
        self.assertEqual(round(l.con_lai(t2) / PHUT), 45)

    def test_vua_chon_xong_thi_khong_bao_ngay_con_5_phut(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        viec, _ = xem(l, SANG_T6, 30)
        self.assertEqual(viec, [])

    def test_muc_chon_theo_gio_con_lai(self):
        def muc(con):
            l = Luat(CauHinh())
            l.da_xem, l.ngay = 3600 - con, "2026-12-25"
            return l.muc_chon(SANG_T6)
        self.assertEqual(muc(40 * PHUT), [5, 10, 15])
        self.assertEqual(muc(15 * PHUT), [5, 10, 15])
        self.assertEqual(muc(13 * PHUT), [5, 10, 13])
        self.assertEqual(muc(10 * PHUT + 20), [5, 11])
        self.assertEqual(muc(3 * PHUT), [3])
        self.assertEqual(muc(0), [])

    def test_khong_chon_duoc_nhieu_hon_muc_cho_san(self):
        l = Luat(CauHinh())
        for sai in (0, 7, 60, "5", True, None):
            with self.assertRaises(ValueError, msg=repr(sai)):
                l.chon(SANG_T6, sai)
        self.assertIsNone(l.phien)

    def test_dang_trong_phien_thi_khong_chon_lai_de_an_gian(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        _, t = xem(l, SANG_T6, 4 * PHUT)
        with self.assertRaises(ValueError):
            l.chon(t, 15)
        self.assertEqual(l.con_lai(t), PHUT)

    def test_mat_mang_vai_phut_van_giu_phien_tat_lau_thi_chon_lai(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 15)
        _, t = xem(l, SANG_T6, 5 * PHUT)
        _, t = xem(l, t, 5 * PHUT, bat=False)
        self.assertEqual(l.con_lai(t), 10 * PHUT)
        _, t = xem(l, t, 6 * PHUT, bat=False)
        self.assertIsNone(l.phien)

    def test_khoi_dong_lai_giua_phien_van_nho(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 15)
        _, t = xem(l, SANG_T6, 5 * PHUT)
        l2 = Luat(CauHinh(), l.xuat())
        self.assertEqual(l2.con_lai(t), 10 * PHUT)
        self.assertIsNone(Luat(CauHinh(), Luat(CauHinh()).xuat()).phien)

    def test_phu_huynh_dat_phut_thi_con_van_phai_chon_trong_so_do(self):
        l = Luat(CauHinh())
        l.dat_con(SANG_T6, 12)
        self.assertEqual((l.phien, l.muc_chon(SANG_T6)), (None, [5, 10, 12]))

    def test_phu_huynh_dat_phut_giua_phien_thi_phien_theo_so_moi(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        l.dat_con(SANG_T6, 20)
        self.assertEqual((l.phien, l.con_lai(SANG_T6)), (20 * PHUT, 20 * PHUT))

    def test_bo_phien_do_ban_cu_luu_khi_phu_huynh_dat_phut(self):
        self.assertIsNone(Luat(CauHinh(), {"ngay": "2026-12-25", "phien": 1720.7}).phien)

    def test_phu_huynh_them_30_giua_phien_thi_duoc_them_that(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        _, t = xem(l, SANG_T6, 3 * PHUT)
        l.them_gio(t, 30)
        self.assertEqual(l.con_lai(t), 32 * PHUT)

    def test_them_30_luc_chua_chon_thi_khong_tu_tao_phien(self):
        l = Luat(CauHinh())
        l.them_gio(SANG_T6, 30)
        self.assertEqual((l.phien, l.con_lai(SANG_T6)), (None, 90 * PHUT))

    def test_nguoi_lon_xem_xong_thi_con_chon_lai_tu_dau(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        l.nguoi_lon(SANG_T6, True)
        l.nguoi_lon(SANG_T6 + 60, False)
        self.assertIsNone(l.phien)

    def test_dang_hien_bang_chon_thi_khong_tru_gio(self):
        l = Luat(CauHinh())
        for i in range(20):
            l.nhip(SANG_T6 + i * 3, 0, True, "bang")
        self.assertEqual((l.con_lai(SANG_T6), l.theo_app), (60 * PHUT, {}))


class TestManChe(unittest.TestCase):
    """Màn che hiện được thì hết giờ chỉ che, không tắt TV."""

    def chay(self, l, t, giay, che_duoc=True):
        viec = []
        for _ in range(giay // 3):
            t += 3
            viec += [(round(t - SANG_T6), v) for v in l.nhip(t, 3, True, "youtube", che_duoc)]
        return viec, t

    def test_het_gio_thi_che_ngay_va_khong_tat(self):
        l = Luat(CauHinh(canh_bao=[]))
        viec, t = self.chay(l, SANG_T6, 3700)
        self.assertEqual(viec[0], (3600, ("che", "ngay")))
        self.assertEqual({v for _, v in viec}, {("che", "ngay")})
        self.assertEqual(l.da_xem, 3600)

    def test_ly_do(self):
        l = Luat(CauHinh())
        self.assertEqual(l.ly_do_het(SANG_T6), "")
        l.chon(SANG_T6, 5)
        l.phien = 0
        self.assertEqual(l.ly_do_het(SANG_T6), "phien")
        self.assertEqual(l.ly_do_het(luc("2026-12-25 21:00:00")), "ngoai_gio")
        l.da_xem = 3600
        self.assertEqual(l.ly_do_het(SANG_T6), "ngay")
        l.nguoi_lon(SANG_T6, True)
        self.assertEqual(l.ly_do_het(SANG_T6), "")

    def test_man_che_hong_giua_chung_thi_bao_roi_moi_tat(self):
        l = Luat(CauHinh(canh_bao=[]))
        _, t = self.chay(l, SANG_T6, 3630)
        viec, _ = self.chay(l, t, 30, che_duoc=False)
        self.assertEqual([v[0] for _, v in viec][:2], ["bao", "tat"])

    def test_het_so_phut_da_chon_thi_chon_tiep_duoc(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        with self.assertRaises(ValueError):
            l.chon_tiep(SANG_T6)          # chưa hết phiên
        l.phien = 0
        l.chon_tiep(SANG_T6)
        self.assertEqual((l.phien, l.muc_chon(SANG_T6)), (None, [5, 10, 15]))

    def test_het_gio_ca_ngay_thi_khong_chon_tiep_duoc(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 5)
        l.phien, l.da_xem = 0, 3600
        with self.assertRaises(ValueError):
            l.chon_tiep(SANG_T6)

    def test_nho_so_phut_da_chon_de_ghi_len_man_che(self):
        l = Luat(CauHinh())
        l.chon(SANG_T6, 10)
        self.assertEqual(Luat(CauHinh(), l.xuat()).phien_phut, 10)
        l.them_gio(SANG_T6, 30)
        self.assertEqual(l.phien_phut, 0)


class TestCauHinh(unittest.TestCase):
    def test_doc_tu_file(self):
        c = CauHinh.tu_dict({"phut_ngay_thuong": 45, "phut_cuoi_tuan": 90,
                             "gio_bat_dau": "08:00", "gio_ket_thuc": "19:30",
                             "canh_bao_phut": [5]})
        self.assertEqual((c.ngay_thuong, c.cuoi_tuan, c.bat_dau, c.ket_thuc, c.canh_bao),
                         (45, 90, "08:00", "19:30", (5,)))

    def test_gia_tri_sai_thi_bao_loi_ro(self):
        for sai in ({"gio_bat_dau": "25:00"}, {"phut_ngay_thuong": -1},
                    {"gio_bat_dau": "21:00", "gio_ket_thuc": "20:00"},
                    {"phut_ngay_thuong": "sáu mươi"}, {"canh_bao_phut": "10"}):
            with self.assertRaises(ValueError, msg=str(sai)):
                CauHinh.tu_dict(sai)


if __name__ == "__main__":
    unittest.main()
