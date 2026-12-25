"""Đồng hồ đếm ngược nhỏ ở góc TV: một app cài qua Developer Mode, tự hỏi số phút còn lại.

Mở một app mới thì webOS ngắt app đang xem (YouTube mất video), còn gọi lại app đang chạy sẵn thì
không. Nên chỉ mở lần đầu lúc TV vừa bật, ở màn hình chính hoặc đang ở HDMI/truyền hình.
Đây chỉ là phần trang trí: hỏng kiểu gì cũng không được ảnh hưởng việc đếm giờ và tắt TV.
"""
import contextlib
import json
import logging
import os
import re
import signal
import socket
import subprocess
import threading
import urllib.parse
import urllib.request
from datetime import datetime

from gioxem.chon_gio import APP as APP_CHON, APP_DONG_HO as APP
from gioxem.tv import KhongThayTV, LoiTV

log = logging.getLogger("gioxem")
NHA = "com.webos.app.home"
NGAT_KHONG_SAO = re.compile(r"com\.webos\.app\.(home|hdmi\d|livetv)$")
VUA_BAT = 15          # giây đầu sau khi bật TV, chưa ai xem gì
IM_QUA = 25           # app hỏi 10 giây một lần; im lâu hơn thế là không còn hiện
GOI_LAI = 20
CHUA_CAI = 600
GIA_HAN_KHI_CON = 900  # giờ, trên tối đa 1000
CAI_LAI_SAU = 3600     # Developer Mode tắt thì mỗi giờ mới thử lại
THU_LAI_SAU = 60       # trục trặc khác (TV vừa bật, mạng chập chờn) thì mỗi phút
THU_LAI_THUA = 600     # vẫn hỏng sau THU_LAI_LAN lần thì thưa ra
THU_LAI_LAN = 5
IM_NHIEU = 6           # mở ngần này lần mà app không hỏi giờ thì xem nó còn trên TV không
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LG = "https://developer.lge.com/secure/"


def gia_han(token, goc=LG):
    """Gia hạn phiên Developer Mode, trả về số giờ còn lại."""
    def goi(viec):
        try:
            with urllib.request.urlopen(goc + viec + "DevModeSession.dev?"
                                        + urllib.parse.urlencode({"sessionToken": token}), timeout=15) as r:
                d = json.loads(r.read(5000))
        except (OSError, ValueError) as e:
            raise ValueError("không gọi được LG (%s)" % type(e).__name__) from None
        return d if isinstance(d, dict) else {}

    def con():
        d = goi("Check")
        gio = re.fullmatch(r"(\d+):\d+:\d+", str(d.get("errorMsg")))
        if d.get("result") != "success" or not gio:
            raise ValueError("LG trả lời: %s" % str(d.get("errorMsg"))[:60].replace(token, "***"))
        return int(gio.group(1))

    gio = con()
    if gio >= GIA_HAN_KHI_CON:
        return gio
    goi("Reset")
    return con()


@contextlib.contextmanager
def cau_noi(dich):
    """Mở một cổng trên chính máy Mac, chuyển thẳng tới TV.

    macOS có thể chặn Node.js ra mạng nhà (báo EHOSTUNREACH) dù chương trình này vẫn ra được, nên công cụ
    của LG chỉ nói chuyện với 127.0.0.1 còn phần ra mạng do ở đây làm.
    """
    may, xong = socket.create_server(("127.0.0.1", 0)), threading.Event()
    may.settimeout(0.5)

    def bom(a, b):
        try:
            while True:
                d = a.recv(65536)
                if not d:
                    break
                b.sendall(d)
            b.shutdown(socket.SHUT_WR)
        except OSError:
            for s in (a, b):      # đứt một đầu thì ngắt cả hai cho đầu kia khỏi chờ
                with contextlib.suppress(OSError):
                    s.shutdown(socket.SHUT_RDWR)

    def noi(khach):
        try:
            tv = socket.create_connection(dich, 10)
            tv.settimeout(None)
        except OSError as e:
            log.warning("Cầu nối không tới được TV: %s", e)
            khach.close()
            return
        with khach, tv:
            ve = threading.Thread(target=bom, args=(tv, khach), daemon=True)
            ve.start()
            bom(khach, tv)
            ve.join(30)

    def nhan():
        while not xong.is_set():
            try:
                khach, _ = may.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            khach.settimeout(None)
            threading.Thread(target=noi, args=(khach,), daemon=True).start()

    luong = threading.Thread(target=nhan, daemon=True)
    luong.start()
    try:
        yield may.getsockname()[1]
    finally:
        xong.set()
        luong.join(5)
        may.close()


