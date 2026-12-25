"""Giới hạn giờ xem TV. Dùng: python3 chay.py chuan-bi | ghep [ip] | chay | kiem-tra | dia-chi
| luu-dong-ho | xem-dong-ho"""
import http.client
import json
import logging
import logging.handlers
import os
import re
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time

GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, GOC)

from gioxem.dich_vu import DichVu, doc_json, ghi_json  # noqa: E402
from gioxem.dong_ho import gia_han  # noqa: E402
from gioxem.trang import mo_trang  # noqa: E402
from gioxem.tv import LoiTV, TV, ip_may_nay, tim_ip  # noqa: E402

DU_LIEU = os.path.join(GOC, "du_lieu")
NHIP = 3

KHONG_THAY = """Không thấy TV trong mạng. Kiểm tra giúp:
  1. TV đang BẬT và chung mạng với máy Mac.
  2. Trên TV, mục Mạng: "LG Connect Apps" (nếu có) đang bật.
  3. Biết IP của TV thì chạy lại, thêm IP vào cuối lệnh, ví dụ:
     bash "%s/cai_dat.sh" 192.168.1.50""" % GOC


def f(ten):
    return os.path.join(DU_LIEU, ten)


def cong_trong(bat_dau=8787):
    for cong in range(bat_dau, bat_dau + 50):
        with socket.socket() as s:
            try:
                s.bind(("0.0.0.0", cong))
                return cong
            except OSError:
                continue
    raise SystemExit("Không còn cổng trống cho trang điều khiển")


def chuan_bi():
    os.makedirs(DU_LIEU, exist_ok=True)
    os.chmod(DU_LIEU, 0o700)
    if not os.path.exists(f("cau_hinh.json")):
        ghi_json(f("cau_hinh.json"), {
            "phut_ngay_thuong": 60, "phut_cuoi_tuan": 120, "gio_bat_dau": "07:00", "gio_ket_thuc": "20:30",
            "canh_bao_phut": [10, 5, 1], "pin": "%06d" % secrets.randbelow(10 ** 6), "cong_web": cong_trong()})
    print("Đã có file cài đặt.")


def ghep(ip=None):
    nk = logging.FileHandler(f("chan_doan.log"), mode="w", encoding="utf-8")
    nk.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    l_tv = logging.getLogger("gioxem.tv")
    l_tv.setLevel(logging.DEBUG)
    l_tv.addHandler(nk)
    try:
        _ghep(ip)
    finally:
        l_tv.removeHandler(nk)
        nk.close()


def nhan_khoa(ip, khoa):
    tv = TV(ip, khoa)
    try:
        tv.ket_noi()
        return True
    except LoiTV:
        return False
    finally:
        tv.dong()


def _ghep(ip):
    cu = doc_json(f("ket_noi.json")) or {}
    if cu.get("khoa") and ip in (None, cu.get("ip")):
        if nhan_khoa(cu["ip"], cu["khoa"]):
            print("TV đã ghép từ trước: %s (%s)" % (cu.get("ten"), cu["ip"]))
            return
        print("Khoá ghép cũ không dùng được, ghép lại.")
    if ip:
        ds = [ip]
    else:
        print("Đang tìm TV trong mạng...")
        ds = tim_ip()
        if not ds:
            raise SystemExit(KHONG_THAY)
        print("Thấy: %s" % ", ".join(ds))
    for i, may in enumerate(ds):
        print("\nGhép với %s..." % may)
        print(">>> NHÌN LÊN TV, cầm remote bấm ĐỒNG Ý trong 2 phút <<<")
        if len(ds) > 1:
            print("    (bảng hỏi hiện nhầm máy khác thì bấm Từ chối, sẽ thử máy kế)")
        tv = TV(may, cho=8)
        try:
            tv.ket_noi(cho_ghep=True)
            ten = tv.ten_may()
            print("Ghép xong với %s." % ten)
            ips = [may]
            for khac in ds[i + 1:]:
                if nhan_khoa(khac, tv.khoa):
                    ips.append(khac)
                    print("%s cũng là TV này, nó có hai đường mạng." % khac)
            ghi_json(f("ket_noi.json"), {"ip": may, "ips": ips, "ten": ten, "khoa": tv.khoa})
        except LoiTV as e:
            print("Chưa được: %s" % e)
            tv.dong()
            continue
        try:
            bat, app = tv.trang_thai()
            print("Đọc trạng thái: %s %s" % ("đang xem" if bat else "không xem", app or ""))
            tv.bao("Đã nối với máy Mac.")
            print("Đã gửi thử một thông báo lên TV.")
        except LoiTV as e:
            print("Ghép được rồi, nhưng: %s" % e)
        finally:
            tv.dong()
        return
    raise SystemExit("Chưa ghép được với TV nào. Chi tiết: %s" % f("chan_doan.log"))


