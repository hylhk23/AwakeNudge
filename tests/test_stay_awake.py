"""The computer must stay awake when nudges are blocked: fallback, sleep and screen requests, refusals, sleep gaps."""

import io
import itertools
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import kinds, make, simulate, st

from awakenudge import cli
from awakenudge.engine import runner as runner_mod
from awakenudge.engine import texts
from awakenudge.platform.fake import FakeClock, FakePlatform

# The settings of the reported case: mouse, 60 s, 30 %, only when away, no sleep request.
REPORTED = st.update(st.DEFAULTS, action="mouse", keep_system_awake=False)


def block(platform, cause):
    if cause == "no_effect":
        platform.block_input = True
    elif cause == "refused":
        platform.send_returns_zero = True
    elif cause == "pointer":
        def fails():
            raise OSError(5, "GetCursorPos failed")
        platform.cursor_pos = fails


def unblock(platform):
    platform.block_input = platform.send_returns_zero = False
    platform.__dict__.pop("cursor_pos", None)


def nudge(clock, svc):
    clock.t = max(clock.t, svc.runner.due)
    svc.process()


class FallbackTests(unittest.TestCase):
    def begin(self, settings=REPORTED):
        clock, p, svc = make(settings)
        svc.start()
        svc.process()
        return clock, p, svc

    def test_reported_case(self):
        """Every nudge blocked for 14 hours with the option off: Windows is asked from the second one on."""
        for cause in ("no_effect", "refused", "pointer"):
            with self.subTest(cause=cause):
                clock, p, svc = self.begin()
                block(p, cause)
                start = clock.now()
                snap = simulate(svc, clock, p, start + 14 * 3600)
                self.assertEqual(snap["nudged"], 0)
                self.assertGreater(snap["blocked"], 800)
                self.assertTrue(p.awake_requested)
                requests = [c for c in p.calls if c.name == "request_awake"]
                self.assertEqual([c.args for c in requests], [(True, False)])
                self.assertLess(requests[0].time - start, 2 * 78 + 2)
                self.assertEqual((snap["sleep_request"], snap["fallback"]), ("on", True))

    def test_on_at_second_block_and_off_after_success(self):
        clock, p, svc = self.begin()
        block(p, "no_effect")
        nudge(clock, svc)
        self.assertFalse(p.awake_requested)
        nudge(clock, svc)
        self.assertTrue(p.awake_requested)
        self.assertEqual(svc.snapshot()["events"][-1]["text"], texts.FALLBACK_ON)
        self.assertTrue(svc.snapshot()["events"][-1]["warn"])
        nudge(clock, svc)
        self.assertEqual(kinds(svc.snapshot()).count("fallback_on"), 1)      # said once
        unblock(p)
        nudge(clock, svc)
        self.assertFalse(p.awake_requested)
        self.assertEqual(kinds(svc.snapshot())[-2:], ["moved", "fallback_off"])
        block(p, "refused")                                                  # and it can start again
        nudge(clock, svc)
        nudge(clock, svc)
        self.assertTrue(p.awake_requested)

    def test_success_between_blocks_resets_the_count(self):
        clock, p, svc = self.begin()
        for _ in range(4):
            block(p, "no_effect")
            nudge(clock, svc)
            unblock(p)
            nudge(clock, svc)
        self.assertEqual([c for c in p.calls if c.name == "request_awake"], [])

    def test_released_on_stop_and_exit(self):
        for end in ("stop", "close"):
            clock, p, svc = self.begin()
            block(p, "no_effect")
            nudge(clock, svc)
            nudge(clock, svc)
            self.assertTrue(p.awake_requested)
            getattr(svc, end)()
            svc.process()
            self.assertFalse(p.awake_requested, end)
        svc = self.begin()[2]
        self.assertFalse(svc.runner.fallback)

    def test_restart_starts_clean(self):
        clock, p, svc = self.begin()
        block(p, "no_effect")
        nudge(clock, svc)
        nudge(clock, svc)
        svc.stop()
        svc.start()
        svc.process()
        self.assertFalse(p.awake_requested)
        nudge(clock, svc)
        self.assertFalse(p.awake_requested)

    def test_kept_when_windows_locks_itself(self):
        """Blocked nudges let the inactivity lock come on; the computer must still not go to sleep."""
        clock, p, svc = self.begin()
        block(p, "no_effect")
        nudge(clock, svc)
        nudge(clock, svc)
        p.locked = True
        nudge(clock, svc)
        self.assertEqual(svc.snapshot()["state"], "paused_locked")
        self.assertTrue(p.awake_requested)

    def test_option_on_needs_no_fallback_messages(self):
        clock, p, svc = self.begin(st.update(REPORTED, keep_system_awake=True))
        self.assertTrue(p.awake_requested)
        block(p, "no_effect")
        for _ in range(3):
            nudge(clock, svc)
        self.assertFalse(svc.snapshot()["fallback"])
        unblock(p)
        nudge(clock, svc)
        self.assertTrue(p.awake_requested)
        self.assertNotIn("fallback_on", kinds(svc.snapshot()))
        self.assertNotIn("fallback_off", kinds(svc.snapshot()))
        # turning the option off while nudges are blocked keeps the request, as the fallback
        block(p, "no_effect")
        nudge(clock, svc)
        nudge(clock, svc)
        svc.update_settings(REPORTED)
        svc.process()
        self.assertTrue(p.awake_requested)
        self.assertTrue(svc.snapshot()["fallback"])

    def test_test_once_while_stopped_asks_nothing(self):
        clock, p, svc = make(REPORTED)
        block(p, "no_effect")
        clock.t += 60
        for _ in range(3):
            svc.nudge_now()
            svc.process()
        self.assertEqual(svc.snapshot()["blocked"], 3)
        self.assertEqual([c for c in p.calls if c.name == "request_awake"], [])

    def test_keys(self):
        clock, p, svc = self.begin(st.update(REPORTED, action="keys"))
        block(p, "refused")
        nudge(clock, svc)
        nudge(clock, svc)
        self.assertTrue(p.awake_requested)

    def test_unexpected_oserror_with_keys(self):
        clock, p, svc = self.begin(st.update(REPORTED, action="keys"))
        p.press = mock.Mock(side_effect=OSError("x"))
        nudge(clock, svc)
        self.assertEqual(svc.snapshot()["events"][-1]["text"], texts.BLOCKED["keys", "refused"])


