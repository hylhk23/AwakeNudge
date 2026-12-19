"""Mouse movement planning. Pure: rectangles and points are data.

Rectangles are Windows RECTs: (left, top, right, bottom) with right and bottom exclusive.
The virtual desktop is (x, y, width, height).
"""

import math

STEPS = 6
STEP_INTERVAL_S = 0.040
PAUSE_BEFORE_BACK_S = 0.150
EDGE_INSET = 2
USER_MOVE_TOLERANCE = 2


def pick_move(rng, max_px):
    """Random direction and distance r in [1, max_px]; returns (dx, dy).

    Because r >= 1, max(|cos|, |sin|) >= 0.707 makes at least one of dx, dy non-zero.
    """
    theta = rng.uniform(0.0, 2.0 * math.pi)
    r = rng.uniform(1.0, float(max_px))
    return int(round(r * math.cos(theta))), int(round(r * math.sin(theta)))


def _inside(value, low, high):
    return low <= value <= high


def plan_target(x, y, dx, dy, rect, inset=EDGE_INSET):
    """Target that stays on the screen `rect`, `inset` pixels inside its edges."""
    left, top, right, bottom = rect
    lo_x, hi_x = left + inset, right - 1 - inset
    lo_y, hi_y = top + inset, bottom - 1 - inset
    if hi_x < lo_x:
        lo_x = hi_x = (left + right - 1) // 2
    if hi_y < lo_y:
        lo_y = hi_y = (top + bottom - 1) // 2
    tx, ty = x + dx, y + dy
    if not _inside(tx, lo_x, hi_x):
        tx = x - dx
    if not _inside(ty, lo_y, hi_y):
        ty = y - dy
    return min(max(tx, lo_x), hi_x), min(max(ty, lo_y), hi_y)


def path_points(start, end, steps=STEPS):
    """Points 1..steps from start to end, evenly spaced; the last one is `end`."""
    sx, sy = start
    ex, ey = end
    return [(sx + int(round((ex - sx) * k / steps)), sy + int(round((ey - sy) * k / steps)))
            for k in range(1, steps + 1)]


def normalise(x, y, vdesk):
    """Pixel -> SendInput absolute coordinates on the virtual desktop, 0..65535."""
    vx, vy, vw, vh = vdesk
    nx = int(round((x - vx) * 65535.0 / max(vw - 1, 1)))
    ny = int(round((y - vy) * 65535.0 / max(vh - 1, 1)))
    return min(max(nx, 0), 65535), min(max(ny, 0), 65535)


def denormalise(nx, ny, vdesk):
    """Inverse of normalise, for tests."""
    vx, vy, vw, vh = vdesk
    return vx + int(round(nx * max(vw - 1, 1) / 65535.0)), vy + int(round(ny * max(vh - 1, 1) / 65535.0))


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def moved_px(start, target):
    """Whole pixels moved, as shown in events."""
    return int(round(distance(start, target)))


def mouse_hint(max_px, back):
    """The live note under the mouse settings."""
    span = "1 pixel" if max_px == 1 else "1–%d pixels" % max_px
    tail = "then back." if back else "and stays there."
    joiner = ", " if back else " "
    return "The pointer moves %s in a random direction%s%s" % (span, joiner, tail)
