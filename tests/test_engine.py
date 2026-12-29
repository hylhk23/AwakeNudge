"""Engine tests: timing, keys, activity rule, lock, run control, snapshot, sleep request."""

import random
import threading
import unittest

from helpers import kinds, make, simulate, st

from awakenudge.engine import keys as keycat
from awakenudge.engine import schedule, texts
from awakenudge.engine.runner import Runner


class TimingTests(unittest.TestCase):
    def test_waits_in_range(self):
        rng = random.Random(11)
        for t in (10, 60, 3600):
            for v in (0, 30, 50):
                lo, hi = t * (1 - v / 100.0), t * (1 + v / 100.0)
                for _ in range(10000):
                    w = schedule.next_wait(rng, t, v)
                    self.assertGreaterEqual(w, max(5.0, round(lo, 1) - 0.05))
                    self.assertLessEqual(w, round(hi, 1) + 0.05)
                    self.assertGreaterEqual(w, 5.0)
                    self.assertAlmostEqual(w, round(w, 1), places=9)

    def test_uniform_spread(self):
        rng = random.Random(12)
        t, v = 60, 30
        draws = [schedule.next_wait(rng, t, v) for _ in range(10000)]
        self.assertAlmostEqual(sum(draws) / len(draws), t, delta=0.6)
        lo, hi = 42.0, 78.0
        bins = [0] * 10
        for w in draws:
            bins[min(9, int((w - lo) / (hi - lo) * 10))] += 1
        for count in bins:
            self.assertAlmostEqual(count / 10000.0, 0.10, delta=0.015)

    def test_no_variation(self):
        rng = random.Random(1)
        self.assertEqual({schedule.next_wait(rng, 60, 0) for _ in range(100)}, {60.0})

    def test_changes_apply_from_next_wait(self):
        clock, p, svc = make()
        svc.start()
        svc.process()
        due_before = svc.runner.due
        svc.update_settings(st.update(svc.settings, interval_s=600, variation_pct=0))
        svc.process()
        self.assertEqual(svc.runner.due, due_before)
        clock.t = due_before
        svc.process()
        self.assertAlmostEqual(svc.runner.due - svc.runner.ref, 600.0)
        svc.update_settings(st.update(svc.settings, action="mouse"))
        clock.t = svc.runner.due
        svc.process()
        self.assertEqual(kinds(svc.snapshot())[-1], "moved")

    def test_hints_and_formats(self):
        self.assertEqual(schedule.timing_hint(60, 30), "1 min; each wait is 42–78 seconds.")
        self.assertEqual(schedule.timing_hint(150, 0), "2 min 30 s; each wait is exactly 150 seconds.")
        self.assertEqual(schedule.timing_hint(45, 50), "45 s; each wait is 22–68 seconds.")
        self.assertEqual(schedule.timing_hint(3600, 50), "60 min; each wait is 1800–5400 seconds.")
        self.assertEqual(schedule.timing_hint(10, 50), "10 s; each wait is 5–15 seconds.")
        self.assertEqual(schedule.range_text(60, 30), "every 60 s ± 30% (42–78 s)")
        self.assertEqual(schedule.range_text(60, 0), "every 60 s")
        self.assertEqual(schedule.mm_ss(67.4), "1:07")
        self.assertEqual(schedule.mm_ss(-3), "0:00")


