"""TV LG giả lập để kiểm thử: wss tự ký ở một cổng, cổng ws thường thì ngắt ngay."""
import asyncio
import contextlib
import datetime
import json
import os
import socket
import ssl
import struct
import tempfile
import threading

import websockets
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def _chung_chi():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "LG")])
    now = datetime.datetime(2025, 1, 1)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(1).not_valid_before(now)
            .not_valid_after(now + datetime.timedelta(days=9000)).sign(key, hashes.SHA256()))
    path = os.path.join(tempfile.mkdtemp(), "tv.pem")
    with open(path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM,
                                  serialization.PrivateFormat.TraditionalOpenSSL,
                                  serialization.NoEncryption()))
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    return path


def _co_ip_thu_hai():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.2", 0))
        return True
    except OSError:
        return False


PEM = _chung_chi()
CO_IP_THU_HAI = _co_ip_thu_hai()      # macOS chỉ mở sẵn 127.0.0.1; muốn chạy đủ: sudo ifconfig lo0 alias 127.0.0.2


class TVGia:
    def __init__(self, cipher=None, dong_y=True, tu_choi_chu_ky=True, cong=(0, 0),
                 ip="127.0.0.1", la_tv=True, tra_loi_chao=True,
                 can_hoi_may=False, khoa="khoa-that", dong_sau_403=False):
        self._cong, self._ip, self.la_tv = cong, ip, la_tv
        self.tra_loi_chao, self.can_hoi_may, self.dong_sau_403 = tra_loi_chao, can_hoi_may, dong_sau_403
        self.state, self.processing, self.app = "Active", None, "youtube.leanback.v4"
        self.key, self.dong_y, self.tu_choi_chu_ky = khoa, dong_y, tu_choi_chu_ky
        self.thong_bao, self.lenh_tat, self.hien_bang_hoi = [], 0, 0
        self.im_lang = self.loi_nguon = self.cam_bao = False
        self.kieu_dong_ho, self.dong_ho_chay, self.da_mo, self.da_dong = "noi", False, [], []
        self.da_ngat = None
        self.chon_da_cai, self.chon_bi_bo_qua = True, False
        self.cam_hoi_app = False
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(PEM)
        if cipher:
            ctx.maximum_version = ssl.TLSVersion.TLSv1_2
            ctx.set_ciphers(cipher)
        self._san, self._ctx = threading.Event(), ctx
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._chay, daemon=True).start()
        self._san.wait(5)
        self._mo_cong_thuong()

    def _chay(self):
        asyncio.set_event_loop(self._loop)

        async def mo():
            self._server = await websockets.serve(self._khach, self._ip, self._cong[0], ssl=self._ctx)
            self.cong_wss = self._server.sockets[0].getsockname()[1]
            self._san.set()
        self._loop.run_until_complete(mo())
        self._loop.run_forever()
        self._loop.close()

    def _mo_cong_thuong(self):
        self._sock = socket.create_server((self._ip, self._cong[1]))
        self.cong_ws = self._sock.getsockname()[1]

        def ngat():
            while True:
                try:
                    c, _ = self._sock.accept()
                except OSError:
                    return
                c.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
                c.close()
        threading.Thread(target=ngat, daemon=True).start()

    def dong(self):
        async def tat():
            self._server.close()
            await self._server.wait_closed()
        asyncio.run_coroutine_threadsafe(tat(), self._loop).result(5)
        self._loop.call_soon_threadsafe(self._loop.stop)
        with contextlib.suppress(OSError):         # macOS báo lỗi khi shutdown một cổng đang nghe
            self._sock.shutdown(socket.SHUT_RDWR)  # đánh thức accept() đang chờ
        self._sock.close()

    async def _khach(self, ws, *_):
        try:
            await self._phuc_vu(ws)
        except websockets.ConnectionClosed:
            pass

    async def _phuc_vu(self, ws):
        da_dk = da_hoi_may = False
        async for raw in ws:
            m = json.loads(raw)
            if self.im_lang:
                continue
            if not self.la_tv:
                await ws.send('["chao ban"]')
                continue

            async def dap(payload, loai="response", **them):
                await ws.send(json.dumps(dict({"type": loai, "id": m["id"], "payload": payload}, **them)))

            if m.get("uri") == "ssap://system/getSystemInfo" and not da_dk:
                da_hoi_may = True
                await dap({"modelName": "OLED55TEST"})
            elif m["type"] == "hello":
                if not self.tra_loi_chao:
                    continue
                await dap({"deviceOS": "webOS", "deviceOSReleaseVersion": "11.2.0", "deviceUUID": "uuid-tv"}, "hello")
            elif m["type"] == "register":
                if self.can_hoi_may and not da_hoi_may:
                    continue
                if "signatures" in m["payload"]["manifest"] and self.tu_choi_chu_ky:
                    await dap({}, "error", error="403 Pairing rejected: blacklisted certificate detected")
                    if self.dong_sau_403:
                        return
                elif "signatures" not in m["payload"]["manifest"] and not self.tu_choi_chu_ky:
                    await dap({}, "error", error="403 unsigned manifest")
                    if self.dong_sau_403:
                        return
                elif m["payload"].get("client-key") == self.key:
                    da_dk = True
                    await dap({"client-key": self.key}, "registered")
                else:
                    self.hien_bang_hoi += 1
                    await dap({"pairingType": "PROMPT", "returnValue": True})
                    await asyncio.sleep(0.3)
                    if self.dong_y:
                        da_dk = True
                        await dap({"client-key": self.key}, "registered")
                    else:
                        await dap({}, "error", error="403 User denied access")
            elif not da_dk:
                await dap({}, "error", error="401 insufficient permissions")
            else:
                uri = m["uri"].replace("ssap://", "")
                if uri.endswith("getPowerState"):
                    if self.loi_nguon:
                        await dap({}, "error", error="404 no such service or method")
                    else:
                        p = {"returnValue": True, "state": self.state}
                        if self.processing:
                            p["processing"] = self.processing
                        await dap(p)
                elif uri.endswith("getForegroundAppInfo"):
                    await dap({"returnValue": True, "appId": self.app})
                elif uri.endswith("listLaunchPoints"):
                    await dap({"launchPoints": [{"id": "youtube.leanback.v4", "title": "YouTube"}] + [
                        {"id": k, "title": v} for k, v in getattr(self, "ten_them", {}).items()]})
                elif uri.endswith("getSystemInfo"):
                    await dap({"modelName": "OLED55TEST"})
                elif uri == "system.launcher/launch":
                    p = m["payload"]
                    if p["id"] == "com.gioxemtv.chon":
                        if not self.chon_da_cai:
                            await dap({}, "error", error="500 Application error")
                            continue
                        if not self.chon_bi_bo_qua:
                            self.app = p["id"]
                    elif p["id"] == "com.gioxemtv.dongho":
                        if self.kieu_dong_ho == "chua_cai_kieu_2":      # webOS có lúc trả lời thường kèm returnValue false
                            await dap({"returnValue": False, "errorText": "not exist"})
                            continue
                        if self.kieu_dong_ho == "chua_cai":
                            await dap({}, "error", error="500 Application error")
                            continue
                        if not self.dong_ho_chay and self.app not in ("", "com.webos.app.home"):
                            self.da_ngat = self.app        # mở app mới làm app đang xem bị ngắt
                        if not self.dong_ho_chay and self.app == "com.gioxemtv.chon":
                            self.app = "com.webos.app.home"      # bảng chọn bị che thì tự đóng
                        self.dong_ho_chay = True
                        if self.kieu_dong_ho in ("chiem", "chiem_mai"):
                            self.app = p["id"]
                    elif self.kieu_dong_ho != "chiem_mai":
                        self.app = p["id"]
                    self.da_mo.append((p["id"], p.get("params")))
                    await dap({"returnValue": True})
                elif uri == "system.launcher/close":
                    self.da_dong.append(m["payload"]["id"])
                    self.dong_ho_chay = False
                    self.app = "com.webos.app.home"
                    await dap({"returnValue": True})
                elif uri == "system.launcher/getAppState" and self.kieu_dong_ho == "chua_cai":
                    self.hoi_app = getattr(self, "hoi_app", 0) + 1
                    await dap({}, "error", error="500 Application error")
                elif uri == "system.launcher/getAppState" and self.cam_hoi_app:
                    await dap({}, "error", error="403 access denied")
                elif uri == "system.launcher/getAppState":
                    await dap({"returnValue": True, "running": self.dong_ho_chay})
                elif uri.endswith("connectionmanager/getinfo"):
                    await dap({"returnValue": True, "wiredInfo": {"macAddress": "AA:BB:CC:00:00:01"},
                               "wifiInfo": {"macAddress": "aa:bb:cc:00:00:02"}})
                elif uri.endswith("createToast") and self.cam_bao:
                    await dap({}, "error", error="401 insufficient permissions")
                elif uri.endswith("createToast"):
                    self.thong_bao.append(m["payload"]["message"])
                    await dap({"returnValue": True})
                elif uri == "system/turnOff":
                    self.lenh_tat += 1
                    self.state = "Active Standby"
                    await dap({"returnValue": True})
