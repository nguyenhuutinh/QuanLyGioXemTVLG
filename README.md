# GioXemTV: giới hạn giờ xem TV LG cho con

**Tiếng Việt** · [English summary](README.en.md)

Một chương trình nhỏ chạy nền trên máy Mac ở nhà, đếm số phút con xem TV LG mỗi ngày. Hết giờ thì phủ màn che lên TV. Ba mẹ thêm giờ, bật hoặc tắt TV bằng điện thoại.

Không cần root TV, không cần tài khoản đám mây. Dữ liệu nằm trên máy của bạn.

![Đồng hồ đếm ngược ở góc TV](hinh/dong-ho.png)

> Các hình trong trang này chụp từ đúng giao diện của chương trình với số liệu mẫu. Cảnh nền phía sau đồng hồ là hình vẽ minh hoạ.

## Vì sao cần nó

TV LG có sẵn mục giới hạn theo **khung giờ** (ví dụ chỉ xem từ 18:00 đến 20:00). GioXemTV thêm phần **hạn mức số phút mỗi ngày**, tính chung YouTube, Netflix, HDMI và mọi thứ khác trên TV.

## Tính năng

### 1. Hạn mức mỗi ngày và khung giờ được xem

- Mặc định 60 phút từ thứ 2 đến thứ 6, 120 phút cuối tuần, chỉ xem từ 07:00 đến 20:30. Đổi được hết.
- Chỉ trừ giờ khi TV đang bật và có hình. Màn hình chờ thì không trừ.
- Nhớ số phút đã xem, nên khởi động lại máy Mac không làm con có lại từ đầu.
- Báo trên TV khi còn 10, 5 và 1 phút.

### 2. Trang điều khiển trên điện thoại

![Trang điều khiển ở ba trạng thái: đang xem, người lớn đang xem, hết giờ](hinh/trang-dieu-khien.png)

Mở bằng trình duyệt khi điện thoại bắt Wi-Fi ở nhà, có mã PIN. Không phải cài app.

| Nút | Tác dụng |
|---|---|
| **15 · 30 · 45 · 60**, hoặc số khác | Bỏ số cũ, từ lúc bấm con còn đúng chừng ấy phút |
| **Cộng thêm 30 phút** | Cộng thêm vào số đang còn |
| **Người lớn đang xem** | Ngừng tính giờ. Tự hết sau 3 tiếng, hoặc khi TV tắt 10 phút |
| **Tắt TV / Bật TV** | Tắt qua mạng, bật bằng Wake-on-LAN |
| **Hỏi số phút khi mở YouTube** | Bật hoặc tắt bảng chọn ở mục 4 |

Khối đầu trang đổi màu theo tình trạng: chàm là đang tính giờ cho con, xanh ngọc là người lớn xem, đỏ là hết giờ. Có sẵn nền tối. Bên dưới là danh sách hôm nay con xem app nào, bao lâu.

### 3. Đồng hồ đếm ngược ở góc TV

![Ba mức của đồng hồ: bình thường, dưới 5 phút, phút cuối](hinh/dong-ho-3-muc.png)

- Nằm nổi trên YouTube, Netflix hay HDMI, không chiếm remote.
- Miếng bánh trên mặt đồng hồ nhỏ dần, để bé chưa rành số vẫn hiểu.
- Dưới 5 phút thì đếm từng giây, phút cuối chuyển đỏ và rung lắc.
- Cứ 2 phút nhích chỗ một chút cho màn OLED đỡ lưu ảnh.

### 4. Bảng chọn số phút khi mở YouTube

![Bảng chọn 5, 10 hoặc 15 phút](hinh/bang-chon.png)

Mở YouTube là bảng này đè lên. Con chọn 5, 10 hoặc 15 phút bằng remote rồi mới xem được. Tổng cả ngày vẫn không vượt hạn mức. Lúc bảng đang hiện thì không trừ giờ.

### 5. Màn che khi hết giờ

| Hết giờ cả ngày | Hết số phút đã chọn, trong ngày vẫn còn |
|---|---|
| ![Màn che hết giờ cả ngày](hinh/man-che-het-ngay.png) | ![Màn che có nút Chọn tiếp](hinh/man-che-het-phien.png) |

- TV không tắt đột ngột. Màn che phủ kín, con bấm Home hay mở app khác thì vài giây sau nó phủ lại.
- Ba mẹ cho thêm giờ thì màn che tự mất và TV quay về app đang xem.
- Để yên 1 phút thì mờ đi và nhích chỗ. Để yên 15 phút thì TV tắt.
- **Màn che không hiện lên được thì TV tắt hẳn**, và bật lại sẽ bị tắt tiếp, nên lúc nào cũng còn giới hạn.

### 6. Tự lo phần lặt vặt

