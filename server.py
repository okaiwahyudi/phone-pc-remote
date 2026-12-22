"""OKAI Remote - server di PC Windows.

Menyajikan web app ke HP (iPhone/Android) lewat WiFi dan menerima perintah mouse/keyboard
lewat WebSocket, lalu menjalankannya dengan SendInput Windows.
Hanya pakai pustaka standar Python (segno opsional untuk QR code).
"""
import argparse
import base64
import ctypes
import hashlib
import ipaddress
import json
import mimetypes
import os
import secrets
import socket
import struct
import sys
import threading
import time
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

APP_NAME = "OKAI Remote"
VERSION = "1.1"
FROZEN = getattr(sys, "frozen", False)  # True saat berjalan sebagai OKAI Remote.exe
# File aplikasi (halaman web, gambar) ikut dikemas; data (PIN, log, QR) disimpan per pengguna.
ROOT = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(os.environ.get("LOCALAPPDATA", ROOT), APP_NAME) if FROZEN else ROOT
STATIC = os.path.join(ROOT, "static")
CONFIG = os.path.join(DATA, "config.json")
WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
DRY_RUN = False


def lang(indonesia, english):
    """Teks sesuai bahasa Windows: Indonesia, atau Inggris untuk bahasa lain."""
    return indonesia if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x21 else english


# ---------------------------------------------------------------- Windows input
user32 = ctypes.WinDLL("user32", use_last_error=True)
try:
    ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)  # per-monitor DPI aware
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP = 0x0008, 0x0010
MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP = 0x0020, 0x0040
MOUSEEVENTF_WHEEL, MOUSEEVENTF_HWHEEL = 0x0800, 0x1000
KEYEVENTF_EXTENDEDKEY, KEYEVENTF_KEYUP, KEYEVENTF_UNICODE = 0x1, 0x2, 0x4

BUTTONS = {
    "l": (MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP),
    "r": (MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP),
    "m": (MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP),
}
# name -> (virtual key, extended?)
KEYS = {
    "esc": (0x1B, False), "tab": (0x09, False), "backspace": (0x08, False),
    "enter": (0x0D, False), "space": (0x20, False), "delete": (0x2E, True),
    "left": (0x25, True), "up": (0x26, True), "right": (0x27, True), "down": (0x28, True),
    "home": (0x24, True), "end": (0x23, True), "pageup": (0x21, True), "pagedown": (0x22, True),
    "volup": (0xAF, True), "voldown": (0xAE, True), "mute": (0xAD, True),
    "prev": (0xB1, True), "next": (0xB0, True), "playpause": (0xB3, True),
    "plus": (0xBB, False), "minus": (0xBD, False),  # Win+Plus / Win+Minus = Magnifier
    "slash": (0xBF, False), "f": (0x46, False), "a": (0x41, False),
    "ctrl": (0x11, False), "alt": (0x12, False), "shift": (0x10, False), "win": (0x5B, True),
}


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.LONG),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)


def _send(inputs):
    if not inputs:
        return
    if DRY_RUN:
        return
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT))


def _mouse(flags, data=0):
    i = INPUT(type=INPUT_MOUSE)
    i.u.mi = MOUSEINPUT(0, 0, data, flags, 0, 0)
    return i


def _key(vk=0, scan=0, flags=0):
    i = INPUT(type=INPUT_KEYBOARD)
    i.u.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    return i


def _vk(name, up=False):
    vk, ext = KEYS[name]
    flags = (KEYEVENTF_EXTENDEDKEY if ext else 0) | (KEYEVENTF_KEYUP if up else 0)
    return _key(vk, user32.MapVirtualKeyW(vk, 0), flags)


class Pointer:
    """Gerak kursor relatif, menyimpan sisa pecahan piksel."""

    def __init__(self):
        self.fx = self.fy = 0.0
        self.lock = threading.Lock()

    def move(self, dx, dy):
        with self.lock:
            self.fx += dx
            self.fy += dy
            ix, iy = int(self.fx), int(self.fy)
            if not ix and not iy:
                return
            self.fx -= ix
            self.fy -= iy
            if DRY_RUN:
                return
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            user32.SetCursorPos(pt.x + ix, pt.y + iy)


POINTER = Pointer()


def _combo(*names):
    """Tekan kombinasi tombol, misalnya _combo('win', 'plus')."""
    _send([_vk(n) for n in names] + [_vk(n, True) for n in reversed(names)])


# ---------------------------------------------------------------- Magnifier
ZOOM_LOCK = threading.Lock()
CREATE_NO_WINDOW = 0x08000000


