# GioXemTV: screen-time limits for LG TVs

[Tiếng Việt (full documentation)](README.md) · **English summary**

A small background program for an always-on Mac that counts how many minutes a child watches an LG webOS TV each day. When time is up it covers the screen. Parents control it from a phone browser. No root and no cloud account. The interface is currently in Vietnamese only.

![Countdown clock in the corner of the TV](hinh/dong-ho.png)

## Features

- **Daily allowance plus allowed hours**, counted across every app and HDMI input. Defaults: 60 min on weekdays, 120 min on weekends, 07:00 to 20:30.
- **Phone control page** protected by a PIN: set or add minutes, "an adult is watching", TV on/off, and today's usage per app.
- **Floating countdown clock** on the TV, over whatever is playing.
- **YouTube picker**: opening YouTube asks the child to choose 5, 10 or 15 minutes first.
- **Time's-up cover** that comes back if the child leaves it. If the cover cannot be shown, the TV is switched off instead.

| Phone page | YouTube picker | Time's up |
|---|---|---|
| ![Phone page](hinh/trang-dieu-khien.png) | ![YouTube picker](hinh/bang-chon.png) | ![Time's up cover](hinh/man-che-het-ngay.png) |

## Install

Needs macOS with Python 3.9+, on the same network as the TV.

```bash
git clone https://github.com/nguyenhuutinh/QuanLyGioXemTVLG.git ~/Applications/GioXemTV
bash ~/Applications/GioXemTV/cai_dat.sh       # pair with the TV, install the background service
bash ~/Applications/GioXemTV/cai_dong_ho.sh   # optional: clock, picker and cover
```

The second script needs Node.js on the Mac, plus LG's **Developer Mode** app on the TV with Dev Mode Status and Key Server turned on.

## Good to know

- Used daily on one LG OLED C5 (webOS 25). Other models are untested. The time's-up cover works there, but on an HDMI input the TV sometimes jumped back every few seconds and had to be covered again. The cause is still unknown.
- Unplugging the TV from the network defeats the limit for HDMI inputs.
- The control page is plain HTTP for home networks. Do not expose it to the Internet.
- PIN, TV pairing key and logs live in `du_lieu/`, which is git-ignored. Never share that folder.

License: [MIT](LICENSE). Third-party parts are listed in the [Vietnamese README](README.md#giấy-phép). Not affiliated with LG.
