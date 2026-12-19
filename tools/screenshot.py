"""Save a screenshot of the Awake Nudge window, for the README (developer tool).

Opens a separate demo window and closes it again by itself:
- fake input only: nothing is pressed and the pointer is not moved;
- a temporary settings folder: your own settings are not read or changed;
- a scripted run with a few nudges, so the window shows its running state;
- no single-instance lock, so it does not clash with a copy of Awake Nudge that is running.

Usage (from the AwakeNudge folder):
    python\\python.exe tools\\screenshot.py [out.png] [--scale 2] [--action keys|mouse]

The PNG is the window as Windows draws it (title bar included), saved without any other
program. On Linux (for testing) it uses ImageMagick's "import".
"""

import argparse
import ctypes
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "app"))

import tkinter as tk  # noqa: E402

from awakenudge.engine import settings as st  # noqa: E402
from awakenudge.gui.app import App  # noqa: E402
from awakenudge.platform.fake import FakeClock, FakePlatform  # noqa: E402
from awakenudge.service import Service  # noqa: E402


def write_png(path, width, height, rgba):
    """RGBA bytes (top row first) to a PNG file, standard library only."""
    stride = width * 4
    raw = b"".join(b"\x00" + rgba[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def capture_windows(hwnd):
    """Copy the window's visible frame from the screen. Returns (width, height, RGBA bytes)."""
    from ctypes import wintypes
    user32, gdi32, dwmapi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("dwmapi")
    for fn, res, args in ((user32.GetDC, ctypes.c_void_p, [ctypes.c_void_p]),
                          (user32.ReleaseDC, ctypes.c_int, [ctypes.c_void_p, ctypes.c_void_p]),
                          (user32.GetWindowRect, wintypes.BOOL, [ctypes.c_void_p, ctypes.c_void_p]),
                          (dwmapi.DwmGetWindowAttribute, ctypes.c_long,
                           [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]),
                          (gdi32.CreateCompatibleDC, ctypes.c_void_p, [ctypes.c_void_p]),
                          (gdi32.CreateDIBSection, ctypes.c_void_p,
                           [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p,
                            wintypes.DWORD]),
                          (gdi32.SelectObject, ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]),
                          (gdi32.BitBlt, wintypes.BOOL,
                           [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ctypes.c_void_p, ctypes.c_int, ctypes.c_int, wintypes.DWORD]),
                          (gdi32.DeleteObject, wintypes.BOOL, [ctypes.c_void_p]),
                          (gdi32.DeleteDC, wintypes.BOOL, [ctypes.c_void_p])):
        fn.restype, fn.argtypes = res, args

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                    ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", ctypes.c_long),
                    ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    rect = wintypes.RECT()
    DWMWA_EXTENDED_FRAME_BOUNDS = 9   # the frame without the invisible resize border
    if dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)):
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    header = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
    screen = user32.GetDC(None)
    memory = gdi32.CreateCompatibleDC(screen)
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(memory, ctypes.byref(header), 0, ctypes.byref(bits), None, 0)
    old = gdi32.SelectObject(memory, bitmap)
    SRCCOPY, CAPTUREBLT = 0x00CC0020, 0x40000000
    ok = gdi32.BitBlt(memory, 0, 0, width, height, screen, rect.left, rect.top, SRCCOPY | CAPTUREBLT)
    bgra = ctypes.string_at(bits, width * height * 4) if ok else None
    gdi32.SelectObject(memory, old)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(memory)
    user32.ReleaseDC(None, screen)
    if bgra is None:
        raise OSError("BitBlt failed")
    rgba = bytearray(bgra)
    rgba[0::4], rgba[2::4] = bgra[2::4], bgra[0::4]
    rgba[3::4] = b"\xff" * (width * height)
    return width, height, bytes(rgba)


def demo_run(app, root, service, platform, clock):
    """A short scripted run: nudges, one wait skipped because 'you' were typing, the next wait counting down."""

    def step(advance_to=None):
        deadline = service.process()
        if advance_to is not None:
            clock.t = advance_to
        elif deadline is not None:
            clock.t = max(clock.t, deadline)
        service.process()

    app.toggle_run()
    step(clock.now())
    for n in range(6):
        if n == 3:
            platform.user_input(clock.now() + 20)   # someone used the keyboard during this wait
        step()
    clock.t += 17                                    # part-way through the next wait
    service.process()
    app.refresh()
    root.update()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Save a demo screenshot of the Awake Nudge window.")
    parser.add_argument("out", nargs="?", default="awake-nudge-window.png")
    parser.add_argument("--scale", type=float, default=2.0, help="1 = 96 dpi; 2 gives a sharp image")
    parser.add_argument("--action", choices=("keys", "mouse"), default="keys")
    args = parser.parse_args(argv)

    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # real pixels, no blurry stretching
        except (AttributeError, OSError):
            pass
    lt = time.localtime()
    wall_start = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 9, 41, 0, 0, 0, -1))
    clock = FakeClock(start=1000.0, wall_start=wall_start)
    platform = FakePlatform(clock)
    settings = st.update(st.DEFAULTS, action=args.action, window_x=None, window_y=None)
    service = Service(platform, settings, rng=random.Random(11), clock=clock)
    folder = tempfile.mkdtemp(prefix="awakenudge-demo-")
    root = tk.Tk()
    root.tk.call("tk", "scaling", args.scale * 96.0 / 72.0)
    icon = os.path.join(HERE, "..", "app", "awakenudge", "assets", "awakenudge.ico")
    if sys.platform == "win32" and os.path.exists(icon):
        root.iconbitmap(default=icon)
    app = App(root, platform, service, folder, saver=lambda folder, s: None)
    root.geometry("+40+40")
    root.attributes("-topmost", True)
    demo_run(app, root, service, platform, clock)
    result = {"code": 1}

    def shot():
        try:
            root.update()
            if sys.platform == "win32":
                width, height, rgba = capture_windows(int(root.wm_frame(), 16))
                write_png(args.out, width, height, rgba)
            else:
                subprocess.run(["import", "-window", root.wm_frame(), args.out], check=True, timeout=30)
            print("Saved", os.path.abspath(args.out))
            result["code"] = 0
        except Exception as exc:   # report and close in any case
            print("Could not save the screenshot:", exc)
        finally:
            app.closed = True
            root.destroy()
            shutil.rmtree(folder, ignore_errors=True)

    root.after(1500, shot)
    root.mainloop()
    return result["code"]


if __name__ == "__main__":
    sys.exit(main())