def magnifier_running():
    import subprocess
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Magnify.exe", "/NH"], capture_output=True,
                             text=True, timeout=3, creationflags=CREATE_NO_WINDOW).stdout
    except Exception:
        return False
    return "magnify.exe" in out.lower()


def magnifier_level():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\ScreenMagnifier") as k:
            return int(winreg.QueryValueEx(k, "Magnification")[0])
    except OSError:
        return 0


def zoom(direction):
    """Perbesar/perkecil/tutup lewat Magnifier Windows.

    Win+Plus saat Magnifier mati hanya menyalakannya di tingkat zoom terakhir; kalau itu 100%,
    jendela Magnifier muncul tapi layar tidak diperbesar. Dalam kasus itu kirim satu langkah lagi.
    """
    with ZOOM_LOCK:  # ketukan beruntun diproses berurutan
        if direction == "close":
            _combo("win", "esc")
            return
        if direction == "out":
            _combo("win", "minus")
            return
        was_running = DRY_RUN or magnifier_running()
        _combo("win", "plus")
        if was_running:
            return
        for _ in range(30):  # tunggu Magnifier selesai menyala (maks. 3 detik)
            time.sleep(0.1)
            if magnifier_running():
                break
        time.sleep(0.5)
        level = magnifier_level()
        if level <= 100:
            _combo("win", "plus")
        print(f"    Magnifier dinyalakan (zoom tersimpan {level}%)")


# Hanya alamat tetap ini yang bisa dibuka dari HP.
SITES = {"youtube": "https://www.youtube.com/", "netflix": "https://www.netflix.com/browse"}


