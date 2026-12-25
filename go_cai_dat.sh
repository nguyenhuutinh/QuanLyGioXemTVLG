#!/bin/bash
# Gỡ chương trình chạy nền. Thư mục GioXemTV vẫn còn, muốn xoá thì tự xoá.
sudo launchctl bootout system/com.gioxemtv 2>/dev/null
sudo rm -f /Library/LaunchDaemons/com.gioxemtv.plist && echo "Đã gỡ. TV không còn bị giới hạn giờ."
