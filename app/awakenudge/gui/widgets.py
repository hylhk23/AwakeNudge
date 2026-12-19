"""Small Tkinter building blocks: drawn icons, number box, note line, tooltip."""

import math
import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg": "#F0F0F0",
    "white": "#FFFFFF",
    "text": "#000000",
    "note": "#595959",
    "disabled": "#6D6D6D",
    "warn": "#A4262C",
    "outline": "#005FB8",
    "border": "#7A7A7A",
}


def _seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = ((px - ax) * vx + (py - ay) * vy) / float(vx * vx + vy * vy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def warning_mask(size=12):
    """Pixels (x, y) of a triangle outline with an exclamation mark. Pure."""
    s = float(size)
    a, b, c = (s / 2.0, 0.6), (s - 0.6, s - 1.2), (0.6, s - 1.2)
    stroke = max(0.75, s / 14.0)
    pixels = set()
    for y in range(size):
        for x in range(size):
            px, py = x + 0.5, y + 0.5
            edge = min(_seg_dist(px, py, *a, *b), _seg_dist(px, py, *b, *c), _seg_dist(px, py, *c, *a))
            bar = abs(px - s / 2.0) <= stroke * 0.8 and s * 0.36 <= py <= s * 0.62
            dot = abs(px - s / 2.0) <= stroke * 0.8 and s * 0.70 <= py <= s * 0.80
            if edge <= stroke or bar or dot:
                pixels.add((x, y))
    return pixels


def warning_image(master, size=12, color=COLORS["warn"]):
    img = tk.PhotoImage(master=master, width=size, height=size)
    rows = []
    mask = warning_mask(size)
    for y in range(size):
        rows.append("{" + " ".join(color if (x, y) in mask else "#FFFFFF" for x in range(size)) + "}")
    img.put(" ".join(rows))
    for y in range(size):
        for x in range(size):
            if (x, y) not in mask:
                img.transparency_set(x, y, True)
    return img


class NumberBox(object):
    """A ttk.Spinbox inside a 2-pixel frame used as the click-to-change outline."""

    def __init__(self, parent, name, lo, hi, step, value, on_change, bold_font, normal_font, bg):
        self.name, self.lo, self.hi, self.step_size = name, lo, hi, step
        self.on_change = on_change
        self.bold_font, self.normal_font, self.bg = bold_font, normal_font, bg
        self.var = tk.StringVar(master=parent, value=str(value))
        self.last_valid = value
        self.container = tk.Frame(parent, bg=bg, padx=2, pady=2, highlightthickness=0, bd=0)
        self.widget = ttk.Spinbox(self.container, from_=lo, to=hi, increment=step, width=6, justify="right",
                                  textvariable=self.var, command=self._arrows, font=normal_font)
        self.widget.pack()
        self.widget.bind("<Return>", lambda e: self.commit())
        self.widget.bind("<FocusOut>", lambda e: self.commit(), add="+")
        self._enabled = True

    # field-guard interface
    def enabled(self):
        return self._enabled

    def set_armed(self, armed):
        self.container.configure(bg=COLORS["outline"] if armed else self.bg)
        self.widget.configure(font=self.bold_font if armed else self.normal_font)

    def step(self, direction):
        value = self.current() + direction * self.step_size
        self.set(min(max(value, self.lo), self.hi))
        self.on_change(self.name, self.last_valid, None)

    # value handling
    def current(self):
        try:
            return int(self.var.get().strip())
        except ValueError:
            return self.last_valid

    def set(self, value):
        self.last_valid = value
        self.var.set(str(value))

    def _arrows(self):
        self.commit()

    def commit(self):
        text = self.var.get().strip()
        try:
            value = int(text)
        except ValueError:
            self.var.set(str(self.last_valid))
            return
        message = None
        if value < self.lo or value > self.hi:
            value = self.lo if value < self.lo else self.hi
            message = True
        changed = value != self.last_valid
        self.set(value)
        if changed or message:
            self.on_change(self.name, value, message)

    def set_enabled(self, enabled):
        self._enabled = enabled
        self.widget.state(["!disabled"] if enabled else ["disabled"])


class NoteLine(object):
    """A wrapping note that can show a short warning for 6 s."""

    def __init__(self, parent, text, warn_image, root, wrap_px):
        self.root = root
        self.base = text
        self.warn_image = warn_image
        self.enabled = True
        self.after_id = None
        # A fixed wrap width: wrapping on <Configure> makes equal-width columns oscillate.
        self.label = ttk.Label(parent, text=text, foreground=COLORS["note"], justify="left", anchor="w",
                               wraplength=wrap_px)

    def set_base(self, text):
        self.base = text
        if self.after_id is None:
            self.label.configure(text=text)

    def set_enabled(self, enabled):
        self.enabled = enabled
        if self.after_id is None:
            self.label.configure(foreground=COLORS["note"] if enabled else COLORS["disabled"])

    def message(self, text, seconds=6.0):
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
        self.label.configure(text=text, foreground=COLORS["warn"], image=self.warn_image, compound="left")
        self.after_id = self.root.after(int(seconds * 1000), self.restore)

    def restore(self):
        self.after_id = None
        self.label.configure(text=self.base, image="", compound="none",
                             foreground=COLORS["note"] if self.enabled else COLORS["disabled"])


class Tooltip(object):
    def __init__(self, widget, text):
        self.widget, self.text = widget, text
        self.tip = None
        self.after_id = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event=None):
        self._cancel()
        self.after_id = self.widget.after(600, self._show)

    def _cancel(self):
        if self.after_id is not None:
            self.widget.after_cancel(self.after_id)
            self.after_id = None

    def _show(self):
        self.after_id = None
        x = self.widget.winfo_rootx() + 16
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry("+%d+%d" % (x, y))
        tk.Label(self.tip, text=self.text, bg="#FFFFFF", fg="#000000", relief="solid", bd=1,
                 padx=6, pady=3, wraplength=320, justify="left").pack()

    def _hide(self, _event=None):
        self._cancel()
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None