- TV đổi địa chỉ IP thì tự tìm lại. TV vừa cắm dây vừa bắt Wi-Fi cũng nhận ra.
- App trên TV bị xoá thì tự cài lại, nếu Developer Mode vẫn bật.
- Tự gia hạn phiên Developer Mode trước khi hết hạn 1000 giờ.
- Sửa sai file cài đặt thì giữ mức cũ và báo trên trang điều khiển.

## Cần có

- **TV LG chạy webOS**, chung mạng nhà với máy Mac.
- **Máy Mac luôn bật**, ví dụ Mac mini, có Python 3.9 trở lên. Chương trình sẽ giữ cho máy không tự ngủ.
- Riêng mục 3, 4 và 5: **Node.js** trên Mac và **Developer Mode** trên TV. Không có hai thứ này thì vẫn đếm giờ, vẫn dùng được trang điều khiển, và hết giờ thì TV tắt.

### Đã thử trên máy nào

| | Tình trạng |
|---|---|
| LG OLED C5, webOS 25, Mac mini | Đang dùng hằng ngày ở nhà tác giả |
| Màn che hết giờ (mục 5) | Che được trên TV thật với YouTube và HDMI. Có lúc TV tự nhảy về HDMI cứ vài giây một lần và màn che phải phủ lại liên tục, đang tìm nguyên nhân |
| Tự gia hạn Developer Mode | Đọc được số giờ còn lại từ LG, lần gia hạn thật đầu tiên chưa tới |
| TV LG đời khác | Chưa thử. Chạy được hay không, nhờ bạn mở Issue báo giúp |
| Linux, Windows | Chưa có bộ cài. Bộ cài hiện tại dùng `launchd` của macOS |

## Cài đặt

### Bước 1. Phần chính

Bật TV, cầm sẵn remote, rồi chạy trên máy Mac:

```bash
git clone https://github.com/nguyenhuutinh/QuanLyGioXemTVLG.git ~/Applications/GioXemTV
bash ~/Applications/GioXemTV/cai_dat.sh
```

1. TV hiện bảng hỏi thì bấm **Đồng ý** bằng remote.
2. Nhập mật khẩu máy Mac khi được hỏi, để cài chương trình chạy nền.
3. Cuối cùng Terminal in ra địa chỉ trang điều khiển và mã PIN. Mở địa chỉ đó trên điện thoại.

Không thấy TV thì thêm IP của TV vào cuối lệnh: `bash ~/Applications/GioXemTV/cai_dat.sh 192.168.1.50`

Đừng đặt thư mục trong Documents, Desktop hay Downloads, vì macOS có thể chặn chương trình nền đọc các chỗ đó.

### Bước 2. Đồng hồ, bảng chọn và màn che (không bắt buộc)

