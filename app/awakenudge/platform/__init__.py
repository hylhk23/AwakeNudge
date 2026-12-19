"""Platform adapters: the only code that talks to the operating system's input APIs."""

import sys


class PlatformNotSupported(Exception):
    """Raised when the running system is not Windows 10 or 11."""


def windows_supported():
    if sys.platform != "win32":
        return False
    try:
        return sys.getwindowsversion().major >= 10
    except AttributeError:
        return False


def get_platform():
    """The Windows adapter, or PlatformNotSupported."""
    if not windows_supported():
        raise PlatformNotSupported("Awake Nudge runs on Windows 10 and 11 only.")
    from .win32 import Win32Platform  # pragma: no cover - Windows only
    return Win32Platform()  # pragma: no cover - Windows only
