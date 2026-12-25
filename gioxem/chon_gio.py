"""Hai màn hình phủ kín TV, cùng một app cài qua Developer Mode:
- Bảng chọn: YouTube vừa mở thì đè lên hỏi "xem mấy phút", con chọn xong mới quay lại YouTube.
- Màn che: hết giờ thì phủ lên app đang xem, TV không tắt. Phụ huynh cho thêm giờ thì tự về app cũ.

Bảng chọn hỏng thì chỉ mất phần hỏi. Màn che hỏng thì che_duoc() trả về False và luật quay về cách tắt TV.
"""
import logging
import re
import time
from datetime import datetime

from gioxem.tv import KhongThayTV, LoiTV

log = logging.getLogger("gioxem")
APP = "com.gioxemtv.chon"
APP_DONG_HO = "com.gioxemtv.dongho"
# Bản của từng app trên TV; đổi số thì Mac mini tự cài đè đúng app đó. Cài đè làm app đang hiện bị đóng.
BAN, BAN_DONG_HO = "3", "2"
NHA = "com.webos.app.home"
YOUTUBE = re.compile(r"youtube\.leanback\.")
CHO_BANG_LEN = 5         # giây, webOS mở app xong mới báo app nào đang ở trước
CHO_DONG_HO = 2          # giây để app đồng hồ hiện lên rồi thu vào góc
THU_TOI_DA = 4           # mở ngần này lần liền mà app không lên tiếng thì hôm nay thôi dùng
CHE_TOI_DA = 15 * 60     # che lâu thế mà không ai làm gì thì tắt TV cho khỏi lưu ảnh trên OLED


