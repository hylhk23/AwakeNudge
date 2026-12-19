"""Build the portable Windows package of Awake Nudge. Runs on Linux (needs msiextract from msitools).

Usage: python3 build_portable.py <dir with core.msi exe.msi lib.msi tcltk.msi> <out dir>

Steps: check the python.org installer parts against pinned SHA-256, extract them with msiextract,
copy a trimmed runtime, isolate it with python313._pth, copy the app, write launchers and texts
(CRLF), write SHA256SUMS.txt and BUILD.txt, then zip. It refuses to write into an existing folder.
"""

import datetime
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
PYTHON_VERSION = "3.13.17"
MSI_SHA256 = {  # https://www.python.org/ftp/python/3.13.17/amd64/
    "core.msi": "592af28b25b8142111b3600c82792f778ffb522b12768170a205fb90e40c72e8",
    "exe.msi": "985e3ce8b3f0a432fdadfa5aacac506635816c5d24a36fd6222b9e390da279d5",
    "lib.msi": "7d047ae8b57857e33c3827fe77b052297e61bdab6b3fd4fecd343c3c30e3a8ff",
    "tcltk.msi": "ae3e5f9dd998b36d14655cd3444d0af906c1849c60aee40994eeb1e460a3cabf",
}
# Parts of the runtime the app does not use.
DROP_LIB_DIRS = {"idlelib", "turtledemo", "test", "ensurepip", "venv", "pydoc_data", "sqlite3", "site-packages",
                 "lib2to3", "__phello__"}
DROP_DLLS = {"_ssl.pyd", "_hashlib.pyd", "libssl-3.dll", "libcrypto-3.dll", "_sqlite3.pyd", "sqlite3.dll",
             "_ctypes_test.pyd", "_testcapi.pyd", "_testinternalcapi.pyd", "_testbuffer.pyd", "_testimportmultiple.pyd",
             "_testmultiphase.pyd", "_testsinglephase.pyd", "_testconsole.pyd", "_testclinic.pyd", "_testlimitedcapi.pyd",
             "xxlimited.pyd", "xxlimited_35.pyd", "python_lib.cat"}
DROP_TOP = {"libs", "include", "Tools", "Scripts", "Doc", "NEWS.txt"}
DROP_TCL = {"demos", "tzdata", "nmake"}
DROP_TCL_SUFFIX = (".lib", ".sh")
APP_FILES = ("main_gui.py", "main_cli.py", "make_shortcut.py", "verify_files.py")