def dau_ban():
    thu_muc = os.path.join(GOC, "gioxem")
    ds = [os.path.join(GOC, "chay.py")] + [os.path.join(thu_muc, x) for x in sorted(os.listdir(thu_muc))
                                          if x.endswith((".py", ".html"))]
    return {x: (os.stat(x).st_mtime_ns, os.stat(x).st_size) for x in ds}


class BanMoi:
    """Thấy mã nguồn được thay thì dừng êm để launchd mở lại bằng bản mới, khỏi phải gõ lệnh."""
    def __init__(self):
        self.dang_chay = self.thay = dau_ban()
        self.luc = 0
        self.cho = float(os.environ.get("GIOXEM_CHO_BAN_MOI", 15))      # chờ chép xong hẳn

    def co(self):
        try:
            nay = dau_ban()
            if nay != self.thay:
                self.thay, self.luc = nay, time.monotonic()
            if nay == self.dang_chay or time.monotonic() - self.luc < self.cho:
                return False
            for x in nay:
                if x.endswith(".py"):
                    with open(x, encoding="utf-8") as f_:
                        compile(f_.read(), x, "exec")
            return True
        except (OSError, SyntaxError, ValueError) as e:
            logging.getLogger("gioxem").error("Bản mới có lỗi, vẫn chạy bản cũ: %s", e)
            self.dang_chay = self.thay      # không báo lại cho tới khi file đổi tiếp
            return False


def chay():
    log = logging.getLogger("gioxem")
    log.setLevel(logging.INFO)
    h = logging.handlers.RotatingFileHandler(f("nhat_ky.log"), maxBytes=1_000_000, backupCount=2, encoding="utf-8")
    h.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(h)
    log.info("Bắt đầu chạy (pid %d)", os.getpid())

    dung = threading.Event()
    dv = DichVu(DU_LIEU)

    def ngung(*_):
        dung.set()
        dv.co_lenh.set()
    signal.signal(signal.SIGTERM, ngung)
    signal.signal(signal.SIGINT, ngung)

    if sys.platform == "darwin":      # giữ Mac không tự ngủ khi chương trình còn chạy
        subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(os.getpid())])

    trang, ban_moi = None, BanMoi()
    truoc = time.monotonic()
    while not dung.is_set():
        if trang is None:             # trang web hỏng thì việc giới hạn giờ vẫn phải chạy
            try:
                trang = mo_trang(dv, ("0.0.0.0", int(dv.cau_hinh.get("cong_web") or 8787)))
                threading.Thread(target=trang.serve_forever, daemon=True).start()
            except (OSError, ValueError, OverflowError) as e:
                log.error("Chưa mở được trang điều khiển: %s", e)
        nay = time.monotonic()
        try:
            dv.vong(nay - truoc)
        except Exception:
            log.exception("Lỗi bất ngờ, vẫn chạy tiếp")
        truoc = nay
        if ban_moi.co():
            log.info("Có bản mới, khởi động lại")
            break
        dv.co_lenh.wait(NHIP)
        dv.co_lenh.clear()
    if trang:
        trang.shutdown()
    dv.dong()
    log.info("Đã dừng")


