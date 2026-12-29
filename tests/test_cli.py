"""Command-line tests."""

import io
import json
import shutil
import tempfile
import unittest

from pathlib import Path

from helpers import st

from awakenudge import cli, store
from awakenudge.version import __version__
from awakenudge.platform.fake import FakeClock, FakePlatform


def fixed_clock(wall):
    return "09:%02d:%02d" % divmod(int(wall) % 3600, 60)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_cli(self, argv, polls=6, platform=None, clock=None):
        clock = clock or FakeClock()
        platform = platform or FakePlatform(clock)
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(argv, platform=platform, clock=clock, stdout=out, stderr=err, root=self.root,
                        clock_text=fixed_clock, max_polls=polls)
        return code, out.getvalue(), err.getvalue(), platform

    def saved(self):
        return json.loads((self.root / "data" / "settings.json").read_text(encoding="utf-8"))

    def test_invalid_values(self):
        bad = [["--interval", "9"], ["--interval", "3601"], ["--interval", "x"], ["--variation", "51"],
               ["--distance", "0"], ["--distance", "101"], ["--stop-after", "1441"], ["--keys", "tab"],
               ["--keys", ","], ["--keys", "pgup,pgup"], ["--action", "both"], ["--back", "--stay"],
               ["--when-away", "--always"], ["--screen-on", "--screen-off"], ["--unknown"], ["--interval"]]
        for argv in bad:
            code, out, err, _ = self.run_cli(argv + ["--save"])
            self.assertEqual(code, cli.EXIT_ARGS, argv)
            self.assertTrue(err.endswith("Use --help for the options.\n"), (argv, err))
            self.assertEqual(len(err.strip().splitlines()), 2, err)
            self.assertFalse((self.root / "data" / "settings.json").exists())
        for argv in (["--interval", "10"], ["--interval", "3600"], ["--variation", "0"], ["--variation", "50"],
                     ["--distance", "1"], ["--distance", "100"], ["--stop-after", "0"], ["--stop-after", "1440"]):
            code, out, err, _ = self.run_cli(argv + ["--dry-run"], polls=1)
            self.assertEqual(code, cli.EXIT_OK, (argv, err))

    def test_defaults_and_saved(self):
        code, out, err, _ = self.run_cli(["--dry-run"], polls=1)
        lines = out.splitlines()
        self.assertEqual(lines[0], "Awake Nudge %s – command line" % __version__)
        self.assertEqual(lines[1], "No saved settings; using the defaults.")
        self.assertEqual(lines[2], "Settings: press Page Up or Page Down · every 60 s ± 30% (42–78 s) · only when away · asks Windows not to sleep · stop: never")
        store.save(self.root / "data", st.update(st.DEFAULTS, action="mouse", mouse_distance_px=20, mouse_back=False))
        code, out, err, _ = self.run_cli(["--dry-run"], polls=1)
        self.assertIn("Settings: move the mouse up to 20 px (no return) ·", out)
        self.assertNotIn("No saved settings", out)

    def test_save_only_with_flag(self):
        store.save(self.root / "data", st.DEFAULTS)
        before = (self.root / "data" / "settings.json").read_bytes()
        self.run_cli(["--interval", "120", "--dry-run"], polls=1)
        self.assertEqual((self.root / "data" / "settings.json").read_bytes(), before)
        code, out, err, _ = self.run_cli(["--interval", "120", "--action", "mouse", "--keys", "f15", "--save",
                                          "--dry-run"], polls=1)
        data = self.saved()
        self.assertEqual((data["interval_s"], data["action"], data["keys"]), (120, "mouse", ["f15"]))
        self.assertIn("move the mouse", out)
        self.assertNotIn("F15", out.splitlines()[1])

    def test_transcripts(self):
        expected_keys = [
            "Awake Nudge %s – command line" % __version__,
            "No saved settings; using the defaults.",
            "Settings: press Page Up or Page Down · every 60 s ± 30% (42–78 s) · only when away · asks Windows not to sleep · stop: never",
            "Press Ctrl+C to stop.",
        ]
        code, out, err, _ = self.run_cli(["--dry-run", "--seed", "1"], polls=4)
        lines = out.splitlines()
        self.assertEqual(lines[:4], expected_keys)
        self.assertRegex(lines[4], r"^09:\d\d:\d\d  Started$")
        self.assertRegex(lines[5], r"^09:\d\d:\d\d  Pressed Page (Up|Down) +next in \d:\d\d$")
        self.assertEqual(lines[5].index("next in"), 10 + 35)
        self.assertRegex(lines[-1], r"^09:\d\d:\d\d  Stopped\. Nudged \d, skipped 0, blocked 0\.$")
        code, out, err, _ = self.run_cli(["--dry-run", "--seed", "1", "--action", "mouse"], polls=4)
        lines = out.splitlines()
        self.assertEqual(lines[2], "Settings: move the mouse up to 10 px and back · every 60 s ± 30% (42–78 s) · only when away · asks Windows not to sleep · stop: never")
        self.assertRegex(lines[5], r"^09:\d\d:\d\d  Moved the mouse \d+ px and back +next in \d:\d\d$")
        # the same seed gives the same transcript
        code, out2, err, _ = self.run_cli(["--dry-run", "--seed", "1", "--action", "mouse"], polls=4)
        self.assertEqual(out, out2)

    def test_settings_line_variants(self):
        s = st.update(st.DEFAULTS, keys=["pgup", "pgdn", "f15"], only_when_away=False, keep_system_awake=True,
                      stop_after_min=60, variation_pct=0)
        self.assertEqual(cli.settings_line(s), "Settings: press Page Up, Page Down or F15 · every 60 s · every wait · "
                                               "asks Windows not to sleep · stop: after 60 min")
        s = st.update(st.DEFAULTS, keep_system_awake=False, keep_screen_on=True)
        self.assertIn("only when away · keeps the screen on · stop: never", cli.settings_line(s))
        self.assertIn("Mouse (not used now): up to 10 px, back", cli.show_text(st.DEFAULTS, "D"))
        self.assertIn("Keys (not used now): Page Up and Page Down",
                      cli.show_text(st.update(st.DEFAULTS, action="mouse"), "D"))

    def test_ctrl_c_and_close(self):
        clock = FakeClock()
        p = FakePlatform(clock)
        code, out, err, p = self.run_cli(["--no-sleep"], polls=3, platform=p, clock=clock)
        self.assertEqual(code, cli.EXIT_OK)
        self.assertEqual([c.args[0] for c in p.calls if c.name == "request_awake"], [True, False])
        self.assertTrue(out.splitlines()[-1].endswith("Stopped. Nudged 2, skipped 0, blocked 0."), out)
        # console close: the handler stops the service and the loop ends
        clock = FakeClock()
        p = FakePlatform(clock)
        original = p.install_console_handler

        def install(callback):
            original(callback)
            clock_calls = {"n": 0}
            real_idle = p.idle_seconds

            def idle():
                clock_calls["n"] += 1
                if clock_calls["n"] == 2:
                    callback()
                return real_idle()
            p.idle_seconds = idle
        p.install_console_handler = install
        code, out, err, p = self.run_cli(["--no-sleep"], polls=50, platform=p, clock=clock)
        self.assertEqual(code, cli.EXIT_OK)
        self.assertFalse(p.awake_requested)

    def test_console_title(self):
        clock = FakeClock()
        p = FakePlatform(clock)
        p.console_title = "Command Prompt"
        code, out, err, p = self.run_cli(["--dry-run", "--seed", "2"], polls=3, platform=p, clock=clock)
        titles = [c.args[0] for c in p.calls if c.name == "console_title"]
        self.assertRegex(titles[0], r"^Awake Nudge – running, next nudge \d:\d\d$")
        self.assertEqual(titles[-1], "Command Prompt")          # restored on exit
        self.assertEqual(len(titles), len(set(titles[:-1])) + 1)  # set only when it changes
        clock = FakeClock()
        p = FakePlatform(clock)
        p.get_console_title = lambda: None
        self.run_cli(["--dry-run"], polls=2, platform=p, clock=clock)
        self.assertNotEqual([c.args[0] for c in p.calls if c.name == "console_title"][-1], None)

    def test_time_limit_line(self):
        code, out, err, _ = self.run_cli(["--stop-after", "1", "--dry-run", "--interval", "10", "--variation", "0",
                                          "--always"], polls=100)
        last = out.splitlines()[-1]
        self.assertRegex(last, r"Stopped after 1 minutes, as set\. Nudged \d+, skipped 0, blocked 0\.$")

    def test_instance_show_version(self):
        clock = FakeClock()
        p = FakePlatform(clock)
        p.single_instance = False
        code, out, err, _ = self.run_cli([], platform=p, clock=clock)
        self.assertEqual(code, cli.EXIT_RUNNING)
        self.assertEqual(err.strip(), cli.MSG_RUNNING)
        code, out, err, _ = self.run_cli(["--show"], platform=p, clock=clock)
        self.assertEqual(code, cli.EXIT_OK)
        self.assertIn("Data folder:", out)
        code, out, err, _ = self.run_cli(["--version"], platform=p, clock=clock)
        self.assertEqual(out.strip(), "Awake Nudge " + __version__)

    def test_unsupported_platform_and_messages(self):
        out, err = io.StringIO(), io.StringIO()
        code = cli.main(["--dry-run"], stdout=out, stderr=err, root=self.root)
        self.assertEqual(code, cli.EXIT_UNSUPPORTED)   # the test machine is not Windows
        self.assertEqual(err.getvalue().strip(), "Awake Nudge runs on Windows 10 and 11 only.")
        (self.root / "data").mkdir(exist_ok=True)
        (self.root / "data" / "settings.json").write_text("{bad", encoding="utf-8")
        code, out, err, _ = self.run_cli(["--dry-run"], polls=1)
        self.assertIn(store.MSG_UNREADABLE, out)
        code, out, err, _ = self.run_cli(["--show"])
        self.assertIn(store.MSG_UNREADABLE, out)

    def test_error_exit(self):
        clock = FakeClock()
        p = FakePlatform(clock)

        def boom():
            raise RuntimeError("broken")
        p.is_locked = boom
        code, out, err, _ = self.run_cli([], polls=5, platform=p, clock=clock)
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertIn("RuntimeError: broken", err)

    def test_save_failure(self):
        (self.root / "data").mkdir()
        from unittest import mock
        with mock.patch.object(store, "save", side_effect=OSError(13, "Access is denied")):
            code, out, err, _ = self.run_cli(["--save"], polls=1)
        self.assertEqual(code, cli.EXIT_ERROR)
        self.assertIn("Settings could not be saved", err)


if __name__ == "__main__":
    unittest.main()