class KeyTests(unittest.TestCase):
    def test_all_subsets_uniform(self):
        rng = random.Random(21)
        ids = keycat.ORDER
        for mask in range(1, 16):
            subset = tuple(k for i, k in enumerate(ids) if mask & (1 << i))
            counts = dict.fromkeys(subset, 0)
            for _ in range(10000):
                k = schedule.pick_key(rng, subset)
                self.assertIn(k, subset)
                counts[k] += 1
            for k in subset:
                self.assertAlmostEqual(counts[k] / 10000.0, 1.0 / len(subset), delta=0.02)

    def test_last_key_refused(self):
        with self.assertRaises(st.SettingError) as cm:
            st.update(st.DEFAULTS, keys=[])
        self.assertEqual(str(cm.exception), "Tick at least one key.")

    def test_modifier_held(self):
        clock, p, svc = make(st.update(st.DEFAULTS, only_when_away=False))
        svc.start()
        svc.process()
        p.modifiers_held = True
        due = svc.runner.due
        for i in range(5):
            clock.t = svc.runner.next_deadline()
            svc.process()
            self.assertAlmostEqual(svc.runner.due, due + 2.0 * (i + 1))
            self.assertEqual([c.name for c in p.calls if c.name == "press"], [])
        clock.t = svc.runner.next_deadline()
        svc.process()
        self.assertEqual(svc.snapshot()["events"][-1]["text"], "Skipped (a key was held down)")
        # released on the 3rd check: presses
        clock2, p2, svc2 = make(st.update(st.DEFAULTS, only_when_away=False))
        svc2.start()
        svc2.process()
        p2.modifiers_held = True
        for i in range(2):
            clock2.t = svc2.runner.next_deadline()
            svc2.process()
        p2.modifiers_held = False
        clock2.t = svc2.runner.next_deadline()
        svc2.process()
        self.assertEqual(kinds(svc2.snapshot())[-1], "pressed")

    def test_press_uses_extended_flag(self):
        clock, p, svc = make(st.update(st.DEFAULTS, keys=["pgdn"]))
        svc.start()
        svc.process()
        clock.t = svc.runner.due
        svc.process()
        press = [c for c in p.calls if c.name == "press"][0]
        self.assertEqual(press.args, (0x22, True))
        clock2, p2, svc2 = make(st.update(st.DEFAULTS, keys=["f15"]))
        svc2.start()
        svc2.process()
        clock2.t = svc2.runner.due
        svc2.process()
        self.assertEqual([c for c in p2.calls if c.name == "press"][0].args, (0x7E, False))


class ActivityTests(unittest.TestCase):
    def setUp(self):
        self.clock, self.p, self.svc = make()
        self.svc.start()
        self.svc.process()

    def test_no_input_nudges(self):
        self.clock.t = self.svc.runner.due
        self.svc.process()
        self.assertEqual(kinds(self.svc.snapshot())[-1], "pressed")

    def test_input_early_skips(self):
        r = self.svc.runner
        start = r.ref
        self.p.user_input(start + 5.0)
        self.clock.t = r.due
        self.svc.process()
        snap = self.svc.snapshot()
        self.assertEqual(snap["events"][-1]["text"], "Skipped (you were active)")
        self.assertAlmostEqual(r.ref, start + 5.0)
        self.assertAlmostEqual(r.due, r.ref + r.wait)
        # no further input: the next due time nudges (no second skip)
        self.clock.t = r.due
        self.svc.process()
        self.assertEqual(kinds(self.svc.snapshot())[-1], "pressed")

    def test_input_long_ago_presses_now(self):
        # idle large but below gap - 1: with a short new wait it presses now
        clock, p, svc = make(st.update(st.DEFAULTS, interval_s=10, variation_pct=0))
        svc.start()
        svc.process()
        r = svc.runner
        p.user_input(r.ref + 0.5)          # idle at due = 9.5; gap 10; wait 10 -> 9.5 >= 9 -> press
        clock.t = r.due
        svc.process()
        self.assertEqual(kinds(svc.snapshot())[-1], "pressed")

    def test_boundary(self):
        clock, p, svc = make(st.update(st.DEFAULTS, interval_s=60, variation_pct=0))
        svc.start()
        svc.process()
        r = svc.runner
        p.user_input(r.ref + 1.0)          # idle 59 at due; 59 + 1 = 60 = gap -> not active -> press
        clock.t = r.due
        svc.process()
        self.assertEqual(kinds(svc.snapshot())[-1], "pressed")

    def test_option_off(self):
        clock, p, svc = make(st.update(st.DEFAULTS, only_when_away=False))
        svc.start()
        svc.process()
        p.user_input(svc.runner.due - 0.5)
        clock.t = svc.runner.due
        svc.process()
        self.assertEqual(kinds(svc.snapshot())[-1], "pressed")

    def test_idle_unknown(self):
        self.p.idle_seconds = lambda: None
        self.clock.t = self.svc.runner.due
        self.svc.process()
        self.assertEqual(kinds(self.svc.snapshot())[-1], "pressed")

    def test_blocked_by_idle_check(self):
        self.p.block_input = True
        self.clock.t = self.svc.runner.due
        self.svc.process()
        snap = self.svc.snapshot()
        self.assertEqual(snap["events"][-1]["text"], texts.BLOCKED["keys", "no_effect"])
        self.assertTrue(snap["events"][-1]["warn"])
        self.assertEqual((snap["nudged"], snap["blocked"]), (0, 1))
        self.assertEqual(snap["state"], "running")

    def test_sendinput_failure(self):
        self.p.send_returns_zero = True
        self.clock.t = self.svc.runner.due
        self.svc.process()
        self.assertEqual(self.svc.snapshot()["blocked"], 1)
        self.assertEqual(self.svc.snapshot()["events"][-1]["text"], texts.BLOCKED["keys", "refused"])


