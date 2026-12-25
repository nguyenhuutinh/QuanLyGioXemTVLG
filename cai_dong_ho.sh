#!/bin/bash
# Cài đồng hồ đếm ngược lên TV (cần bật Developer Mode và Key Server trên TV trước).
#   bash cai_dong_ho.sh
GOC="$(cd "$(dirname "$0")" && pwd)"
cd "$GOC" || exit 1
NK="$GOC/du_lieu/cai_dong_ho.log"
MAY=gioxemtv
[ "$(id -u)" = 0 ] && { echo "Chạy lệnh này không kèm sudo."; exit 1; }
[ -f du_lieu/ket_noi.json ] || { echo "Chưa ghép với TV. Chạy cai_dat.sh trước."; exit 1; }

PY=/usr/bin/python3
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || PY="$(command -v python3)"
command -v npx >/dev/null || { [ -s "$HOME/.nvm/nvm.sh" ] && . "$HOME/.nvm/nvm.sh" >/dev/null; }
command -v npx >/dev/null || PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
command -v npx >/dev/null || { echo "Không thấy Node.js (npx) trên máy."; exit 1; }
ares() { local c="$1"; shift; npx -y -p @webos-tools/cli@3.2.1 "$c" "$@"; }

umask 077
IP="$("$PY" -c 'import json; print(json.load(open("du_lieu/ket_noi.json"))["ip"])')" || exit 1
{ echo "=== $(date) ==="; echo "node $(node --version), TV $IP"; } >> "$NK"
hong() { echo; echo "$1"; echo "Việc giới hạn giờ vẫn chạy bình thường."; echo "HỎNG: $1" >> "$NK"; exit 1; }

echo "[1/4] Kiểm tra Developer Mode trên TV ($IP)"
nc -z -G 4 "$IP" 9922 2>/dev/null || nc -z -w 4 "$IP" 9922 2>/dev/null || hong "TV chưa mở Developer Mode. Trên TV: mở app Developer Mode, bật Dev Mode Status, chờ TV khởi động lại."
KHOA="$HOME/.ssh/${MAY}_webos"
vao_duoc() { ares ares-novacom -d "$MAY" --run "echo TV_OK" 2>&1 </dev/null | tee -a "$NK" | grep -q TV_OK; }

echo; echo "[2/4] Đăng nhập vào TV (lần đầu tải công cụ của LG, chờ một chút)"
ares ares-setup-device -m "$MAY" -i "host=$IP" >/dev/null 2>&1 </dev/null
if [ -s "$KHOA" ] && vao_duoc; then
  echo "Khoá lần trước vẫn dùng được, khỏi gõ Passphrase."
else
  nc -z -G 4 "$IP" 9991 2>/dev/null || nc -z -w 4 "$IP" 9991 2>/dev/null || hong "Key Server chưa bật. Trên TV: mở app Developer Mode, bật Key Server rồi chạy lại."
  ares ares-setup-device -r "$MAY" >/dev/null 2>&1 </dev/null
  ares ares-setup-device -a "$MAY" -i "host=$IP" -i "port=9922" -i "username=prisoner" >> "$NK" 2>&1 </dev/null || hong "Không khai báo được TV."
  DUNG=
  for lan in 1 2 3 4 5; do
    echo ">>> Gõ Passphrase 6 ký tự đang hiện trong app Developer Mode trên TV, đúng chữ HOA/thường, rồi Enter <<<"
    IFS= read -r P || break
    case "$P" in
      ??????) ;;
      *) echo "Phải đúng 6 ký tự, vừa nhận ${#P}. Gõ lại nhé."; continue;;
    esac
    case "$P" in *[!0-9A-Za-z]*) echo "Có lẫn ký tự lạ (ví dụ phím mũi tên). Gõ lại nhé."; continue;; esac
    printf '%s\n' "$P" | ares ares-novacom -d "$MAY" --getkey >/dev/null 2>&1
    [ -s "$KHOA" ] || hong "Chưa lấy được khoá. Kiểm lại Key Server trên TV."
    if ssh-keygen -y -P "$P" -f "$KHOA" >/dev/null 2>&1; then DUNG=1; echo "Passphrase đúng."; break; fi
    echo "Passphrase chưa đúng. Nhìn lại trên TV: phân biệt HOA/thường, số 0 với chữ O, số 1 với chữ l."
  done
  [ -n "$DUNG" ] || hong "Chưa có Passphrase đúng."
  # Chuyển Passphrase qua ống thì --getkey chỉ tải khoá chứ không lưu Passphrase, nên phải khai riêng
  ares ares-setup-device -m "$MAY" -i "privatekey=${MAY}_webos" -i "passphrase=$P" >/dev/null 2>&1 </dev/null
  if ! vao_duoc; then
    # Dự phòng: gỡ mật mã khỏi khoá (khoá vẫn chỉ chủ máy đọc được) rồi khai lại không kèm Passphrase
    ssh-keygen -p -P "$P" -N "" -f "$KHOA" >/dev/null 2>&1
    ares ares-setup-device -r "$MAY" >/dev/null 2>&1 </dev/null
    ares ares-setup-device -a "$MAY" -i "host=$IP" -i "port=9922" -i "username=prisoner" -i "privatekey=${MAY}_webos" >/dev/null 2>&1 </dev/null
    vao_duoc || hong "Có khoá rồi mà TV vẫn không cho vào."
  fi
  echo "Đã đăng nhập được vào TV."
fi

echo; echo "[3/4] Cài app đồng hồ lên TV"
ares ares-install -d "$MAY" dong_ho_tv.ipk 2>&1 </dev/null | tee -a "$NK"
[ "${PIPESTATUS[0]}" = 0 ] || hong "Chưa cài được app lên TV, xem chi tiết ở trên."
ares ares-novacom -d "$MAY" --run "cat /var/luna/preferences/devmode_enabled" 2>/dev/null </dev/null | "$PY" chay.py luu-dong-ho "$(command -v npx)" | tee -a "$NK"

echo; echo "[4/4] Khởi động lại chương trình nền (Mac có thể hỏi mật khẩu)"
sudo launchctl kickstart -k system/com.gioxemtv || hong "Chưa khởi động lại được chương trình nền."
echo ">>> Bấm nút HOME trên remote để TV về màn hình chính <<<"
"$PY" -u chay.py xem-dong-ho 2>&1 | tee -a "$NK"
[ "${PIPESTATUS[0]}" = 0 ] && echo "Cài xong."
