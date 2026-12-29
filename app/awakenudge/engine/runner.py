"""Run state machine. Pure: time comes in as arguments.

`now` is a monotonic time in seconds; `wall` is the matching wall-clock time (epoch
seconds), used only to time-stamp events.
"""

from collections import deque

from . import mousemove, schedule, texts

STOPPED = "stopped"
RUNNING = "running"
PAUSED = "paused_locked"

LOCK_POLL_S = 2.0
HOLD_RETRY_S = 2.0
HOLD_RETRIES = 5
IDLE_SLACK_S = 1.0
BLOCKED_IDLE_S = 1.0
FALLBACK_AFTER = 2       # blocked nudges in a row before Windows is asked not to sleep
SLEPT_GAP_S = 60.0       # this late for a deadline: the computer was asleep or suspended
MAX_EVENTS = 50


class Decision(object):
    """What the service must do now. kind is 'none' or 'nudge'."""

    __slots__ = ("kind", "action", "key", "move", "back", "scheduled")

    def __init__(self, kind="none", action=None, key=None, move=None, back=None, scheduled=True):
        self.kind = kind
        self.action = action
        self.key = key
        self.move = move
        self.back = back
        self.scheduled = scheduled

    def __repr__(self):
        return "Decision(%s, %s, key=%s, move=%s)" % (self.kind, self.action, self.key, self.move)


NONE = Decision()


