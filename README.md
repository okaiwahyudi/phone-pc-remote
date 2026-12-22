# OKAI Remote: use your phone as a touchpad, keyboard and remote for your PC

Control a Windows PC from an iPhone or Android phone over WiFi. **Nothing to install on the phone:** scan a QR code and the remote opens in the browser. No account, no cloud, no ads.

[**Download for Windows**](https://github.com/okaiwahyudi/phone-pc-remote/releases/latest) · [Bahasa Indonesia](#bahasa-indonesia)

![OKAI Remote on two phones: the touchpad view and the media remote view](docs/hero.png)

## Get started

1. Download `OKAI-Remote-Setup-….exe` from [Releases](https://github.com/okaiwahyudi/phone-pc-remote/releases/latest) and run it. It doesn't need administrator rights.
2. Open **OKAI Remote** on the PC. A small window shows a QR code and a 6-digit PIN.
3. Scan the QR code with your phone camera. The phone must be on the same WiFi as the PC.

The setup file isn't code-signed, so Windows may show a SmartScreen warning. Click **More info → Run anyway**, or [run it from source](#run-from-source) instead. If Windows asks about network access, choose **Allow**.

To open it like an app, add the page to your home screen: **Share → Add to Home Screen** in Safari, or **⋮ → Add to Home screen** in Chrome.

<img src="docs/pair.png" width="300" alt="The pairing window on the PC, with a QR code and PIN">

## What it does

**Touchpad**

| On the phone | On the PC |
| --- | --- |
| Slide one finger | Move the cursor; faster slides go further |
| Tap | Left click (tap twice to double-click) |
| Tap with two fingers | Right click |
| Tap with three fingers | Middle click |
| Slide two fingers | Scroll in any direction |
| Double-tap and hold, then slide | Drag |
| Pinch | Zoom the screen with Windows Magnifier |

**Keyboard:** type with your phone's own keyboard, including autocorrect, dictation and emoji.

**Remote:** arrow keys with OK, back, play/pause, full screen and volume. Buttons open Chrome, YouTube and Netflix, and search YouTube or Netflix from the phone.

You can change cursor and scroll speed, reverse the scroll direction, and hide rows you don't use. The app is in English and Indonesian and follows the language of your device.

## Privacy and security

- Your phone talks directly to your PC. OKAI Remote sends nothing to any other server.
- Each PC has its own random PIN. Five wrong attempts lock that device out for a minute.
- The QR code and PIN window can only be opened on the PC itself, and other websites are blocked from reaching the server through your browser.
- The connection is plain HTTP, so the PIN and anything you type are **not encrypted** on your network. Use it on WiFi you trust, not on public WiFi, and don't forward the port to the internet.

## Limits

- Windows 10 or 11, 64-bit.
- It can't control windows that run as administrator. Windows blocks this unless OKAI Remote also runs as administrator.

## Run from source

You need Python 3 (tested with 3.12). The server uses only the standard library; `segno` draws the QR code.

```powershell
git clone https://github.com/okaiwahyudi/phone-pc-remote.git
cd phone-pc-remote
pip install -r requirements.txt
python server.py
```

`python server.py --port 9000` uses another port. `--dry-run` accepts commands without moving the mouse or typing, which is handy for testing.

To build the installer, install PyInstaller and [Inno Setup 6](https://jrsoftware.org/isinfo.php), then run this in the `installer` folder:

```powershell
python -m PyInstaller --noconfirm "OKAI Remote.spec"
ISCC okai-remote.iss
```

## Contributing

Bug reports and ideas are welcome in [Issues](https://github.com/okaiwahyudi/phone-pc-remote/issues). If OKAI Remote is useful to you, a star helps other people find it.

## Bahasa Indonesia

Jadikan HP iPhone atau Android sebagai **touchpad, keyboard, dan remote untuk PC Windows** lewat WiFi. HP tidak perlu memasang aplikasi: cukup scan QR code, lalu remote terbuka di browser.

1. Unduh `OKAI-Remote-Setup-….exe` dari [Releases](https://github.com/okaiwahyudi/phone-pc-remote/releases/latest), lalu jalankan. Tidak butuh hak Administrator.
2. Buka **OKAI Remote** di PC. Jendela kecil menampilkan QR code dan PIN.
3. Scan QR code dengan kamera HP. HP harus tersambung ke WiFi yang sama dengan PC.

Kalau Windows menampilkan peringatan SmartScreen, klik **More info → Run anyway**. Peringatan itu muncul karena setup belum memakai sertifikat berbayar. Sambungannya tidak terenkripsi, jadi pakailah di WiFi yang Anda percaya, bukan WiFi umum.

## License

[MIT](LICENSE) · by Okai Wahyudi