class LockAndRunTests(unittest.TestCase):
    def test_pause_resume(self):
        clock, p, svc = make(st.update(st.DEFAULTS, stop_after_min=10))
        svc.start()
        svc.process()
        p.locked = True
        clock.t = svc.runner.due
        svc.process()
        snap = svc.snapshot()
        self.assertEqual(snap["state"], "paused_locked")
        self.assertEqual(snap["events"][-1]["text"], "Paused – the computer is locked.")
        clock.t += 2.0
        svc.process()
        self.assertEqual(svc.snapshot()["state"], "paused_locked")
        p.locked = False
        clock.t += 2.0
        svc.process()
        r = svc.runner
        self.assertEqual(r.state, "running")
        self.assertEqual(svc.snapshot()["events"][-1]["text"], "Resumed")
        self.assertAlmostEqual(r.ref, clock.now())
        self.assertEqual([c.name for c in p.calls if c.name == "press"], [])
        # paused time counts toward Stop after
        self.assertAlmostEqual(r.end_time, r.start_time + 600.0)

    def test_transitions(self):
        clock, p, svc = make(st.update(st.DEFAULTS, stop_after_min=1))
        svc.stop()
        svc.process()
        self.assertEqual(svc.snapshot()["state"], "stopped")
        svc.start()
        svc.start()
        svc.process()
        self.assertEqual(kinds(svc.snapshot()).count("started"), 1)
        p.locked = True
        clock.t = svc.runner.due
        svc.process()
        svc.stop()
        svc.process()
        self.assertEqual(svc.snapshot()["state"], "stopped")
        svc.start()
        svc.process()
        p.locked = False
        clock.t += 61
        svc.process()
        snap = svc.snapshot()
        self.assertEqual(snap["state"], "stopped")
        self.assertEqual(snap["stop_reason"], "time_limit")
        self.assertEqual(snap["events"][-1]["text"], "Stopped after 1 minutes, as set.")

    def test_stop_after(self):
        clock, p, svc = make(st.update(st.DEFAULTS, stop_after_min=30))
        svc.start()
        svc.process()
        start = svc.runner.start_time
        self.assertAlmostEqual(svc.runner.end_time, start + 1800)
        clock.t += 300
        svc.update_settings(st.update(svc.settings, stop_after_min=10))
        svc.process()
        self.assertAlmostEqual(svc.runner.end_time, start + 600)
        svc.update_settings(st.update(svc.settings, stop_after_min=0))
        svc.process()
        self.assertIsNone(svc.runner.end_time)
        svc.update_settings(st.update(svc.settings, stop_after_min=1))
        svc.process()
        self.assertEqual(svc.snapshot()["state"], "stopped")

    def test_snapshot(self):
        clock, p, svc = make(st.update(st.DEFAULTS, interval_s=10, variation_pct=0, only_when_away=False,
                                       stop_after_min=60))
        svc.start()
        snap = simulate(svc, clock, p, clock.now() + 10 * 60)
        self.assertEqual(snap["action"], "keys")
        self.assertEqual(len(snap["events"]), 50)
        self.assertEqual(snap["events"][-1]["seq"], snap["seq"])
        self.assertGreater(snap["nudged"], 50)
        self.assertIsNotNone(snap["next_in_s"])
        self.assertAlmostEqual(snap["ends_in_s"], 3000.0, delta=12)

    def test_nudge_now(self):
        clock, p, svc = make()
        svc.nudge_now()
        svc.process()
        snap = svc.snapshot()
        self.assertEqual((snap["state"], snap["nudged"]), ("stopped", 1))
        svc.start()
        svc.process()
        clock.t += 20
        pressed_at = clock.now()
        svc.nudge_now()
        svc.process()
        r = svc.runner
        self.assertAlmostEqual(r.ref, pressed_at)
        self.assertEqual(svc.snapshot()["nudged"], 1)

    def test_sleep_request(self):
        clock, p, svc = make(st.update(st.DEFAULTS, keep_system_awake=True))
        worker = threading.Thread(target=svc.process)
        svc.start()
        worker.start()
        worker.join()
        self.assertTrue(p.awake_requested)
        self.assertEqual(p.awake_thread, worker.ident)
        p.locked = True
        clock.t = svc.runner.due
        svc.process()
        self.assertTrue(p.awake_requested)
        svc.update_settings(st.update(svc.settings, keep_system_awake=False))
        svc.process()
        self.assertFalse(p.awake_requested)
        svc.update_settings(st.update(svc.settings, keep_system_awake=True))
        svc.process()
        self.assertTrue(p.awake_requested)
        svc.close()
        self.assertFalse(p.awake_requested)
        names = [c.args[0] for c in p.calls if c.name == "request_awake"]
        self.assertEqual(names, [True, False, True, False])

    def test_threaded_loop_and_close(self):
        clock, p, svc = make(st.update(st.DEFAULTS, keep_system_awake=True))
        svc.start_thread()
        svc.start()
        for _ in range(200):
            if svc.snapshot()["state"] == "running" and p.awake_requested:
                break
            threading.Event().wait(0.01)
        self.assertTrue(p.awake_requested)
        svc.close()
        self.assertFalse(p.awake_requested)
        self.assertEqual(svc.snapshot()["stop_reason"], "exit")

    def test_error_stops_and_reports(self):
        clock, p, svc = make()
        svc.start()
        svc.process()

        def boom():
            raise RuntimeError("test")
        p.is_locked = boom
        clock.t = svc.runner.due
        svc.process()
        snap = svc.snapshot()
        self.assertEqual(snap["stop_reason"], "error")
        self.assertIn("RuntimeError", snap["error"])
        self.assertEqual(snap["events"][-1]["text"], "Stopped because of an unexpected error.")

    def test_oserror_counts_as_blocked(self):
        clock, p, svc = make(st.update(st.DEFAULTS, action="mouse"))
        svc.start()
        svc.process()

        def boom():
            raise OSError("no cursor")
        p.cursor_pos = boom
        clock.t = svc.runner.due
        svc.process()
        self.assertEqual(svc.snapshot()["blocked"], 1)
        self.assertEqual(svc.snapshot()["events"][-1]["text"], texts.BLOCKED["mouse", "pointer"])


