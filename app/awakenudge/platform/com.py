"""Small helpers for calling Windows COM interfaces through ctypes (Windows only)."""

import ctypes
import uuid
from ctypes import wintypes

CLSCTX_INPROC_SERVER = 1


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]

    @classmethod
    def parse(cls, text):
        u = uuid.UUID(text)
        g = cls()
        g.Data1, g.Data2, g.Data3 = u.fields[0], u.fields[1], u.fields[2]
        for i, b in enumerate(u.bytes[8:]):
            g.Data4[i] = b
        return g


def method(ptr, index, restype, *argtypes):
    """Slot `index` of a COM object's vtable, as a callable taking the object first."""
    vtable = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
    return proto(vtable[index])


def check(hr, what):
    if hr < 0:
        raise OSError("%s failed (0x%08X)" % (what, hr & 0xFFFFFFFF))


def create(ole32, clsid, iid):
    """CoCreateInstance for an in-process server; returns the interface pointer."""
    fn = ole32.CoCreateInstance
    fn.argtypes = (ctypes.POINTER(GUID), ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(GUID),
                   ctypes.POINTER(ctypes.c_void_p))
    fn.restype = ctypes.c_long
    ptr = ctypes.c_void_p()
    check(fn(ctypes.byref(GUID.parse(clsid)), None, CLSCTX_INPROC_SERVER, ctypes.byref(GUID.parse(iid)),
             ctypes.byref(ptr)), "CoCreateInstance")
    return ptr


def release(ptr):
    method(ptr, 2, wintypes.ULONG)(ptr)
