"""Vòng chạy nền: hỏi TV, áp luật, lưu sổ giờ."""
import contextlib
import hmac
import json
import logging
import os
import secrets
import tempfile
import threading
import time

from gioxem.chon_gio import APP as APP_CHON, ChonGio
from gioxem.danh_thuc import chuan_mac, gui_wol, hoi_arp
from gioxem.dong_ho import APP as APP_DONG_HO, DongHo
from gioxem.luat import CauHinh, Luat
from gioxem.tv import ChuaGhepNoi, LoiTV, TV, ten_san, tim_ip

log = logging.getLogger("gioxem")
TIM_LAI_SAU = 60       # giây không thấy TV thì dò xem nó có đổi IP không
DO_MANG_SAU = 300      # dò cả mạng thì thưa hơn, vì TV tắt cả ngày là chuyện thường
GHEP_LAI_SAU = 300     # khoá hỏng: thử thưa ra, vì mỗi lần thử TV lại hiện bảng hỏi
LUU_MOI = 10
DANH_THUC_TRONG = 60   # giây chờ TV lên sau khi bấm Bật TV


def doc_json(duong):
    try:
        with open(duong, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def ghi_json(duong, d):
    """Ghi trọn rồi mới thay file cũ. Mỗi lần ghi một file tạm riêng (chỉ chủ máy đọc được), vì trang điều khiển
    và vòng chạy nền có thể ghi cùng lúc."""
    so, tam = tempfile.mkstemp(prefix=os.path.basename(duong) + ".", suffix=".tam", dir=os.path.dirname(duong) or ".")
    try:
        with os.fdopen(so, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tam, duong)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tam)
        raise


