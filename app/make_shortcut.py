"""Desktop and Start-menu shortcuts for Awake Nudge. Run by create-shortcut.bat; /remove deletes them."""

import os
import sys


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    from awakenudge.shortcut import main as shortcut_main
    try:
        return shortcut_main(sys.argv[1:])
    except OSError as exc:
        sys.stderr.write("The shortcut could not be made: %s\n" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
