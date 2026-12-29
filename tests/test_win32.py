"""Windows adapter tests that run on any OS.

win32.py and shortcut.py are loaded with Windows-sized ctypes types (DWORD = 4 bytes, WCHAR = 2 bytes,
pointers = 8 bytes) and fake DLLs, so the structure layouts and the call logic are checked here.
"""

import ctypes
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parent.parent / "app"
sys.path.insert(0, str(APP))


def windows_wintypes():
    wt = types.ModuleType("wintypes")
    wt.BYTE, wt.WORD, wt.DWORD = ctypes.c_uint8, ctypes.c_uint16, ctypes.c_uint32
    wt.USHORT, wt.UINT, wt.ULONG = ctypes.c_uint16, ctypes.c_uint32, ctypes.c_uint32
    wt.LONG, wt.BOOL, wt.INT = ctypes.c_int32, ctypes.c_int32, ctypes.c_int32
    wt.WCHAR = ctypes.c_uint16
    wt.HANDLE = wt.LPVOID = ctypes.c_void_p
    wt.LPCWSTR = wt.LPWSTR = ctypes.c_wchar_p
    wt.HWND = wt.HICON = ctypes.c_void_p

    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]

    class RECT(ctypes.Structure):
        _fields_ = [("left", ctypes.c_int32), ("top", ctypes.c_int32), ("right", ctypes.c_int32),
                    ("bottom", ctypes.c_int32)]
    wt.POINT, wt.RECT = POINT, RECT
    return wt


class FakeFunc(mock.MagicMock):
    pass


class FakeDLL(object):
    instances = {}

    def __init__(self, name, use_last_error=False):
        self._name = name
        self._funcs = {}
        FakeDLL.instances[name] = self

    def __getattr__(self, attr):
        if attr.startswith("_"):
            raise AttributeError(attr)
        return self._funcs.setdefault(attr, FakeFunc(name=attr))


ACTIVE = []


def start_fakes():
    wt = windows_wintypes()
    patches = [mock.patch.object(ctypes, "wintypes", wt, create=True),
               mock.patch.dict(sys.modules, {"ctypes.wintypes": wt}),
               mock.patch.object(ctypes, "WinDLL", FakeDLL, create=True),
               mock.patch.object(ctypes, "WINFUNCTYPE", ctypes.CFUNCTYPE, create=True),
               mock.patch.object(ctypes, "get_last_error", lambda: 0, create=True)]
    for p in patches:
        p.start()
    ACTIVE.extend(patches)
    return wt


def stop_fakes():
    while ACTIVE:
        ACTIVE.pop().stop()


def load(module_name, rel_path):
    wt = start_fakes()
    spec = importlib.util.spec_from_file_location(module_name, str(APP / rel_path))
    module = importlib.util.module_from_spec(spec)
    module.__package__ = "awakenudge.platform" if "platform" in rel_path else "awakenudge"
    spec.loader.exec_module(module)
    return module, wt


class LayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w, cls.wt = load("awakenudge.platform.an_win32", "awakenudge/platform/win32.py")

    @classmethod
    def tearDownClass(cls):
        stop_fakes()

    def test_structure_sizes_match_windows_x64(self):
        w = self.w
        self.assertEqual(ctypes.sizeof(w.KEYBDINPUT), 24)
        self.assertEqual(ctypes.sizeof(w.MOUSEINPUT), 32)
        self.assertEqual(ctypes.sizeof(w.INPUT), 40)          # sizeof(INPUT) on x64
        self.assertEqual(w.INPUT.u.offset, 8)
        self.assertEqual(ctypes.sizeof(w.LASTINPUTINFO), 8)
        self.assertEqual(ctypes.sizeof(w.MONITORINFO), 40)
        self.assertEqual(w.WTSINFOEXW.Data.offset, 8)          # union with LARGE_INTEGERs is 8-aligned
        self.assertEqual(w.WTSINFOEX_LEVEL1_W.SessionFlags.offset, 8)
        self.assertEqual(ctypes.sizeof(w.WTSINFOEXW), 232)

    def platform(self):
        return self.w.Win32Platform()

    def test_idle_wraps(self):
        p = self.platform()

        def last_input(ref):
            ref._obj.dwTime = 0xFFFFFFF0
            return 1
        self.w.user32.GetLastInputInfo.side_effect = last_input
        self.w.kernel32.GetTickCount.return_value = 5
        self.assertAlmostEqual(p.idle_seconds(), 0.021)
        self.w.kernel32.GetTickCount.return_value = 0x7FFFFFF0     # 24+ days: unknown
        self.assertIsNone(p.idle_seconds())
        self.w.user32.GetLastInputInfo.side_effect = None
        self.w.user32.GetLastInputInfo.return_value = 0
        self.assertIsNone(p.idle_seconds())

    def test_press_builds_down_and_up(self):
        p = self.platform()
        seen = {}

        def send(count, events, size):
            seen["count"], seen["size"] = count, size
            seen["events"] = [(events[i].type, events[i].u.ki.wVk, events[i].u.ki.dwFlags) for i in range(count)]
            return count
        self.w.user32.SendInput.side_effect = send
        self.w.user32.MapVirtualKeyW.return_value = 0x49
        self.assertTrue(p.press(0x22, True))
        self.assertEqual(seen["size"], 40)
        self.assertEqual(seen["events"], [(1, 0x22, 0x1), (1, 0x22, 0x3)])
        self.assertTrue(p.press(0x7E, False))
        self.assertEqual(seen["events"], [(1, 0x7E, 0x0), (1, 0x7E, 0x2)])
        self.w.user32.SendInput.side_effect = None
        self.w.user32.SendInput.return_value = 1
        self.assertFalse(p.press(0x21, True))

    def test_move_flags(self):
        p = self.platform()
        seen = {}

        def send(count, event, size):
            inp = event._obj
            seen["v"] = (count, inp.type, inp.u.mi.dx, inp.u.mi.dy, inp.u.mi.dwFlags)
            return 1
        self.w.user32.SendInput.side_effect = send
        self.assertTrue(p.move_to(100, 65535))
        self.assertEqual(seen["v"], (1, 0, 100, 65535, 0x8001 | 0x4000))
        self.w.user32.SendInput.side_effect = None

    def test_lock_state(self):
        p = self.platform()
        info = self.w.WTSINFOEXW()
        info.Level = 1

        def query(server, session, cls, buf, size):
            buf._obj.value = ctypes.addressof(info)
            size._obj.value = ctypes.sizeof(info)
            return 1
        p._wtsapi.WTSQuerySessionInformationW.side_effect = query
        info.Data.SessionFlags = 0
        self.assertTrue(p.is_locked())
        info.Data.SessionFlags = 1
        self.assertFalse(p.is_locked())
        info.Level = 2
        self.assertFalse(p.is_locked())
        p._wtsapi.WTSQuerySessionInformationW.side_effect = None
        p._wtsapi.WTSQuerySessionInformationW.return_value = 0
        self.assertFalse(p.is_locked())
        p._wtsapi = None
        self.assertFalse(p.is_locked())

    def test_screens_and_cursor(self):
        p = self.platform()

        def cursor(ref):
            ref._obj.x, ref._obj.y = -5, 300
            return 1
        self.w.user32.GetCursorPos.side_effect = cursor
        self.assertEqual(p.cursor_pos(), (-5, 300))

        def info(handle, ref):
            r = ref._obj.rcMonitor
            r.left, r.top, r.right, r.bottom = -1280, 56, 0, 1080
            return 1
        self.w.user32.MonitorFromPoint.return_value = 1234
        self.w.user32.GetMonitorInfoW.side_effect = info
        self.assertEqual(p.monitor_rect((-5, 300)), (-1280, 56, 0, 1080))
        self.w.user32.MonitorFromPoint.return_value = 0
        with self.assertRaises(OSError):
            p.monitor_rect((9000, 9000))
        self.w.user32.GetSystemMetrics.side_effect = lambda i: {76: -1280, 77: 0, 78: 3200, 79: 1080}[i]
        self.assertEqual(p.virtual_desktop(), (-1280, 0, 3200, 1080))
        self.w.user32.GetCursorPos.side_effect = None
        self.w.user32.GetCursorPos.return_value = 0
        with self.assertRaises(OSError):
            p.cursor_pos()

    def test_held_keys_awake_mutex(self):
        p = self.platform()
        self.w.user32.GetAsyncKeyState.side_effect = lambda vk: -32768 if vk == 0x11 else 0
        self.assertTrue(p.modifier_held())
        self.assertFalse(p.mouse_button_held())
        self.w.user32.GetAsyncKeyState.side_effect = None
        self.w.kernel32.SetThreadExecutionState.return_value = 0x80000000      # the previous state: success
        for args, flags in (((True,), 0x80000001), ((True, True), 0x80000003), ((False,), 0x80000000)):
            self.assertTrue(p.request_awake(*args))
            self.w.kernel32.SetThreadExecutionState.assert_called_with(flags)
        self.w.kernel32.SetThreadExecutionState.return_value = 0               # refused
        self.assertFalse(p.request_awake(True))
        self.w.kernel32.CreateMutexW.return_value = 77
        with mock.patch.object(ctypes, "get_last_error", lambda: 183, create=True):
            self.assertFalse(p.acquire_single_instance())
        with mock.patch.object(ctypes, "get_last_error", lambda: 0, create=True):
            self.assertTrue(p.acquire_single_instance())
        self.w.kernel32.CreateMutexW.return_value = 0
        self.assertTrue(p.acquire_single_instance())

    def test_console_handler(self):
        p = self.platform()
        called = []
        done = p.install_console_handler(lambda: called.append(True))
        done.set()
        self.assertTrue(p._handler(2))         # close event: callback, handled
        self.assertEqual(called, [True])
        self.assertFalse(p._handler(0))        # Ctrl+C goes on to Python
        p.set_dpi_awareness()
        p.set_app_id("X.Y")