def cai_lai(ip, npx, cai_de=()):
    """Chạy cai_lai_dong_ho.sh, trả về mã thoát của nó. cai_de: những app phải cài đè dù TV đã có."""
    if not npx or not os.path.exists(npx):
        raise ValueError("không thấy Node.js trên Mac, cần chạy lại cai_dong_ho.sh")
    with cau_noi((ip, 9922)) as cong:
        # launchd cho rất ít biến môi trường nên phải tự đặt
        p = subprocess.Popen(["/bin/bash", os.path.join(GOC, "cai_lai_dong_ho.sh"), ip, " ".join(cai_de), str(cong)],
                             cwd=GOC, start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env={"HOME": os.path.expanduser("~"), "LANG": "en_US.UTF-8",
                                  "PATH": os.path.dirname(npx) + ":/usr/bin:/bin:/usr/sbin:/sbin"})
        try:
            ra = p.communicate(timeout=300)[0]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
            raise ValueError("cài lại quá 5 phút chưa xong") from None
    log.info("Cài app lên TV (mã %d): %s", p.returncode, ra.decode("utf-8", "replace").strip()[-600:])
    return p.returncode


class DongHo:
    def __init__(self, dv):
        self.dv, self.gia_han = dv, gia_han
        self.dev_con, self.dev_loi = None, ""
        self._bat_luc = self._hoi_luc = self._goi_luc = None
        self._cho = GOI_LAI
        self._hoi_app_luc = 0
        self._da_tat = False                   # đã từng thấy TV tắt, tức lần bật sau là vừa bật thật
        self._truoc, self._che = None, 0       # app xem trước đó; số nhịp liền bị đồng hồ che màn hình
        self._hong_ngay = ""
        self._gia_han_luc, self._luong = 0, None
        self._cai_tu, self._luong_cai, self._im, self._mat_dev = 0, None, 0, False
        self._cai_hong = 0        # số lần cài hỏng liền nhau

    def cai_lai(self, ip):
        with open(self.dv._f("dong_ho.json"), encoding="utf-8") as f:
            return cai_lai(ip, json.load(f).get("npx"), self.dv.chon.can_cai_de())

    def _cai(self):
        return os.path.exists(self.dv._f("dong_ho.json"))

    def tinh_trang(self):
        if not self._cai():
            return "khong"
        now = self.dv.gio()
        if self._hong_ngay == self._ngay(now):
            return "hong"
        if self._con_hoi(now):
            return "chay"
        return "mat_dev" if self._mat_dev else "chua_chay"

    @staticmethod
    def _ngay(now):
        return datetime.fromtimestamp(now).date().isoformat()

    def _con_hoi(self, now):
        return self._hoi_luc is not None and now - self._hoi_luc < IM_QUA

    def app_hoi(self, ip):
        """App trên TV hỏi số phút còn lại. Ai trong nhà hỏi cũng được nên chỉ trả đúng con số."""
        dv, now = self.dv, self.dv.gio()
        if ip in (dv.noi.get("ips") or [dv.noi.get("ip")]):
            self._hoi_luc, self._im, self._mat_dev = now, 0, False
        with dv.khoa:
            nguoi_lon = dv.luat.dang_nguoi_lon(now)
            return {"con": round(dv.luat.con_lai(now)), "dem": dv.tinh_trang == "dang_xem" and not nguoi_lon and dv._app != APP_CHON,
                    "hien": dv.tinh_trang == "dang_xem" and not nguoi_lon
                    and not (dv._app == APP_CHON and dv.luat.con_lai(now) <= 0)}      # màn che đã nói hết giờ

    def nhip(self, now, bat, app):
        """Trả về app thật sự đang xem (bỏ qua chính app đồng hồ)."""
        if not self._cai():
            return app
        self._gia_han_dinh_ky(now)
        if not bat:
            self._bat_luc = self._hoi_luc = None
            self._che, self._da_tat = 0, True
            return app
        if self._bat_luc is None:      # chương trình vừa khởi động lại thì TV có thể đang chiếu dở
            self._bat_luc, self._goi_luc = now if self._da_tat else now - VUA_BAT, None
        try:
            if app == APP:
                self._tra_man_hinh(now)
                return self._truoc
            self._truoc, self._che = app if app != APP_CHON else self._truoc, 0
            self._mo_neu_can(now, app)
        except LoiTV as e:
            log.warning("Đồng hồ trên TV: %s", e)
            self._goi_luc, self._cho = now, max(self._cho, 60)
            if not isinstance(e, KhongThayTV):
                self._xem_app_con_khong(now)
        return app

    def _tra_man_hinh(self, now):
        self._che += 1
        if self._che == 1:
            self.dv.tv.mo_app(self._truoc or NHA)
        elif self._che == 2:
            log.error("Đồng hồ che màn hình, đã đóng và thôi dùng hôm nay")
            self._hong_ngay = self._ngay(now)
            self.dv.tv.dong_app(APP)

    def _mo_neu_can(self, now, app):
        if self._hong_ngay == self._ngay(now) or self._con_hoi(now):
            return
        if self._goi_luc is not None and now - self._goi_luc < self._cho:
            return
        tv = self.dv.tv
        if not (now - self._bat_luc < VUA_BAT or not app or NGAT_KHONG_SAO.match(app)):
            if now - self._hoi_app_luc < 60:
                return
            self._hoi_app_luc = now
            if not tv.app_dang_chay(APP):
                return
        self._goi_app(now)

    def mo_kem(self, now):
        """Bảng chọn sắp mở lại YouTube: lúc này chưa chiếu gì nên mở đồng hồ được. Trả về True nếu có mở."""
        if self._hong_ngay == self._ngay(now) or self._con_hoi(now) or self.vua_goi(now, GOI_LAI):
            return False
        self._goi_app(now)
        return True

    def vua_goi(self, now, trong):
        return self._goi_luc is not None and now - self._goi_luc < trong

    def _goi_app(self, now):
        self._goi_luc, self._cho = now, CHUA_CAI
        self.dv.tv.mo_app(APP, {"url": self.dv.dia_chi_mac_mini("/dong-ho")})
        self._cho = GOI_LAI
        log.info("Mở đồng hồ trên TV")
        self._im += 1
        if self._im >= IM_NHIEU:
            self._im = 0
            self._xem_app_con_khong(now)

    # --- app bị xoá thì cài lại: chạy ở luồng riêng vì mất cả phút ---

    def _xem_app_con_khong(self, now):
        if self._luong_cai and self._luong_cai.is_alive():
            return
        if now < self._cai_tu:
            return
        self._cai_tu = now + (THU_LAI_SAU if self._cai_hong < THU_LAI_LAN else THU_LAI_THUA)
        self._cai_hong += 1
        self._luong_cai = threading.Thread(target=self._cai_lai, daemon=True)
        self._luong_cai.start()

    def _cai_lai(self):
        try:
            ma = self.cai_lai(self.dv.noi.get("ip"))
        except (OSError, ValueError, AttributeError) as e:
            log.warning("Chưa cài lại được đồng hồ: %s", e)
            return
        self._mat_dev = ma == 3
        if ma in (0, 3):
            self._cai_tu, self._cai_hong = self.dv.gio() + CAI_LAI_SAU, 0
        if ma == 0:
            self._goi_luc, self._cho = None, GOI_LAI
            self.dv.chon.cai_xong()

    def cho_cai_lai(self):
        if self._luong_cai:
            self._luong_cai.join(310)

    # --- gia hạn Developer Mode: làm ở luồng riêng để không kẹt việc đếm giờ ---

    def _gia_han_dinh_ky(self, now):
        if now < self._gia_han_luc or (self._luong and self._luong.is_alive()):
            return
        self._gia_han_luc = now + 3600
        self._luong = threading.Thread(target=self._gia_han, args=(now,), daemon=True)
        self._luong.start()

    def _gia_han(self, now):
        try:
            with open(self.dv._f("dong_ho.json"), encoding="utf-8") as f:
                token = json.load(f).get("token")
            if not token:
                raise ValueError("chưa có mã phiên")
            self.dev_con, self.dev_loi = self.gia_han(token), ""
            self._gia_han_luc = now + 86400
            log.info("Developer Mode còn %d giờ", self.dev_con)
        except (OSError, ValueError, AttributeError) as e:
            self.dev_loi = str(e)
            log.warning("Chưa gia hạn được Developer Mode: %s", e)

    def cho_gia_han(self):
        if self._luong:
            self._luong.join(20)
