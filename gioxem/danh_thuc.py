"""Bật TV qua mạng: gửi gói tin Wake-on-LAN tới địa chỉ MAC của TV."""
import logging
import re
import socket
import subprocess

log = logging.getLogger("gioxem")


def chuan_mac(text):
    """macOS in MAC bỏ số 0 đứng đầu (a:bb:c:0:0:1), phải bù lại."""
    khuc = re.split("[:-]", str(text or "").strip().lower())
    if len(khuc) != 6 or not all(re.fullmatch("[0-9a-f]{1,2}", k) for k in khuc):
        return None
    mac = ":".join(k.zfill(2) for k in khuc)
    return None if mac in ("00:00:00:00:00:00", "ff:ff:ff:ff:ff:ff") else mac


def mac_tu_arp(text):
    m = re.search(r"\bat ([0-9a-fA-F:]{11,17})\b", text)
    return chuan_mac(m.group(1)) if m else None


def hoi_arp(ip):
    for lenh in ("/usr/sbin/arp", "arp"):
        try:
            return mac_tu_arp(subprocess.run([lenh, "-n", ip], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                             timeout=5).stdout.decode("utf-8", "replace"))
        except (OSError, subprocess.SubprocessError):
            continue
    return None


def gui_wol(macs, ip=None, dich=None):
    """Gửi cho cả mạng và cho riêng IP cũ của TV; TV có hai MAC (dây và Wi-Fi) thì gửi cả hai."""
    if dich is None:
        dich = [("255.255.255.255", 9)]
        if ip:
            dich += [(ip.rsplit(".", 1)[0] + ".255", 9), (ip, 9)]
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for mac in macs:
            for d in dich:
                try:
                    s.sendto(b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16, d)
                except OSError as e:
                    log.debug("Không gửi được tín hiệu đánh thức tới %s: %s", d[0], e)
