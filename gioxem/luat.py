"""Luật giờ xem: chỉ tính toán, không đụng mạng hay file."""
import math
from datetime import datetime

BUOC_TOI_DA = 15          # giây; lâu hơn nghĩa là Mac vừa ngủ dậy, không tính cả khoảng đó
CHO_DOC_THONG_BAO = 6     # giây, từ lúc báo hết giờ tới lúc tắt
TAT_LAI_SAU = 10          # giây, nếu TV vẫn bật
NGUOI_LON_TOI_DA = 3 * 3600
NGUOI_LON_TV_TAT = 10 * 60
MUC_CHON = (5, 10, 15)    # phút, con chọn trước khi xem YouTube
PHIEN_TV_TAT = 10 * 60    # TV tắt lâu hơn thế thì lần sau chọn lại


def _gio(text):
    try:
        t = datetime.strptime(text, "%H:%M")
    except (TypeError, ValueError):
        raise ValueError("Giờ phải viết dạng HH:MM, đang là %r" % (text,))
    return t.hour, t.minute


def _so(value, ten):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1440:
        raise ValueError("%s phải là số phút từ 0 đến 1440, đang là %r" % (ten, value))
    return value


class CauHinh:
    def __init__(self, ngay_thuong=60, cuoi_tuan=120, bat_dau="07:00", ket_thuc="20:30",
                 canh_bao=(10, 5, 1)):
        self.ngay_thuong = _so(ngay_thuong, "phut_ngay_thuong")
        self.cuoi_tuan = _so(cuoi_tuan, "phut_cuoi_tuan")
        if _gio(bat_dau) >= _gio(ket_thuc):
            raise ValueError("gio_bat_dau phải sớm hơn gio_ket_thuc")
        self.bat_dau, self.ket_thuc = bat_dau, ket_thuc
        if not isinstance(canh_bao, (list, tuple)):
            raise ValueError("canh_bao_phut phải là danh sách, ví dụ [10, 5, 1]")
        self.canh_bao = tuple(_so(p, "canh_bao_phut") for p in canh_bao)

    @classmethod
    def tu_dict(cls, d):
        ten = {"phut_ngay_thuong": "ngay_thuong", "phut_cuoi_tuan": "cuoi_tuan",
               "gio_bat_dau": "bat_dau", "gio_ket_thuc": "ket_thuc", "canh_bao_phut": "canh_bao"}
        return cls(**{ten[k]: v for k, v in d.items() if k in ten})