def chrome_path():
    """Lokasi chrome.exe, atau None kalau Chrome tidak terpasang."""
    import winreg
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r"Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe") as k:
                p = winreg.QueryValue(k, None)
                if p and os.path.exists(p):
                    return p
        except OSError:
            pass
    for p in (r"%ProgramFiles%\Google\Chrome\Application\chrome.exe",
              r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe",
              r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"):
        p = os.path.expandvars(p)
        if os.path.exists(p):
            return p
    return None


def _process_name(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid.value)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        return os.path.basename(buf.value).lower()
    finally:
        k32.CloseHandle(h)


def find_chrome_window():
    """Jendela Chrome paling atas (yang terakhir dipakai), atau None."""
    found = []
    cls = ctypes.create_unicode_buffer(64)

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # lewati jendela milik jendela lain
            return True
        user32.GetClassNameW(hwnd, cls, 64)
        if cls.value == "Chrome_WidgetWin_1" and user32.GetWindowTextLengthW(hwnd) > 0 \
                and _process_name(hwnd) == "chrome.exe":
            found.append(hwnd)
            return False  # EnumWindows berurutan dari atas: yang pertama = terakhir dipakai
        return True

    user32.EnumWindows(each, 0)
    return found[0] if found else None


def bring_to_front(hwnd):
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    # Windows hanya mengizinkan pindah jendela setelah ada input; tekan-lepas Alt sebagai input itu.
    _send([_vk("alt"), _vk("alt", True)])
    user32.SetForegroundWindow(hwnd)


def open_chrome(url=None):
    """Tanpa url: munculkan Chrome yang sudah terbuka, atau nyalakan Chrome. Dengan url: tab baru di Chrome."""
    print("    chrome", (url or "").split("?")[0])
    if DRY_RUN:
        return
    exe = chrome_path()
    if url is None:
        hwnd = find_chrome_window()
        if hwnd:
            bring_to_front(hwnd)
        elif exe:
            import subprocess
            subprocess.Popen([exe])
        return
    if not exe:
        os.startfile(url)  # Chrome tidak ada: pakai browser bawaan
        return
    import subprocess
    subprocess.Popen([exe, url])
    # Chrome kadang hanya berkedip di taskbar; munculkan jendelanya ke depan
    for _ in range(20):
        time.sleep(0.15)
        hwnd = find_chrome_window()
        if hwnd:
            bring_to_front(hwnd)
            break


def handle_command(msg):
    t = msg.get("t")
    if t == "open":
        site = msg.get("site")
        if site == "chrome":
            threading.Thread(target=open_chrome, daemon=True).start()
        elif site in SITES:
            threading.Thread(target=open_chrome, args=(SITES[site],), daemon=True).start()
        return
    if t == "showqr":  # tombol "Tampilkan QR di PC" di HP: buka jendela QR + PIN di PC ini
        print("    tampilkan QR")
        if not DRY_RUN:
            import subprocess
            if FROZEN:
                cmd = [sys.executable]
            else:
                pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                cmd = [pyw if os.path.exists(pyw) else sys.executable, os.path.join(ROOT, "app.py")]
            subprocess.Popen(cmd, creationflags=0x08000000, close_fds=True)
        return
    if t == "nfsearch":
        from urllib.parse import quote
        q = " ".join(str(msg.get("q", "")).split())[:100]
        if q:
            threading.Thread(target=open_chrome, args=("https://www.netflix.com/search?q=" + quote(q),),
                             daemon=True).start()
        return
    if t == "zoom":
        d = msg.get("d")
        if d in ("in", "out", "close"):
            threading.Thread(target=zoom, args=(d,), daemon=True).start()
        return
    if t == "m":
        POINTER.move(float(msg.get("x", 0)), float(msg.get("y", 0)))
    elif t == "c":
        down, up = BUTTONS[msg.get("b", "l")]
        _send([_mouse(down), _mouse(up)] * max(1, min(int(msg.get("n", 1)), 3)))
    elif t == "d":
        _send([_mouse(BUTTONS[msg.get("b", "l")][0])])
    elif t == "u":
        _send([_mouse(BUTTONS[msg.get("b", "l")][1])])
    elif t == "s":
        y, x = int(msg.get("y", 0)), int(msg.get("x", 0))
        ev = []
        if y:
            ev.append(_mouse(MOUSEEVENTF_WHEEL, max(-2400, min(2400, y))))
        if x:
            ev.append(_mouse(MOUSEEVENTF_HWHEEL, max(-2400, min(2400, x))))
        _send(ev)
    elif t == "txt":
        ev = []
        for ch in str(msg.get("s", ""))[:2000]:
            if ch == "\n":
                ev += [_vk("enter"), _vk("enter", True)]
                continue
            data = ch.encode("utf-16-le")
            for k in range(0, len(data), 2):
                unit = int.from_bytes(data[k:k + 2], "little")
                ev += [_key(0, unit, KEYEVENTF_UNICODE), _key(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP)]
        _send(ev)
    elif t == "bs":
        n = max(0, min(int(msg.get("n", 1)), 500))
        _send([_vk("backspace"), _vk("backspace", True)] * n)
    elif t == "k":
        name = msg.get("k")
        if name not in KEYS:
            return
        mods = [m for m in msg.get("m", []) if m in ("ctrl", "alt", "shift", "win")]
        ev = [_vk(m) for m in mods] + [_vk(name), _vk(name, True)] + [_vk(m, True) for m in reversed(mods)]
        _send(ev)


# ---------------------------------------------------------------- config / auth
def load_config():
    os.makedirs(DATA, exist_ok=True)
    cfg = {}
    if os.path.exists(CONFIG):
        try:
            with open(CONFIG, encoding="utf-8") as f:
                cfg = json.load(f)
        except Exception:
            cfg = {}
    if not str(cfg.get("pin", "")).isdigit():
        cfg["pin"] = f"{secrets.randbelow(10**6):06d}"
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
    return cfg


CFG = {}
CLIENTS = {}  # ip -> jumlah koneksi yang sudah masuk dengan PIN
CLIENTS_LOCK = threading.Lock()
FAILS = {}  # ip -> [count, locked_until]
FAILS_LOCK = threading.Lock()
MAX_FAILS, LOCK_SECONDS = 5, 60


def check_pin(ip, pin):
    now = time.time()
    with FAILS_LOCK:
        cnt, until = FAILS.get(ip, [0, 0])
        if until > now:
            return False, f"Terlalu banyak percobaan. Coba lagi {int(until - now)} detik lagi."
        if secrets.compare_digest(str(pin), CFG["pin"]):
            FAILS.pop(ip, None)
            return True, ""
        cnt += 1
        FAILS[ip] = [0, now + LOCK_SECONDS] if cnt >= MAX_FAILS else [cnt, 0]
        return False, "PIN salah."


# ---------------------------------------------------------------- WebSocket
def ws_recv(rfile):
    """Baca satu pesan WebSocket. Kembalikan (opcode, bytes) atau None jika putus."""
    buf, first_op = b"", None
    while True:
        head = rfile.read(2)
        if len(head) < 2:
            return None
        b1, b2 = head
        fin, op = b1 & 0x80, b1 & 0x0F
        ln = b2 & 0x7F
        if ln == 126:
            ln = struct.unpack(">H", rfile.read(2))[0]
        elif ln == 127:
            ln = struct.unpack(">Q", rfile.read(8))[0]
        if ln > 1 << 20:
            return None
        mask = rfile.read(4) if b2 & 0x80 else b""
        data = rfile.read(ln)
        if len(data) < ln:
            return None
        if mask:
            data = bytes(c ^ mask[i & 3] for i, c in enumerate(data))
        if op >= 0x8:  # control frame
            return op, data
        if first_op is None:
            first_op = op
        buf += data
        if fin:
            return first_op, buf


def ws_frame(op, payload):
    n = len(payload)
    if n < 126:
        head = struct.pack(">BB", 0x80 | op, n)
    elif n < 65536:
        head = struct.pack(">BBH", 0x80 | op, 126, n)
    else:
        head = struct.pack(">BBQ", 0x80 | op, 127, n)
    return head + payload


class Handler(BaseHTTPRequestHandler):
    server_version = "OKAIRemote/" + VERSION
    protocol_version = "HTTP/1.1"  # browser menolak upgrade WebSocket lewat HTTP/1.0

    def log_message(self, fmt, *args):
        if self.path.split("?")[0] in ("/", "/index.html"):
            print(f"[i] {self.client_address[0]} membuka halaman")

    def trusted_request(self):
        """Tolak halaman web lain yang mencoba memakai server ini lewat browser.

        Host harus alamat IP, localhost, atau nama PC ini. Nama domain lain berarti DNS rebinding:
        situs luar menyamar sebagai PC ini supaya bisa membaca PIN. Origin harus sama dengan Host.
        """
        host = self.headers.get("Host", "")
        try:
            name = (urlsplit("//" + host).hostname or "").rstrip(".")
        except ValueError:
            return False
        pc = socket.gethostname().lower()
        if name not in ("localhost", pc) and name.split(".", 1) not in ([pc, "local"], [pc, "lan"], [pc, "home"]):
            try:
                ipaddress.ip_address(name)
            except ValueError:
                return False
        origin = self.headers.get("Origin")
        return origin is None or origin.lower() == "http://" + host.lower()

    def do_GET(self):
        if not self.trusted_request():
            self.send_error(403)
            return
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        if path == "/ws" and self.headers.get("Upgrade", "").lower() == "websocket":
            return self.websocket()
        if path in ("/pair", "/pair/status"):
            # Jendela QR + PIN hanya untuk PC ini sendiri, tidak untuk perangkat lain di jaringan.
            if self.client_address[0] not in ("127.0.0.1", "::1"):
                self.send_error(404)
                return
            return self.pair_status() if path == "/pair/status" else self.pair_page()
        if path == "/":
            path = "/index.html"
        file = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not file.startswith(STATIC + os.sep) or not os.path.isfile(file):
            self.send_error(404)
            return
        with open(file, "rb") as f:
            body = f.read()
        ctype = mimetypes.guess_type(file)[0] or "application/octet-stream"
        if file.endswith(".json"):
            ctype = "application/manifest+json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def _reply(self, body, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def pair_status(self):
        with CLIENTS_LOCK:
            devices = sorted(CLIENTS)
        self._reply(json.dumps({"devices": devices}).encode(), "application/json")

    def pair_page(self):
        url = f"http://{local_ip()}:{self.server.server_address[1]}/"
        try:
            import segno
            qr_svg = segno.make(f"{url}#pin={CFG['pin']}", error="m").svg_inline(scale=8, border=2, dark="#111", omitsize=True)
        except ImportError:
            qr_svg = lang("<p>QR tidak tersedia (pasang segno)</p>", "<p>QR not available (install segno)</p>")
        with open(os.path.join(ROOT, "pair.html"), encoding="utf-8") as f:  # di luar static/: tidak disajikan ke jaringan
            page = f.read()
        page = page.replace("{{QR}}", qr_svg).replace("{{PIN}}", CFG["pin"]).replace("{{URL}}", url)
        self._reply(page.encode("utf-8"), "text/html; charset=utf-8")

    def websocket(self):
        key = self.headers.get("Sec-WebSocket-Key", "")
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()
        self.close_connection = True
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        ip = self.client_address[0]
        authed = authed_once = False
        held = set()  # tombol mouse yang sedang ditekan, dilepas kalau koneksi putus

        def reply(obj):
            self.wfile.write(ws_frame(0x1, json.dumps(obj).encode()))

        print(time.strftime("%H:%M:%S"), f"[+] {ip} tersambung")
        try:
            while True:
                frame = ws_recv(self.rfile)
                if frame is None:
                    break
                op, data = frame
                if op == 0x8:
                    self.wfile.write(ws_frame(0x8, b""))
                    break
                if op == 0x9:
                    self.wfile.write(ws_frame(0xA, data))
                    continue
                if op != 0x1:
                    continue
                try:
                    msg = json.loads(data)
                except ValueError:
                    continue
                if msg.get("t") == "auth":
                    ok, why = check_pin(ip, msg.get("pin", ""))
                    authed = ok
                    reply({"t": "ok", "name": socket.gethostname()} if ok else {"t": "bad", "msg": why})
                    if ok and not authed_once:
                        authed_once = True
                        with CLIENTS_LOCK:
                            CLIENTS[ip] = CLIENTS.get(ip, 0) + 1
                    if ok:
                        print(f"[+] {ip} masuk dengan PIN")
                    continue
                if msg.get("t") == "ping":
                    reply({"t": "pong"})
                    continue
                if not authed:
                    reply({"t": "bad", "msg": "Masukkan PIN dulu."})
                    continue
                if msg.get("t") == "d":
                    held.add(msg.get("b", "l"))
                elif msg.get("t") == "u":
                    held.discard(msg.get("b", "l"))
                try:
                    handle_command(msg)
                except Exception as e:  # jangan putuskan koneksi karena satu perintah rusak
                    print("    perintah gagal:", msg.get("t"), e)
        except (ConnectionError, OSError):
            pass
        finally:
            if authed_once:
                with CLIENTS_LOCK:
                    CLIENTS[ip] -= 1
                    if CLIENTS[ip] <= 0:
                        del CLIENTS[ip]
            for b in held:
                if b in BUTTONS:
                    _send([_mouse(BUTTONS[b][1])])
            print(f"[-] {ip} terputus")


# ---------------------------------------------------------------- startup
def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))  # tidak mengirim paket, hanya memilih antarmuka
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class Server(ThreadingHTTPServer):
    daemon_threads = True
    # Di Windows SO_REUSEADDR membuat dua server bisa memakai port yang sama.
    # Pakai port secara eksklusif supaya server kedua langsung tahu port sudah dipakai.
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], ConnectionError):
            return  # HP menutup koneksi (misalnya layar dikunci): normal, tidak perlu dicatat
        super().handle_error(request, client_address)


