"""Mouse movement tests."""

import math
import random
import unittest

from helpers import kinds, make, st

from awakenudge.engine import mousemove as mm
from awakenudge.engine import texts

SCREENS = [(0, 0, 1920, 1080), (-1280, 56, 0, 1080), (1920, -360, 4480, 1080), (0, 0, 50, 50)]


def points_of(rect):
    l, t, r, b = rect
    xs, ys = (l + 2, (l + r) // 2, r - 3), (t + 2, (t + b) // 2, b - 3)
    return [(x, y) for x in xs for y in ys]


class PlanTests(unittest.TestCase):
    def test_distribution(self):
        rng = random.Random(31)
        for d in (1, 2, 10, 100):
            quarters = [0] * 4
            total = 0.0
            for _ in range(10000):
                theta_state = rng.getstate()
                dx, dy = mm.pick_move(rng, d)
                self.assertNotEqual((dx, dy), (0, 0))
                self.assertLessEqual(math.hypot(dx, dy), d + 0.71)
                rng2 = random.Random()
                rng2.setstate(theta_state)
                theta = rng2.uniform(0, 2 * math.pi)
                r = rng2.uniform(1, d)
                quarters[int(theta // (math.pi / 2)) % 4] += 1
                total += r
            if d >= 10:
                for q in quarters:
                    self.assertAlmostEqual(q / 10000.0, 0.25, delta=0.02)
                self.assertAlmostEqual(total / 10000.0, (1 + d) / 2.0, delta=(1 + d) / 2.0 * 0.02)

    def test_edges(self):
        rng = random.Random(32)
        for rect in SCREENS:
            l, t, r, b = rect
            for (x, y) in points_of(rect):
                for d in (1, 10, 100):
                    for _ in range(200):
                        dx, dy = mm.pick_move(rng, d)
                        tx, ty = mm.plan_target(x, y, dx, dy, rect)
                        self.assertTrue(l + 2 <= tx <= r - 3 and t + 2 <= ty <= b - 3, (rect, x, y, dx, dy, tx, ty))

    def test_edge_reverses_direction(self):
        self.assertEqual(mm.plan_target(1915, 500, 8, 0, (0, 0, 1920, 1080)), (1907, 500))
        self.assertEqual(mm.plan_target(3, 3, -5, -5, (0, 0, 1920, 1080)), (8, 8))
        self.assertEqual(mm.plan_target(5, 5, 3, 3, (0, 0, 4, 4)), (1, 1))   # tiny screen: clamped

    def test_path(self):
        pts = mm.path_points((100, 100), (106, 97))
        self.assertEqual(len(pts), 6)
        self.assertEqual(pts[-1], (106, 97))
        xs = [p[0] for p in pts]
        self.assertEqual(xs, [101, 102, 103, 104, 105, 106])

    def test_normalise_round_trip(self):
        rng = random.Random(34)
        desks = [(0, 0, 1920, 1080), (-1280, 0, 3200, 1080), (-1280, -360, 5760, 1440), (0, 0, 50, 50)]
        for vd in desks:
            vx, vy, vw, vh = vd
            border = [(x, vy) for x in range(vx, vx + vw)] + [(vx, y) for y in range(vy, vy + vh)]
            border += [(vx + vw - 1, y) for y in range(vy, vy + vh)] + [(x, vy + vh - 1) for x in range(vx, vx + vw)]
            sample = [(rng.randrange(vx, vx + vw), rng.randrange(vy, vy + vh)) for _ in range(10000)]
            for x, y in border + sample:
                nx, ny = mm.normalise(x, y, vd)
                self.assertTrue(0 <= nx <= 65535 and 0 <= ny <= 65535)
                bx, by = mm.denormalise(nx, ny, vd)
                self.assertLessEqual(abs(bx - x), 1)
                self.assertLessEqual(abs(by - y), 1)

    def test_hint(self):
        self.assertEqual(mm.mouse_hint(10, True), "The pointer moves 1–10 pixels in a random direction, then back.")
        self.assertEqual(mm.mouse_hint(10, False), "The pointer moves 1–10 pixels in a random direction and stays there.")
        self.assertEqual(mm.mouse_hint(1, True), "The pointer moves 1 pixel in a random direction, then back.")


class ServiceMouseTests(unittest.TestCase):
    def run_one(self, **pset):
        clock, p, svc = make(st.update(st.DEFAULTS, action="mouse", **pset.pop("settings", {})), **pset)
        svc.start()
        svc.process()
        clock.t = svc.runner.due
        return clock, p, svc

    def test_path_and_back(self):
        clock, p, svc = self.run_one()
        t0 = clock.now()
        svc.process()
        moves = [c for c in p.calls if c.name == "move_to"]
        self.assertEqual(len(moves), 12)
        self.assertEqual([round(m.time - moves[0].time, 3) for m in moves[:6]], [0, 0.04, 0.08, 0.12, 0.16, 0.2])
        self.assertAlmostEqual(moves[6].time - moves[5].time, 0.04 + 0.15)
        self.assertEqual(p.cursor, (960, 540))
        ev = svc.snapshot()["events"][-1]
        self.assertTrue(ev["text"].startswith("Moved the mouse ") and ev["text"].endswith(" px and back"))
        self.assertGreater(clock.now() - t0, 0.6)

    def test_user_moves(self):
        clock, p, svc = self.run_one(cursor=(960, 540))
        p.user_moves_at_step = 2
        svc.process()
        moves = [c for c in p.calls if c.name == "move_to"]
        self.assertEqual(len(moves), 2)
        ev = svc.snapshot()["events"][-1]
        self.assertTrue(ev["text"].endswith("; stopped because you moved the mouse."), ev["text"])
        self.assertEqual(svc.snapshot()["nudged"], 1)

    def test_user_moves_during_pause_before_back(self):
        clock, p, svc = self.run_one()
        p.user_moves_at_step = 6   # jump after the last outward step
        svc.process()
        self.assertEqual(len([c for c in p.calls if c.name == "move_to"]), 6)
        self.assertIn("stopped because", svc.snapshot()["events"][-1]["text"])

    def test_user_moves_on_way_back(self):
        clock, p, svc = self.run_one()
        p.user_moves_at_step = 8
        svc.process()
        self.assertEqual(len([c for c in p.calls if c.name == "move_to"]), 8)
        self.assertIn("stopped because", svc.snapshot()["events"][-1]["text"])

    def test_button_held(self):
        clock, p, svc = self.run_one(settings={"only_when_away": False})
        p.buttons_held = True
        for _ in range(6):
            svc.process()
            clock.t = svc.runner.next_deadline()
        svc.process()
        self.assertEqual(svc.snapshot()["events"][-1]["text"], "Skipped (a mouse button was held down)")
        self.assertEqual([c for c in p.calls if c.name == "move_to"], [])

    def test_stay_drift(self):
        rng = random.Random(37)
        for start in ((960, 540), (2, 2), (1917, 1077)):
            clock, p, svc = make(st.update(st.DEFAULTS, action="mouse", mouse_back=False, mouse_distance_px=100),
                                 cursor=start)
            svc.runner.rng = rng
            for _ in range(500):
                svc.nudge_now()
                svc.process()
                x, y = p.cursor
                self.assertTrue(2 <= x <= 1917 and 2 <= y <= 1077, p.cursor)
            self.assertNotIn("back", svc.snapshot()["events"][-1]["text"])

    def test_send_fails(self):
        clock, p, svc = self.run_one()
        p.fail_mouse_at_step = 3
        svc.process()
        self.assertEqual(len([c for c in p.calls if c.name == "move_to"]), 4)
        snap = svc.snapshot()
        self.assertEqual(snap["blocked"], 1)
        self.assertEqual(snap["events"][-1]["text"], texts.BLOCKED["mouse", "refused"])

    def test_send_fails_on_way_back(self):
        clock, p, svc = self.run_one()
        p.fail_mouse_at_step = 9
        svc.process()
        self.assertEqual(svc.snapshot()["blocked"], 1)

    def test_blocked_by_idle(self):
        clock, p, svc = self.run_one()
        p.block_input = True
        svc.process()
        self.assertEqual(svc.snapshot()["events"][-1]["text"], texts.BLOCKED["mouse", "no_effect"])

    def test_final_correction(self):
        clock, p, svc = self.run_one()
        real_move = p.move_to

        def off_by_one(nx, ny):
            ok = real_move(nx, ny)
            if p.moves_done == 12:
                p.cursor = (p.cursor[0] + 1, p.cursor[1])
            return ok
        p.move_to = off_by_one
        svc.process()
        self.assertEqual([c.args for c in p.calls if c.name == "set_cursor"], [(960, 540)])
        self.assertEqual(p.cursor, (960, 540))

    def test_second_screen_negative(self):
        clock, p, svc = self.run_one(screens=[(0, 0, 1920, 1080), (-1280, 56, 0, 1080)], cursor=(-3, 600))
        svc.process()
        self.assertEqual(p.cursor, (-3, 600))
        for c in p.calls:
            if c.name == "move_to":
                x, y = mm.denormalise(c.args[0], c.args[1], p.virtual_desktop())
                self.assertTrue(-1278 <= x <= -3, (x, y))

    def test_dry_run_sends_nothing(self):
        clock, p, svc = make(st.update(st.DEFAULTS, action="mouse", keep_system_awake=True))
        svc.dry_run = True
        svc.start()
        svc.process()
        clock.t = svc.runner.due
        svc.process()
        self.assertEqual([c.name for c in p.calls], [])
        self.assertEqual(kinds(svc.snapshot())[-1], "moved")


if __name__ == "__main__":
    unittest.main()
