"""Nói chuyện với TV LG webOS qua mạng trong nhà (giao thức SSAP, giống app remote).

Cách ghép nối theo thư viện aiowebostv (Apache-2.0).
Chứng chỉ của TV là loại tự ký nên không xác minh được; chỉ dùng trong mạng nhà.
"""
import hashlib
import json
import logging
import os
import re
import socket
import ssl
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "thu_vien"))
import websocket  # noqa: E402

from gioxem.ban_khai import ban_khai  # noqa: E402

log = logging.getLogger("gioxem.tv")
CHO_CHAO = 2           # giây; TV chạy webOS 25 có thể lờ luôn lời chào
CHO_BAM_DONG_Y = 130   # TV tự đóng bảng hỏi sau 120 giây
DA_TAT = {"Power Off", "Suspend", "Active Standby"}
KHONG_XEM = {"Screen Off", "Screen Saver"}     # vẫn bật nhưng không có hình
DANG_TAT = ("power off", "active standby", "suspend")
# Mọi TV LG dùng chung một chứng chỉ, nên nó cho biết "là TV LG" chứ không cho biết TV nào
CHUNG_CHI_LG = "11c5b1c5907750abb9da2a6665ccce2bb288a583f45a3339e71f87bf2f808552"


class LoiTV(Exception):
    pass


class KhongThayTV(LoiTV):
    """TV tắt hẳn, rớt mạng, hoặc không trả lời."""


class ChuaGhepNoi(LoiTV):
    """TV không nhận khoá ghép nối."""


def _tls(kieu_cu=False):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    if kieu_cu:
        ctx.set_ciphers("AES256-GCM-SHA384:AES128-GCM-SHA256")
    return ctx


TEN_SAN = {"com.webos.app.home": "Màn hình chính", "com.palmdts.devmode": "Developer Mode",
           "youtube.leanback.v4": "YouTube", "netflix": "Netflix", "com.gioxemtv.chon": "bảng chọn giờ YouTube"}


def ten_san(app_id):
    """Tên biết sẵn, không cần hỏi TV; không biết thì trả lại mã."""
    hdmi = re.fullmatch(r"com\.webos\.app\.hdmi(\d)", app_id or "")
    return "HDMI" + hdmi.group(1) if hdmi else TEN_SAN.get(app_id, app_id)


