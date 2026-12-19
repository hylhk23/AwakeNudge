"""Targeted tests for paths the scenario tests do not reach."""

import io
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path
from unittest import mock

from helpers import st

from awakenudge import cli, store
from awakenudge.version import __version__
from awakenudge import platform as plat
from awakenudge.engine.runner import Runner
from awakenudge.platform.fake import FakePlatform
from awakenudge.service import RealClock

APP = Path(__file__).resolve().parent.parent / "app"


class EngineGaps(unittest.TestCase):
    def test_unknown_setting(self):
        with self.assertRaises(st.SettingError):
            st.update(st.DEFAULTS, colour="red")
        with self.assertRaises(st.SettingError):
            st.from_dict([1, 2])

    def test_deadline_while_nudge_pending(self):
        r = Runner(st.update(st.DEFAULTS, stop_after_min=5), random.Random(1))
        r.start(0.0, 0.0)
        decision = r.on_tick(r.due, r.due, 100.0, False)
        self.assertEqual(decision.kind, "nudge")
        self.assertEqual(r.next_deadline(), 300.0)     # only the time limit is pending


class StoreGaps(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_windows_fallback_folder(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.dir)}):
            self.assertEqual(store.fallback_folder(), self.dir / "AwakeNudge")

    def test_bad_copy_fails(self):
        (self.dir / "settings.json").write_text("{bad", encoding="utf-8")
        with mock.patch("shutil.copyfile", side_effect=OSError("denied")):
            self.assertEqual(store.load(self.dir).messages, [store.MSG_UNREADABLE])

    def test_tmp_cleanup_fails(self):
        with mock.patch("os.replace", side_effect=OSError("disk")), \
                mock.patch.object(Path, "unlink", side_effect=OSError("locked")):
            with self.assertRaises(OSError):
                store.save(self.dir, st.DEFAULTS)
        with mock.patch("os.fsync", side_effect=OSError("io")), \
                mock.patch.object(Path, "exists", return_value=False):
            with self.assertRaises(OSError):
                store.save(self.dir, st.DEFAULTS)


class PlatformGaps(unittest.TestCase):
    def test_windows_supported(self):
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(sys, "getwindowsversion", create=True,
                                  return_value=mock.Mock(major=10)):
            self.assertTrue(plat.windows_supported())
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(sys, "getwindowsversion", create=True,
                                  return_value=mock.Mock(major=6)):
            self.assertFalse(plat.windows_supported())
        with mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(sys, "getwindowsversion", create=True, side_effect=AttributeError):
            self.assertFalse(plat.windows_supported())