1. Tạo tài khoản ở [webostv.developer.lge.com](https://webostv.developer.lge.com) và xác nhận email.
2. Trên TV, vào kho ứng dụng LG, cài app **Developer Mode** và đăng nhập.
3. Bật **Dev Mode Status**. TV khởi động lại.
4. Mở lại app đó, bật **Key Server**, để nguyên màn hình đang hiện **Passphrase**.
5. Trên máy Mac:

```bash
bash ~/Applications/GioXemTV/cai_dong_ho.sh
```

Gõ Passphrase đúng chữ hoa, chữ thường. Khi được nhắc thì bấm **Home** trên remote, đồng hồ sẽ hiện ở góc phải phía trên. Bảng chọn và màn che được tự cài thêm sau đó vài phút.

### Bước 3. Cho phép bật TV từ điện thoại (không bắt buộc)

Trên TV, bật **Cài đặt → Hỗ trợ → Cài đặt điều khiển IP → Wake on LAN**. Trên đời TV khác, mục này có thể tên là **Bật TV bằng di động → Bật qua Wi-Fi**.

## Đổi mức giờ

Sửa file `~/Applications/GioXemTV/du_lieu/cau_hinh.json`, lưu lại là nhận ngay:

```json
{
  "phut_ngay_thuong": 60,
  "phut_cuoi_tuan": 120,
  "gio_bat_dau": "07:00",
  "gio_ket_thuc": "20:30",
  "canh_bao_phut": [10, 5, 1],
  "pin": "******",
  "cong_web": 8787
}
```

Quên mã PIN hoặc địa chỉ trang điều khiển:

```bash
python3 ~/Applications/GioXemTV/chay.py dia-chi
```

## Cập nhật và gỡ

```bash
git -C ~/Applications/GioXemTV pull                # tự chạy bản mới sau khoảng 15 giây
bash ~/Applications/GioXemTV/go_cai_dat.sh         # gỡ chương trình chạy nền
```

Gỡ xong thì tự xoá thư mục `GioXemTV` và hai app **Giờ xem TV**, **Chọn giờ YouTube** trên TV.

## Giới hạn cần biết

- **Con ngắt mạng của TV** thì máy Mac không điều khiển được nữa. YouTube, Netflix cũng không xem được, nhưng HDMI thì vẫn xem được. Nên đặt thêm khung giờ có mật khẩu của chính LG và đổi mật khẩu khỏi `0000`.
- Chương trình không biết ai đang xem, nên người lớn xem thì phải bấm **Người lớn đang xem**.
- Developer Mode bị tắt thì đồng hồ, bảng chọn và màn che mất. Phải bật lại bằng remote.
- Giao diện hiện chỉ có tiếng Việt.

## Bảo mật và riêng tư

- Trang điều khiển chỉ nhận máy trong mạng nhà. Sai PIN 5 lần thì khoá 10 phút.
- Trang dùng HTTP thường, không mã hoá. Chỉ dùng trong mạng nhà, **đừng mở cổng ra Internet**.
- Máy khác trong nhà hỏi được số phút còn lại mà không cần PIN, vì app trên TV cần số đó. Mọi lệnh thay đổi giờ đều cần PIN, trừ việc chọn 5/10/15 phút, chỉ nhận từ chính TV (theo địa chỉ hoặc mã riêng của app trên TV).
- Mã PIN, khoá ghép TV, mã Developer Mode và nhật ký nằm trong `du_lieu/`, đã được `.gitignore` chặn. Đừng gửi thư mục này cho ai hay đính kèm vào Issue.
- Chương trình chỉ ra Internet để gọi LG gia hạn Developer Mode và để tải công cụ cài app của LG.

## Cách hoạt động

```mermaid
flowchart LR
  DT["Điện thoại của ba mẹ"] -- "trang web, mã PIN" --> MAC["GioXemTV trên máy Mac"]
  MAC -- "hỏi trạng thái, tắt, mở app (SSAP)" --> TV["TV LG"]
  MAC -- "Wake-on-LAN" --> TV
  TV -- "đồng hồ và bảng chọn hỏi số phút" --> MAC
  MAC -- "gia hạn Developer Mode" --> LG["Máy chủ LG"]
```

Cứ 3 giây máy Mac hỏi TV đang bật không, đang mở app nào, rồi áp luật giờ.

| Đường dẫn | Việc |
|---|---|
| `gioxem/luat.py` | Luật giờ, chỉ tính toán, không đụng mạng hay file |
| `gioxem/dich_vu.py` | Vòng chạy nền: hỏi TV, áp luật, lưu sổ giờ |
| `gioxem/tv.py` | Nói chuyện với TV, dò TV trong mạng |
| `gioxem/trang.py`, `trang.html` | Trang điều khiển |
| `gioxem/dong_ho.py`, `chon_gio.py` | Điều khiển hai app trên TV |
| `dong_ho_tv/`, `chon_gio_tv/` | Mã nguồn hai app webOS, đóng gói sẵn thành `.ipk` |
| `dung_3d/` | Mã Blender dựng hình 3D |
| `kiem_thu/` | Bài kiểm, kèm TV LG giả lập |

## Góp ý và phát triển

```bash
python3 -m venv .venv && .venv/bin/pip install -r kiem_thu/yeu_cau.txt
.venv/bin/python -m unittest discover -s kiem_thu -t .
```

Bài kiểm dùng TV giả lập nên không đụng TV thật, mất khoảng 3 phút. Cần các cổng 3000, 3001 và 8787 đang trống, nên hãy chạy trên máy không cài GioXemTV. Trên macOS có 4 bài tự bỏ qua nếu máy chưa có địa chỉ `127.0.0.2`.

Sửa app trên TV thì đóng gói lại, rồi tăng số `BAN` hoặc `BAN_DONG_HO` trong `gioxem/chon_gio.py` để máy Mac tự cài đè:

```bash
npx -y -p @webos-tools/cli@3.2.1 ares-package -n chon_gio_tv
```

Khi báo lỗi, ghi giúp đời TV, bản webOS và vài dòng cuối của `du_lieu/nhat_ky.log`. Xem lại trước khi dán để không lộ thông tin riêng.

## Giấy phép

Mã của dự án: [MIT](LICENSE). Phần dùng của người khác:

- [websocket-client](https://github.com/websocket-client/websocket-client) 1.8.0, Apache-2.0, trong `thu_vien/websocket`
- Bản khai và cách ghép nối TV theo [aiowebostv](https://github.com/home-assistant-libs/aiowebostv), [Apache-2.0](giay_phep/aiowebostv-Apache-2.0.txt)
- Cách làm ô nổi trên TV theo [ha-lg-webos-pip](https://github.com/iDaddyCz/ha-lg-webos-pip), [MIT](giay_phep/ha-lg-webos-pip-MIT.txt)
- Font [Baloo 2](https://github.com/EkType/Baloo2), [SIL OFL 1.1](chon_gio_tv/h/LICENSE_FONT.txt)

Dự án cá nhân, không liên quan tới LG, YouTube hay Netflix.
