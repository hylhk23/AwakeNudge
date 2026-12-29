"""GUI tests: what the window draws. Needs Tk and a display (Xvfb on Linux)."""

import os
import shutil
import tempfile
import subprocess
import sys
import unittest

from unittest import mock

from helpers import make, st

try:
    import tkinter as tk
    from awakenudge.gui import app as gui_app
    from awakenudge.gui import helptext, windows, widgets
    from awakenudge.gui.fieldguard import wheel_direction
    HAVE_TK = bool(os.environ.get("DISPLAY")) or os.name == "nt"
except ImportError:  # pragma: no cover - Python without Tk
    HAVE_TK = False

from awakenudge import store
from awakenudge.version import __version__
from awakenudge.engine import texts


class GuiBase(unittest.TestCase):
    """Builds the real window with the fake platform; no tests of its own."""

    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.saved = []

    def tearDown(self):
        self.destroy_root()
        shutil.rmtree(self.folder, ignore_errors=True)

    def destroy_root(self):
        try:
            self.app.closed = True
            for after_id in self.root.tk.splitlist(self.root.tk.call("after", "info")):
                self.root.after_cancel(after_id)
            self.root.destroy()
        except (tk.TclError, AttributeError):
            pass

    def build(self, settings=None, **pkw):
        self.clock, self.p, self.svc = make(settings or st.DEFAULTS, **pkw)
        self.root = tk.Tk()

        def saver(folder, s):
            self.saved.append(s)
            store.save(folder, s)
        self.app = gui_app.App(self.root, self.p, self.svc, self.folder, saver=saver)
        self.root.update()
        return self.app

    def step(self, until=None):
        deadline = self.svc.process()
        if until is not None:
            self.clock.t = until
        elif deadline is not None:
            self.clock.t = max(self.clock.t, deadline)
        self.svc.process()
        self.app.refresh()
        self.root.update()

    def text(self, widget):
        return widget.cget("text")