class StatusTests(unittest.TestCase):
    """Taskbar badge, window title and console title for each run state."""

    def snap(self, state, last=None, next_in=52.4):
        return {"state": state, "last_event": {"kind": last} if last else None, "next_in_s": next_in}

    def test_badges_and_titles(self):
        from awakenudge.engine import status
        base = "Awake Nudge (1.2.3)"
        cases = [
            (self.snap("stopped"), "none", base, "", "Awake Nudge – stopped"),
            (self.snap("running", "pressed"), "running", base + " – Running", "Running",
             "Awake Nudge – running, next nudge 0:52"),
            (self.snap("running", None, None), "running", base + " – Running", "Running", "Awake Nudge – running"),
            (self.snap("running", "blocked"), "blocked", base + " – Running, last nudge blocked",
             "Running, last nudge blocked", "Awake Nudge – running, last nudge blocked"),
            (self.snap("running", "skipped"), "running", base + " – Running", "Running",
             "Awake Nudge – running, next nudge 0:52"),
            (self.snap("paused_locked"), "paused", base + " – Paused", "Paused while the computer is locked",
             "Awake Nudge – paused (computer locked)"),
        ]
        for snap, badge, title, desc, console in cases:
            self.assertEqual(status.badge_for(snap), badge)
            self.assertEqual(status.window_title(base, snap), title)
            self.assertEqual(status.description(snap), desc)
            self.assertEqual(status.console_title("Awake Nudge", snap), console)


