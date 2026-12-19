"""Click-to-change fields for Tkinter.

The mouse wheel changes a number box only after it has been clicked, so scrolling over the
window never changes a value by accident. The clicked box is shown with bold text and a 2-pixel
outline (not by colour alone). Clicking anywhere else, or moving the keyboard focus away,
removes it. Keyboard behaviour is not touched. Read-only text such as the activity list is not
a field and scrolls itself.
"""

WHEEL_EVENTS = ("<MouseWheel>", "<Button-4>", "<Button-5>")


def wheel_direction(event):
    """+1 for wheel up, -1 for wheel down (Windows/macOS delta, X11 buttons 4/5)."""
    if getattr(event, "num", None) == 4:
        return 1
    if getattr(event, "num", None) == 5:
        return -1
    delta = getattr(event, "delta", 0) or 0
    return 1 if delta > 0 else -1 if delta < 0 else 0


class FieldGuard(object):
    def __init__(self, root):
        self.root = root
        self.fields = []
        self.armed = None
        root.bind_all("<Button-1>", self._on_click, add="+")

    def register(self, field):
        """field: an object with .widget, .enabled(), .set_armed(bool), .step(direction)."""
        self.fields.append(field)
        for sequence in WHEEL_EVENTS:
            field.widget.bind(sequence, lambda e, f=field: self._on_wheel(f, e))
        field.widget.bind("<FocusOut>", lambda e, f=field: self._on_focus_out(f), add="+")

    def _field_of(self, widget):
        for field in self.fields:
            w = widget
            while w is not None:
                if w is field.widget:
                    return field
                w = getattr(w, "master", None)
        return None

    def _on_click(self, event):
        field = self._field_of(event.widget) if hasattr(event.widget, "master") else None
        if field is not None and field.enabled():
            self.arm(field)
        else:
            self.disarm()

    def _on_focus_out(self, field):
        if self.armed is field:
            self.disarm()

    def _on_wheel(self, field, event):
        if self.armed is field and field.enabled():
            direction = wheel_direction(event)
            if direction:
                field.step(direction)
        return "break"   # never let the spinbox's own wheel binding run

    def arm(self, field):
        if self.armed is field:
            return
        self.disarm()
        self.armed = field
        field.set_armed(True)

    def disarm(self):
        if self.armed is not None:
            field, self.armed = self.armed, None
            field.set_armed(False)