@unittest.skipUnless(HAVE_TK, "Tk and a display are needed")
class GuiTests(GuiBase):
    def test_states_and_events(self):
        app = self.build(st.update(st.DEFAULTS, stop_after_min=5))
        self.assertEqual(self.text(app.state_lbl), "Stopped")
        self.assertEqual(self.text(app.next_lbl), "Next nudge in: —")
        self.assertEqual(self.text(app.last_lbl), "Last: —")
        self.assertEqual(app.activity_text(), "No activity yet.")
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertTrue(self.text(app.state_lbl).startswith("Running – stops at "))
        self.assertRegex(self.text(app.next_lbl), r"^Next nudge in: \d:\d\d$")
        self.assertEqual(self.text(app.start_btn), "Stop")
        self.assertRegex(app.activity_text(), r"^\d\d:\d\d:\d\d\tStarted \(keys, 60 s ± 30%\)$")
        self.step()
        self.assertRegex(self.text(app.last_lbl), r"^Last: Page (Up|Down) at \d\d:\d\d:\d\d$")
        self.assertEqual(self.text(app.counts_lbl), "Nudged 1 · Skipped 0 ·")
        self.assertEqual(self.text(app.blocked_lbl), "Blocked 0")
        self.p.user_input(self.svc.runner.ref + 3)
        self.step()
        self.assertRegex(self.text(app.last_lbl), r"^Last: skipped at \d\d:\d\d:\d\d \(you were active\)$")
        self.p.block_input = True
        self.step()
        self.assertEqual(self.text(app.blocked_lbl), "Blocked 1")
        self.assertIn(str(app.warn_img), str(app.blocked_lbl.cget("image")))
        self.assertTrue(app.activity_text().endswith(texts.BLOCKED["keys", "no_effect"]))
        self.assertIn("warn", app.activity.tag_names("end-2c"))
        self.p.block_input = False
        self.p.locked = True
        self.step()
        self.assertEqual(self.text(app.state_lbl), "Paused – the computer is locked")
        self.step(until=self.clock.now() + 400)
        self.assertEqual(self.text(app.state_lbl), "Stopped after 5 minutes, as set")
        self.assertEqual(self.text(app.start_btn), "Start")
        self.assertTrue(app.activity_text().endswith("Stopped after 5 minutes, as set."))

    def test_mouse_events(self):
        app = self.build(st.update(st.DEFAULTS, action="mouse"))
        app.nudge_now()
        self.step(until=self.clock.now())
        self.assertRegex(self.text(app.last_lbl), r"^Last: mouse \d+ px and back at ")
        self.assertRegex(app.activity_text(), r"Moved the mouse \d+ px and back$")
        app._set("mouse_back", False)
        app.nudge_now()
        self.step(until=self.clock.now())
        self.assertRegex(app.activity_text(), r"Moved the mouse \d+ px$")
        self.p.user_moves_at_step = self.p.moves_done + 2
        app.nudge_now()
        self.step(until=self.clock.now())
        self.assertTrue(app.activity_text().endswith("; stopped because you moved the mouse."))
        self.assertIn("(you moved the mouse)", self.text(app.last_lbl))

    def test_hints(self):
        app = self.build()
        cases = [((60, 30), "1 min; each wait is 42–78 seconds."), ((150, 0), "2 min 30 s; each wait is exactly 150 seconds."),
                 ((45, 50), "45 s; each wait is 22–68 seconds."), ((3600, 50), "60 min; each wait is 1800–5400 seconds.")]
        for (t, v), text in cases:
            app._set("interval_s", t)
            app._set("variation_pct", v)
            self.assertEqual(self.text(app.timing_note.label), text)
        for d, back, text in ((1, True, "The pointer moves 1 pixel in a random direction, then back."),
                              (10, True, "The pointer moves 1–10 pixels in a random direction, then back."),
                              (100, False, "The pointer moves 1–100 pixels in a random direction and stays there.")):
            app._set("mouse_distance_px", d)
            app._set("mouse_back", back)
            self.assertEqual(self.text(app.mouse_note.label), text)

    def test_clamping(self):
        app = self.build()
        box = app.boxes["interval_s"]
        box.var.set("5000")
        box.commit()
        self.assertEqual(box.var.get(), "3600")
        self.assertEqual(self.text(app.timing_note.label), "Interval must be 10–3600 seconds; set to 3600.")
        self.assertIn(str(app.warn_img), str(app.timing_note.label.cget("image")))
        self.assertEqual(app.settings.interval_s, 3600)
        app.timing_note.restore()
        self.assertEqual(self.text(app.timing_note.label), "60 min; each wait is 2520–4680 seconds.")
        box.var.set("abc")
        box.commit()
        self.assertEqual(box.var.get(), "3600")
        box = app.boxes["stop_after_min"]
        box.var.set("-4")
        box.commit()
        self.assertEqual(app.settings.stop_after_min, 0)
        self.assertTrue(app.activity_text().endswith("Stop after must be 0–1440 minutes; set to 0."))
        box = app.boxes["mouse_distance_px"]
        box.var.set("0")
        box.commit()
        self.assertEqual(self.text(app.mouse_note.label), "Distance must be 1–100 pixels; set to 1.")
        box = app.boxes["variation_pct"]
        box.var.set("99")
        box.commit()
        self.assertEqual(self.text(app.timing_note.label), "Random variation must be 0–50 %; set to 50.")
        self.assertEqual(self.saved[-1].variation_pct, 50)

    def test_last_key(self):
        app = self.build(st.update(st.DEFAULTS, keys=["pgdn"]))
        app.key_vars["pgdn"].set(False)
        app._on_key("pgdn")
        self.assertTrue(app.key_vars["pgdn"].get())
        self.assertEqual(self.text(app.keys_note.label), "Tick at least one key.")
        self.assertEqual(app.settings.keys, ("pgdn",))
        app.key_vars["f15"].set(True)
        app._on_key("f15")
        self.assertEqual(app.settings.keys, ("pgdn", "f15"))

    def assert_outline_drawn(self, container):
        """Read the drawn pixels: the outline colour must be at the box's left and top edges."""
        grabber = shutil.which("import")
        if not grabber or not sys.platform.startswith("linux"):
            return   # the colour check above still runs
        self.root.update()
        w, h = container.winfo_width(), container.winfo_height()
        raw = subprocess.run([grabber, "-window", hex(container.winfo_id()), "-depth", "8", "rgb:-"],
                             capture_output=True, timeout=30, check=True).stdout
        self.assertEqual(len(raw), w * h * 3)
        want = tuple(int(widgets.COLORS["outline"][i:i + 2], 16) for i in (1, 3, 5))

        def pixel(x, y):
            i = (y * w + x) * 3
            return tuple(raw[i:i + 3])
        for x, y in ((0, h // 2), (1, h // 2), (w // 2, 0), (w // 2, 1), (w - 1, h // 2), (w // 2, h - 1)):
            self.assertEqual(pixel(x, y), want, (x, y))
        self.assertNotEqual(pixel(w // 2, h // 2), want)   # inside the box is not outline

    def wheel(self, widget, up=True):
        widget.event_generate("<Button-4>" if up else "<Button-5>")
        self.root.update()

    def test_click_to_change(self):
        self.check_click_to_change(self.build())

    def test_click_to_change_needs_the_guard(self):
        """With the guard switched off the same check fails, so the test really tests the guard."""
        from awakenudge.gui import fieldguard
        with mock.patch.object(fieldguard.FieldGuard, "register", lambda self, field: None), \
                mock.patch.object(fieldguard.FieldGuard, "__init__",
                                  lambda self, root: setattr(self, "armed", None) or setattr(self, "fields", [])):
            app = self.build()
            with self.assertRaises(AssertionError):
                self.check_click_to_change(app)

    def check_click_to_change(self, app):
        box = app.boxes["interval_s"]
        self.wheel(box.widget)
        self.assertEqual(box.var.get(), "60")
        self.assertIsNone(app.guard.armed)
        box.widget.event_generate("<Button-1>", x=5, y=5)
        self.root.update()
        self.assertIs(app.guard.armed, box)
        self.assertEqual(str(box.widget.cget("font")), str(app.fonts["bold"]))
        self.assertEqual(box.container.cget("bg").upper(), widgets.COLORS["outline"])
        self.assert_outline_drawn(box.container)
        self.wheel(box.widget)
        self.assertEqual(box.var.get(), "65")
        self.wheel(box.widget, up=False)
        self.wheel(box.widget, up=False)
        self.assertEqual(box.var.get(), "55")
        self.assertEqual(app.settings.interval_s, 55)
        other = app.boxes["variation_pct"]
        self.wheel(other.widget)
        self.assertEqual(other.var.get(), "30")
        app.state_lbl.event_generate("<Button-1>", x=2, y=2)
        self.root.update()
        self.assertIsNone(app.guard.armed)
        self.assertEqual(box.container.cget("bg"), app.bg)
        # the keyboard still changes a focused box without a click
        other.widget.focus_force()
        self.root.update()
        other.widget.event_generate("<Up>")
        self.root.update()
        other.commit()
        self.assertEqual(other.var.get(), "35")
        # the activity list is not a field
        self.assertIsNone(app.guard._field_of(app.activity))
        # disabled box cannot be armed
        dist = app.boxes["mouse_distance_px"]
        dist.widget.event_generate("<Button-1>", x=5, y=5)
        self.root.update()
        self.assertIsNone(app.guard.armed)
        # focus leaving the armed box disarms it
        app.guard.arm(box)
        app.guard._on_focus_out(box)
        self.assertIsNone(app.guard.armed)

    def test_wheel_direction(self):
        class E(object):
            def __init__(self, num=None, delta=0):
                self.num, self.delta = num, delta
        self.assertEqual(wheel_direction(E(num=4)), 1)
        self.assertEqual(wheel_direction(E(num=5)), -1)
        self.assertEqual(wheel_direction(E(delta=120)), 1)
        self.assertEqual(wheel_direction(E(delta=-120)), -1)
        self.assertEqual(wheel_direction(E(delta=0)), 0)

    def test_keyboard(self):
        app = self.build()
        self.root.event_generate("<F5>")
        self.root.update()
        self.svc.process()
        self.assertEqual(self.svc.snapshot()["state"], "running")
        self.root.event_generate("<F6>")
        self.root.update()
        self.svc.process()
        self.assertEqual(self.svc.snapshot()["nudged"], 1)
        app.toggle_run()
        self.svc.process()
        self.assertEqual(self.svc.snapshot()["state"], "stopped")
        # disabled section is skipped by Tab
        takes = self.root.tk.call("ttk::takefocus", str(app.boxes["mouse_distance_px"].widget))
        self.assertEqual(str(takes), "0")
        self.assertEqual(str(self.root.tk.call("ttk::takefocus", str(app.key_checks["pgup"]))), "1")
        self.assertEqual(app._focus(app.key_checks["pgup"]), "break")
        with mock.patch.object(windows, "show_text_window") as show:
            self.root.event_generate("<F1>")
            self.root.update()
            show.assert_called_once()

    def test_close(self):
        app = self.build(st.update(st.DEFAULTS, keep_system_awake=True))
        app.toggle_run()
        self.svc.process()

        class Win(object):
            def grab_set(self):
                pass
        with mock.patch.object(windows, "ask_stop_and_exit", return_value=(Win(), {"stop": False})), \
                mock.patch.object(self.root, "wait_window"):
            app.request_close()
        self.assertFalse(app.closed)
        self.assertTrue(self.p.awake_requested)
        with mock.patch.object(windows, "ask_stop_and_exit", return_value=(Win(), {"stop": True})), \
                mock.patch.object(self.root, "wait_window"):
            app.request_close()
        self.assertTrue(app.closed)
        self.assertFalse(self.p.awake_requested)

    def test_stop_dialog(self):
        self.build()
        for key, expected in (("<Escape>", False), ("<Return>", True)):
            win, result = windows.ask_stop_and_exit(self.root, self.app.fonts)
            result["stop"] = not expected
            win.focus_force()
            self.root.update()
            win.event_generate(key)
            self.root.update()
            self.assertEqual(result["stop"], expected, key)
            self.assertFalse(win.winfo_exists())
        win, result = windows.ask_stop_and_exit(self.root, self.app.fonts)
        buttons = [w for w in win.winfo_children()[1].winfo_children() if w.winfo_class() == "TButton"]
        self.assertEqual([b.cget("text") for b in buttons], ["Stop and exit", "Cancel"])
        buttons[1].invoke()
        self.assertFalse(result["stop"])

    def test_position(self):
        app = self.build(st.update(st.DEFAULTS, window_x=5000, window_y=5000))
        self.root.update()
        self.assertLess(self.root.winfo_x(), 2000)
        self.destroy_root()
        app = self.build(st.update(st.DEFAULTS, window_x=100, window_y=80))
        self.root.update()
        self.assertEqual(self.root.geometry().split("+")[1:], ["100", "80"])
        app._save_position()
        self.assertEqual((app.settings.window_x, app.settings.window_y), (self.root.winfo_x(), self.root.winfo_y()))

    def test_action_switch(self):
        app = self.build()
        self.assertIn("disabled", app.boxes["mouse_distance_px"].widget.state())
        self.assertNotIn("disabled", app.key_checks["pgup"].state())
        self.assertEqual(str(app.keys_note.label.cget("foreground")), widgets.COLORS["note"])
        app.action_var.set("mouse")
        app._on_action()
        self.assertEqual(app.settings.action, "mouse")
        self.assertEqual(self.saved[-1].action, "mouse")
        self.assertIn("disabled", app.key_checks["pgup"].state())
        self.assertNotIn("disabled", app.boxes["mouse_distance_px"].widget.state())
        self.assertEqual(str(app.keys_note.label.cget("foreground")), widgets.COLORS["disabled"])
        self.assertEqual(app.keys_frame.cget("style"), "Disabled.TLabelframe")
        self.assertEqual(app.settings.keys, ("pgup", "pgdn"))
        app.guard.arm(app.boxes["mouse_distance_px"])
        app.action_var.set("keys")
        app._on_action()
        self.assertIsNone(app.guard.armed)

    def test_layout_size(self):
        self.build()
        self.root.update()
        w, h = self.root.winfo_width(), self.root.winfo_height()
        self.assertTrue(680 <= w <= 820 and 500 <= h <= 640, (w, h))

    def test_windows(self):
        self.build()
        win, text = self.app.show_about()
        body = text.get("1.0", "end")
        for part in ("Awake Nudge", "Version " + __version__, "Neo Time Consulting", "software.4u.hk",
                     "winapp@office.4u.hk", "Disclaimer", "Privacy", "Copyright © 2026 Neo Time Consulting.",
                     "Third-party notices", self.folder):
            self.assertIn(part, body)
        self.assertTrue(text.tag_ranges("link_mail"))
        win.destroy()
        self.app.show_help()
        self.root.update()
        helps = [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel) and w.title() == "Awake Nudge Help"]
        self.assertEqual(len(helps), 1)
        body = [c for c in helps[0].winfo_children() if isinstance(c, tk.Text)][0]
        text = body.get("1.0", "end")
        self.assertIn("Windows+L", text)
        heading_line = text.split("\n").index("ACTION") + 1
        self.assertIn("h", body.tag_names("%d.0" % heading_line))
        self.assertNotIn("h", body.tag_names("%d.0" % (heading_line + 2)))
        self.app.show_command_line()
        self.root.update()

    def test_save_failure_and_error_report(self):
        app = self.build()

        def failing(folder, s):
            raise OSError(13, "Access is denied")
        app.saver = failing
        app._set("interval_s", 90)
        self.assertTrue(app.activity_text().endswith("Settings could not be saved: Access is denied"))
        self.svc.error = "Traceback\nRuntimeError: x"
        with mock.patch.object(gui_app.messagebox, "showerror") as show:
            app.refresh()
            show.assert_called_once()
        self.assertTrue(os.path.exists(os.path.join(self.folder, "crash.txt")))

    def test_start_on_open_and_messages(self):
        clock, p, svc = make(st.update(st.DEFAULTS, start_on_open=True))
        self.clock, self.p, self.svc = clock, p, svc
        self.root = tk.Tk()
        with mock.patch.object(gui_app.messagebox, "showwarning") as warn:
            self.app = gui_app.App(self.root, p, svc, self.folder, loaded_messages=["Test message"])
            self.root.after(350, lambda: None)
            self.root.update()
            self.root.after(400)
            self.root.update()
        svc.process()
        self.assertEqual(svc.snapshot()["state"], "running")
        self.assertTrue(warn.called)

    def test_activity_limit_and_tooltip(self):
        app = self.build()
        for i in range(60):
            app._activity_local("line %d" % i)
        self.assertEqual(app.activity_rows, 50)
        self.assertTrue(app.activity_text().split("\n")[0].endswith("line 10"))
        tip = widgets.Tooltip(app.check_away, "tip")
        tip._show()
        self.assertIsNotNone(tip.tip)
        tip._hide()
        self.assertIsNone(tip.tip)
        tip._schedule()
        tip._cancel()


class PureGuiPieces(unittest.TestCase):
    def test_warning_mask(self):
        if not HAVE_TK:
            self.skipTest("Tk needed for import")
        mask = widgets.warning_mask(12)
        self.assertIn((6, 1), mask)          # apex
        self.assertIn((6, 6), mask)          # exclamation bar
        self.assertNotIn((0, 0), mask)       # corners empty
        self.assertNotIn((11, 0), mask)
        big = widgets.warning_mask(18)
        self.assertGreater(len(big), len(mask))



@unittest.skipUnless(HAVE_TK, "Tk and a display are needed")
class Release011Tests(GuiBase):
    """Test once in the Action section, Help covering every control, state shown outside the window."""

    def test_test_once_placement(self):
        app = self.build()
        self.assertEqual(app.test_btn.cget("text"), "Test once")
        self.assertEqual(int(str(app.test_btn.cget("underline"))), 1)
        action = app.radio_keys.master
        self.assertIs(app.test_btn.master, action)
        self.assertEqual(app.test_note.cget("text"), gui_app.TEST_NOTE)
        texts = []

        def walk(w):
            for c in w.winfo_children():
                if c.winfo_class() == "TButton":
                    texts.append(c.cget("text"))
                walk(c)
        walk(self.root)
        self.assertNotIn("Nudge now", texts)
        self.assertEqual(sorted(texts), ["Start", "Test once"])
        self.assertEqual(app.file_menu.entrycget(1, "label"), "Test once")
        self.root.event_generate("<Alt-e>")
        self.root.update()
        self.svc.process()
        self.assertEqual(self.svc.snapshot()["nudged"], 1)

    def test_help_covers_every_control(self):
        app = self.build()
        found = set()

        def walk(w):
            for c in w.winfo_children():
                cls = c.winfo_class()
                if cls in ("TCheckbutton", "TRadiobutton", "TButton", "TLabelframe"):
                    found.add(str(c.cget("text")))
                if cls == "TLabel" and str(c.cget("text")).endswith(")") and c.master.winfo_class() == "TLabelframe":
                    found.add(str(c.cget("text")))
                walk(c)
        walk(self.root)
        for menu in (app.file_menu, self.root.nametowidget(self.root.cget("menu")).nametowidget(
                self.root.nametowidget(self.root.cget("menu")).entrycget(2, "menu"))):
            for i in range(menu.index("end") + 1):
                if menu.type(i) == "command":
                    found.add(menu.entrycget(i, "label").rstrip("…"))
        found.discard("Stop")
        self.assertGreaterEqual(len(found), 25)
        # section titles appear as upper-case headings in the Help text
        missing = sorted(label for label in found
                         if label not in helptext.HELP and label.upper() not in helptext.HELP)
        self.assertEqual(missing, [], "controls missing from the Help text")
        for field in st.FIELDS:
            self.assertIn(field, helptext.FIELD_LABELS, "setting without a help entry")
            for label in helptext.FIELD_LABELS[field] or ():
                self.assertIn(label, found | {"Page Up", "Page Down", "F15", "Shift"})
                self.assertIn(label, helptext.HELP)

    def test_title_and_taskbar_badge(self):
        app = self.build()
        self.assertEqual(self.root.title(), "Awake Nudge (%s)" % __version__ + "")
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertEqual(self.root.title(), "Awake Nudge (%s)" % __version__ + " – Running")
        self.assertEqual(self.p.badge, ("status_running.ico", "Running"))
        self.p.block_input = True
        self.step()
        self.assertEqual(self.root.title(), "Awake Nudge (%s)" % __version__ + " – Running, last nudge blocked")
        self.assertEqual(self.p.badge, ("status_blocked.ico", "Running, last nudge blocked"))
        self.p.block_input = False
        self.p.locked = True
        self.step()
        self.assertEqual(self.p.badge[0], "status_paused.ico")
        self.assertTrue(self.root.title().endswith("– Paused"))
        self.p.locked = False
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertEqual(self.root.title(), "Awake Nudge (%s)" % __version__ + "")
        self.assertEqual(self.p.badge, (None, ""))
        for name in ("status_running.ico", "status_blocked.ico", "status_paused.ico"):
            self.assertTrue((store.package_root() / "app" / "awakenudge" / "assets" / name).exists())
        calls = [c for c in self.p.calls if c.name == "badge"]
        self.assertEqual(len(calls), 4)       # only on change

    def test_badge_retried_when_refused(self):
        app = self.build()
        self.p.set_taskbar_badge = lambda hwnd, path, text: False
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertEqual(app.shown_badge, "none")
        with mock.patch.object(self.root, "wm_frame", side_effect=tk.TclError("no frame")):
            self.assertIsNone(app.window_handle())
        with mock.patch.object(app, "window_handle", return_value=None):
            app._show_state_outside(self.svc.snapshot())
        self.assertEqual(app.shown_badge, "none")


@unittest.skipUnless(HAVE_TK, "Tk and a display are needed")
class Release012Tests(GuiBase):
    """Sleep request line, Keep the screen on, and the spacing of the counts line."""

    def test_sleep_request_line(self):
        app = self.build(st.update(st.DEFAULTS, keep_system_awake=False))
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: off")
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: off")
        self.p.block_input = True
        self.step()
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: off")
        self.step()
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: on, because nudges are blocked")
        self.assertTrue(app.activity_text().endswith(texts.FALLBACK_ON))
        self.assertTrue(app.sleep_lbl.winfo_ismapped())
        self.assertLessEqual(app.sleep_lbl.winfo_reqwidth(), app.sleep_lbl.master.winfo_width() - 20)   # not cut off
        self.p.block_input = False
        self.step()
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: off")

    def test_refused_is_a_warning(self):
        app = self.build()
        self.p.refuse_awake = True
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: refused by Windows")
        self.assertEqual(app.sleep_lbl.cget("style"), "Warn.TLabel")
        self.assertIn(str(app.warn_img), str(app.sleep_lbl.cget("image")))      # not by colour alone
        self.p.refuse_awake = False
        self.step()
        self.assertEqual((self.text(app.sleep_lbl), app.sleep_lbl.cget("style")), ("Sleep request: on", "TLabel"))

    def test_options(self):
        app = self.build()
        self.assertTrue(app.sleep_var.get())
        self.assertFalse(app.screen_var.get())
        app.check_screen.invoke()
        self.assertTrue(self.saved[-1].keep_screen_on)
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertTrue(self.p.screen_requested)
        self.assertEqual(self.text(app.sleep_lbl), "Sleep request: on, and the screen stays on")
        app.check_screen.invoke()
        app.check_sleep.invoke()
        self.svc.process()
        self.assertEqual((self.p.awake_requested, self.p.screen_requested), (False, False))
        self.assertEqual(self.saved[-1].keep_system_awake, False)

    def test_counts_line_has_no_double_gap(self):
        app = self.build()
        self.assertFalse(self.text(app.counts_lbl).endswith(" "))
        app.toggle_run()
        self.step(until=self.clock.now())
        self.assertFalse(self.text(app.counts_lbl).endswith(" "))
        gap = app.blocked_lbl.winfo_x() - (app.counts_lbl.winfo_x() + app.counts_lbl.winfo_width())
        space = app.fonts["normal"].measure(" ")
        self.assertLessEqual(abs(gap - space), 1)

    def test_every_blocked_text_fits_the_list(self):
        app = self.build()
        for text in texts.BLOCKED.values():
            app._activity_local(text, warn=True)
        self.assertEqual(app.activity_rows, len(texts.BLOCKED))


if __name__ == "__main__":
    unittest.main()
