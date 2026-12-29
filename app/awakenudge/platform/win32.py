"""Windows adapter, ctypes only. Reads no keys, titles, screen content or clipboard."""

import ctypes
import threading
from ctypes import wintypes

from . import com

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

ULONG_PTR = ctypes.c_size_t

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000
MAPVK_VK_TO_VSC = 0
MONITOR_DEFAULTTONEAREST = 2
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002
ERROR_ALREADY_EXISTS = 183
WTS_CURRENT_SERVER_HANDLE = None
WTS_CURRENT_SESSION = 0xFFFFFFFF
WTS_SESSION_INFO_EX = 25
WTS_SESSIONSTATE_LOCK = 0
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x10
SM_CXSMICON, SM_CYSMICON = 49, 50
CLSID_TASKBARLIST = "{56FDF344-FD6D-11D0-958A-006097C9A090}"
IID_ITASKBARLIST3 = "{EA1AFB91-9E28-4B86-90E9-9E9F8A5EEFAF}"
TASKBAR_HRINIT = 3            # ITaskbarList::HrInit
TASKBAR_SET_OVERLAY_ICON = 18  # ITaskbarList3::SetOverlayIcon
MODIFIER_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C)   # Shift, Ctrl, Alt, left and right Windows
BUTTON_VKS = (0x01, 0x02, 0x04, 0x05, 0x06)     # left, right, middle, X1, X2


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


class WTSINFOEX_LEVEL1_W(ctypes.Structure):
    _fields_ = [("SessionId", wintypes.ULONG), ("SessionState", ctypes.c_int),
                ("SessionFlags", wintypes.LONG), ("WinStationName", wintypes.WCHAR * 33),
                ("UserName", wintypes.WCHAR * 21), ("DomainName", wintypes.WCHAR * 18),
                ("LogonTime", ctypes.c_longlong), ("ConnectTime", ctypes.c_longlong),
                ("DisconnectTime", ctypes.c_longlong), ("LastInputTime", ctypes.c_longlong),
                ("CurrentTime", ctypes.c_longlong), ("IncomingBytes", wintypes.DWORD),
                ("OutgoingBytes", wintypes.DWORD), ("IncomingFrames", wintypes.DWORD),
                ("OutgoingFrames", wintypes.DWORD), ("IncomingCompressedBytes", wintypes.DWORD),
                ("OutgoingCompressedBytes", wintypes.DWORD)]


