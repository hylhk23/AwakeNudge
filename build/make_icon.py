"""Draw the Awake Nudge icon (build-time only; Pillow is not shipped).

A blue rounded square with a white screen outline and a chevron (the 'nudge').
Writes app/awakenudge/assets/awakenudge.ico (16-256 px), awakenudge.png (256 px) and the taskbar
badges status_running.ico, status_blocked.ico and status_paused.ico.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw

BLUE = (0, 95, 184, 255)      # #005FB8: white on it is 6.3:1
WHITE = (255, 255, 255, 255)
SIZES = (16, 24, 32, 48, 64, 256)


def draw(size):
    scale = 8
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, s - 1, s - 1), radius=int(s * 0.2), fill=BLUE)
    w = max(int(s * 0.075), scale)
    # screen
    d.rounded_rectangle((s * 0.17, s * 0.2, s * 0.83, s * 0.66), radius=int(s * 0.06), outline=WHITE, width=w)
    # stand
    d.line((s * 0.5, s * 0.66, s * 0.5, s * 0.8), fill=WHITE, width=w)
    d.line((s * 0.33, s * 0.8, s * 0.67, s * 0.8), fill=WHITE, width=w)
    # chevron
    d.line((s * 0.43, s * 0.32, s * 0.57, s * 0.43, s * 0.43, s * 0.54), fill=WHITE, width=w, joint="curve")
    return img.resize((size, size), Image.LANCZOS)


BADGE_SIZES = (16, 20, 24, 32, 48)
GREY = (60, 60, 60, 255)        # #3C3C3C: white on it is 11:1
RED = (164, 38, 44, 255)        # #A4262C: white on it is 7.3:1


def draw_badge(kind, size):
    """Taskbar status badges: the state is told by shape (play, triangle, pause), not colour alone."""
    scale = 8
    s = size * scale
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    ring = max(int(s * 0.08), scale)
    if kind == "blocked":
        tri = [(s * 0.5, s * 0.04), (s * 0.97, s * 0.93), (s * 0.03, s * 0.93)]
        d.polygon(tri, fill=WHITE)
        inner = [(s * 0.5, s * 0.04 + ring * 2.2), (s * 0.97 - ring * 1.9, s * 0.93 - ring),
                 (s * 0.03 + ring * 1.9, s * 0.93 - ring)]
        d.polygon(inner, fill=RED)
        w = max(int(s * 0.11), scale)
        d.rounded_rectangle((s * 0.5 - w / 2, s * 0.33, s * 0.5 + w / 2, s * 0.62), radius=w / 2, fill=WHITE)
        d.ellipse((s * 0.5 - w * 0.6, s * 0.69, s * 0.5 + w * 0.6, s * 0.69 + w * 1.2), fill=WHITE)
    else:
        d.ellipse((0, 0, s - 1, s - 1), fill=WHITE)
        d.ellipse((ring, ring, s - 1 - ring, s - 1 - ring), fill=BLUE if kind == "running" else GREY)
        if kind == "running":
            d.polygon([(s * 0.38, s * 0.28), (s * 0.74, s * 0.5), (s * 0.38, s * 0.72)], fill=WHITE)
        else:
            w = s * 0.12
            d.rectangle((s * 0.33, s * 0.3, s * 0.33 + w, s * 0.7), fill=WHITE)
            d.rectangle((s * 0.67 - w, s * 0.3, s * 0.67, s * 0.7), fill=WHITE)
    return img.resize((size, size), Image.LANCZOS)


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    big = draw(256)
    big.save(out / "awakenudge.png")
    images = [draw(n) for n in SIZES]
    images[-1].save(out / "awakenudge.ico", format="ICO", sizes=[(n, n) for n in SIZES],
                    append_images=images[:-1])
    for kind in ("running", "blocked", "paused"):
        badges = [draw_badge(kind, n) for n in BADGE_SIZES]
        badges[-1].save(out / ("status_%s.ico" % kind), format="ICO", sizes=[(n, n) for n in BADGE_SIZES],
                        append_images=badges[:-1])
    print("icons written to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "app/awakenudge/assets")
