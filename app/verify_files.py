"""Check every file of the package against SHA256SUMS.txt. Run by verify-files.bat."""

import hashlib
import os
import sys


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sums = os.path.join(root, "SHA256SUMS.txt")
    bad, missing, ok = [], [], 0
    with open(sums, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\r\n")
            if not line or line.startswith("#"):
                continue
            digest, rel = line.split("  ", 1)
            path = os.path.join(root, *rel.split("/"))
            if not os.path.isfile(path):
                missing.append(rel)
                continue
            h = hashlib.sha256()
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    h.update(chunk)
            if h.hexdigest() != digest:
                bad.append(rel)
            else:
                ok += 1
    print("Files checked: %d" % (ok + len(bad) + len(missing)))
    for rel in missing:
        print("MISSING: " + rel)
    for rel in bad:
        print("CHANGED: " + rel)
    if bad or missing:
        print("Some files are missing or changed. Extract the whole zip again "
              "(right-click the zip > Properties > Unblock first).")
        return 1
    print("All %d files match SHA256SUMS.txt." % ok)
    return 0


if __name__ == "__main__":
    sys.exit(main())
