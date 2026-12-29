"""Keep windows on a connected screen.

On a laptop used with external displays, a window left on a display that is unplugged, or placed from a position
that only made sense with it, is out of sight. A window counts as reachable when at least half of it is on the screens' work areas (without the taskbar)
and enough of its title bar to take hold of it; otherwise it is moved to the middle of a screen. A reachable window
is never moved. Dialogs open over the main window and inside the work area of the screen the main window is on.

``fit_rect`` and ``place_over`` are the rules on plain (x, y, width, height) tuples, so they can be tested without
screens. ``work_areas`` asks Windows for every screen's work area; elsewhere it falls back to Tk's screen size.
Tests replace ``work_areas`` with a list of their own.
"""
from __future__ import annotations

import sys

MARGIN = 24          # from the screen's edge when a window is moved
GRIP = 40            # the top strip of a window (its title bar) that must be on a screen to drag it
TITLE = 32           # Windows' title bar above a Tk window's own area (an estimate; only for the check)


def _inter(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[0] + a[2], b[0] + b[2]), min(a[1] + a[3], b[1] + b[3])
    return (x1, y1, max(0, x2 - x1), max(0, y2 - y1))


def on_screens(rect, areas) -> bool:
    """True when at least half the window is on the screens and enough of its top strip to take hold of it."""
    x, y, w, h = rect
    if w <= 0 or h <= 0 or not areas:
        return False
    shown = sum(r[2] * r[3] for r in (_inter(rect, a) for a in areas))
    grip = (x, y, w, min(GRIP, h))
    grip_w = max((_inter(grip, a)[2] for a in areas if _inter(grip, a)[3] > 0), default=0)
    return shown * 2 >= w * h and grip_w >= min(120, w // 2)


def fit_rect(rect, areas, target):
    """Where to move a window of outer rectangle ``rect`` so it can be seen (the middle of ``target``, made smaller
    if it does not fit), or None when it can already."""
    if on_screens(rect, areas):
        return None
    tx, ty, tw, th = target
    w = min(rect[2], max(1, tw - 2 * MARGIN))
    h = min(rect[3], max(1, th - 2 * MARGIN))
    return (tx + (tw - w) // 2, ty + (th - h) // 2, w, h)


def area_of(rect, areas):
    """The work area that holds most of ``rect``; the first (the primary screen) if none holds any of it."""
    best = max(areas, key=lambda a: _inter(rect, a)[2] * _inter(rect, a)[3])
    return best if _inter(rect, best)[2] * _inter(rect, best)[3] > 0 else areas[0]


def place_over(root_rect, w, h, areas, keep_below=0):
    """A dialog of width ``w`` and wanted height ``h`` over the main window: centred across it, a third of the way
    down, then moved and made shorter so it stays inside the work area of the main window's screen, with
    ``keep_below`` pixels left free under it. Returns (x, y, height)."""
    ax, ay, aw, ah = area_of(root_rect, areas)
    rx, ry, rw, rh = root_rect
    height = max(1, min(h, ah - keep_below))
    x = rx + max(0, (rw - w) // 2)
    y = ry + max(0, (rh - height) // 3)
    x = max(ax, min(x, ax + aw - w))
    y = max(ay, min(y, ay + ah - keep_below - height))
    return x, y, height


def _windows_work_areas():
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD)]
    user32 = ctypes.windll.user32
    found = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)

    def each(hmon, _hdc, _rect, _data):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcWork
            found.append(((mi.dwFlags & 1) == 0, (r.left, r.top, r.right - r.left, r.bottom - r.top)))
        return 1
    user32.EnumDisplayMonitors(None, None, proc(each), 0)
    return [a for _not_primary, a in sorted(found, key=lambda f: f[0])]       # the primary screen first


def work_areas(widget):
    """Every screen's work area, the primary screen first. Physical pixels on Windows, as Tk uses them."""
    if sys.platform == "win32":
        try:
            areas = _windows_work_areas()
            if areas:
                return areas
        except Exception:                                   # never stop the program over this
            pass
    return [(0, 0, widget.winfo_screenwidth(), widget.winfo_screenheight())]


def outer_rect(win):
    """A Tk window's rectangle with Windows' title bar above it."""
    return (win.winfo_x(), win.winfo_y(), win.winfo_width(), win.winfo_height() + TITLE)


def keep_on_screen(win) -> bool:
    """Move a Tk window into the middle of the primary screen if too little of it can be reached. True if moved."""
    try:
        if not win.winfo_exists() or not win.winfo_ismapped() or win.state() in ("iconic", "withdrawn"):
            return False
        areas = work_areas(win)
        new = fit_rect(outer_rect(win), areas, areas[0])
    except Exception:
        return False
    if new is None:
        return False
    x, y, w, h = new
    win.geometry(f"{w}x{max(1, h - TITLE)}+{x}+{y}")
    return True
