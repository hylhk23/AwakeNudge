"""Settings file tests."""

import json
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import st

from awakenudge import store

VALID = {
    "action": ["keys", "mouse"],
    "keys": [["pgup"], ["pgup", "pgdn", "f15", "shift"]],
    "mouse_distance_px": [1, 100],
    "mouse_back": [True, False],
    "interval_s": [10, 3600],
    "variation_pct": [0, 50],
    "only_when_away": [True, False],
    "keep_system_awake": [True, False],
    "keep_screen_on": [True, False],
    "stop_after_min": [0, 1440],
    "start_on_open": [True, False],
    "window_x": [None, -1500, 0],
    "window_y": [None, 20],
}
INVALID = {
    "action": ["both", 1, None],
    "keys": [[], ["pgup", "pgup"], ["tab"], "pgup", [1]],
    "mouse_distance_px": [0, 101, 10.0, "10", True],
    "mouse_back": [1, "true", None],
    "interval_s": [9, 3601, 60.0, "60", False],
    "variation_pct": [-1, 51, 30.5],
    "only_when_away": [0, "yes"],
    "keep_system_awake": [1],
    "keep_screen_on": [0, "on"],
    "stop_after_min": [-1, 1441],
    "start_on_open": ["false"],
    "window_x": [1.5, "10"],
    "window_y": [True],
}


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, data):
        (self.dir / "settings.json").write_text(json.dumps(data), encoding="utf-8")

    def test_each_field(self):
        for field, values in VALID.items():
            for value in values:
                self.write({field: value})
                res = store.load(self.dir)
                self.assertEqual(res.messages, [], (field, value))
                expected = tuple(value) if field == "keys" else value
                self.assertEqual(getattr(res.settings, field), expected)
        for field, values in INVALID.items():
            for value in values:
                self.write({field: value, "interval_s": 120} if field != "interval_s" else {field: value})
                res = store.load(self.dir)
                self.assertEqual(getattr(res.settings, field), getattr(st.DEFAULTS, field), (field, value))
                self.assertEqual(res.messages, ["Some saved settings were not valid and were reset: %s." % field])
                if field != "interval_s":
                    self.assertEqual(res.settings.interval_s, 120)

    def test_keys_order_and_types(self):
        self.write({"keys": ["shift", "pgup"]})
        self.assertEqual(store.load(self.dir).settings.keys, ("pgup", "shift"))

    def test_unreadable(self):
        for content in (b"not json", b"[1, 2]", b"\xff\xfe\x00bad", b"{" + b" " * (70 * 1024) + b"}"):
            (self.dir / "settings.json").write_bytes(content)
            res = store.load(self.dir)
            self.assertEqual(res.settings, st.DEFAULTS)
            self.assertEqual(res.messages, [store.MSG_UNREADABLE])
            self.assertEqual((self.dir / "settings.json.bad").read_bytes(), content)

    def test_newer_and_older(self):
        self.write({"schema": 2, "interval_s": 90, "future_field": 1})
        res = store.load(self.dir)
        self.assertEqual(res.messages, [store.MSG_NEWER])
        self.assertEqual(res.settings.interval_s, 90)
        v1 = {"schema": 1, "keys": ["pgup", "pgdn"], "interval_s": 60, "variation_pct": 30,
              "only_when_away": True, "keep_system_awake": False, "stop_after_min": 0,
              "start_on_open": False, "window_x": None, "window_y": None}
        self.write(v1)
        res = store.load(self.dir)
        self.assertEqual(res.messages, [])
        self.assertEqual((res.settings.action, res.settings.mouse_distance_px, res.settings.mouse_back),
                         ("keys", 10, True))
        # an older version's choice is kept although the default is now on; the new option takes its default
        self.assertEqual((res.settings.keep_system_awake, res.settings.keep_screen_on), (False, False))
        self.assertEqual((st.DEFAULTS.keep_system_awake, st.DEFAULTS.keep_screen_on), (True, False))
        self.write({"schema": "x"})
        self.assertIn("schema", store.load(self.dir).messages[0])

    def test_missing_file(self):
        res = store.load(self.dir)
        self.assertFalse(res.found)
        self.assertEqual(res.settings, st.DEFAULTS)

    def test_atomic(self):
        s = st.update(st.DEFAULTS, interval_s=90)
        store.save(self.dir, s)
        self.assertEqual(store.load(self.dir).settings, s)
        self.assertFalse((self.dir / "settings.json.tmp").exists())
        before = (self.dir / "settings.json").read_bytes()
        with mock.patch("os.replace", side_effect=OSError(28, "No space left on device")):
            with self.assertRaises(OSError):
                store.save(self.dir, st.update(s, interval_s=300))
        self.assertEqual((self.dir / "settings.json").read_bytes(), before)
        self.assertFalse((self.dir / "settings.json.tmp").exists())
        round_trip = json.loads(before.decode("utf-8"))
        self.assertEqual(round_trip["schema"], 1)
        self.assertEqual(round_trip["keys"], ["pgup", "pgdn"])

    def test_unicode_and_fallback(self):
        root = self.dir / "工具" / "Awake Nudge"
        root.mkdir(parents=True)
        folder, moved = store.data_folder(root)
        self.assertFalse(moved)
        self.assertEqual(folder, root / "data")
        store.save(folder, st.DEFAULTS)
        self.assertEqual(store.load(folder).settings, st.DEFAULTS)
        ro = self.dir / "readonly"
        (ro / "data").mkdir(parents=True)
        os.chmod(ro / "data", stat.S_IREAD | stat.S_IEXEC)
        home = self.dir / "home"
        try:
            with mock.patch.dict(os.environ, {"HOME": str(home)}):
                if os.geteuid() == 0:
                    with mock.patch.object(store, "_writable", side_effect=lambda f: f != ro / "data"):
                        folder, moved = store.data_folder(ro)
                else:
                    folder, moved = store.data_folder(ro)
            self.assertTrue(moved)
            self.assertTrue(str(folder).endswith("AwakeNudge"))
        finally:
            os.chmod(ro / "data", stat.S_IRWXU)

    def test_writable_failure(self):
        target = self.dir / "file"
        target.write_text("x")
        self.assertFalse(store._writable(target / "sub"))

    def test_crash_file(self):
        path = store.write_crash(self.dir, "Traceback\nError")
        self.assertEqual(Path(path).read_text(encoding="utf-8"), "Traceback\nError")
        blocker = self.dir / "blocker"
        blocker.write_text("x")
        self.assertIsNone(store.write_crash(blocker / "sub", "x"))

    def test_package_root(self):
        self.assertTrue((store.package_root() / "app" / "awakenudge" / "store.py").exists())


if __name__ == "__main__":
    unittest.main()
