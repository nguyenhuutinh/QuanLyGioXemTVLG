#!/bin/bash
# Cài chương trình giới hạn giờ xem TV. Chạy lại bao nhiêu lần cũng được.
#   bash cai_dat.sh [IP của TV]
GOC="$(cd "$(dirname "$0")" && pwd)"
TEN=com.gioxemtv
DICH=/Library/LaunchDaemons/$TEN.plist
cd "$GOC" || exit 1

[ "$(id -u)" = 0 ] && { echo "Chạy lệnh này không kèm sudo."; exit 1; }

PY=/usr/bin/python3
"$PY" -c 'import sys,ssl; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || PY="$(command -v python3)"
"$PY" -c 'import sys,ssl; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || {
  echo "Cần Python 3.9 trở lên. Chạy: xcode-select --install"; exit 1; }

"$PY" chay.py chuan-bi || exit 1
NK="$GOC/du_lieu/cai_dat.log"
ghi() { tee -a "$NK"; }
{ echo "=== $(date) ==="; "$PY" -c 'import sys,ssl; print(sys.executable, sys.version.split()[0], ssl.OPENSSL_VERSION)'; sw_vers 2>/dev/null; } >> "$NK" 2>&1
chmod 600 "$NK"

echo; echo "[1/3] Ghép nối với TV"
set -o pipefail
"$PY" -u chay.py ghep "$@" 2>&1 | ghi || { echo; echo "Dừng ở bước ghép nối, chưa cài gì vào hệ thống."; exit 1; }

echo; echo "[2/3] Cài chạy nền (Mac sẽ hỏi mật khẩu đăng nhập máy)"
TAM="$(mktemp)"
"$PY" - "$TEN" "$PY" "$GOC" "$(id -un)" > "$TAM" <<'PYEOF' || exit 1
import plistlib, sys
ten, py, goc, nguoi = sys.argv[1:]
plistlib.dump({
    "Label": ten, "ProgramArguments": [py, "-u", goc + "/chay.py", "chay"], "UserName": nguoi,
    "WorkingDirectory": goc, "RunAtLoad": True, "KeepAlive": True, "ThrottleInterval": 10,
    "EnvironmentVariables": {"PYTHONUTF8": "1"},
    "StandardOutPath": goc + "/du_lieu/loi.log", "StandardErrorPath": goc + "/du_lieu/loi.log",
}, sys.stdout.buffer)
PYEOF
sudo -v || { rm -f "$TAM"; echo "Chưa có quyền cài, dừng ở đây."; exit 1; }
sudo launchctl bootout "system/$TEN" 2>/dev/null && sleep 2
sudo install -o root -g wheel -m 644 "$TAM" "$DICH" || exit 1
rm -f "$TAM"
XONG=
for _ in 1 2 3 4 5; do
  sudo launchctl bootstrap system "$DICH" 2>>"$NK" && { XONG=1; break; }
  sleep 2
done
[ -n "$XONG" ] || { echo "Mac không nhận chương trình nền. Nhật ký: $NK"; exit 1; }

echo; echo "[3/3] Kiểm tra chương trình nền"
"$PY" -u chay.py kiem-tra 2>&1 | ghi || exit 1

"$PY" chay.py dia-chi
if /usr/libexec/ApplicationFirewall/socketfilterfw --getglobalstate 2>/dev/null | grep -q enabled; then
  echo "Tường lửa của Mac đang bật. Nếu Mac hỏi cho python3 nhận kết nối thì bấm Cho phép."
fi
echo "Cài xong."