class CliGaps(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_local_clock_and_none_stream(self):
        self.assertRegex(cli.local_clock(0), r"^\d\d:\d\d:\d\d$")
        cli._out(None, "ignored")

    def test_moved_folder_message(self):
        out = io.StringIO()
        with mock.patch.object(store, "data_folder", return_value=(self.root / "x", True)):
            code = cli.main(["--show"], stdout=out, stderr=io.StringIO(), root=self.root)
        self.assertEqual(code, 0)
        self.assertIn("The program folder cannot be written", out.getvalue())

    def test_setting_error_after_parse(self):
        err = io.StringIO()
        with mock.patch.object(st, "update", side_effect=st.SettingError("Bad.")):
            code = cli.main([], stdout=io.StringIO(), stderr=err, root=self.root)
        self.assertEqual(code, cli.EXIT_ARGS)
        self.assertIn("Bad.", err.getvalue())

    def test_threaded_run_and_sigbreak(self):
        clock = RealClock()
        p = FakePlatform(clock)
        handlers = {}

        class FakeSignal(object):
            SIGBREAK = 21

            @staticmethod
            def signal(num, handler):
                handlers[num] = handler
        out = io.StringIO()
        sleeps = []
        states = []
        real_snapshot = cli.Service.snapshot

        def snapshot(service):
            snap = real_snapshot(service)
            states.append(snap["state"])
            return snap

        def sleep(seconds):
            sleeps.append(seconds)
            import time
            time.sleep(0.05)
        with mock.patch.object(cli, "signal", FakeSignal), mock.patch.object(cli.Service, "snapshot", snapshot):
            code = cli.main(["--dry-run"], platform=p, stdout=out, stderr=io.StringIO(), root=self.root,
                            max_polls=4, sleep=sleep)
        self.assertEqual(code, 0)
        # regression: the loop must not end on the worker's initial "stopped" state (bug found 16 Dec 2026)
        self.assertEqual(len(sleeps), 3)
        self.assertIn("running", states)
        self.assertIn("Started", out.getvalue())
        self.assertTrue(out.getvalue().rstrip().endswith("Stopped. Nudged 0, skipped 0, blocked 0."))
        with self.assertRaises(KeyboardInterrupt):
            handlers[21](21, None)


class LauncherTests(unittest.TestCase):
    def run_script(self, *args, env=None):
        return subprocess.run([sys.executable, str(APP / args[0])] + list(args[1:]), capture_output=True,
                              text=True, encoding="utf-8", timeout=60, env=env)

    def test_main_cli(self):
        r = self.run_script("main_cli.py", "--version")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "Awake Nudge " + __version__))
        r = self.run_script("main_cli.py")
        self.assertEqual(r.returncode, 4)
        self.assertIn("Windows 10 and 11 only", r.stderr)

    def test_main_cli_in_process(self):
        sys.path.insert(0, str(APP))
        import main_cli
        with mock.patch.object(sys, "argv", ["main_cli.py", "--version"]):
            self.assertEqual(main_cli.main(), 0)
        with mock.patch("awakenudge.cli.main", side_effect=RuntimeError("boom")), \
                mock.patch.object(store, "data_folder", return_value=(Path(tempfile.mkdtemp()), False)), \
                mock.patch.dict(os.environ, {"AWAKENUDGE_DEBUG": "1"}), \
                mock.patch.object(sys, "stderr", io.StringIO()) as err:
            self.assertEqual(main_cli.main(), 1)
        self.assertIn("unexpected error", err.getvalue())
        with mock.patch.dict(sys.modules, {"awakenudge.cli": None}), \
                mock.patch.object(sys, "stderr", io.StringIO()) as err:
            self.assertEqual(main_cli.main(), 1)
        self.assertIn("Some program files are missing", err.getvalue())

    def test_main_gui_in_process(self):
        sys.path.insert(0, str(APP))
        import main_gui
        with mock.patch.dict(sys.modules, {"tkinter": None}), \
                mock.patch.object(main_gui, "_message_box") as box:
            self.assertEqual(main_gui.main(), 1)
            box.assert_called_once_with(main_gui.MISSING)
        fake_app = mock.Mock(run=mock.Mock(return_value=0))
        with mock.patch.dict(sys.modules, {"awakenudge.gui.app": fake_app, "tkinter": mock.Mock()}), \
                mock.patch.object(sys, "stdout", None), mock.patch.object(sys, "stderr", None):
            self.assertEqual(main_gui.main(), 0)
        fake_app = mock.Mock(run=mock.Mock(side_effect=RuntimeError("x")))
        folder = Path(tempfile.mkdtemp())
        with mock.patch.dict(sys.modules, {"awakenudge.gui.app": fake_app, "tkinter": mock.Mock()}), \
                mock.patch.object(store, "data_folder", return_value=(folder, False)), \
                mock.patch.object(main_gui, "_message_box") as box:
            self.assertEqual(main_gui.main(), 1)
        self.assertTrue((folder / "crash.txt").exists())
        with mock.patch.object(sys, "stderr", io.StringIO()) as err:
            main_gui._message_box("text")      # not Windows: ctypes.windll is missing
        self.assertIn("text", err.getvalue())


if __name__ == "__main__":
    unittest.main()