class TV:
    def __init__(self, ip, khoa=None, cong_wss=3001, cong_ws=3000, cho=3):
        self.ip, self.khoa, self.cho = ip, khoa, cho
        self._cach = [("wss", cong_wss, False), ("wss", cong_wss, True), ("ws", cong_ws, False)]
        self._ws, self._id, self._ten_app, self._chu_ky = None, 0, None, False
        self._im = set()        # những câu TV này không bao giờ trả lời
        self.la_lg = False
        self.man_hinh_cho = False      # TV bật nhưng đang ở bảo vệ màn hình hoặc tắt hình

    # --- kết nối ---

    def _mo(self):
        loi = None
        for cach in list(self._cach):
            giao_thuc, cong, kieu_cu = cach
            try:
                ws = websocket.create_connection(
                    "%s://%s:%d" % (giao_thuc, self.ip, cong), timeout=self.cho,
                    sslopt={"context": _tls(kieu_cu)} if giao_thuc == "wss" else None,
                    suppress_origin=True, http_no_proxy=["*"])
            except (socket.timeout, websocket.WebSocketTimeoutException) as e:
                log.debug("%s:%d %s: quá giờ", self.ip, cong, giao_thuc)
                raise KhongThayTV("TV không trả lời (%s)" % self.ip) from e
            except (OSError, websocket.WebSocketException) as e:
                log.debug("%s:%d %s kiểu cũ=%s: %r", self.ip, cong, giao_thuc, kieu_cu, e)
                loi = e
                continue
            if giao_thuc == "wss":
                van_tay = hashlib.sha256(ws.sock.getpeercert(True)).hexdigest()
                self.la_lg = self.la_lg or van_tay == CHUNG_CHI_LG
                log.debug("%s:%d wss nối được, %s %s, chứng chỉ %s (LG: %s)", self.ip, cong,
                          ws.sock.version(), ws.sock.cipher()[0], van_tay[:12], van_tay == CHUNG_CHI_LG)
            else:
                log.debug("%s:%d ws nối được", self.ip, cong)
            self._cach.remove(cach)
            self._cach.insert(0, cach)      # lần sau thử cách vừa chạy được trước
            return ws
        raise KhongThayTV("Không nối được tới TV %s: %s" % (self.ip, loi)) from loi

    def ket_noi(self, cho_ghep=False):
        """cho_ghep=True: cho phép TV hiện bảng hỏi và chờ người bấm đồng ý."""
        try:
            tra_loi = self._dang_ky()
            if tra_loi["type"] == "error":
                # Firmware mới từ chối bản khai có chữ ký, firmware cũ có thể đòi. Thử nốt kiểu kia
                self._chu_ky = not self._chu_ky
                tra_loi = self._dang_ky()
            if tra_loi["type"] == "response" and tra_loi["payload"].get("pairingType"):
                if not cho_ghep:
                    raise ChuaGhepNoi("TV không còn nhận khoá ghép nối, cần ghép lại")
                tra_loi = self._nhan(tra_loi["id"], CHO_BAM_DONG_Y, mem=True)
                if tra_loi is None:
                    raise ChuaGhepNoi("hết 2 phút mà chưa ai bấm Đồng ý")
            if tra_loi["type"] != "registered":
                loi = tra_loi.get("error", "không rõ")
                if self.khoa and not cho_ghep:
                    # TV đã ghép có thể từ chối tạm thời lúc vừa khởi động
                    raise KhongThayTV("TV chưa sẵn sàng: %s" % loi)
                raise ChuaGhepNoi("TV từ chối ghép nối: %s" % loi)
            self.khoa = tra_loi["payload"].get("client-key") or self.khoa
        except LoiTV:
            self.dong()
            raise

    def _dang_ky(self):
        self.gioi_thieu()
        payload = {"forcePairing": False, "pairingType": "PROMPT", "manifest": ban_khai(self._chu_ky)}
        if self.khoa:
            payload["client-key"] = self.khoa
        return self._gui({"type": "register", "payload": payload})

    def gioi_thieu(self):
        """Mở kết nối, chào và hỏi thông tin máy. Không hiện gì trên TV.
        TV đời mới chỉ cho đăng ký sau bước này; TV nào lờ câu nào thì lần sau khỏi chờ câu đó."""
        self.dong()
        self._ws = self._mo()
        for ten, tin in (("chao", {"type": "hello", "payload": {}}),
                         ("may", {"type": "request", "uri": "ssap://system/getSystemInfo", "payload": {}})):
            id_ = self._phat(tin)
            if ten in self._im:
                continue
            tra_loi = self._nhan(id_, CHO_CHAO, mem=True)
            if tra_loi is None:
                self._im.add(ten)
            elif tra_loi["payload"].get("deviceOS") == "webOS" or tra_loi["payload"].get("modelName"):
                self.la_lg = True

    def dong(self):
        ws, self._ws = self._ws, None
        if ws is not None:
            try:
                ws.close(timeout=1)
            except (OSError, websocket.WebSocketException):
                pass

    def _phat(self, tin):
        self._id += 1
        tin = dict(tin, id="gx%d" % self._id)
        log.debug("%s gửi %s %s", self.ip, tin["id"], tin.get("uri") or tin["type"])
        try:
            self._ws.send(json.dumps(tin))
        except (OSError, websocket.WebSocketException) as e:
            self.dong()
            raise KhongThayTV("Mất kết nối với TV") from e
        return tin["id"]

    def _gui(self, tin):
        return self._nhan(self._phat(tin), self.cho)

    def _nhan(self, id_, cho, mem=False):
        """mem=True: quá giờ thì trả về None và giữ kết nối."""
        han = time.monotonic() + cho
        try:
            while True:
                con = han - time.monotonic()
                if con <= 0:
                    raise websocket.WebSocketTimeoutException("quá giờ")
                self._ws.settimeout(con)
                tin = json.loads(self._ws.recv() or "{}")
                if not isinstance(tin, dict):
                    continue
                payload = tin["payload"] = tin.get("payload") or {}
                if log.isEnabledFor(logging.DEBUG):
                    log.debug("%s nhận %s %s %s %s", self.ip, tin.get("id"), tin.get("type"), tin.get("error", ""),
                              {k: v for k, v in payload.items() if k != "client-key"})
                if tin.get("id") == id_:
                    return tin
        except (OSError, ValueError, websocket.WebSocketException) as e:
            if mem and isinstance(e, (socket.timeout, websocket.WebSocketTimeoutException)):
                log.debug("%s không trả lời câu %s", self.ip, id_)
                return None
            self.dong()
            raise KhongThayTV("TV không trả lời") from e

    def _hoi(self, uri, **payload):
        if self._ws is None:
            self.ket_noi()
        return self._gui({"type": "request", "uri": "ssap://" + uri, "payload": payload})

    # --- đọc trạng thái ---

    def _nguon(self):
        """'tat', 'cho' (bật nhưng không có hình), 'bat', hoặc None nếu TV không cho đọc."""
        d = self._hoi("com.webos.service.tvpower/power/getPowerState")
        nguon = d["payload"].get("state")
        if d["type"] == "error" or not nguon:
            return None
        dang_lam = str(d["payload"].get("processing", "")).lower()
        if nguon in DA_TAT or any(c in dang_lam for c in DANG_TAT):
            return "tat"
        return "cho" if nguon in KHONG_XEM else "bat"

    def trang_thai(self):
        """(đang xem hay không, id app đang mở)"""
        nguon = self._nguon()
        self.man_hinh_cho = nguon == "cho"
        if nguon in ("tat", "cho"):
            return False, None
        app = self._hoi("com.webos.applicationManager/getForegroundAppInfo")["payload"].get("appId")
        return bool(nguon or app), app or None

    def ten_app(self, app_id):
        if ten_san(app_id) != app_id:
            return ten_san(app_id)
        if self._ten_app is None:
            ds = self._hoi("com.webos.applicationManager/listLaunchPoints")["payload"]
            self._ten_app = {a.get("id"): a.get("title") for a in ds.get("launchPoints", [])}
        return self._ten_app.get(app_id) or app_id

    def ten_may(self):
        return self._hoi("system/getSystemInfo")["payload"].get("modelName") or "TV LG"

    def dia_chi_mac(self):
        """MAC của cổng dây và Wi-Fi, để sau này đánh thức TV."""
        d = self._hoi("com.webos.service.connectionmanager/getinfo")["payload"]
        return [m for m in ((d.get(k) or {}).get("macAddress") for k in ("wiredInfo", "wifiInfo")) if m]

    # --- điều khiển ---

    def bao(self, loi_nhan):
        tra_loi = self._hoi("system.notifications/createToast", message=loi_nhan)
        if tra_loi["type"] == "error":
            raise LoiTV("TV không hiện được thông báo: %s" % tra_loi.get("error"))

    def tat(self):
        """Chỉ gửi khi TV đang bật: gửi lúc TV đang tắt có thể làm nó bật lên."""
        nguon = self._nguon()
        if nguon == "tat" or (nguon is None and not self.trang_thai()[0]):
            return False
        tra_loi = self._hoi("system/turnOff")
        if tra_loi["type"] == "error":
            raise LoiTV("TV không nhận lệnh tắt: %s" % tra_loi.get("error"))
        return True

    def _launcher(self, viec, **payload):
        d = self._hoi("system.launcher/" + viec, **payload)
        if d["type"] == "error" or d["payload"].get("returnValue") is False:
            raise LoiTV("%s %s: %s" % (viec, payload["id"], d.get("error") or d["payload"].get("errorText")))
        return d["payload"]

    def mo_app(self, app_id, tham_so=None):
        self._launcher("launch", id=app_id, **({"params": tham_so} if tham_so else {}))

    def dong_app(self, app_id):
        self._launcher("close", id=app_id)

    def app_dang_chay(self, app_id):
        try:
            return bool(self._launcher("getAppState", id=app_id).get("running"))
        except KhongThayTV:
            raise
        except LoiTV:      # webOS 25 không cho hỏi (403), coi như không chạy
            return False

    def ip_minh(self):
        """IP của Mac mini mà TV nhìn thấy."""
        return self._ws.sock.getsockname()[0]


