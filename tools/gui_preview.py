"""Open the main window with the fake platform, set a scenario, and save a screenshot (dev tool)."""

import os
import subprocess
import sys
import tempfile
import tkinter as tk

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from awakenudge.engine import settings as st  # noqa: E402
from awakenudge.gui.app import App  # noqa: E402
from awakenudge.platform.fake import FakePlatform  # noqa: E402
from awakenudge.service import RealClock, Service  # noqa: E402


class Clock(RealClock):
    pass


def main(out, scenario):
    clock = Clock()
    platform = FakePlatform(clock)
    folder = tempfile.mkdtemp()
    settings = st.DEFAULTS
    if scenario == "mouse":
        settings = st.update(settings, action="mouse")
    service = Service(platform, settings, clock=clock)
    service.start_thread()
    root = tk.Tk()
    app = App(root, platform, service, folder)
    if scenario == "mouse":
        service.start()
        service.nudge_now()
        platform.block_input = True
        root.after(1500, service.nudge_now)
        root.after(2600, lambda: app.guard.arm(app.boxes["mouse_distance_px"]))
    root.update()
    print("window", root.winfo_width(), "x", root.winfo_height())

    def shot():
        root.update()
        subprocess.run(["import", "-window", "root", out], check=False, timeout=20)
        print("saved", out, "size", root.winfo_width(), root.winfo_height())
        app.closed = True
        service.close()
        root.destroy()

    root.after(4000, shot)
    root.mainloop()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "keys")