class Luat:
    """nhip() được gọi vài giây một lần và trả về việc cần làm với TV:
    ("bao", lời nhắn), ("tat", lý do) hoặc ("che", lý do) khi TV hiện được màn che."""

    def __init__(self, cau_hinh, da_luu=None):
        self.cau_hinh = cau_hinh
        d = da_luu if isinstance(da_luu, dict) else {}

        def so(khoa):
            v = d.get(khoa, 0)
            ok = isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            return v if ok else 0

        self.ngay = d.get("ngay") if isinstance(d.get("ngay"), str) else ""
        self.da_xem = so("da_xem")
        self.thuong = so("thuong")
        self.mo_them_den = so("mo_them_den")
        self.nguoi_lon_den = so("nguoi_lon_den")
        self.nguoi_lon_moc = so("nguoi_lon_moc")
        app = d.get("theo_app")
        self.theo_app = {str(k): v for k, v in app.items() if isinstance(v, (int, float))} \
            if isinstance(app, dict) else {}
        # Phiên: số giây còn lại của lần chọn gần nhất; None là chưa chọn, chỉ có hạn mức của ngày
        self.phien = max(0, so("phien_con")) if d.get("phien_con") is not None else None
        self.phien_moc = so("phien_moc")
        self.phien_phut = int(so("phien_phut"))      # số phút con đã chọn, để ghi lên màn che
        self._da_bao = set()
        self._chan_tu = None
        self._tat_luc = None

    def xuat(self):
        d = {k: getattr(self, k) for k in ("ngay", "da_xem", "thuong", "mo_them_den", "nguoi_lon_den",
                                           "nguoi_lon_moc", "phien_moc", "phien_phut")}
        return dict(d, theo_app=dict(self.theo_app), phien_con=self.phien)      # bản sao, vì ghi file ở luồng khác

    # --- tính giờ ---

    def _sang_ngay(self, now):
        ngay = datetime.fromtimestamp(now).date().isoformat()
        if ngay != self.ngay:
            self.ngay, self.da_xem, self.thuong, self.theo_app = ngay, 0, 0, {}
            self.phien = None
            self._da_bao.clear()

    def han_muc(self, now):
        cuoi_tuan = datetime.fromtimestamp(now).weekday() >= 5
        return 60 * (self.cau_hinh.cuoi_tuan if cuoi_tuan else self.cau_hinh.ngay_thuong)

    def _con_han_muc(self, now):
        return self.han_muc(now) + self.thuong - self.da_xem

    def _con_khung_gio(self, now):
        n = datetime.fromtimestamp(now)
        dau, cuoi = (n.replace(hour=h, minute=m, second=0, microsecond=0).timestamp()
                     for h, m in (_gio(self.cau_hinh.bat_dau), _gio(self.cau_hinh.ket_thuc)))
        den = self.mo_them_den if now < self.mo_them_den else now
        if dau <= max(now, den) and now < cuoi:
            den = max(den, cuoi)
        return den - now

    def con_lai(self, now):
        """Số giây còn được xem: của phiên đang chọn, không thì của cả ngày."""
        con = self._con_ngay(now)
        return con if self.phien is None else min(con, self.phien)

    def _con_ngay(self, now):
        self._sang_ngay(now)
        return max(0, min(self._con_han_muc(now), self._con_khung_gio(now)))

    def ly_do_het(self, now):
        """"" khi còn được xem, không thì vì sao hết: ngoài khung giờ, hết phiên đã chọn, hay hết cả ngày."""
        if self.dang_nguoi_lon(now) or self.con_lai(now) > 0:
            return ""
        return "ngoai_gio" if self._con_khung_gio(now) <= 0 else "phien" if self._con_ngay(now) > 0 else "ngay"

    # --- con chọn ---

    def muc_chon(self, now):
        """Các số phút con được chọn. Còn ít hơn 15 phút thì mức cuối là đúng phần còn lại."""
        con = math.ceil(self._con_ngay(now) / 60)
        if con >= MUC_CHON[-1]:
            return list(MUC_CHON)
        return [p for p in MUC_CHON if p <= con - 2] + ([con] if con else [])

    def chon(self, now, phut):
        if self.phien is not None:
            raise ValueError("Đang trong giờ đã chọn")
        if type(phut) is not int or phut not in self.muc_chon(now):
            raise ValueError("Không có mức này")
        self.phien, self.phien_moc, self.phien_phut = phut * 60, now, phut
        self._vua_dinh(phut)

    def chon_tiep(self, now):
        """Hết số phút đã chọn mà trong ngày còn giờ thì cho chọn lần nữa."""
        if self.ly_do_het(now) != "phien":
            raise ValueError("Chưa chọn tiếp được")
        self.phien, self._chan_tu = None, None

    def _vua_dinh(self, phut):
        """Vừa có người định số phút thì khỏi báo lại ngay các mốc lớn hơn số đó."""
        self._chan_tu = None
        self._da_bao = {p for p in self.cau_hinh.canh_bao if phut <= p}

    # --- phụ huynh bấm ---

    def them_gio(self, now, phut):
        muon = self.con_lai(now) + phut * 60
        self.thuong += max(0, muon - self._con_han_muc(now))
        if self._con_khung_gio(now) < muon:
            self.mo_them_den = now + muon
        if self.phien is not None:
            self.phien, self.phien_phut = muon, 0
        self._chan_tu = None

    def dat_con(self, now, phut):
        """Bỏ hết phần đang còn, từ lúc này còn đúng ngần ấy phút."""
        self._sang_ngay(now)
        muon = phut * 60
        self.thuong = muon - (self.han_muc(now) - self.da_xem)
        self.mo_them_den = 0
        if self._con_khung_gio(now) < muon:
            self.mo_them_den = now + muon
        self.nguoi_lon(now, False)
        if self.phien is not None:      # đang giữa phiên thì theo số mới; chưa chọn thì mở YouTube vẫn phải chọn
            self.phien, self.phien_phut = muon, phut
        self._vua_dinh(phut)

    def nguoi_lon(self, now, bat):
        self.nguoi_lon_den = now + NGUOI_LON_TOI_DA if bat else 0
        self.nguoi_lon_moc = now
        if bat:
            self.phien = None

    def dang_nguoi_lon(self, now):
        return now < self.nguoi_lon_den and now - self.nguoi_lon_moc < NGUOI_LON_TV_TAT

    # --- chạy nền ---

    def nhip(self, now, buoc, tv_bat, app, che_duoc=False):
        self._sang_ngay(now)
        if not tv_bat:
            self._chan_tu = None
            if self.phien is not None and (self.phien <= 0 or now - self.phien_moc >= PHIEN_TV_TAT):
                self.phien = None
            return []
        self.phien_moc = now
        if self.dang_nguoi_lon(now):
            self.nguoi_lon_moc = now
            self._chan_tu = None
            return []

        if self._chan_tu is None and buoc > 0:
            buoc = min(buoc, BUOC_TOI_DA)
            self.da_xem += buoc
            if self.phien is not None:
                self.phien = max(0, self.phien - buoc)
            self.theo_app[app or "khác"] = self.theo_app.get(app or "khác", 0) + buoc

        con = self.con_lai(now)
        if con <= 0:
            return self._chan(now, che_duoc)
        self._chan_tu = None
        return self._canh_bao(con)

    def _chan(self, now, che_duoc):
        ly_do = self.ly_do_het(now)
        if self._chan_tu is None:
            self._chan_tu, self._tat_luc = now, None
        if che_duoc:
            self._tat_luc = None
            return [("che", ly_do)]
        if self._tat_luc is None:
            self._tat_luc = now + CHO_DOC_THONG_BAO
            return [("bao", {"ngoai_gio": "Ngoài giờ xem TV (%s - %s). TV sắp tắt."
                             % (self.cau_hinh.bat_dau, self.cau_hinh.ket_thuc),
                             "phien": "Hết số phút con đã chọn. TV sắp tắt."}
                     .get(ly_do, "Hết giờ xem TV hôm nay. TV sắp tắt."))]
        if now >= self._tat_luc:
            self._tat_luc = now + TAT_LAI_SAU
            return [("tat", {"ngoai_gio": "ngoài khung giờ", "phien": "hết phiên đã chọn"}.get(ly_do, "hết hạn mức"))]
        return []

    def _canh_bao(self, con):
        toi_moc = {p for p in self.cau_hinh.canh_bao if con <= p * 60}
        self._da_bao &= toi_moc            # được cộng giờ thì mốc cũ sẽ báo lại
        moi = toi_moc - self._da_bao
        if not moi:
            return []
        self._da_bao |= moi
        return [("bao", "Còn %d phút xem TV." % math.ceil(con / 60))]
