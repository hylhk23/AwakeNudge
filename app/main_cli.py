"""Awake Nudge command line. Started by run-cli.bat with python\\python.exe."""

import os
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        from awakenudge.cli import main as cli_main
    except ImportError:
        sys.stderr.write("Some program files are missing. Extract the whole zip again "
                         "(right-click the zip > Properties > Unblock first).\n")
        return 1
    try:
        return cli_main(sys.argv[1:])
    except Exception:
        import traceback
        from awakenudge import store
        folder, _ = store.data_folder()
        path = store.write_crash(folder, traceback.format_exc())
        sys.stderr.write("Awake Nudge met an unexpected error."
                         + (" Details were saved in %s.\n" % path if path else "\n"))
        if os.environ.get("AWAKENUDGE_DEBUG") == "1":
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