class NeverIdleWithoutRequest(unittest.TestCase):
    """Rule over 288 runs: while running, a long idle time without a sleep request never happens."""

    LIMIT_S = 2 * 78 + 3

    def violations(self):
        bad, runs = [], 0
        combos = itertools.product(("keys", "mouse"), (True, False), (True, False), (True, False),
                                   ("no_effect", "refused", "pointer"), ("all", "middle", "every second"),
                                   ("none", "lock"))
        for n, (action, away, system, screen, cause, when, lock) in enumerate(combos):
            settings = st.update(st.DEFAULTS, action=action, only_when_away=away, keep_system_awake=system,
                                 keep_screen_on=screen)
            clock, p, svc = make(settings, seed=n)
            svc.start()
            svc.process()
            runs += 1
            for i in range(24):
                if when == "all" or (when == "middle" and 6 <= i < 18) or (when == "every second" and i % 2):
                    block(p, cause)
                else:
                    unblock(p)
                p.locked = lock == "lock" and 10 <= i < 14
                clock.t = svc.runner.next_deadline()
                svc.process()
                idle = p.clock.now() - p.last_input
                if idle > self.LIMIT_S and not p.awake_requested:
                    bad.append((action, away, system, screen, cause, when, lock, i))
                self.assertEqual(p.screen_requested, screen and svc.runner.state == "running")
            svc.close()
            self.assertEqual((p.awake_requested, p.screen_requested), (False, False))
        self.assertEqual(runs, 288)
        return bad

    def test_rule(self):
        self.assertEqual(self.violations(), [])

    def test_rule_fails_without_the_fallback(self):
        """With the fallback switched off (as in the version before) the rule is broken, so it tests it."""
        with mock.patch.object(runner_mod, "FALLBACK_AFTER", 10 ** 9):
            self.assertTrue(self.violations())