class DichVu:
    def __init__(self, thu_muc, tao_tv=TV, gio=time.time):
        self.thu_muc, self._tao_tv, self.gio = thu_muc, tao_tv, gio
        self.tim, self.gui_wol = tim_ip, gui_wol
        self._bat_tu, self.dang_bat, self._hoc_ip = None, "", None
        self.khoa, self._khoa_luu = threading.RLock(), threading.Lock()
        self.co_lenh = threading.Event()
        self._cho_bao, self._tat_ngay = [], False
        self.tinh_trang, self._app = "khong_thay", None
        self._thay_luc = self._tim_luc = self._do_luc = self._luu_luc = gio()
        self._thu_ghep_luc = 0
        self._khong_phai = {}      # ip của TV LG khác trong nhà -> lúc nó từ chối khoá
        self.cau_hinh, self.loi_cau_hinh, self._ch_dau = {}, "", None

        try:
            da_luu = doc_json(self._f("so_gio.json"))
        except (OSError, ValueError) as e:
            log.error("Sổ giờ hỏng, bắt đầu lại từ 0: %s", e)
            da_luu = None
        self.luat = Luat(CauHinh(), da_luu)
        self._doc_cau_hinh()
        self.noi = doc_json(self._f("ket_noi.json")) or {}
        self._ten = dict(self.noi.get("ten_app") or {})
        self.ma_app = self._lay_ma_app()
        self.tv = self._tao_tv(self.noi.get("ip"), self.noi.get("khoa"))
        self.dong_ho = DongHo(self)
        self.chon = ChonGio(self, doc_json, ghi_json)

    def _f(self, ten):
        return os.path.join(self.thu_muc, ten)

    # --- cấu hình: sửa file là nhận ngay, sửa sai thì giữ mức cũ ---

    def _doc_cau_hinh(self):
        try:
            s = os.stat(self._f("cau_hinh.json"))
            dau = (s.st_mtime_ns, s.st_size, s.st_ino)
            if dau == self._ch_dau:
                return
            self._ch_dau = dau
            d = doc_json(self._f("cau_hinh.json"))
            if not isinstance(d, dict) or not str(d.get("pin") or "").strip():
                raise ValueError("thiếu pin")
            moi = CauHinh.tu_dict(d)
        except (OSError, ValueError) as e:
            if self.loi_cau_hinh != str(e):
                log.error("cau_hinh.json sai, giữ mức cũ: %s", e)
            self.loi_cau_hinh = str(e)
            return
        with self.khoa:
            self.cau_hinh, self.luat.cau_hinh, self.loi_cau_hinh = d, moi, ""
        log.info("Mức giờ: T2-T6 %g phút, cuối tuần %g phút, %s-%s",
                 moi.ngay_thuong, moi.cuoi_tuan, moi.bat_dau, moi.ket_thuc)

    # --- một nhịp ---

    def vong(self, buoc):
        self._doc_cau_hinh()
        now = self.gio()
        self._danh_thuc(now)
        bat, app = self._hoi_tv(now)
        try:
            app = self.dong_ho.nhip(now, bat, app)
        except Exception:
            log.exception("Đồng hồ trên TV lỗi, việc đếm giờ vẫn chạy")
            app = None if app == APP_DONG_HO else app
        try:
            self.chon.nhip(now, bat, app)
        except Exception:
            log.exception("Bảng chọn giờ lỗi, việc đếm giờ vẫn chạy")
        with self.khoa:
            # đang hiện bảng chọn thì chưa xem gì, không trừ giờ
            viec = self.luat.nhip(now, 0 if app == APP_CHON else buoc, bat, app, self.chon.che_duoc(now))
            cho, self._cho_bao = self._cho_bao, []
            tat_ngay, self._tat_ngay = self._tat_ngay, False
        if any(loai == "che" for loai, _ in viec):
            viec = []
            self.chon.che(now, app)
        if self.chon.che_qua_lau(now):
            viec = [("tat", "màn che để yên quá lâu")]
        viec = ([("bao", b) for b in cho] if bat else []) + viec
        if tat_ngay:
            viec = [("tat", "phụ huynh bấm")]
        for loai, noi_dung in viec:
            self._lam(loai, noi_dung)
        if now - self._luu_luc >= LUU_MOI or viec:
            self.luu()

    def _hoi_tv(self, now):
        if self.tinh_trang == "chua_ghep" and now - self._thu_ghep_luc < GHEP_LAI_SAU:
            return False, None
        try:
            bat, app = self.tv.trang_thai()
            self._hoc_ten(app)
        except ChuaGhepNoi as e:
            self._thu_ghep_luc = now
            self._doi("chua_ghep", None, str(e))
            return False, None
        except LoiTV as e:
            self._doi("khong_thay", None, str(e))
            if now - max(self._thay_luc, self._tim_luc) >= TIM_LAI_SAU:
                self._tim_luc = now
                do_mang = now - max(self._thay_luc, self._do_luc) >= DO_MANG_SAU
                if do_mang:
                    self._do_luc = now
                self._tim_ip_moi(do_mang)
            return False, None
        self._thay_luc = now
        self._hoc_mac()
        if bat and self._bat_tu is not None:
            log.info("TV đã lên sau %d giây", now - self._bat_tu)
            self._bat_tu, self.dang_bat = None, ""
        elif bat:
            self.dang_bat = ""
        self._doi("dang_xem" if bat else "tat", app)
        return bat, app

    def _doi(self, tinh_trang, app, ly_do=""):
        if (tinh_trang, app) != (self.tinh_trang, self._app):
            log.info("TV: %s %s %s", tinh_trang, app or "", ly_do)
            self.tinh_trang, self._app = tinh_trang, app

    def _hoc_ten(self, app):
        """Nhớ tên app vào file, để khởi động lại lúc TV tắt vẫn hiện tên chứ không hiện mã."""
        moi = {a: self.tv.ten_app(a) for a in {app, *self.luat.theo_app} if a and a not in self._ten}
        if moi:
            self._ten.update(moi)
            self.noi["ten_app"] = self._ten
            ghi_json(self._f("ket_noi.json"), self.noi)

    def dia_chi_mac_mini(self, duong):
        """Địa chỉ để app trên TV gọi về, kèm mã để biết đúng là app của mình gọi."""
        return "http://%s:%d%s?ma=%s" % (self.tv.ip_minh(), int(self.cau_hinh.get("cong_web") or 8787), duong, self.ma_app)

    def _lay_ma_app(self):
        try:
            ma = (doc_json(self._f("ma_app.json")) or {}).get("ma")
        except (OSError, ValueError, AttributeError):
            ma = None
        if not isinstance(ma, str) or len(ma) < 16:
            ma = secrets.token_hex(16)
            try:
                ghi_json(self._f("ma_app.json"), {"ma": ma})
            except OSError as e:
                log.error("Không lưu được mã của app trên TV: %s", e)
        return ma

    def tu_tv(self, ip, ma=""):
        """TV vừa cắm dây vừa bắt Wi-Fi có thể gọi về từ địa chỉ khác địa chỉ mình đang nối, nên tin mã trước."""
        return hmac.compare_digest(str(ma or "").encode(), self.ma_app.encode()) \
            or ip in (self.noi.get("ips") or [self.noi.get("ip")])

    # --- bật TV từ xa ---

    def _hoc_mac(self):
        """Lúc TV đang nối thì ghi lại địa chỉ MAC, vì TV tắt rồi thì không hỏi được nữa."""
        ip = self.noi.get("ip")
        if ip == self._hoc_ip:
            return
        self._hoc_ip = ip
        try:
            ds = self.tv.dia_chi_mac()
        except LoiTV:
            ds = []
        macs = sorted({m for m in map(chuan_mac, [*ds, hoi_arp(ip), *(self.noi.get("macs") or [])]) if m})
        if macs and macs != self.noi.get("macs"):
            self.noi["macs"] = macs
            ghi_json(self._f("ket_noi.json"), self.noi)
            log.info("Đã nhớ %d địa chỉ mạng của TV để bật từ xa", len(macs))

    def _danh_thuc(self, now):
        if self._bat_tu is None:
            return
        if now - self._bat_tu > DANH_THUC_TRONG:
            log.warning("Đã gửi tín hiệu %d giây mà TV không lên", DANH_THUC_TRONG)
            self._bat_tu, self.dang_bat = None, "khong_len"
            return
        self.gui_wol(self.noi.get("macs") or [], self.noi.get("ip"))

    def _tim_ip_moi(self, do_mang):
        """Máy nào nhận khoá của mình thì đó là TV của mình."""
        now, cu = self.gio(), self.noi.get("ip")
        for ip in dict.fromkeys([*(self.noi.get("ips") or []), *(self.tim() if do_mang else [])]):
            if ip == cu or now - self._khong_phai.get(ip, -86400) < 86400:
                continue
            tv = self._tao_tv(ip, self.noi.get("khoa"))
            try:
                tv.ket_noi()
            except ChuaGhepNoi:
                self._khong_phai[ip] = now      # mỗi lần thử nó hiện bảng hỏi, nên cả ngày mới thử lại
                continue
            except LoiTV:
                continue
            log.info("TV đổi địa chỉ: %s -> %s", cu, ip)
            self.noi.update(ip=ip, ips=list(dict.fromkeys([ip, *(self.noi.get("ips") or [])])))
            ghi_json(self._f("ket_noi.json"), self.noi)
            self.tv.dong()
            self.tv = tv
            return

    def _lam(self, loai, noi_dung):
        try:
            if loai == "bao":
                self.tv.bao(noi_dung)
                log.info("Báo trên TV: %s", noi_dung)
            else:
                log.info("Tắt TV (%s): %s", noi_dung, "đã gửi lệnh" if self.tv.tat() else "TV đã tắt sẵn")
        except LoiTV as e:
            log.warning("Không làm được việc '%s': %s", loai, e)

    def luu(self):
        with self._khoa_luu:      # chụp số và ghi file liền một mạch, để bản cũ không đè lên bản mới
            with self.khoa:
                d = self.luat.xuat()
            self._luu_luc = self.gio()
            try:
                ghi_json(self._f("so_gio.json"), d)
            except OSError as e:
                log.error("Không lưu được sổ giờ: %s", e)

    def dong(self):
        self.luu()
        self.tv.dong()

    # --- cho trang điều khiển ---

    def lenh(self, ten, phut=None):
        now = self.gio()
        if ten == "dat" and (type(phut) is not int or not 1 <= phut <= 600):
            raise ValueError("Số phút phải từ 1 đến 600")
        with self.khoa:
            if ten == "them30":
                self.luat.them_gio(now, 30)
                self._cho_bao.append("Được xem thêm 30 phút.")
            elif ten == "dat":
                self.luat.dat_con(now, phut)
                self._cho_bao.append("Còn %d phút xem TV." % phut)
            elif ten == "nguoi_lon":
                self.luat.nguoi_lon(now, True)
            elif ten == "het_nguoi_lon":
                self.luat.nguoi_lon(now, False)
            elif ten == "tat":
                self.luat.nguoi_lon(now, False)
                self._tat_ngay = True
                self._bat_tu, self.dang_bat = None, ""
            elif ten == "bat":
                if self.luat.con_lai(now) <= 0 and not self.luat.dang_nguoi_lon(now):
                    raise ValueError("Hết giờ rồi, bật lên cũng không xem được. Bấm số phút hoặc Người lớn đang xem trước.")
                if not self.noi.get("macs"):
                    raise ValueError("Chưa biết địa chỉ mạng của TV. Bật bằng remote một lần rồi thử lại.")
                self._bat_tu, self.dang_bat = now, "dang_bat"
                self._danh_thuc(now)    # gửi ngay, vì lúc TV mất mạng mỗi vòng có thể lâu cả chục giây
            elif ten in ("chon_bat", "chon_tat"):
                self.chon.dat_bat(ten == "chon_bat")
            else:
                raise ValueError("Không có lệnh này")
        log.info("Phụ huynh bấm: %s %s", ten, phut or "")
        self.luu()
        self.co_lenh.set()

    def trang_thai(self):
        now = self.gio()
        with self.khoa:
            l = self.luat
            con = l.con_lai(now)
            return {
                "con_lai": round(con), "da_xem": round(l.da_xem), "han_muc": round(l.han_muc(now) + l.thuong),
                "gio": "%s - %s" % (l.cau_hinh.bat_dau, l.cau_hinh.ket_thuc),
                "ngoai_gio": l._con_khung_gio(now) <= 0,
                "nguoi_lon_con": round(l.nguoi_lon_den - now) if l.dang_nguoi_lon(now) else 0,
                "tv": self.tinh_trang, "dang_bat": self.dang_bat,
                "tv_bat": self.tinh_trang == "dang_xem" or (self.tinh_trang == "tat" and self.tv.man_hinh_cho),
                "app": "màn che hết giờ" if self._app == APP_CHON and l.ly_do_het(now)
                       else self._ten.get(self._app) or ten_san(self._app or ""), "het": l.ly_do_het(now),
                "theo_app": sorted(([self._ten.get(a) or ten_san(a), round(s)] for a, s in l.theo_app.items()),
                                   key=lambda x: -x[1]),
                "loi_cau_hinh": self.loi_cau_hinh, "chon_gio": self.chon.tinh_trang(), "con_ngay": round(l._con_ngay(now)),
                "dong_ho": self.dong_ho.tinh_trang(), "dev_con": self.dong_ho.dev_con, "dev_loi": self.dong_ho.dev_loi,
            }
