"""Data folder and atomic settings file."""

import json
import os
import shutil
import sys
from pathlib import Path

from .engine import settings as st

MAX_BYTES = 64 * 1024
SETTINGS_NAME = "settings.json"

MSG_UNREADABLE = ("The saved settings could not be read, so the defaults are used. "
                  "The old file was kept as settings.json.bad.")
MSG_NEWER = "These settings were saved by a newer version. Unknown items are ignored."
MSG_MOVED = "The program folder cannot be written, so settings are saved in: %s"


def package_root():
    """The folder that holds run.bat: awakenudge/ -> app/ -> package root."""
    return Path(os.path.abspath(__file__)).parent.parent.parent


def _writable(folder):
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / (".write-test-%d" % os.getpid())
        with open(probe, "w", encoding="utf-8") as fh:
            fh.write("x")
        probe.unlink()
        return True
    except OSError:
        return False


def fallback_folder():
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        return Path(base) / "AwakeNudge"
    return Path(os.path.expanduser("~")) / ".local" / "share" / "AwakeNudge"


def data_folder(root=None):
    """(folder, moved): data\\ beside run.bat, else the per-user fallback."""
    primary = (Path(root) if root else package_root()) / "data"
    if _writable(primary):
        return primary, False
    fallback = fallback_folder()
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback, True


class LoadResult(object):
    def __init__(self, settings, messages, found):
        self.settings = settings
        self.messages = messages   # user-facing messages, shown once
        self.found = found         # False: no file yet


def load(folder):
    path = Path(folder) / SETTINGS_NAME
    if not path.exists():
        return LoadResult(st.DEFAULTS, [], False)
    try:
        if path.stat().st_size > MAX_BYTES:
            raise ValueError("too large")
        with open(path, "r", encoding="utf-8") as fh:
            data = json.loads(fh.read())
        settings, invalid, newer = st.from_dict(data)
    except (OSError, ValueError, UnicodeDecodeError):
        try:
            shutil.copyfile(path, Path(folder) / (SETTINGS_NAME + ".bad"))
        except OSError:
            pass
        return LoadResult(st.DEFAULTS, [MSG_UNREADABLE], True)
    messages = []
    if invalid:
        messages.append("Some saved settings were not valid and were reset: %s." % ", ".join(invalid))
    if newer:
        messages.append(MSG_NEWER)
    return LoadResult(settings, messages, True)


def save(folder, settings):
    """Atomic: temporary file, flush, fsync, replace. Raises OSError on failure."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / SETTINGS_NAME
    tmp = folder / (SETTINGS_NAME + ".tmp")
    text = json.dumps(st.to_dict(settings), indent=2, ensure_ascii=False) + "\n"
    try:
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise


def write_crash(folder, text):
    """crash.txt with the traceback only. Returns the path or None."""
    try:
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / "crash.txt"
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
        return path
    except OSError:
        return None
