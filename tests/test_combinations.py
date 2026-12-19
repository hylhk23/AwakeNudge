"""Combination matrix: 21 action settings x away x sleep x stop-after x lock = 504 runs."""

import itertools
import unittest

from helpers import make, simulate, st

from awakenudge.engine import keys as keycat
from awakenudge.engine import mousemove

MINUTES = 30
SCREEN = (0, 0, 1920, 1080)


def action_settings():
    for mask in range(1, 16):
        yield {"action": "keys", "keys": [k for i, k in enumerate(keycat.ORDER) if mask & (1 << i)]}
    for d in (1, 10, 100):
        for back in (True, False):
            yield {"action": "mouse", "mouse_distance_px": d, "mouse_back": back}


class CombinationTests(unittest.TestCase):
    def test_matrix(self):
        runs = 0
        for n, (act, away, sleep, stop, lock) in enumerate(itertools.product(
                list(action_settings()), (True, False), (True, False), (0, 2), ("none", "wait", "due"))):
            with self.subTest(n=n, act=act, away=away, sleep=sleep, stop=stop, lock=lock):
                self.check_run(n, act, away, sleep, stop, lock)
                runs += 1
        self.assertEqual(runs, 504)

    def check_run(self, n, act, away, sleep, stop, lock):
        settings = st.update(st.DEFAULTS, only_when_away=away, keep_system_awake=sleep, stop_after_min=stop, **act)
        clock, p, svc = make(settings, seed=n, screens=[SCREEN], cursor=(960, 540))
        t0 = clock.now()
        svc.start()
        svc.process()
        if lock == "wait":
            locks = [(t0 + 100.0, t0 + 400.0)]
        elif lock == "due":
            first = svc.runner.due
            locks = [(first, first + 200.0)]
        else:
            locks = []
        user = [t0 + 300 + 7 * i for i in range(43)]          # active from minute 5 to 10
        snap = simulate(svc, clock, p, t0 + MINUTES * 60, user_inputs=user, lock_periods=locks)
        svc.close()

        def locked_at(t):
            return any(a <= t < b for a, b in locks)

        sends = [c for c in p.calls if c.name in ("press", "move_to")]
        self.assertTrue(sends or stop or lock != "none", "no nudges at all")
        for c in sends:
            self.assertFalse(locked_at(c.time), "input while locked")
        if act["action"] == "keys":
            allowed = {keycat.CATALOGUE[k].vk for k in act["keys"]}
            for c in sends:
                self.assertEqual(c.name, "press")
                self.assertIn(c.args[0], allowed)
        else:
            vd = p.virtual_desktop()
            for c in sends:
                x, y = mousemove.denormalise(c.args[0], c.args[1], vd)
                self.assertTrue(0 <= x < 1920 and 0 <= y < 1080)
            if act["mouse_back"]:
                self.assertEqual(p.cursor, (960, 540))
        max_wait = 60 * 1.3 + 1.0
        for t, idle, state, was_locked in p.due_checks:
            if state != "running" or was_locked:
                continue
            if any(b <= t <= b + max_wait for a, b in locks):
                continue
            self.assertLessEqual(idle, max_wait, "idle too long at %.1f" % t)
        events = snap["events"]
        if len(events) < 50:
            kinds = [e["kind"] for e in events]
            self.assertEqual(kinds.count("pressed") + kinds.count("moved"), snap["nudged"])
            self.assertEqual(kinds.count("skipped"), snap["skipped"])
            self.assertEqual(kinds.count("blocked"), snap["blocked"])
        requests = [c.args[0] for c in p.calls if c.name == "request_awake"]
        if sleep:
            self.assertEqual(requests[:1], [True])
            self.assertEqual(requests[-1], False)
            for i in range(1, len(requests)):
                self.assertNotEqual(requests[i], requests[i - 1])
        else:
            self.assertEqual(requests, [])
        if stop:
            stops = [e for e in events if e["kind"] == "stopped"]
            self.assertEqual(stops[0]["detail"]["reason"], "time_limit")


if __name__ == "__main__":
    unittest.main()
