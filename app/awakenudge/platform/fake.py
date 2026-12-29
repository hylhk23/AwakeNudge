"""Test double for the platform. Scripted idle time, pointer, screens and lock."""

from collections import namedtuple

Call = namedtuple("Call", "time name args")


class FakeClock(object):
    """Monotonic and wall time that only move when told to."""

    def __init__(self, start=1000.0, wall_start=1797415200.0):
        self.t = start
        self.wall0 = wall_start - start

    def now(self):
        return self.t

    def wall(self):
        return self.wall0 + self.t

    def sleep(self, seconds):
        self.t += max(0.0, seconds)


class FakePlatform(object):
    def __init__(self, clock, screens=((0, 0, 1920, 1080),), cursor=(960, 540)):
        self.clock = clock
        self.screens = [tuple(s) for s in screens]
        self.cursor = tuple(cursor)
        self.last_input = clock.now()
        self.locked = False
        self.modifiers_held = False
        self.buttons_held = False
        self.block_input = False        # SendInput reports success but input is dropped (UIPI)
        self.send_returns_zero = False  # SendInput returns 0
        self.fail_mouse_at_step = None  # step index (0-based) that returns 0
        self.user_moves_at_step = None  # pointer jumps before this step (0-based)
        self.user_jump = (40, 0)
        self.awake_requested = False
        self.screen_requested = False
        self.refuse_awake = False       # SetThreadExecutionState returns 0
        self.awake_thread = None
        self.calls = []
        self.single_instance = True
        self.moves_done = 0

    # ----- scripting helpers ------------------------------------------------------
    def user_input(self, at=None):
        self.last_input = self.clock.now() if at is None else at

    def _log(self, name, *args):
        self.calls.append(Call(self.clock.now(), name, args))

    # ----- platform interface -----------------------------------------------------
    def idle_seconds(self):
        return max(0.0, self.clock.now() - self.last_input)

    def is_locked(self):
        return self.locked

    def modifier_held(self):
        return self.modifiers_held

    def mouse_button_held(self):
        return self.buttons_held

    def press(self, vk, extended):
        self._log("press", vk, extended)
        if self.send_returns_zero:
            return False
        if not self.block_input:
            self.last_input = self.clock.now()
        return True

    def cursor_pos(self):
        return self.cursor

    def monitor_rect(self, point):
        x, y = point
        best, best_d = None, None
        for rect in self.screens:
            left, top, right, bottom = rect
            if left <= x < right and top <= y < bottom:
                return rect
            dx = max(left - x, 0, x - (right - 1))
            dy = max(top - y, 0, y - (bottom - 1))
            d = dx * dx + dy * dy
            if best is None or d < best_d:
                best, best_d = rect, d
        return best

    def virtual_desktop(self):
        left = min(s[0] for s in self.screens)
        top = min(s[1] for s in self.screens)
        right = max(s[2] for s in self.screens)
        bottom = max(s[3] for s in self.screens)
        return left, top, right - left, bottom - top

    def move_to(self, nx, ny):
        from ..engine import mousemove
        step = self.moves_done
        self.moves_done += 1
        self._log("move_to", nx, ny)
        if self.send_returns_zero or self.fail_mouse_at_step == step:
            return False
        if self.user_moves_at_step is not None and step + 1 == self.user_moves_at_step:
            x, y = mousemove.denormalise(nx, ny, self.virtual_desktop())
            self.cursor = (x + self.user_jump[0], y + self.user_jump[1])
            self.last_input = self.clock.now()
            return True
        self.cursor = mousemove.denormalise(nx, ny, self.virtual_desktop())
        if not self.block_input:
            self.last_input = self.clock.now()
        return True

    def set_cursor(self, x, y):
        self._log("set_cursor", x, y)
        self.cursor = (x, y)
        return True

    def request_awake(self, no_sleep, screen_on=False):
        import threading
        self._log("request_awake", no_sleep, screen_on)
        self.awake_thread = threading.get_ident()
        if self.refuse_awake:
            return False
        self.awake_requested, self.screen_requested = no_sleep, screen_on
        return True

    def acquire_single_instance(self):
        return self.single_instance

    def set_dpi_awareness(self):
        pass

    def set_app_id(self, app_id):
        pass

    def install_console_handler(self, callback):
        self.console_callback = callback

    def set_taskbar_badge(self, hwnd, icon_path, text):
        self._log("badge", icon_path.name if icon_path else None, text)
        self.badge = (icon_path.name if icon_path else None, text)
        return True

    def get_console_title(self):
        return getattr(self, "console_title", "Command Prompt")

    def set_console_title(self, text):
        self._log("console_title", text)
        self.console_title = text