class ChonGio:
    def __init__(self, dv, doc_json, ghi_json):
        self.dv, self._ghi_json, self.ngu = dv, ghi_json, time.sleep
        try:
            d = doc_json(dv._f("chon_gio.json"))
        except (OSError, ValueError):
            d = None
        d = d if isinstance(d, dict) else {}
        self.bat, self.da_cai = d.get("bat") is not False, str(d.get("da_cai") or "")
        self.ban_dong_ho = str(d.get("dong_ho") or self.da_cai)      # file cũ ghi chung một số cho cả hai app
        self._ve = "youtube.leanback.v4"      # app sẽ mở lại sau khi chọn hoặc khi được thêm giờ
        self._che_luc = None                  # lần gần nhất phải phủ màn che lên
        self._mo_luc, self._mo_lan, self._hong_ngay = None, 0, ""

    def _luu(self):
        self._ghi_json(self.dv._f("chon_gio.json"), {"bat": self.bat, "da_cai": self.da_cai,
                                                            "dong_ho": self.ban_dong_ho})

    def dat_bat(self, bat):
        self.bat, self._hong_ngay, self._mo_lan = bat, "", 0
        self._luu()

    def _hong(self, now):
        return self._hong_ngay == datetime.fromtimestamp(now).date().isoformat()

    def tinh_trang(self):
        if not self.dv.dong_ho._cai():
            return "khong"
        if not self.bat:
            return "tat"
        if self._hong(self.dv.gio()):
            return "hong"
        return "bat" if self.da_cai == BAN else "chua_cai"

    # --- mỗi nhịp ---

    def nhip(self, now, bat, app):
        if not self.dv.dong_ho._cai():
            return
        if not bat:
            self._mo_luc = None
            if not self.dv.tv.man_hinh_cho:      # bảo vệ màn hình hiện lên trên màn che thì vẫn tính tiếp 15 phút
                self._che_luc = None
            return
        if self.can_cai_de():
            self.dv.dong_ho._xem_app_con_khong(now)      # bên đó tự lo chuyện thử lại thưa dần
        with self.dv.khoa:
            l = self.dv.luat
            het = l.ly_do_het(now)
            hoi = self.bat and l.phien is None and not l.dang_nguoi_lon(now)
        if het:
            return      # việc che do luật quyết, xem che()
        self._che_luc = None
        try:
            if app == APP:
                if not (hoi and YOUTUBE.match(self._ve)):
                    self._ve_lai(now)
            elif YOUTUBE.match(app or "") and hoi and self._dung_duoc(now):
                self._ve = app
                if self._mo(now):
                    log.info("Hỏi trên TV: xem YouTube mấy phút?")
        except LoiTV as e:
            self._loi(e, app)

    def _dung_duoc(self, now):
        return self.dv.dong_ho._cai() and self.da_cai == BAN and not self._hong(now)

    def _loi(self, e, app):
        log.warning("Bảng chọn giờ trên TV: %s", e)
        if not isinstance(e, KhongThayTV) and app != APP:      # TV không có app này: cài lại
            self.da_cai = ""
            self._luu()

    def _ve_lai(self, now):
        try:
            if self.dv.dong_ho.mo_kem(now):
                self.ngu(CHO_DONG_HO)      # đồng hồ hiện xong mới thành ô nổi, app mở sau sẽ nằm dưới nó
        except LoiTV as e:
            log.warning("Đồng hồ trên TV: %s", e)
        self.dv.tv.mo_app(self._ve)

    def _mo(self, now):
        """Phủ app lên TV. Trả về True nếu vừa gửi lệnh mở."""
        if self._mo_luc is not None and now - self._mo_luc < CHO_BANG_LEN:
            return False
        if self.dv.dong_ho.vua_goi(now, CHO_DONG_HO):      # đồng hồ đang lên, mở chồng ngay thì bị nó che
            return False
        if self._mo_lan >= THU_TOI_DA:
            log.error("Mở %d lần mà bảng trên TV không lên, hôm nay thôi dùng", self._mo_lan)
            self._hong_ngay = datetime.fromtimestamp(now).date().isoformat()
            return False
        self.dv.tv.mo_app(APP, dict(self._du_lieu(now), url=self.dv.dia_chi_mac_mini("/chon")))
        self._mo_luc = now
        self._mo_lan += 1
        return True

    # --- màn che khi hết giờ ---

    def che_duoc(self, now):
        return self._dung_duoc(now)

    def che(self, now, app):
        """Luật gọi mỗi nhịp khi hết giờ. Con thoát ra app nào thì phủ lên lại app đó."""
        if app == APP:
            self._che_luc = self._che_luc or now
            return
        if self._che_luc is None or (app and app != NHA):
            self._ve = app or NHA
        try:
            if self._mo(now):
                log.info("Hết giờ, che màn hình (đang ở %s)", app)
                self._che_luc = now
        except LoiTV as e:
            self._loi(e, app)

    def che_qua_lau(self, now):
        if self._che_luc is None or now - self._che_luc < CHE_TOI_DA:
            return False
        self._che_luc = now - CHE_TOI_DA + 30      # TV không chịu tắt thì nửa phút sau gửi lại
        return True

    # --- bảng gọi về ---

    def _tu_tv(self, ip):
        return ip in (self.dv.noi.get("ips") or [self.dv.noi.get("ip")])

    def app_hoi(self, ip):
        now = self.dv.gio()
        if self._tu_tv(ip):
            self._mo_lan, self._mo_luc = 0, None
        return self._du_lieu(now)

    def _du_lieu(self, now):
        with self.dv.khoa:
            l = self.dv.luat
            d, het = {"muc": l.muc_chon(now), "con": -(-l._con_ngay(now) // 60)}, l.ly_do_het(now)
            if het:
                d.update(het=het, phut=l.phien_phut, gio=[l.cau_hinh.bat_dau, l.cau_hinh.ket_thuc])
            return d

    def chon_tiep(self, ip):
        if not self._tu_tv(ip):
            raise ValueError("Chỉ chọn được trên TV")
        with self.dv.khoa:
            self.dv.luat.chon_tiep(self.dv.gio())
        log.info("Con bấm Chọn tiếp")
        self.dv.co_lenh.set()

    def chon(self, ip, phut):
        """Không có PIN, nhưng chỉ nhận từ TV và chỉ chọn được trong số giờ con đang có."""
        if not self._tu_tv(ip):
            raise ValueError("Chỉ chọn được trên TV")
        with self.dv.khoa:
            self.dv.luat.chon(self.dv.gio(), phut)
        log.info("Con chọn xem YouTube %d phút", phut)
        self.dv.luu()
        self.dv.co_lenh.set()

    # --- cài lên TV: đồng hồ lo phần chạy lệnh, xong thì báo về đây ---

    def can_cai_de(self):
        """Những app mà TV đang giữ bản cũ, phải cài đè dù đã có."""
        return [a for a, cu, moi in ((APP, self.da_cai, BAN), (APP_DONG_HO, self.ban_dong_ho, BAN_DONG_HO)) if cu != moi]

    def cai_xong(self):
        if self.can_cai_de():
            self.da_cai, self.ban_dong_ho = BAN, BAN_DONG_HO
            self._luu()