BATS = {
    "run.bat": r"""@echo off
rem Awake Nudge - starts the window (no console).
cd /d "%~dp0"
if not exist "%~dp0python\pythonw.exe" (
  echo Some program files are missing. Extract the whole zip again ^(right-click the zip ^> Properties ^> Unblock first^).
  pause
  exit /b 1
)
start "" "%~dp0python\pythonw.exe" "%~dp0app\main_gui.py"
""",
    "run-cli.bat": r"""@echo off
rem Awake Nudge - command line. With no options it runs with the last saved settings. Ctrl+C stops it.
"%~dp0python\python.exe" "%~dp0app\main_cli.py" %*
exit /b %errorlevel%
""",
    "Start Awake Nudge (show messages).bat": r"""@echo off
rem Awake Nudge - the window, with a console that shows any error messages.
cd /d "%~dp0"
"%~dp0python\python.exe" "%~dp0app\main_gui.py"
echo.
echo Awake Nudge has closed (exit code %errorlevel%).
pause
""",
    "create-shortcut.bat": r"""@echo off
rem Awake Nudge - Desktop and Start-menu shortcuts. "create-shortcut.bat /remove" deletes them.
"%~dp0python\python.exe" "%~dp0app\make_shortcut.py" %*
if errorlevel 1 (
  echo.
  echo The shortcuts could not be made. You can still start Awake Nudge with run.bat.
)
pause
""",
    "verify-files.bat": r"""@echo off
rem Awake Nudge - checks every file against SHA256SUMS.txt.
"%~dp0python\python.exe" "%~dp0app\verify_files.py"
pause
""",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def app_version():
    text = (SRC / "app" / "awakenudge" / "version.py").read_text(encoding="utf-8")
    return re.search(r'__version__ = "([^"]+)"', text).group(1)


def crlf(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")


def extract(msi_dir, work):
    for name, digest in MSI_SHA256.items():
        got = sha256(Path(msi_dir) / name)
        if got != digest:
            raise SystemExit("%s: SHA-256 %s does not match the pinned %s" % (name, got, digest))
        subprocess.run(["msiextract", "-C", str(work), str(Path(msi_dir) / name)], check=True,
                       stdout=subprocess.DEVNULL)
    return work


def copy_runtime(runtime, dest):
    def ignore(folder, names):
        rel = Path(folder).relative_to(runtime)
        dropped = set()
        for n in names:
            if n == "__pycache__":
                dropped.add(n)
            elif rel == Path(".") and n in DROP_TOP:
                dropped.add(n)
            elif rel == Path("Lib") and n in DROP_LIB_DIRS:
                dropped.add(n)
            elif rel == Path("DLLs") and n in DROP_DLLS:
                dropped.add(n)
            elif rel.parts[:1] == ("tcl",) and (n in DROP_TCL or n.endswith(DROP_TCL_SUFFIX)):
                dropped.add(n)
        return dropped
    shutil.copytree(runtime, dest, ignore=ignore)
    (dest / "python313._pth").write_bytes(crlf("Lib\nDLLs\n..\\app\n# no 'import site': isolated from any other Python\n"))


def copy_app(dest):
    (dest).mkdir(parents=True)
    for name in APP_FILES:
        shutil.copy2(SRC / "app" / name, dest / name)
    shutil.copytree(SRC / "app" / "awakenudge", dest / "awakenudge",
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))


def notices(runtime):
    lic = (Path(runtime) / "LICENSE.txt").read_text(encoding="utf-8", errors="replace")
    tk_terms = (Path(runtime) / "tcl" / "tk8.6" / "license.terms").read_text(encoding="utf-8", errors="replace")
    head = """THIRD-PARTY NOTICES – Awake Nudge

Awake Nudge's own code uses only the Python standard library. This package
includes the following third-party software, unmodified:

- Python {ver} for Windows x64 (python.exe, pythonw.exe, python313.dll, the
  standard library and its extension modules), from https://www.python.org/
  (installer parts core.msi, exe.msi, lib.msi, tcltk.msi). Licence: Python
  Software Foundation License Version 2. The Python files carry the Python
  Software Foundation's code signature; some standard-library parts were left
  out to make the package smaller.
- Components that Python's Windows build includes and that are in this
  package: Tcl/Tk 8.6 (Tcl/Tk licence), libffi (MIT), bzip2 (BSD-style),
  zlib, Expat, liblzma, mpdecimal, and the Microsoft Visual C++ runtime
  (vcruntime140.dll, vcruntime140_1.dll; Microsoft Distributable Code).
  Their licences are in Python's licence text below and in the source files.

The full licence text shipped with Python {ver} follows, then the Tk licence.

========================================================================
Python {ver} LICENSE.txt
========================================================================

""".format(ver=PYTHON_VERSION)
    return head + lic.strip() + "\n\n" + "=" * 72 + "\nTcl/Tk license.terms (tcl\\tk8.6\\license.terms)\n" + "=" * 72 + "\n\n" + tk_terms.strip() + "\n"


def build(msi_dir, out_dir):
    out = Path(out_dir)
    version = app_version()
    pkg = out / "AwakeNudge"
    if pkg.exists():
        raise SystemExit("%s exists; choose an empty output folder" % pkg)
    work = Path(tempfile.mkdtemp(prefix="an-runtime-"))
    runtime = extract(msi_dir, work)
    pkg.mkdir(parents=True)
    copy_runtime(runtime, pkg / "python")
    copy_app(pkg / "app")
    for name, text in BATS.items():
        (pkg / name).write_bytes(crlf(text))
    readme = (HERE / "package" / "README.txt").read_text(encoding="utf-8").replace("{VERSION}", version)
    (pkg / "README.txt").write_bytes(crlf(readme))
    (pkg / "LICENSE.txt").write_bytes(crlf((HERE / "package" / "LICENSE.txt").read_text(encoding="utf-8")))
    (pkg / "THIRD-PARTY-NOTICES.txt").write_bytes(crlf(notices(runtime)))
    build_txt = ["Awake Nudge %s" % version,
                 "Built: %s UTC" % datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"),
                 "Python runtime: %s x64 from python.org installer parts:" % PYTHON_VERSION]
    build_txt += ["  %s  %s" % (d, n) for n, d in MSI_SHA256.items()]
    build_txt.append("Build script: build/build_portable.py")
    (pkg / "BUILD.txt").write_bytes(crlf("\n".join(build_txt) + "\n"))
    files = sorted(p for p in pkg.rglob("*") if p.is_file())
    lines = ["# SHA-256 of every file in this package; checked by verify-files.bat"]
    lines += ["%s  %s" % (sha256(p), p.relative_to(pkg).as_posix()) for p in files]
    (pkg / "SHA256SUMS.txt").write_bytes(crlf("\n".join(lines) + "\n"))
    zip_path = out / ("AwakeNudge-portable-win64-v%s.zip" % version)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for p in sorted(pkg.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(out).as_posix())
    shutil.rmtree(work)
    print("package:", pkg)
    print("zip:", zip_path, os.path.getsize(zip_path), "bytes")
    print("sha256:", sha256(zip_path))
    return pkg, zip_path


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