class WTSINFOEXW(ctypes.Structure):
    _fields_ = [("Level", wintypes.DWORD), ("Data", WTSINFOEX_LEVEL1_W)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT
user32.MapVirtualKeyW.argtypes = (wintypes.UINT, wintypes.UINT)
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetLastInputInfo.argtypes = (ctypes.POINTER(LASTINPUTINFO),)
user32.GetLastInputInfo.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
user32.GetCursorPos.restype = wintypes.BOOL
user32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
user32.SetCursorPos.restype = wintypes.BOOL
user32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
user32.MonitorFromPoint.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = (wintypes.HANDLE, ctypes.POINTER(MONITORINFO))
user32.GetMonitorInfoW.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
user32.GetSystemMetrics.restype = ctypes.c_int
kernel32.GetTickCount.restype = wintypes.DWORD
kernel32.SetThreadExecutionState.argtypes = (wintypes.DWORD,)
kernel32.SetThreadExecutionState.restype = wintypes.DWORD
kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateMutexW.restype = wintypes.HANDLE

kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.SetConsoleTitleW.argtypes = (wintypes.LPCWSTR,)
kernel32.SetConsoleTitleW.restype = wintypes.BOOL
kernel32.GetConsoleTitleW.argtypes = (wintypes.LPWSTR, wintypes.DWORD)
kernel32.GetConsoleTitleW.restype = wintypes.DWORD
user32.LoadImageW.argtypes = (wintypes.HANDLE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int,
                              wintypes.UINT)
user32.LoadImageW.restype = wintypes.HANDLE
user32.DestroyIcon.argtypes = (wintypes.HANDLE,)
user32.DestroyIcon.restype = wintypes.BOOL

_HANDLER_TYPE = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
kernel32.SetConsoleCtrlHandler.argtypes = (_HANDLER_TYPE, wintypes.BOOL)
kernel32.SetConsoleCtrlHandler.restype = wintypes.BOOL


class Win32Platform(object):
    def __init__(self):
        self._mutex = None
        self._handler = None
        self._taskbar = None
        self._badge_icon = None
        try:
            self._wtsapi = ctypes.WinDLL("wtsapi32", use_last_error=True)
            self._wtsapi.WTSQuerySessionInformationW.argtypes = (
                wintypes.HANDLE, wintypes.DWORD, ctypes.c_int,
                ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD))
            self._wtsapi.WTSQuerySessionInformationW.restype = wintypes.BOOL
            self._wtsapi.WTSFreeMemory.argtypes = (ctypes.c_void_p,)
            self._wtsapi.WTSFreeMemory.restype = None
        except OSError:
            self._wtsapi = None

    # ----- idle, lock, held keys ----------------------------------------------------
    def idle_seconds(self):
        info = LASTINPUTINFO()
        info.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if not user32.GetLastInputInfo(ctypes.byref(info)):
            return None
        ms = (kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF
        if ms > 24 * 24 * 3600 * 1000:
            return None
        return ms / 1000.0

    def is_locked(self):
        if self._wtsapi is None:
            return False
        buf = ctypes.c_void_p()
        size = wintypes.DWORD()
        ok = self._wtsapi.WTSQuerySessionInformationW(
            WTS_CURRENT_SERVER_HANDLE, WTS_CURRENT_SESSION, WTS_SESSION_INFO_EX,
            ctypes.byref(buf), ctypes.byref(size))
        if not ok or not buf.value:
            return False
        try:
            if size.value < WTSINFOEXW.Data.offset + WTSINFOEX_LEVEL1_W.SessionFlags.offset + 4:
                return False   # too short to hold SessionFlags
            info = ctypes.cast(buf, ctypes.POINTER(WTSINFOEXW)).contents
            if info.Level != 1:
                return False
            return info.Data.SessionFlags == WTS_SESSIONSTATE_LOCK
        finally:
            self._wtsapi.WTSFreeMemory(buf)

    def modifier_held(self):
        return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in MODIFIER_VKS)

    def mouse_button_held(self):
        return any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in BUTTON_VKS)

    # ----- keys ---------------------------------------------------------------------
    def press(self, vk, extended):
        scan = user32.MapVirtualKeyW(vk, MAPVK_VK_TO_VSC)
        flags = KEYEVENTF_EXTENDEDKEY if extended else 0
        events = (INPUT * 2)()
        for i, up in enumerate((0, KEYEVENTF_KEYUP)):
            events[i].type = INPUT_KEYBOARD
            events[i].u.ki = KEYBDINPUT(vk, scan, flags | up, 0, 0)
        return user32.SendInput(2, events, ctypes.sizeof(INPUT)) == 2

    # ----- mouse --------------------------------------------------------------------
    def cursor_pos(self):
        point = wintypes.POINT()
        if not user32.GetCursorPos(ctypes.byref(point)):
            raise OSError(ctypes.get_last_error(), "GetCursorPos failed")
        return point.x, point.y

    def monitor_rect(self, point):
        rect = None
        handle = user32.MonitorFromPoint(wintypes.POINT(point[0], point[1]), MONITOR_DEFAULTTONEAREST)
        if handle:
            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
                r = info.rcMonitor
                rect = r.left, r.top, r.right, r.bottom
        if rect is None:
            raise OSError("No screen found for the pointer")
        return rect

    def virtual_desktop(self):
        return (user32.GetSystemMetrics(SM_XVIRTUALSCREEN), user32.GetSystemMetrics(SM_YVIRTUALSCREEN),
                user32.GetSystemMetrics(SM_CXVIRTUALSCREEN), user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))

    def move_to(self, nx, ny):
        event = INPUT()
        event.type = INPUT_MOUSE
        event.u.mi = MOUSEINPUT(nx, ny, 0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK, 0, 0)
        return user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(INPUT)) == 1

    def set_cursor(self, x, y):
        return bool(user32.SetCursorPos(x, y))

    # ----- power, instance, process -------------------------------------------------
    def request_awake(self, no_sleep, screen_on=False):
        """Replace this thread's requests. True if Windows accepted them (it returns 0 when it fails)."""
        flags = ES_CONTINUOUS
        if no_sleep:
            flags |= ES_SYSTEM_REQUIRED
        if screen_on:
            flags |= ES_DISPLAY_REQUIRED
        return kernel32.SetThreadExecutionState(flags) != 0

    def acquire_single_instance(self):
        handle = kernel32.CreateMutexW(None, False, "Local\\NeoTimeConsulting.AwakeNudge")
        if not handle:
            return True  # cannot tell; do not block the user
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            kernel32.CloseHandle(handle)
            return False
        self._mutex = handle
        return True

    def set_dpi_awareness(self):
        try:
            ctypes.WinDLL("shcore").SetProcessDpiAwareness(2)
        except (OSError, AttributeError):
            try:
                user32.SetProcessDPIAware()
            except (OSError, AttributeError):
                pass

    def set_app_id(self, app_id):
        try:
            ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(app_id))
        except (OSError, AttributeError):
            pass

    # ----- taskbar badge and console title ---------------------------------------------
    def _taskbar_list(self):
        if self._taskbar is None:
            ole32 = ctypes.WinDLL("ole32")
            ole32.CoInitialize(None)
            taskbar = com.create(ole32, CLSID_TASKBARLIST, IID_ITASKBARLIST3)
            com.check(com.method(taskbar, TASKBAR_HRINIT, ctypes.c_long)(taskbar), "HrInit")
            self._taskbar = taskbar
        return self._taskbar

    def set_taskbar_badge(self, hwnd, icon_path, text):
        """Overlay icon on the window's taskbar button (None clears it). True if Windows accepted it."""
        try:
            taskbar = self._taskbar_list()
        except OSError:
            return False
        icon = None
        if icon_path:
            icon = user32.LoadImageW(None, str(icon_path), IMAGE_ICON, user32.GetSystemMetrics(SM_CXSMICON),
                                     user32.GetSystemMetrics(SM_CYSMICON), LR_LOADFROMFILE)
            if not icon:
                return False
        call = com.method(taskbar, TASKBAR_SET_OVERLAY_ICON, ctypes.c_long, wintypes.HWND, wintypes.HANDLE,
                          wintypes.LPCWSTR)
        hr = call(taskbar, hwnd, icon, text or None)
        if self._badge_icon:
            user32.DestroyIcon(self._badge_icon)
        self._badge_icon = icon
        return hr >= 0

    def get_console_title(self):
        buf = ctypes.create_unicode_buffer(1024)
        return buf.value if kernel32.GetConsoleTitleW(buf, 1024) else None

    def set_console_title(self, text):
        kernel32.SetConsoleTitleW(text)

    def install_console_handler(self, callback):
        """Ctrl+C, Ctrl+Break and closing the console window."""
        done = threading.Event()

        def handler(ctrl_type):
            if ctrl_type in (2, 5, 6):   # CTRL_CLOSE_EVENT, CTRL_LOGOFF_EVENT, CTRL_SHUTDOWN_EVENT
                callback()
                done.wait(4.0)
                return True
            return False                  # Ctrl+C and Ctrl+Break go on to Python (KeyboardInterrupt)

        self._handler = _HANDLER_TYPE(handler)
        kernel32.SetConsoleCtrlHandler(self._handler, True)
        return done
