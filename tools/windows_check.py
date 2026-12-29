"""Check the Windows adapter on a real PC (developer tool, Windows only).

Calls each Windows function Awake Nudge uses and writes the results to windows-check.txt:
idle time, lock state, held keys, pointer and screens, the sleep request, the single-instance
lock, the console title, and the taskbar badge on a small test window (with a picture of the
taskbar for each badge). It presses F15 only while its own test window is in front, and it moves
the pointer up to 10 pixels and back, as one nudge does. It changes no settings and leaves nothing
running. Do not touch the keyboard or mouse for the 15 seconds it takes.

Usage (from the AwakeNudge folder):  python\\python.exe tools\\windows_check.py [output folder]
"""

import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "app"))
sys.path.insert(0, HERE)

import tkinter as tk  # noqa: E402

from awakenudge.engine import mousemove, settings  # noqa: E402
from awakenudge.service import Service  # noqa: E402
from awakenudge.version import __version__  # noqa: E402

ASSETS = os.path.join(HERE, "..", "app", "awakenudge", "assets")


def capture_taskbar(path):
    import ctypes
    from ctypes import wintypes
    from screenshot import capture_windows, write_png
    user32 = ctypes.WinDLL("user32")
    user32.FindWindowW.restype = ctypes.c_void_p
    user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    tray = user32.FindWindowW("Shell_TrayWnd", None)
    if not tray:
        return "taskbar window not found"
    width, height, rgba = capture_windows(tray)
    write_png(path, width, height, rgba)
    return "saved %s (%dx%d)" % (os.path.basename(path), width, height)


def main(out_dir):
    lines = ["Awake Nudge %s - Windows check, %s" % (__version__, time.strftime("%Y-%m-%d %H:%M:%S")),
             "Python %s, %s" % (sys.version.split()[0], sys.executable), ""]

    def log(name, func):
        try:
            value = func()
            lines.append("OK    %-34s %r" % (name, value))
            return value
        except Exception as exc:
            lines.append("ERROR %-34s %s: %s" % (name, type(exc).__name__, exc))
            lines.append("      " + traceback.format_exc().strip().replace("\n", "\n      "))
            return None

    from awakenudge.gui import screens
    from awakenudge.platform import get_platform
    p = log("get_platform", get_platform)
    if p is None:
        return lines
    log("set_dpi_awareness", p.set_dpi_awareness)
    log("set_app_id (test id)", lambda: p.set_app_id("NeoTimeConsulting.AwakeNudge.Check"))
    log("idle_seconds", p.idle_seconds)
    log("is_locked (expect False)", p.is_locked)
    log("modifier_held (expect False)", p.modifier_held)
    log("mouse_button_held (expect False)", p.mouse_button_held)
    pos = log("cursor_pos", p.cursor_pos)
    if pos:
        log("monitor_rect(pointer)", lambda: p.monitor_rect(pos))
    vdesk = log("virtual_desktop", p.virtual_desktop)
    if pos and vdesk:
        def pointer_round_trip():
            ok = p.move_to(*mousemove.normalise(pos[0], pos[1], vdesk))
            time.sleep(0.2)
            after = p.cursor_pos()
            return {"SendInput accepted": ok, "before": pos, "after": after,
                    "within 2 px": mousemove.distance(pos, after) <= 2}
        log("mouse move to the same point", pointer_round_trip)

        def mouse_nudge():
            """One real mouse nudge through the app's own service: does it restart the idle timer?"""
            time.sleep(2.0)
            before = p.idle_seconds()
            service = Service(p, settings.update(settings.DEFAULTS, action="mouse", keep_system_awake=False))
            service.nudge_now()
            service.process()
            snap = service.snapshot()
            return {"nudged": snap["nudged"], "blocked": snap["blocked"], "text": snap["events"][-1]["text"],
                    "idle before": before, "idle after": p.idle_seconds()}
        log("mouse nudge (expect nudged 1)", mouse_nudge)
    log("ask not to sleep (expect True)", lambda: p.request_awake(True))
    log("ask to keep the screen on (expect True)", lambda: p.request_awake(True, True))
    log("release both (expect True)", lambda: p.request_awake(False))
    log("acquire_single_instance (expect True)", p.acquire_single_instance)
    log("second copy acquire (expect False)", lambda: type(p)().acquire_single_instance())
    original = log("get_console_title", p.get_console_title)

    def console_title():
        p.set_console_title("Awake Nudge - running, next nudge 0:42")
        shown = p.get_console_title()
        p.set_console_title(original or "")
        return shown
    log("set_console_title (read back)", console_title)

    root = tk.Tk()
    root.title("Awake Nudge check")
    root.geometry("360x120+60+60")
    tk.Label(root, text="Awake Nudge: checking Windows functions.\nThis window closes by itself.").pack(expand=True)
    icon = os.path.join(ASSETS, "awakenudge.ico")
    if os.path.exists(icon):
        root.iconbitmap(default=icon)
    root.update()
    log("work areas of the screens", lambda: screens._windows_work_areas())
    time.sleep(1.0)
    root.update()
    hwnd = int(root.wm_frame(), 16)
    lines.append("")
    for kind, text in (("running", "Running"), ("blocked", "Running, last nudge blocked"),
                       ("paused", "Paused while the computer is locked"), (None, "")):
        path = os.path.join(ASSETS, "status_%s.ico" % kind) if kind else None
        log("set_taskbar_badge(%s)" % (kind or "clear"), lambda: p.set_taskbar_badge(hwnd, path, text))
        root.update()
        time.sleep(0.8)
        log("taskbar picture", lambda: capture_taskbar(os.path.join(out_dir, "taskbar-%s.png" % (kind or "clear"))))

    def key_test():
        import ctypes
        user32 = ctypes.WinDLL("user32")
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        root.deiconify()
        root.lift()
        root.focus_force()
        root.update()
        time.sleep(0.3)
        front = user32.GetForegroundWindow()
        if front != hwnd:
            return "skipped: the test window is not in front (foreground %s, test window %s)" % (front, hwnd)
        time.sleep(1.0)
        before = p.idle_seconds()
        ok = p.press(0x7E, False)   # F15
        time.sleep(0.2)
        after = p.idle_seconds()
        return {"SendInput accepted": ok, "idle before": before, "idle after": after,
                "idle timer reset": after is not None and before is not None and after < before}
    log("press F15 into the test window", key_test)
    root.destroy()
    return lines


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    result = main(out)
    report = os.path.join(out, "windows-check.txt")
    with open(report, "w", encoding="utf-8") as fh:
        fh.write("\n".join(result) + "\n")
    print("\n".join(result))
    print("\nSaved", report)
