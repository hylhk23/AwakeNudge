"""Shared test helpers: a simulated run of the service on a fake clock."""

import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))

from awakenudge.engine import settings as st  # noqa: E402
from awakenudge.platform.fake import FakeClock, FakePlatform  # noqa: E402
from awakenudge.service import Service  # noqa: E402


class RecordingPlatform(FakePlatform):
    """Records the idle time seen at each due-time check, with the runner state."""

    def __init__(self, clock, **kw):
        FakePlatform.__init__(self, clock, **kw)
        self.service = None
        self.due_checks = []

    def idle_seconds(self):
        idle = FakePlatform.idle_seconds(self)
        if self.service is not None:
            r = self.service.runner
            if r.due is not None and self.clock.now() >= r.due:
                self.due_checks.append((self.clock.now(), idle, r.state, self.locked))
        return idle


def make(settings=None, seed=1, platform_cls=RecordingPlatform, **pkw):
    clock = FakeClock()
    platform = platform_cls(clock, **pkw)
    service = Service(platform, settings or st.DEFAULTS, rng=random.Random(seed), clock=clock)
    if hasattr(platform, "service"):
        platform.service = service
    return clock, platform, service


def simulate(service, clock, platform, until, user_inputs=(), lock_periods=()):
    """Advance the fake clock to `until`, firing deadlines, user input and lock changes."""
    inputs = sorted(user_inputs)
    changes = sorted([(a, True) for a, b in lock_periods] + [(b, False) for a, b in lock_periods])
    guard = 0
    while True:
        guard += 1
        if guard > 200000:
            raise RuntimeError("simulation did not finish")
        deadline = service.process()
        candidates = [until]
        if deadline is not None:
            candidates.append(deadline)
        if inputs:
            candidates.append(inputs[0])
        if changes:
            candidates.append(changes[0][0])
        nxt = min(candidates)
        if nxt > clock.now():
            clock.t = nxt
        if inputs and inputs[0] <= clock.now():
            platform.user_input(inputs.pop(0))
            continue
        if changes and changes[0][0] <= clock.now():
            platform.locked = changes.pop(0)[1]
            continue
        if clock.now() >= until and (deadline is None or deadline > clock.now()):
            break
    return service.snapshot()


def kinds(snapshot):
    return [e["kind"] for e in snapshot["events"]]
