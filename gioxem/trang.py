"""Trang điều khiển cho điện thoại, chỉ nhận máy trong mạng nhà và phải có mã PIN."""
import hashlib
import hmac
import ipaddress
import json
import os
import secrets
import urllib.parse
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from gioxem.dich_vu import doc_json, ghi_json

NHO_MAY = 90 * 86400
SAI_TOI_DA, KHOA_TRONG = 5, 600
GOC_NAO_CUNG_DUOC = [("Access-Control-Allow-Origin", "*")]      # app trên TV không có địa chỉ gốc


def trong_nha(ip):
    try:
        a = ipaddress.ip_address(ip.split("%")[0])
    except ValueError:
        return False
    a = getattr(a, "ipv4_mapped", None) or a
    return a.is_private or a.is_loopback or a.is_link_local


def mo_trang(dv, dia_chi):
    f_bi_mat = os.path.join(dv.thu_muc, "bi_mat.json")
    try:
        bi_mat = (doc_json(f_bi_mat) or {}).get("khoa")
    except (OSError, ValueError, AttributeError):
        bi_mat = None
    if not bi_mat:
        bi_mat = secrets.token_hex(32)
        ghi_json(f_bi_mat, {"khoa": bi_mat})
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trang.html"), "rb") as f:
        html = f.read()
    sai = {}      # ip -> (số lần sai, mở khoá lúc)

    def pin():
        return str(dv.cau_hinh.get("pin") or "")

    def ky(han):
        return hmac.new((bi_mat + pin()).encode(), str(han).encode(), hashlib.sha256).hexdigest()

    class XuLy(BaseHTTPRequestHandler):
        timeout = 10
        server_version, sys_version = "GioXem", ""

        def log_message(self, *a):
            pass

        def _dap(self, ma, d=None, than=None, loai="application/json", them=()):
            than = than if than is not None else json.dumps(d or {}, ensure_ascii=False).encode()
            self.send_response(ma)
            for k, v in (("Content-Type", loai + "; charset=utf-8"), ("Content-Length", str(len(than))),
                         ("Cache-Control", "no-store"), ("X-Frame-Options", "DENY"),
                         ("X-Content-Type-Options", "nosniff"), *them):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(than)

        def _da_vao(self):
            try:
                han, _, chu_ky = SimpleCookie(self.headers.get("Cookie", ""))["gioxem"].value.partition(".")
                return bool(pin()) and int(han) > dv.gio() and hmac.compare_digest(chu_ky, ky(han))
            except (KeyError, ValueError, TypeError, CookieError):
                return False

        def _than(self):
            try:
                n = int(self.headers.get("Content-Length") or 0)
                d = json.loads(self.rfile.read(n)) if 0 < n <= 1000 else None
            except ValueError:
                d = None
            return d if isinstance(d, dict) else {}

        def _ip(self):
            return self.client_address[0].replace("::ffff:", "")

        def _tach(self):
            """(đường dẫn, mã app trên TV gửi kèm)"""
            duong, _, hoi = self.path.partition("?")
            return duong, urllib.parse.parse_qs(hoi).get("ma", [""])[0]

        def do_GET(self):
            duong, ma = self._tach()
            if not trong_nha(self.client_address[0]):
                return self._dap(403)
            if self.path == "/":
                return self._dap(200, than=html, loai="text/html")
            if duong == "/dong-ho":      # app trên TV hỏi, không có PIN nên chỉ trả số giây còn lại
                return self._dap(200, dv.dong_ho.app_hoi(self._ip(), ma), them=GOC_NAO_CUNG_DUOC)
            if duong == "/chon":         # bảng chọn giờ trên TV hỏi có những mức nào
                return self._dap(200, dv.chon.app_hoi(self._ip(), ma), them=GOC_NAO_CUNG_DUOC)
            if self.path == "/trang-thai":
                return self._dap(200, dv.trang_thai()) if self._da_vao() else self._dap(401)
            return self._dap(404)

        def do_POST(self):
            duong, ma = self._tach()
            if duong == "/chon" and trong_nha(self.client_address[0]):      # chỉ nhận từ TV, xem ChonGio.chon
                than = self._than()
                try:
                    if than.get("tiep"):
                        dv.chon.chon_tiep(self._ip(), ma)
                    else:
                        dv.chon.chon(self._ip(), than.get("phut"), ma)
                except ValueError as e:
                    return self._dap(400, {"loi": str(e)}, them=GOC_NAO_CUNG_DUOC)
                return self._dap(200, dv.chon.app_hoi(self._ip(), ma), them=GOC_NAO_CUNG_DUOC)
            # Đầu X-Gio-Xem chặn trang web khác gửi lệnh hộ
            if not trong_nha(self.client_address[0]) or self.headers.get("X-Gio-Xem") != "1":
                return self._dap(403)
            than = self._than()
            if self.path == "/vao":
                return self._vao(than.get("pin"))
            if self.path != "/lenh":
                return self._dap(404)
            if not self._da_vao():
                return self._dap(401)
            try:
                dv.lenh(than.get("lenh"), than.get("phut"))
            except ValueError as e:
                return self._dap(400, {"loi": str(e)})
            return self._dap(200, dv.trang_thai())

        def _vao(self, thu):
            ip, now = self.client_address[0], dv.gio()
            with dv.khoa:
                lan, mo_luc = sai.get(ip, (0, 0))
                if lan >= SAI_TOI_DA:
                    if now < mo_luc:
                        return self._dap(429, {"loi": "Sai nhiều lần, thử lại sau 10 phút"})
                    lan = 0
                dung = isinstance(thu, str) and pin() and hmac.compare_digest(thu.encode(), pin().encode())
                if not dung:
                    sai[ip] = (lan + 1, now + KHOA_TRONG)
                    return self._dap(403, {"loi": "Mã PIN chưa đúng"})
                sai.pop(ip, None)
            han = int(now + NHO_MAY)
            return self._dap(200, them=[("Set-Cookie", "gioxem=%d.%s; Max-Age=%d; Path=/; HttpOnly; SameSite=Strict"
                                         % (han, ky(han), NHO_MAY))])

    ThreadingHTTPServer.daemon_threads = True
    return ThreadingHTTPServer(dia_chi, XuLy)