# --- tìm TV trong mạng ---

def hoi_ssdp(cho=3, dich=("239.255.255.250", 1900)):
    """IP của các máy tự nhận là TV LG."""
    st = "urn:lge-com:service:webos-second-screen:1"
    tin = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
           "MX: 2\r\nST: %s\r\n\r\n" % st).encode()
    thay = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        han = time.monotonic() + cho
        try:
            s.sendto(tin, dich)
            while time.monotonic() < han:
                s.settimeout(max(0.05, han - time.monotonic()))
                du_lieu, (ip, _) = s.recvfrom(4096)
                if st.encode() in du_lieu and ip not in thay:
                    thay.append(ip)
        except OSError:
            pass
    return thay


def ip_may_nay():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("192.0.2.1", 9))       # UDP: không gửi gì, chỉ để hệ điều hành chọn card mạng
        return s.getsockname()[0]


def quet_mang(cong=3001, dau=None):
    """IP của các máy cùng mạng có mở cổng của TV. Chưa chắc là TV, phải qua loc_tv_lg()."""
    try:
        dau = dau or ip_may_nay().rsplit(".", 1)[0]
    except OSError:
        return []

    def mo(ip):
        try:
            socket.create_connection((ip, cong), timeout=0.8).close()
            return ip
        except OSError:
            return None
    with ThreadPoolExecutor(64) as nhom:
        return [ip for ip in nhom.map(mo, ["%s.%d" % (dau, n) for n in range(1, 255)]) if ip]


def loc_tv_lg(ds_ip):
    """Bỏ máy không phải TV LG. Không máy nào xưng tên thì giữ hết những máy nối được."""
    def xem(ip):
        tv = TV(ip)
        try:
            tv.gioi_thieu()
            return tv.la_lg
        except LoiTV:
            return True if tv.la_lg else None
        finally:
            tv.dong()
    with ThreadPoolExecutor(16) as nhom:
        kq = list(zip(ds_ip, nhom.map(xem, ds_ip)))
    return [ip for ip, lg in kq if lg] or [ip for ip, lg in kq if lg is not None]


def tim_ip():
    return loc_tv_lg(hoi_ssdp() or quet_mang())