class TextTests(unittest.TestCase):
    def test_texts(self):
        s = st.DEFAULTS
        self.assertEqual(texts.started_text(s), "Started (keys, 60 s ± 30%)")
        self.assertEqual(texts.started_text(st.update(s, action="mouse")), "Started (mouse up to 10 px, 60 s ± 30%)")
        self.assertEqual(texts.started_text(st.update(s, variation_pct=0)), "Started (keys, 60 s)")
        clock = lambda w: "09:46:03"  # noqa: E731
        ev = {"kind": "moved", "wall": 0, "detail": {"px": 7, "outcome": "back"}}
        self.assertEqual(texts.last_text(ev, clock), "mouse 7 px and back at 09:46:03")
        ev = {"kind": "pressed", "wall": 0, "detail": {"key": "pgdn"}}
        self.assertEqual(texts.last_text(ev, clock), "Page Down at 09:46:03")
        ev = {"kind": "skipped", "wall": 0, "detail": {"reason": "active"}}
        self.assertEqual(texts.last_text(ev, clock), "skipped at 09:46:03 (you were active)")
        ev = {"kind": "blocked", "wall": 0, "detail": {"action": "keys"}}
        self.assertEqual(texts.last_text(ev, clock), "blocked at 09:46:03")
        self.assertEqual(texts.last_text(None, clock), "—")
        ev = {"kind": "moved", "wall": 0, "detail": {"px": 4, "outcome": "stopped_by_user"}}
        self.assertEqual(texts.last_text(ev, clock), "mouse 4 px (you moved the mouse) at 09:46:03")
        ev = {"kind": "moved", "wall": 0, "detail": {"px": 4, "outcome": "stayed"}}
        self.assertEqual(texts.last_text(ev, clock), "mouse 4 px at 09:46:03")
        self.assertEqual(texts.last_text({"kind": "paused", "wall": 0, "detail": {}}, clock), "—")
        self.assertEqual(texts.event_text("other", {"text": "x"}), "x")
        self.assertEqual(keycat.join_labels(["pgup", "pgdn", "f15"]), "Page Up, Page Down or F15")
        self.assertEqual(keycat.join_labels(["shift"]), "Shift")

    def test_runner_guards(self):
        r = Runner(st.DEFAULTS, random.Random(1))
        self.assertIsNone(r.next_deadline())
        self.assertEqual(r.on_tick(0, 0, 0, False).kind, "none")
        r.start(0, 0)
        self.assertEqual(r.on_tick(1, 1, 0, False).kind, "none")   # not due yet
        r.state = "paused_locked"
        r.next_poll = 10
        self.assertEqual(r.on_tick(5, 5, 0, False).kind, "none")   # poll not due
        self.assertEqual(r.nudge_now(6).kind, "none")              # no nudge while locked
        self.assertIn("Decision", repr(r.nudge_now(6)))


if __name__ == "__main__":
    unittest.main()
