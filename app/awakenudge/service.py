"""Worker loop shared by the GUI and the CLI.

One thread owns the platform calls that send input and the sleep request.
The GUI and CLI talk to it only through commands and snapshots.
"""

import random
import threading
import time
import traceback
from collections import deque

from .engine import keys as keycat
from .engine import mousemove
from .engine.runner import STOPPED, Runner

BLOCK_CHECK_DELAY_S = 0.2


class RealClock(object):
    now = staticmethod(time.monotonic)
    wall = staticmethod(time.time)
    sleep = staticmethod(time.sleep)


class Service(object):
    def __init__(self, platform, settings, rng=None, clock=None, dry_run=False):
        self.platform = platform
        self.clock = clock or RealClock()
        self.dry_run = dry_run
        self.runner = Runner(settings, rng or random.Random())
        self.error = None
        self._lock = threading.RLock()
        self._commands = deque()
        self._wake = threading.Event()
        self._quit = False
        self._awake_on = False
        self._thread = None

    # ----- commands (any thread) ------------------------------------------------------
    def _command(self, *cmd):
        with self._lock:
            self._commands.append(cmd)
        self._wake.set()

    def start(self):
        self._command("start")

    def stop(self, reason="user"):
        self._command("stop", reason)

    def nudge_now(self):
        self._command("nudge_now")

    def update_settings(self, settings):
        self._command("settings", settings)

    def snapshot(self):
        with self._lock:
            snap = self.runner.snapshot(self.clock.now())
            snap["error"] = self.error
            return snap

    @property
    def settings(self):
        return self.runner.settings

    # ----- thread ---------------------------------------------------------------------
    def start_thread(self):
        self._thread = threading.Thread(target=self._loop, name="AwakeNudgeWorker", daemon=True)
        self._thread.start()

    def close(self, timeout=3.0):
        """Stop, release the sleep request and end the worker."""
        self._command("stop", "exit")
        self._quit = True
        self._wake.set()
        if self._thread is not None:
            self._thread.join(timeout)
        else:
            self.process()
            self._set_awake(False)

    def _loop(self):
        while True:
            self._wake.clear()
            deadline = self.process()
            if self._quit:
                self.process()
                self._set_awake(False)
                return
            timeout = None if deadline is None else max(0.0, deadline - self.clock.now())
            self._wake.wait(timeout)

    # ----- one iteration ----------------------------------------------------------------
    def process(self):
        """Run queued commands and any due work; return the next deadline (or None)."""
        try:
            self._process()
        except Exception:  # keep the app alive; report and stop
            self.error = traceback.format_exc()
            with self._lock:
                self.runner.stop(self.clock.now(), self.clock.wall(), "error")
        self._sync_awake()
        with self._lock:
            return self.runner.next_deadline()

    def _process(self):
        clock = self.clock
        while True:
            with self._lock:
                if not self._commands:
                    break
                cmd = self._commands.popleft()
                now, wall = clock.now(), clock.wall()
                decision = None
                if cmd[0] == "start":
                    self.runner.start(now, wall)
                elif cmd[0] == "stop":
                    self.runner.stop(now, wall, cmd[1])
                elif cmd[0] == "settings":
                    self.runner.update_settings(cmd[1], now)
                else:  # "nudge_now"
                    decision = self.runner.nudge_now(now)
            if decision is not None and decision.kind == "nudge":
                self._carry_out(decision)
        with self._lock:
            deadline = self.runner.next_deadline()
            if deadline is None or clock.now() < deadline:
                return
        p = self.platform
        idle = p.idle_seconds()
        locked = p.is_locked()
        held_keys = p.modifier_held()
        held_buttons = p.mouse_button_held()
        with self._lock:
            decision = self.runner.on_tick(clock.now(), clock.wall(), idle, locked, held_keys, held_buttons)
        if decision.kind == "nudge":
            self._carry_out(decision)

    # ----- nudges -----------------------------------------------------------------------
    def _carry_out(self, decision):
        px = outcome = None
        try:
            if decision.action == "keys":
                accepted = self._press(decision.key)
            else:
                px, outcome, accepted = self._move(decision)
            idle_after = None
            if accepted and not self.dry_run:
                self.clock.sleep(BLOCK_CHECK_DELAY_S)
                idle_after = self.platform.idle_seconds()
        except OSError:
            accepted, idle_after = False, None
        with self._lock:
            self.runner.record(self.clock.now(), self.clock.wall(), decision, accepted, idle_after, px, outcome)

    def _press(self, key_id):
        if self.dry_run:
            return True
        key = keycat.CATALOGUE[key_id]
        return self.platform.press(key.vk, key.extended)

    def _move(self, decision):
        p = self.platform
        start = tuple(p.cursor_pos())
        rect = p.monitor_rect(start)
        vdesk = p.virtual_desktop()
        dx, dy = decision.move
        target = mousemove.plan_target(start[0], start[1], dx, dy, rect)
        px = mousemove.moved_px(start, target)
        if self.dry_run:
            return px, "back" if decision.back else "stayed", True
        ok, outcome = self._glide(start, target, vdesk)
        if not ok:
            return px, None, False
        if outcome == "stopped_by_user":
            return px, outcome, True
        if not decision.back:
            return px, "stayed", True
        self.clock.sleep(mousemove.PAUSE_BEFORE_BACK_S)
        if mousemove.distance(p.cursor_pos(), target) > mousemove.USER_MOVE_TOLERANCE:
            return px, "stopped_by_user", True
        ok, outcome = self._glide(target, start, vdesk)
        if not ok:
            return px, None, False
        if outcome == "stopped_by_user":
            return px, outcome, True
        here = tuple(p.cursor_pos())
        if here != start and mousemove.distance(here, start) <= mousemove.USER_MOVE_TOLERANCE:
            p.set_cursor(start[0], start[1])     # undo 1-2 px rounding of the absolute coordinates
        return px, "back", True

    def _glide(self, a, b, vdesk):
        """Six steps from a to b, 40 ms apart; stop if the user moves the mouse."""
        p = self.platform
        expected = a
        for i, point in enumerate(mousemove.path_points(a, b)):
            if i > 0 and mousemove.distance(p.cursor_pos(), expected) > mousemove.USER_MOVE_TOLERANCE:
                return True, "stopped_by_user"
            if not p.move_to(*mousemove.normalise(point[0], point[1], vdesk)):
                return False, None
            expected = point
            self.clock.sleep(mousemove.STEP_INTERVAL_S)
        return True, "done"

    # ----- sleep request ------------------------------------------------------------------
    def _sync_awake(self):
        with self._lock:
            want = (self.runner.settings.keep_system_awake and self.runner.state != STOPPED
                    and not self.dry_run and not self._quit)
        self._set_awake(want)

    def _set_awake(self, on):
        if on != self._awake_on:
            self.platform.request_awake(on)
            self._awake_on = on