class ScreenAndRefusalTests(unittest.TestCase):
    def test_keep_screen_on(self):
        clock, p, svc = make(st.update(REPORTED, keep_screen_on=True))
        svc.start()
        svc.process()
        self.assertEqual((p.awake_requested, p.screen_requested), (True, True))
        self.assertEqual(texts.sleep_request_text(svc.snapshot()), "Sleep request: on, and the screen stays on")
        p.locked = True
        nudge(clock, svc)
        self.assertEqual((p.awake_requested, p.screen_requested), (True, False))     # locked: the screen may go off
        p.locked = False
        clock.t += 2
        svc.process()
        self.assertTrue(p.screen_requested)
        svc.update_settings(REPORTED)
        svc.process()
        self.assertEqual((p.awake_requested, p.screen_requested), (False, False))

    def test_refused_said_once_retried_and_recovers(self):
        clock, p, svc = make(st.DEFAULTS)
        p.refuse_awake = True
        svc.start()
        svc.process()
        snap = svc.snapshot()
        self.assertEqual(snap["sleep_request"], "refused")
        self.assertEqual((snap["events"][-1]["text"], snap["events"][-1]["warn"]), (texts.SLEEP_REFUSED, True))
        self.assertEqual(texts.sleep_request_text(snap), "Sleep request: refused by Windows")
        nudge(clock, svc)
        nudge(clock, svc)
        self.assertEqual(kinds(svc.snapshot()).count("sleep_refused"), 1)
        self.assertGreaterEqual(len([c for c in p.calls if c.name == "request_awake"]), 3)
        p.refuse_awake = False
        nudge(clock, svc)
        self.assertEqual(svc.snapshot()["sleep_request"], "on")
        svc.stop()
        svc.process()
        self.assertEqual(svc.snapshot()["sleep_request"], "off")
        p.refuse_awake = True                           # refused, then stopped: nothing left to refuse
        svc.start()
        svc.process()
        svc.stop()
        svc.process()
        self.assertEqual(svc.snapshot()["sleep_request"], "off")

    def test_refused_release_is_tried_again(self):
        clock, p, svc = make(st.DEFAULTS)
        svc.start()
        svc.process()
        p.refuse_awake = True
        svc.stop()
        svc.process()
        self.assertEqual(svc.snapshot()["sleep_request"], "on")     # still held, and shown as such
        self.assertNotIn("sleep_refused", kinds(svc.snapshot()))
        p.refuse_awake = False
        svc.process()
        self.assertFalse(p.awake_requested)

    def test_status_texts(self):
        base = {"sleep_request": "on", "fallback": False, "screen_request": False}
        self.assertEqual(texts.sleep_request_text(base), "Sleep request: on")
        self.assertEqual(texts.sleep_request_text(dict(base, fallback=True)),
                         "Sleep request: on, because nudges are blocked")
        self.assertEqual(texts.sleep_request_text(dict(base, sleep_request="off")), "Sleep request: off")


class SleptTests(unittest.TestCase):
    def test_gap_while_running(self):
        clock, p, svc = make(REPORTED)
        svc.start()
        svc.process()
        clock.t = svc.runner.due + 51 * 60        # the reported case: asleep, then the lock screen
        p.locked = True
        svc.process()
        events = svc.snapshot()["events"]
        self.assertEqual([e["kind"] for e in events], ["started", "slept", "paused"])
        self.assertEqual(events[1]["text"], "The computer was asleep or suspended for about 51 minutes.")
        self.assertTrue(events[1]["warn"])

    def test_gap_while_locked_is_no_warning(self):
        clock, p, svc = make(REPORTED)
        svc.start()
        svc.process()
        p.locked = True
        nudge(clock, svc)
        clock.t += 7500
        svc.process()
        event = svc.snapshot()["events"][-1]
        self.assertEqual((event["kind"], event["warn"]), ("slept", False))
        self.assertIn("about 2 h 5 min.", event["text"])

    def test_small_delay_and_moved_time_limit_are_not_sleep(self):
        clock, p, svc = make(st.update(REPORTED, interval_s=3600, variation_pct=0))
        svc.start()
        svc.process()
        clock.t = svc.runner.due + 59
        svc.process()
        self.assertNotIn("slept", kinds(svc.snapshot()))
        clock.t += 1800
        svc.update_settings(st.update(svc.settings, stop_after_min=5))     # already past: stops at once
        svc.process()
        self.assertEqual(kinds(svc.snapshot())[-1], "stopped")
        self.assertNotIn("slept", kinds(svc.snapshot()))

    def test_duration_text(self):
        for seconds, text in ((61, "1 minute"), (120, "2 minutes"), (3569, "59 minutes"), (3600, "1 h 0 min"),
                              (90000, "25 h 0 min")):
            self.assertEqual(texts.duration_text(seconds), text)


class CommandLineTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_cli(self, argv, **kw):
        clock = FakeClock()
        p = FakePlatform(clock)
        for name, value in kw.items():
            setattr(p, name, value)
        out = io.StringIO()
        code = cli.main(argv, platform=p, clock=clock, stdout=out, stderr=io.StringIO(), root=self.root,
                        max_polls=6, clock_text=lambda w: "09:00:00")
        self.assertEqual(code, 0)
        return out.getvalue(), [c.args for c in p.calls if c.name == "request_awake"]

    def test_fallback_and_options(self):
        out, requests = self.run_cli(["--allow-sleep"], block_input=True)
        self.assertIn("09:00:00  " + texts.FALLBACK_ON, out)
        self.assertEqual(requests, [(True, False), (False, False)])
        out, requests = self.run_cli(["--allow-sleep", "--screen-on"])
        self.assertIn("keeps the screen on", out)
        self.assertEqual(requests, [(True, True), (False, False)])
        out, requests = self.run_cli(["--allow-sleep", "--screen-off"])
        self.assertEqual(requests, [])
        out, requests = self.run_cli([], refuse_awake=True)
        self.assertIn(texts.SLEEP_REFUSED, out)


if __name__ == "__main__":
    unittest.main()
