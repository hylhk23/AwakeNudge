"""Desktop and Start-menu shortcuts (create-shortcut.bat), through Windows' IShellLinkW.

Uses the shell's own COM objects through ctypes, so folders with non-English names
(for example a OneDrive Desktop named in Chinese) work, and the shortcut carries the
app's taskbar ID (System.AppUserModel.ID) so pinned and running icons group together.
No PowerShell, no VBScript, no temporary files.
"""

import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

from .platform import com
from .platform.com import GUID
from .version import APP_NAME, APP_USER_MODEL_ID

LINK_NAME = APP_NAME + ".lnk"
VT_LPWSTR = 31
FOLDERID_DESKTOP = "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}"
FOLDERID_PROGRAMS = "{A77F5D77-2E2B-44C3-A6A2-ABA601054A51}"
CLSID_SHELLLINK = "{00021401-0000-0000-C000-000000000046}"
IID_ISHELLLINKW = "{000214F9-0000-0000-C000-000000000046}"
IID_IPERSISTFILE = "{0000010B-0000-0000-C000-000000000046}"
IID_IPROPERTYSTORE = "{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}"
PKEY_APPUSERMODEL_ID = ("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}", 5)


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", wintypes.USHORT), ("r1", wintypes.WORD), ("r2", wintypes.WORD), ("r3", wintypes.WORD),
                ("pwszVal", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]


_method = com.method
_check = com.check


class _Shell(object):
    def __init__(self):
        self.ole32 = ctypes.WinDLL("ole32")
        self.shell32 = ctypes.WinDLL("shell32")
        self.ole32.CoInitialize(None)

    def known_folder(self, folder_id):
        path = ctypes.c_wchar_p()
        fn = self.shell32.SHGetKnownFolderPath
        fn.argtypes = (ctypes.POINTER(GUID), wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_wchar_p))
        fn.restype = ctypes.c_long
        _check(fn(ctypes.byref(GUID.parse(folder_id)), 0, None, ctypes.byref(path)), "SHGetKnownFolderPath")
        try:
            return Path(path.value)
        finally:
            self.ole32.CoTaskMemFree(path)

    def save_link(self, link_path, target, arguments, workdir, icon, description):
        link = com.create(self.ole32, CLSID_SHELLLINK, IID_ISHELLLINKW)
        objects = [link]
        try:
            w = ctypes.c_wchar_p
            _check(_method(link, 20, ctypes.c_long, w)(link, str(target)), "SetPath")
            _check(_method(link, 11, ctypes.c_long, w)(link, arguments), "SetArguments")
            _check(_method(link, 9, ctypes.c_long, w)(link, str(workdir)), "SetWorkingDirectory")
            _check(_method(link, 17, ctypes.c_long, w, ctypes.c_int)(link, str(icon), 0), "SetIconLocation")
            _check(_method(link, 7, ctypes.c_long, w)(link, description), "SetDescription")
            store = ctypes.c_void_p()
            qi = _method(link, 0, ctypes.c_long, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))
            if qi(link, ctypes.byref(GUID.parse(IID_IPROPERTYSTORE)), ctypes.byref(store)) >= 0:
                objects.append(store)
                key = PROPERTYKEY(GUID.parse(PKEY_APPUSERMODEL_ID[0]), PKEY_APPUSERMODEL_ID[1])
                value = PROPVARIANT()
                value.vt = VT_LPWSTR
                value.pwszVal = APP_USER_MODEL_ID
                _check(_method(store, 6, ctypes.c_long, ctypes.POINTER(PROPERTYKEY), ctypes.POINTER(PROPVARIANT))(
                    store, ctypes.byref(key), ctypes.byref(value)), "SetValue")
                _check(_method(store, 7, ctypes.c_long)(store), "Commit")
            persist = ctypes.c_void_p()
            _check(qi(link, ctypes.byref(GUID.parse(IID_IPERSISTFILE)), ctypes.byref(persist)), "QueryInterface")
            objects.append(persist)
            _check(_method(persist, 6, ctypes.c_long, ctypes.c_wchar_p, wintypes.BOOL)(
                persist, str(link_path), True), "Save")
        finally:
            for obj in reversed(objects):
                com.release(obj)


def main(argv):
    root = Path(__file__).resolve().parent.parent.parent
    remove = "/remove" in [a.lower() for a in argv]
    shell = _Shell()
    places = [shell.known_folder(FOLDERID_DESKTOP), shell.known_folder(FOLDERID_PROGRAMS)]
    for folder in places:
        link = folder / LINK_NAME
        if remove:
            if link.exists():
                link.unlink()
                print("Removed: %s" % link)
            continue
        shell.save_link(link, root / "python" / "pythonw.exe", '"%s"' % (root / "app" / "main_gui.py"), root,
                        root / "app" / "awakenudge" / "assets" / "awakenudge.ico",
                        "Keeps the computer awake with small random nudges")
        print("Created: %s" % link)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main(sys.argv[1:]))