def hoi_nen():
    """Trạng thái từ chương trình nền, None nếu nó chưa trả lời."""
    ch = doc_json(f("cau_hinh.json")) or {}
    try:
        c = http.client.HTTPConnection("127.0.0.1", ch.get("cong_web", 8787), timeout=5)
        c.request("POST", "/vao", json.dumps({"pin": str(ch.get("pin"))}),
                  {"Content-Type": "application/json", "X-Gio-Xem": "1"})
        r = c.getresponse()
        r.read()
        c.request("GET", "/trang-thai", headers={"Cookie": (r.getheader("Set-Cookie") or "").split(";")[0]})
        t = json.loads(c.getresponse().read())
        c.close()
        return t if "con_lai" in t else None
    except (OSError, ValueError, http.client.HTTPException):
        return None


def kiem_tra():
    loi = "chương trình nền chưa trả lời"
    for _ in range(20):
        t = hoi_nen()
        if t and t["tv"] in ("dang_xem", "tat"):
            print("Chương trình nền đang chạy và nói chuyện được với TV. Còn %d phút hôm nay." % (t["con_lai"] // 60))
            return
        if t:
            loi = "chương trình nền chạy nhưng chưa thấy TV (%s)" % t["tv"]
        time.sleep(2)
    raise SystemExit("Chưa ổn: %s. Nhật ký: %s" % (loi, f("nhat_ky.log")))


def luu_dong_ho(npx=None):
    """Nhận mã phiên Developer Mode từ stdin. Có mã thì tự gia hạn được, không có thì đồng hồ vẫn chạy."""
    ma = next((d.strip() for d in sys.stdin if re.fullmatch(r"[0-9A-Za-z]{16,128}", d.strip())), None)
    ghi_json(f("dong_ho.json"), {"token": ma, "npx": npx})
    if not ma:
        print("Không đọc được mã phiên Developer Mode, nên phải tự bấm EXTEND trên TV mỗi tháng.")
        return
    try:
        print("Developer Mode còn %d giờ, máy Mac sẽ tự gia hạn." % gia_han(ma))
    except ValueError as e:
        print("Chưa gia hạn thử được (%s), máy Mac sẽ thử lại mỗi giờ." % e)


def xem_dong_ho():
    t = None
    for _ in range(45):
        t = hoi_nen() or {}
        if t.get("dong_ho") == "chay":
            print("App đồng hồ đã chạy trên TV. Nhìn góc phải phía trên xem có thấy số phút không.")
            return
        if t.get("dong_ho") == "hong":
            break
        time.sleep(2)
    raise SystemExit("Đồng hồ chưa hiện (%s). Việc giới hạn giờ vẫn chạy bình thường." % (t or {}).get("dong_ho"))


def dia_chi():
    ch = doc_json(f("cau_hinh.json"))
    try:
        ten = subprocess.run(["/usr/sbin/scutil", "--get", "LocalHostName"], stdout=subprocess.PIPE,
                             text=True).stdout.strip()
    except OSError:
        ten = ""
    ip = ip_may_nay()
    print("\nTrang điều khiển (điện thoại phải bắt Wi-Fi ở nhà):")
    if ten:
        print("   http://%s.local:%d" % (ten, ch["cong_web"]))
    print("   http://%s:%d" % (ip, ch["cong_web"]))
    print("Mã PIN: %s   (đừng cho con biết)\n" % ch["pin"])


if __name__ == "__main__":
    os.umask(0o077)      # nhật ký và dữ liệu chỉ chủ máy đọc được
    viec = {"chuan-bi": chuan_bi, "ghep": ghep, "chay": chay, "kiem-tra": kiem_tra, "dia-chi": dia_chi,
            "luu-dong-ho": luu_dong_ho, "xem-dong-ho": xem_dong_ho}
    if len(sys.argv) < 2 or sys.argv[1] not in viec:
        raise SystemExit(__doc__)
    viec[sys.argv[1]](*sys.argv[2:3] if sys.argv[1] in ("ghep", "luu-dong-ho") else ())
