"""Awake Nudge window. Started by run.bat with python\\pythonw.exe."""

import os
import sys

MISSING = ("Some program files are missing. Extract the whole zip again "
           "(right-click the zip > Properties > Unblock first).")


def _message_box(text):
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "Awake Nudge", 0x10)
    except Exception:
        sys.stderr.write(text + "\n")


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    if sys.stdout is None or sys.stderr is None:          # pythonw.exe
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    try:
        import importlib
        importlib.import_module("tkinter")
        from awakenudge.gui.app import run
    except ImportError:
        _message_box(MISSING)
        return 1
    try:
        return run()
    except Exception:
        import traceback
        from awakenudge import store
        traceback.print_exc()          # visible with "Start Awake Nudge (show messages).bat"
        folder, _ = store.data_folder()
        path = store.write_crash(folder, traceback.format_exc())
        _message_box("Awake Nudge met an unexpected error." + (" Details were saved in %s." % path if path else ""))
        return 1


if __name__ == "__main__":
    sys.exit(main())