class Runner(object):
    def __init__(self, settings, rng):
        self.settings = settings
        self.rng = rng
        self.state = STOPPED
        self.events = deque(maxlen=MAX_EVENTS)
        self.seq = 0
        self.nudged = self.skipped = self.blocked = 0
        self.ref = None          # moment the current wait runs from
        self.due = None
        self.wait = None
        self.start_time = None
        self.start_wall = None
        self.end_time = None
        self.stop_reason = None
        self.next_poll = None
        self.hold_retries = 0
        self.last_nudge_event = None
        self.blocked_in_a_row = 0
        self.fallback = False    # nudges are blocked: ask Windows not to sleep, whatever the option says

    # ----- events -------------------------------------------------------------------
    def _event(self, wall, kind, warn=False, next_in=None, **detail):
        self.seq += 1
        event = {"seq": self.seq, "wall": wall, "kind": kind, "detail": detail,
                 "text": texts.event_text(kind, detail), "warn": warn, "next_in": next_in}
        self.events.append(event)
        if kind in ("pressed", "moved", "skipped", "blocked"):
            self.last_nudge_event = event
        return event

    # ----- helpers ------------------------------------------------------------------
    def _new_wait(self, ref, now):
        self.ref = ref
        self.wait = schedule.next_wait(self.rng, self.settings.interval_s, self.settings.variation_pct)
        self.due = ref + self.wait
        return self.due - now

    def _compute_end(self):
        minutes = self.settings.stop_after_min
        self.end_time = self.start_time + minutes * 60.0 if minutes else None

    def _stop(self, now, wall, reason):
        self.state = STOPPED
        self.due = None
        self.next_poll = None
        self.stop_reason = reason
        self.hold_retries = 0
        self.blocked_in_a_row = 0
        self.fallback = False
        self._event(wall, "stopped", reason=reason, stop_after_min=self.settings.stop_after_min,
                    counts=(self.nudged, self.skipped, self.blocked))

    # ----- commands -----------------------------------------------------------------
    def start(self, now, wall):
        if self.state != STOPPED:
            return
        self.state = RUNNING
        self.nudged = self.skipped = self.blocked = 0
        self.start_time, self.start_wall = now, wall
        self.stop_reason = None
        self.hold_retries = 0
        self.blocked_in_a_row = 0
        self.fallback = False
        self._compute_end()
        next_in = self._new_wait(now, now)
        self._event(wall, "started", next_in=next_in, text=texts.started_text(self.settings))

    def stop(self, now, wall, reason="user"):
        if self.state != STOPPED:
            self._stop(now, wall, reason)

    def update_settings(self, settings, now):
        """New settings apply from the next wait or nudge; Stop after at once."""
        old = self.settings
        self.settings = settings
        if self.state != STOPPED and settings.stop_after_min != old.stop_after_min:
            self._compute_end()

    # ----- the clock ------------------------------------------------------------------
    def next_deadline(self):
        """When the service must call on_tick next (None: nothing scheduled)."""
        if self.state == STOPPED:
            return None
        deadline = self.due if self.state == RUNNING else self.next_poll
        if deadline is None:
            return self.end_time
        if self.end_time is not None:
            deadline = min(deadline, self.end_time)
        return deadline

    def on_tick(self, now, wall, idle_s, locked, held_keys=False, held_buttons=False):
        """Called at or after next_deadline() with fresh platform readings."""
        if self.state == STOPPED:
            return NONE
        expected = self.due if self.state == RUNNING else self.next_poll    # not the time limit: it can be moved
        if expected is not None and now - expected > SLEPT_GAP_S:
            self._event(wall, "slept", warn=self.state == RUNNING, seconds=now - expected)
        if self.end_time is not None and now >= self.end_time:
            self._stop(now, wall, "time_limit")
            return NONE
        if self.state == PAUSED:
            if self.next_poll is not None and now < self.next_poll:
                return NONE
            if locked:
                self.next_poll = now + LOCK_POLL_S
                return NONE
            self.state = RUNNING
            self.next_poll = None
            next_in = self._new_wait(now, now)
            self._event(wall, "resumed", next_in=next_in)
            return NONE
        if self.due is None or now < self.due:
            return NONE
        if locked:
            self.state = PAUSED
            self.due = None
            self.next_poll = now + LOCK_POLL_S
            self.hold_retries = 0
            self._event(wall, "paused")
            return NONE
        settings = self.settings
        if settings.only_when_away and idle_s is not None:
            gap = now - self.ref
            if idle_s + IDLE_SLACK_S < gap:
                wait = schedule.next_wait(self.rng, settings.interval_s, settings.variation_pct)
                if idle_s < wait - IDLE_SLACK_S:
                    self.skipped += 1
                    self.hold_retries = 0
                    self.ref = now - idle_s
                    self.wait = wait
                    self.due = self.ref + wait
                    self._event(wall, "skipped", next_in=self.due - now, reason="active")
                    return NONE
        held = held_keys if settings.action == "keys" else held_buttons
        if held:
            if self.hold_retries < HOLD_RETRIES:
                self.hold_retries += 1
                self.due = now + HOLD_RETRY_S
                return NONE
            self.hold_retries = 0
            self.skipped += 1
            next_in = self._new_wait(now, now)
            reason = "key_held" if settings.action == "keys" else "button_held"
            self._event(wall, "skipped", next_in=next_in, reason=reason)
            return NONE
        self.hold_retries = 0
        self.ref = now
        self.due = None
        return self._decide(scheduled=True)

    def _decide(self, scheduled):
        settings = self.settings
        if settings.action == "mouse":
            move = mousemove.pick_move(self.rng, settings.mouse_distance_px)
            return Decision("nudge", "mouse", move=move, back=settings.mouse_back, scheduled=scheduled)
        key = schedule.pick_key(self.rng, settings.keys)
        return Decision("nudge", "keys", key=key, scheduled=scheduled)

    def nudge_now(self, now):
        """'Test once': one nudge at once; while running it restarts the wait."""
        if self.state == PAUSED:
            return NONE
        running = self.state == RUNNING
        if running:
            self.ref = now
            self.due = None
        return self._decide(scheduled=running)

    def record(self, now, wall, decision, cause, idle_after, px=None, outcome=None):
        """Result of a nudge the service carried out. cause: None, or why it could not be sent."""
        reschedule = decision.scheduled and self.state == RUNNING
        next_in = None
        if reschedule:
            next_in = self._new_wait(self.ref, now)
        if cause is None and idle_after is not None and idle_after > BLOCKED_IDLE_S and outcome != "stopped_by_user":
            cause = texts.CAUSE_NO_EFFECT
        if cause is not None:
            self.blocked += 1
            event = self._event(wall, "blocked", warn=True, next_in=next_in, action=decision.action, cause=cause)
            self._count_blocked(wall)
            return event
        self.nudged += 1
        if decision.action == "mouse":
            event = self._event(wall, "moved", next_in=next_in, px=px, outcome=outcome)
        else:
            event = self._event(wall, "pressed", next_in=next_in, key=decision.key)
        self._count_worked(wall)
        return event

    # ----- fallback: nudges do not work, so the sleep request must -------------------
    def _option_asks(self):
        return self.settings.keep_system_awake or self.settings.keep_screen_on

    def _count_blocked(self, wall):
        if self.state == STOPPED:
            return                      # "Test once" while stopped changes nothing
        self.blocked_in_a_row += 1
        if self.blocked_in_a_row >= FALLBACK_AFTER and not self.fallback:
            self.fallback = True
            if not self._option_asks():
                self._event(wall, "fallback_on", warn=True)

    def _count_worked(self, wall):
        self.blocked_in_a_row = 0
        if self.fallback:
            self.fallback = False
            if not self._option_asks():
                self._event(wall, "fallback_off")

    def wanted_requests(self):
        """(ask Windows not to sleep, ask Windows to keep the screen on) for the present state.

        Both hold while running. While the computer is locked the screen may turn off, but the
        request not to sleep stays: blocked nudges can be the very reason why it locked itself.
        """
        if self.state == STOPPED:
            return False, False
        return self._option_asks() or self.fallback, self.settings.keep_screen_on and self.state == RUNNING

    def note_sleep_refused(self, wall):
        self._event(wall, "sleep_refused", warn=True)

    # ----- view -----------------------------------------------------------------------
    def snapshot(self, now):
        running = self.state == RUNNING
        ends_in = None
        ends_at_wall = None
        if self.state != STOPPED and self.end_time is not None:
            ends_in = max(0.0, self.end_time - now)
            ends_at_wall = self.start_wall + self.settings.stop_after_min * 60.0
        return {
            "state": self.state,
            "action": self.settings.action,
            "next_in_s": max(0.0, self.due - now) if running and self.due is not None else None,
            "wait_s": self.wait if running else None,
            "last_event": self.last_nudge_event,
            "nudged": self.nudged,
            "skipped": self.skipped,
            "blocked": self.blocked,
            "fallback": self.fallback and not self._option_asks(),
            "ends_in_s": ends_in,
            "ends_at_wall": ends_at_wall,
            "stop_reason": self.stop_reason,
            "events": list(self.events),
            "seq": self.seq,
        }