class FakeCom(object):
    """A COM object in memory: a pointer to a vtable of ctypes callbacks (calls are recorded)."""

    PROTO = ctypes.CFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

    def __init__(self, slots=24, results=None):
        self.calls = []
        results = results or {}
        self._callbacks = [self.PROTO(lambda this, a, b, c, i=i: self._record(i, a, b, c, results))
                           for i in range(slots)]
        self.vtable = (ctypes.c_void_p * slots)(*[ctypes.cast(cb, ctypes.c_void_p).value for cb in self._callbacks])
        self.obj = ctypes.c_void_p(ctypes.addressof(self.vtable))
        self.address = ctypes.addressof(self.obj)

    def _record(self, slot, a, b, c, results):
        # a text argument is only valid during the call, so read it here
        if slot == 18 and c:
            c = ctypes.wstring_at(c)
        self.calls.append((slot, a, b, c))
        return results.get(slot, 0)


class TaskbarAndConsoleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w, cls.wt = load("awakenudge.platform.an_win32b", "awakenudge/platform/win32.py")

    @classmethod
    def tearDownClass(cls):
        stop_fakes()

    def test_overlay_icon_call(self):
        p = self.w.Win32Platform()
        fake = FakeCom()
        ole32 = FakeDLL("ole32")

        def create(clsid, outer, ctx, iid, out):
            out._obj.value = fake.address
            return 0
        ole32.CoCreateInstance.side_effect = create
        with mock.patch.object(ctypes, "WinDLL", lambda name, **kw: ole32 if name == "ole32" else FakeDLL(name)):
            self.w.user32.LoadImageW.return_value = 4242
            self.w.user32.GetSystemMetrics.side_effect = lambda i: 16
            self.assertTrue(p.set_taskbar_badge(777, Path("C:/x/status_running.ico"), "Running"))
            self.assertEqual([c[0] for c in fake.calls], [3, 18])          # HrInit, then SetOverlayIcon
            slot, hwnd, icon, text = fake.calls[-1]
            self.assertEqual((hwnd, icon, text), (777, 4242, "Running"))
            self.assertTrue(p.set_taskbar_badge(777, None, ""))           # clear: no icon, no text
            self.assertEqual(fake.calls[-1][1:], (777, None, None))
            self.w.user32.DestroyIcon.assert_called_with(4242)
            self.assertEqual([c[0] for c in fake.calls].count(3), 1)      # created once
            self.w.user32.LoadImageW.return_value = 0
            self.assertFalse(p.set_taskbar_badge(777, Path("C:/missing.ico"), "Running"))
        p2 = self.w.Win32Platform()
        ole32.CoCreateInstance.side_effect = None
        ole32.CoCreateInstance.return_value = -2147221164            # REGDB_E_CLASSNOTREG
        with mock.patch.object(ctypes, "WinDLL", lambda name, **kw: ole32 if name == "ole32" else FakeDLL(name)):
            self.assertFalse(p2.set_taskbar_badge(777, None, ""))

    def test_console_title(self):
        p = self.w.Win32Platform()

        def get(buf, size):
            ctypes.memmove(buf, ctypes.create_unicode_buffer("Prompt"), ctypes.sizeof(ctypes.c_wchar) * 7)
            return 6
        self.w.kernel32.GetConsoleTitleW.side_effect = get
        self.assertEqual(p.get_console_title(), "Prompt")
        self.w.kernel32.GetConsoleTitleW.side_effect = None
        self.w.kernel32.GetConsoleTitleW.return_value = 0
        self.assertIsNone(p.get_console_title())
        p.set_console_title("Awake Nudge – stopped")
        self.w.kernel32.SetConsoleTitleW.assert_called_with("Awake Nudge – stopped")


class ShortcutLayoutTests(unittest.TestCase):
    def tearDown(self):
        stop_fakes()

    def test_com_structures(self):
        s, _ = load("awakenudge.an_shortcut", "awakenudge/shortcut.py")
        self.assertEqual(ctypes.sizeof(s.GUID), 16)
        self.assertEqual(ctypes.sizeof(s.PROPERTYKEY), 20)
        self.assertEqual(ctypes.sizeof(s.PROPVARIANT), 24)       # x64
        self.assertEqual(s.PROPVARIANT.pwszVal.offset, 8)
        g = s.GUID.parse("{00021401-0000-0000-C000-000000000046}")
        self.assertEqual((g.Data1, g.Data2, g.Data3, list(g.Data4)), (0x21401, 0, 0, [0xC0, 0, 0, 0, 0, 0, 0, 0x46]))
        with self.assertRaises(OSError):
            s._check(-2147024891, "X")
        s._check(0, "X")


if __name__ == "__main__":
    unittest.main()
