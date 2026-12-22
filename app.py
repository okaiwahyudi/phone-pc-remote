"""OKAI Remote: satu program untuk server dan jendela QR + PIN.

  OKAI Remote.exe              buka jendela QR + PIN (server dinyalakan dulu kalau belum jalan)
  OKAI Remote.exe --background server tanpa jendela (dipakai saat Windows mulai)
  OKAI Remote.exe --dry-run    server uji coba: perintah diterima tapi mouse/keyboard tidak digerakkan
"""
import ctypes
import os
import socket
import subprocess
import sys
import time
import webbrowser
from ctypes import wintypes

import server

PORT = 8765
URL = f"http://127.0.0.1:{PORT}/pair"
NO_WINDOW = 0x08000000
DETACHED = 0x00000008


def server_up():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            return True
    except OSError:
        return False


def start_server():
    if server.FROZEN:
        cmd = [sys.executable, "--background"]
    else:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        cmd = [pyw if os.path.exists(pyw) else sys.executable, os.path.abspath(__file__), "--background"]
    subprocess.Popen(cmd, creationflags=NO_WINDOW | DETACHED, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def shrink_window(title, w, h):
    """Edge yang sudah berjalan mengabaikan --window-size: ubah ukuran jendelanya sendiri."""
    u = ctypes.windll.user32
    for _ in range(50):  # tunggu jendela muncul, maks. 5 detik
        hwnd = u.FindWindowW(None, title)
        if hwnd and u.IsWindowVisible(hwnd):
            break
        time.sleep(0.1)
    else:
        return
    time.sleep(0.3)  # biarkan Edge selesai mengatur posisinya sendiri dulu
    scale = u.GetDpiForWindow(hwnd) / 96 or 1
    pw, ph = int(w * scale), int(h * scale)

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    mi = MONITORINFO(cbSize=ctypes.sizeof(MONITORINFO))
    u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(mi))  # monitor terdekat
    wa = mi.rcWork
    x = wa.left + (wa.right - wa.left - pw) // 2
    y = wa.top + (wa.bottom - wa.top - ph) // 2
    u.ShowWindow(hwnd, 9)  # SW_RESTORE, kalau sempat dimaksimalkan
    u.SetWindowPos(hwnd, None, x, y, pw, ph, 0x0004)  # SWP_NOZORDER


def open_pair_window():
    if not server_up():
        start_server()
        for _ in range(60):
            time.sleep(0.25)
            if server_up():
                break
    if not server_up():
        ctypes.windll.user32.MessageBoxW(
            None, server.lang("OKAI Remote tidak bisa dinyalakan.\nCoba mulai ulang komputer, lalu buka lagi.",
                              "OKAI Remote could not start.\nRestart your computer, then open it again."),
            server.APP_NAME, 0x10)
        return
    edge = next((p for p in (
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
    ) if os.path.exists(p)), None)
    if edge:
        subprocess.Popen([edge, f"--app={URL}", "--window-size=340,640"], creationflags=NO_WINDOW)
        shrink_window(server.APP_NAME, 340, 640)
    else:
        webbrowser.open(URL)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        server.main()  # --background / --dry-run / --port
    else:
        open_pair_window()
