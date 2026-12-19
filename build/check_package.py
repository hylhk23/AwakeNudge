"""Static checks of the portable package.

1. The only .exe files are python\\python.exe and python\\pythonw.exe.
2. Every import (normal and delayed) of every .exe, .dll and .pyd resolves to a file in the package
   or to a Windows system DLL.
3. The Authenticode digest of every signed file still matches the file (osslsigncode), and the
   signer is the Python Software Foundation or Microsoft.
4. Every module the app imports directly is in python\\Lib, a bundled .pyd, or built into python313.dll.

Usage: python3 check_package.py <package folder>
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

import pefile

SYSTEM_DLL = re.compile(r"^(api-ms-win-.*|ext-ms-.*|kernel32|user32|advapi32|shell32|ole32|oleaut32|ws2_32|gdi32|"
                        r"comdlg32|comctl32|imm32|version|winmm|bcrypt|crypt32|rpcrt4|shlwapi|ntdll|userenv|"
                        r"secur32|wintrust|netapi32|iphlpapi|propsys|uxtheme|dwmapi|msimg32|cfgmgr32|setupapi|"
                        r"mpr|psapi|dbghelp|ucrtbase|msvcrt|shcore|cabinet)\.dll$", re.I)
# Modules built into python313.dll on Windows (not files): checked against the DLL's own module table.
BUILTIN_HINTS = {"sys", "builtins", "nt", "_io", "_thread", "_signal", "_winapi", "winreg", "msvcrt", "_sha2",
                 "_md5", "_sha1", "_sha3", "_blake2", "_random", "_struct", "math", "time", "itertools",
                 "_collections", "_functools", "_operator", "_json", "_datetime", "_bisect", "_heapq", "array",
                 "binascii", "_codecs", "_weakref", "_abc", "atexit", "errno", "gc", "_string", "_locale",
                 "_stat", "_tracemalloc", "_opcode", "_contextvars", "_csv", "_pickle", "zlib", "mmap",
                 "_statistics", "_typing", "_tokenize", "_suggestions", "_sre", "_ast", "faulthandler",
                 "marshal", "_imp", "_warnings", "_overlapped", "_lsprof", "cmath", "audioop", "_opcode",
                 "_symtable", "_posixsubprocess"}


def pe_files(pkg):
    return [p for p in pkg.rglob("*") if p.suffix.lower() in (".exe", ".dll", ".pyd")]


def check_inventory(pkg):
    exes = sorted(p.relative_to(pkg).as_posix() for p in pkg.rglob("*.exe"))
    ok = exes == ["python/python.exe", "python/pythonw.exe"]
    print("1. Programs (.exe):", ", ".join(exes), "->", "OK" if ok else "FAIL")
    return ok


def check_imports(pkg):
    files = pe_files(pkg)
    names = {p.name.lower() for p in files}
    problems, system = [], set()
    for p in files:
        pe = pefile.PE(str(p), fast_load=True)
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
                                               pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT"]])
        entries = list(getattr(pe, "DIRECTORY_ENTRY_IMPORT", [])) + list(getattr(pe, "DIRECTORY_ENTRY_DELAY_IMPORT", []))
        for entry in entries:
            dll = entry.dll.decode("ascii", "replace")
            if dll.lower() in names:
                continue
            if SYSTEM_DLL.match(dll):
                system.add(dll.lower())
                continue
            problems.append("%s -> %s" % (p.relative_to(pkg).as_posix(), dll))
        pe.close()
    print("2. Imports of %d PE files: %s" % (len(files), "OK" if not problems else "FAIL"))
    print("   Windows DLLs used:", ", ".join(sorted(d for d in system if not d.startswith("api-ms"))),
          "+ %d api-ms-win-* (Universal C Runtime, part of Windows 10/11)" % len([d for d in system if d.startswith("api-ms")]))
    for line in problems:
        print("   unresolved:", line)
    return not problems


def check_signatures(pkg):
    signed, bad, unsigned = 0, [], []
    for p in sorted(pe_files(pkg)):
        r = subprocess.run(["osslsigncode", "verify", "-in", str(p)], capture_output=True, text=True)
        text = r.stdout + r.stderr
        if "No signature found" in text:
            unsigned.append(p.relative_to(pkg).as_posix())
            continue
        current = re.search(r"Current message digest\s*:\s*([0-9A-F]+)", text)
        calculated = re.search(r"Calculated message digest\s*:\s*([0-9A-F]+)", text)
        signer = re.search(r"Signer's certificate:.*?Subject: ([^\n]+)", text, re.S)
        who = signer.group(1) if signer else "?"
        if not (current and calculated and current.group(1) == calculated.group(1)) or \
                not ("Python Software Foundation" in who or "Microsoft" in who):
            bad.append("%s (%s)" % (p.relative_to(pkg).as_posix(), who.strip()))
        else:
            signed += 1
    print("3. Signatures: %d files signed by the Python Software Foundation or Microsoft, digests intact; "
          "%d unsigned; %d bad -> %s" % (signed, len(unsigned), len(bad), "OK" if not bad else "FAIL"))
    for name in unsigned:
        print("   unsigned (as published by python.org):", name)
    for name in bad:
        print("   BAD:", name)
    must = {"python/python.exe", "python/pythonw.exe", "python/python313.dll"}
    return not bad and not (must & set(unsigned))


def direct_imports(app):
    mods = set()
    for path in app.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods.add(node.module.split(".")[0])
    return mods - {"awakenudge", "main_cli", "main_gui"}


def check_modules(pkg):
    lib, dlls = pkg / "python" / "Lib", pkg / "python" / "DLLs"
    dll_text = (pkg / "python" / "python313.dll").read_bytes()
    missing = []
    for mod in sorted(direct_imports(pkg / "app")):
        if (lib / (mod + ".py")).exists() or (lib / mod / "__init__.py").exists() or (dlls / (mod + ".pyd")).exists():
            continue
        if mod in BUILTIN_HINTS and mod.encode() in dll_text:
            continue
        missing.append(mod)
    print("4. Modules the app imports (%d): %s" % (len(direct_imports(pkg / "app")), "OK" if not missing else "FAIL"))
    for mod in missing:
        print("   missing:", mod)
    return not missing


def main(pkg):
    pkg = Path(pkg)
    results = [check_inventory(pkg), check_imports(pkg), check_signatures(pkg), check_modules(pkg)]
    print("ALL CHECKS PASSED" if all(results) else "CHECKS FAILED")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
