#!/bin/bash
# Máy Mac tự gọi khi app đồng hồ hoặc bảng chọn giờ chưa có trên TV. $1 = IP của TV, $2 = những app cần cài đè dù đã có.
# $3 = cổng cầu nối trên máy này dẫn tới TV (xem cau_noi trong gioxem/dong_ho.py).
# Mã thoát: 0 app đã có, 3 Developer Mode đang tắt, 4 không vào được TV, 5 cài không được.
cd "$(dirname "$0")" || exit 5
MAY=gioxemtv
ares() { npx -y -p @webos-tools/cli@3.2.1 "$@"; }
nc -z -G 4 "$1" 9922 2>/dev/null || nc -z -w 4 "$1" 9922 2>/dev/null || { echo "Developer Mode đang tắt"; exit 3; }
ares ares-setup-device -m "$MAY" -i "host=127.0.0.1" -i "port=$3" >/dev/null 2>&1
trap 'ares ares-setup-device -m "$MAY" -i "host=$1" -i "port=9922" >/dev/null 2>&1' EXIT      # trả lại địa chỉ thật của TV
DS="$(ares ares-install -d "$MAY" -l 2>&1)" || { echo "Không vào được TV: $DS"; exit 4; }
for CAP in com.gioxemtv.dongho:dong_ho_tv.ipk com.gioxemtv.chon:chon_gio_tv.ipk; do
  APP="${CAP%%:*}"
  case " $2 " in
    *" $APP "*) ;;
    *) if grep -q "$APP" <<< "$DS"; then echo "$APP vẫn còn trên TV"; continue; fi;;
  esac
  ares ares-install -d "$MAY" "${CAP#*:}" 2>&1 || exit 5
  echo "Đã cài $APP"
done