def main():
    global DRY_RUN, CFG
    ap = argparse.ArgumentParser(description="OKAI Remote server")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--dry-run", action="store_true", help="terima perintah tapi jangan gerakkan mouse/keyboard")
    ap.add_argument("--background", action="store_true", help="tanpa jendela: tulis catatan ke server.log")
    args = ap.parse_args()
    DRY_RUN = args.dry_run
    background = args.background or sys.stdout is None  # pythonw tidak punya konsol
    if background:
        sys.stdout = sys.stderr = open(os.devnull, "w")
    CFG = load_config()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    ip = local_ip()
    url = f"http://{ip}:{args.port}/"
    pair_url = f"{url}#pin={CFG['pin']}"
    try:
        httpd = Server(("0.0.0.0", args.port), Handler)
    except OSError:
        print(lang(f"Port {args.port} sudah dipakai: server OKAI Remote kemungkinan sudah berjalan di background.",
                   f"Port {args.port} is in use: OKAI Remote is probably already running in the background."))
        if not background and os.path.exists(os.path.join(DATA, "pair-qr.png")):
            os.startfile(os.path.join(DATA, "pair-qr.png"))
        sys.exit(1)
    if background:  # log baru dibuka setelah port didapat, supaya server kedua tidak menimpanya
        sys.stdout = sys.stderr = open(os.path.join(DATA, "server.log"), "w", encoding="utf-8", buffering=1)
    print(time.strftime("Mulai %Y-%m-%d %H:%M:%S"))

    print("=" * 52)
    print(lang("  OKAI Remote siap", "  OKAI Remote is ready") + ("  (DRY RUN)" if DRY_RUN else ""))
    print(lang("  Buka di browser HP    : ", "  Open in phone browser : ") + url)
    print(f"  PIN                   : {CFG['pin']}")
    print("=" * 52)
    try:
        import segno
        qr = segno.make(pair_url, error="m")
        qr.save(os.path.join(DATA, "pair-qr.png"), scale=10, border=3)
        if background:
            print(lang("  QR disimpan di pair-qr.png", "  QR saved to pair-qr.png"))
        else:
            print(lang("  Scan QR ini dengan kamera HP (PIN ikut terisi):", "  Scan this QR with your phone camera (fills in the PIN):"))
            qr.terminal(compact=True)
            print(lang("  QR juga disimpan di pair-qr.png", "  QR also saved to pair-qr.png"))
    except ImportError:
        print(lang("  (pasang 'segno' untuk QR code: python -m pip install segno)",
                   "  (install 'segno' for the QR code: python -m pip install segno)"))
    print(lang("  Tekan Ctrl+C untuk berhenti.\n", "  Press Ctrl+C to stop.\n"))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print(lang("Berhenti.", "Stopped."))


if __name__ == "__main__":
    main()
