"""Main window."""

import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox, ttk

from .. import store
from ..engine import keys as keycat
from ..engine import mousemove, schedule, status
from ..engine import settings as st
from ..engine.texts import last_text, sleep_request_text
from ..version import APP_NAME, __version__
from . import helptext, screens, windows
from .fieldguard import FieldGuard
from .widgets import COLORS, NoteLine, NumberBox, Tooltip, warning_image

KEYS_NOTE = ("One ticked key is chosen at random each time. "
             "Page Up and Page Down move the page in the window in front.")
TIP_AWAY = "Skips a nudge if you used the keyboard or mouse since the last one."
TIP_SLEEP = ("Keeps the computer awake even when nudges are blocked or it is locked. "
             "Does not keep the screen on.")
TIP_SCREEN = "Keeps the screen on while Awake Nudge runs. While the computer is locked, the screen may turn off."
TEST_NOTE = ("Sends one key press or mouse move now, to check that Windows accepts it. "
             "The result shows under Status.")
BADGE_ICONS = {"running": "status_running.ico", "blocked": "status_blocked.ico", "paused": "status_paused.ico"}
REFRESH_MS = 250
SCREEN_CHECK_TICKS = 8       # every 2 s: is each window still on a connected screen?
NO_ACTIVITY = "No activity yet."


def clock_text(wall):
    return time.strftime("%H:%M:%S", time.localtime(wall))


def short_clock(wall):
    return time.strftime("%H:%M", time.localtime(wall))


class App(object):
    def __init__(self, root, platform, service, folder, loaded_messages=(), saver=store.save):
        self.root = root
        self.platform = platform
        self.service = service
        self.folder = folder
        self.saver = saver
        self.settings = service.settings
        self.closed = False
        self.seen_seq = 0
        self.activity_rows = 0
        self.error_reported = False
        self._pos_after = None
        self._ticks = 0

        self.base_title = "%s (%s)" % (APP_NAME, __version__)
        self.shown_title = self.base_title
        self.shown_badge = "none"
        root.title(self.base_title)
        root.resizable(False, False)
        self._setup_style()
        self.warn_img = warning_image(root, size=max(12, int(round(12 * self.scale))))
        self.guard = FieldGuard(root)
        self._build_menu()
        self._build_body()
        self._bind_keys()
        self._apply_action_state()
        root.protocol("WM_DELETE_WINDOW", self.request_close)
        root.bind("<Configure>", self._on_configure, add="+")
        self._restore_position()
        for message in loaded_messages:
            root.after(300, lambda m=message: messagebox.showwarning(APP_NAME, m, parent=root))
        if self.settings.start_on_open:
            self.service.start()
        self.root.after(REFRESH_MS, self._tick)

    # ----- look -------------------------------------------------------------------------
    def _setup_style(self):
        root = self.root
        self.style = ttk.Style(root)
        names = self.style.theme_names()
        if sys.platform == "win32" and "vista" in names:
            self.style.theme_use("vista")
        elif "clam" in names:
            self.style.theme_use("clam")
        try:
            self.scale = max(1.0, root.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            self.scale = 1.0
        base = tkfont.nametofont("TkDefaultFont")
        self.fonts = {
            "normal": base,
            "bold": base.copy(),
            "title": base.copy(),
        }
        self.fonts["bold"].configure(weight="bold")
        size = base.cget("size")
        self.fonts["title"].configure(weight="bold", size=int(round(size * 1.6)) if size else 15)
        bg = self.style.lookup("TFrame", "background") or COLORS["bg"]
        self.bg = self.style.lookup("TLabelframe", "background") or bg
        root.configure(bg=bg)
        self.style.configure("Disabled.TLabelframe.Label", foreground=COLORS["disabled"])
        self.style.configure("State.TLabel", font=self.fonts["bold"])
        self.style.configure("Warn.TLabel", foreground=COLORS["warn"])

    # ----- menus and keys ------------------------------------------------------------------
    def _build_menu(self):
        bar = tk.Menu(self.root)
        self.file_menu = tk.Menu(bar, tearoff=False)
        self.file_menu.add_command(label="Start", underline=0, accelerator="F5", command=self.toggle_run)
        self.file_menu.add_command(label="Test once", underline=0, accelerator="F6", command=self.nudge_now)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Exit", underline=1, accelerator="Ctrl+Q", command=self.request_close)
        help_menu = tk.Menu(bar, tearoff=False)
        help_menu.add_command(label="Help…", underline=0, accelerator="F1", command=self.show_help)
        help_menu.add_command(label="Command line…", underline=0, command=self.show_command_line)
        help_menu.add_separator()
        help_menu.add_command(label="About " + APP_NAME, underline=0, command=self.show_about)
        bar.add_cascade(label="File", underline=0, menu=self.file_menu)
        bar.add_cascade(label="Help", underline=0, menu=help_menu)
        self.root.configure(menu=bar)

    def _bind_keys(self):
        r = self.root
        r.bind("<F5>", lambda e: self.toggle_run())
        r.bind("<F6>", lambda e: self.nudge_now())
        r.bind("<F1>", lambda e: self.show_help())
        r.bind("<Control-q>", lambda e: self.request_close())
        r.bind("<Control-Q>", lambda e: self.request_close())
        targets = {
            "a": lambda: self.radio_keys,
            "k": lambda: self.key_checks["pgup"],
            "m": lambda: self.boxes["mouse_distance_px"].widget,
            "t": lambda: self.boxes["interval_s"].widget,
            "o": lambda: self.check_away,
        }
        for letter, getter in targets.items():
            r.bind("<Alt-%s>" % letter, lambda e, g=getter: self._focus(g()))
        r.bind("<Alt-s>", lambda e: (self.toggle_run(), "break")[1])
        r.bind("<Alt-e>", lambda e: (self.nudge_now(), "break")[1])

    def _focus(self, widget):
        try:
            if "disabled" not in widget.state():
                widget.focus_set()
        except tk.TclError:
            pass
        return "break"

    # ----- layout ------------------------------------------------------------------------
    def _frame(self, parent, title, underline):
        frame = ttk.LabelFrame(parent, text=title, underline=underline, padding=(10, 2, 10, 8))
        frame.grid_columnconfigure(0, weight=1)
        return frame

    def _build_body(self):
        s = self.settings
        body = ttk.Frame(self.root, padding=(12, 10, 12, 12))
        body.grid(row=0, column=0, sticky="nsew")
        col_w = int(round(356 * self.scale))
        self.wrap_px = col_w - int(round(34 * self.scale))
        body.grid_columnconfigure(0, weight=1, uniform="col", minsize=col_w)
        body.grid_columnconfigure(1, weight=1, uniform="col", minsize=col_w)
        left = ttk.Frame(body)
        right = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        left.grid_columnconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)
        self.boxes = {}

        # Action
        f = self._frame(left, "Action", 0)
        f.grid(row=0, column=0, sticky="ew")
        self.action_var = tk.StringVar(master=self.root, value=s.action)
        self.radio_keys = ttk.Radiobutton(f, text="Press a key", value="keys", variable=self.action_var,
                                          command=self._on_action)
        self.radio_mouse = ttk.Radiobutton(f, text="Move the mouse", value="mouse", variable=self.action_var,
                                           command=self._on_action)
        self.radio_keys.grid(row=0, column=0, sticky="w")
        self.radio_mouse.grid(row=0, column=1, sticky="w", padx=(24, 0))
        f.grid_columnconfigure(0, weight=0)
        f.grid_columnconfigure(1, weight=1)
        self.test_btn = ttk.Button(f, text="Test once", underline=1, width=11, command=self.nudge_now)
        self.test_btn.grid(row=1, column=0, sticky="nw", pady=(8, 0))
        self.test_note = ttk.Label(f, text=TEST_NOTE, foreground=COLORS["note"], justify="left",
                                   wraplength=self.wrap_px - int(round(104 * self.scale)))
        self.test_note.grid(row=1, column=1, sticky="w", padx=(10, 0), pady=(8, 0))

        # Keys
        f = self.keys_frame = self._frame(left, "Keys to press", 0)
        f.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        f.grid_columnconfigure(1, weight=1)
        self.key_vars, self.key_checks = {}, {}
        for i, key_id in enumerate(keycat.ORDER):
            var = tk.BooleanVar(master=self.root, value=key_id in s.keys)
            check = ttk.Checkbutton(f, text=keycat.label(key_id), variable=var,
                                    command=lambda k=key_id: self._on_key(k))
            check.grid(row=i // 2, column=i % 2, sticky="w", pady=1)
            self.key_vars[key_id], self.key_checks[key_id] = var, check
        self.keys_note = NoteLine(f, KEYS_NOTE, self.warn_img, self.root, self.wrap_px)
        self.keys_note.label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        # Mouse movement
        f = self.mouse_frame = self._frame(left, "Mouse movement", 0)
        f.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.distance_label = ttk.Label(f, text="Distance (pixels, up to)")
        self.distance_label.grid(row=0, column=0, sticky="w")
        self._number_box(f, "mouse_distance_px", 1, s.mouse_distance_px).container.grid(row=0, column=1, sticky="e")
        self.back_var = tk.BooleanVar(master=self.root, value=s.mouse_back)
        self.check_back = ttk.Checkbutton(f, text="Move the pointer back to where it was", variable=self.back_var,
                                          command=lambda: self._set("mouse_back", self.back_var.get()))
        self.check_back.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self.mouse_note = NoteLine(f, mousemove.mouse_hint(s.mouse_distance_px, s.mouse_back), self.warn_img, self.root, self.wrap_px)
        self.mouse_note.label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        # Timing
        f = self._frame(left, "Timing", 0)
        f.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Label(f, text="Interval (seconds)").grid(row=0, column=0, sticky="w")
        self._number_box(f, "interval_s", 5, s.interval_s).container.grid(row=0, column=1, sticky="e")
        ttk.Label(f, text="Random variation (± %)").grid(row=1, column=0, sticky="w", pady=(2, 0))
        self._number_box(f, "variation_pct", 5, s.variation_pct).container.grid(row=1, column=1, sticky="e", pady=(2, 0))
        self.timing_note = NoteLine(f, schedule.timing_hint(s.interval_s, s.variation_pct), self.warn_img, self.root, self.wrap_px)
        self.timing_note.label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        # Options
        f = self._frame(right, "Options", 0)
        f.grid(row=0, column=0, sticky="ew")
        self.away_var = tk.BooleanVar(master=self.root, value=s.only_when_away)
        self.check_away = ttk.Checkbutton(f, text="Only nudge when I'm away", variable=self.away_var,
                                          command=lambda: self._set("only_when_away", self.away_var.get()))
        self.check_away.grid(row=0, column=0, columnspan=2, sticky="w")
        Tooltip(self.check_away, TIP_AWAY)
        self.sleep_var = tk.BooleanVar(master=self.root, value=s.keep_system_awake)
        self.check_sleep = ttk.Checkbutton(f, text="Also ask Windows not to sleep", variable=self.sleep_var,
                                           command=lambda: self._set("keep_system_awake", self.sleep_var.get()))
        self.check_sleep.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))
        Tooltip(self.check_sleep, TIP_SLEEP)
        self.screen_var = tk.BooleanVar(master=self.root, value=s.keep_screen_on)
        self.check_screen = ttk.Checkbutton(f, text="Keep the screen on", variable=self.screen_var,
                                            command=lambda: self._set("keep_screen_on", self.screen_var.get()))
        self.check_screen.grid(row=2, column=0, columnspan=2, sticky="w", pady=(2, 0))
        Tooltip(self.check_screen, TIP_SCREEN)
        ttk.Label(f, text="Stop after (minutes, 0 = never)").grid(row=3, column=0, sticky="w", pady=(2, 0))
        self._number_box(f, "stop_after_min", 15, s.stop_after_min).container.grid(row=3, column=1, sticky="e", pady=(2, 0))
        self.open_var = tk.BooleanVar(master=self.root, value=s.start_on_open)
        self.check_open = ttk.Checkbutton(f, text="Start when the window opens", variable=self.open_var,
                                          command=lambda: self._set("start_on_open", self.open_var.get()))
        self.check_open.grid(row=4, column=0, columnspan=2, sticky="w", pady=(2, 0))

        # Buttons
        bar = ttk.Frame(right)
        bar.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.start_btn = ttk.Button(bar, text="Start", underline=0, width=12, command=self.toggle_run, default="active")
        self.start_btn.grid(row=0, column=0)

        # Status
        f = self._frame(right, "Status", -1)
        f.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.state_lbl = ttk.Label(f, text="Stopped", style="State.TLabel")
        self.next_lbl = ttk.Label(f, text="Next nudge in: —")
        self.last_lbl = ttk.Label(f, text="Last: —")
        counts = ttk.Frame(f)
        self.counts_lbl = ttk.Label(counts, text="Nudged 0 · Skipped 0 ·", padding=0)
        self.blocked_lbl = ttk.Label(counts, text="Blocked 0", padding=0)
        self.counts_lbl.grid(row=0, column=0)
        self.blocked_lbl.grid(row=0, column=1, padx=(self.fonts["normal"].measure(" "), 0))   # exactly one space
        self.sleep_lbl = ttk.Label(f, text="Sleep request: off")
        for row, w in enumerate((self.state_lbl, self.next_lbl, self.last_lbl, counts, self.sleep_lbl)):
            w.grid(row=row, column=0, sticky="w")

        # Activity
        f = self._frame(right, "Activity", -1)
        f.grid(row=3, column=0, sticky="nsew", pady=(8, 0))
        right.grid_rowconfigure(3, weight=1)
        f.grid_rowconfigure(0, weight=1)
        indent = self.fonts["normal"].measure("00:00:00") + int(round(12 * self.scale))
        self.activity = tk.Text(f, height=7, width=10, wrap="word", bg=COLORS["white"], fg=COLORS["text"],
                                relief="solid", bd=1, highlightthickness=0, padx=6, pady=4,
                                font=self.fonts["normal"], tabs=(indent,), cursor="arrow", takefocus=0)
        self.activity.tag_configure("row", lmargin1=0, lmargin2=indent)
        self.activity.tag_configure("warn", foreground=COLORS["warn"])
        self.activity.tag_configure("muted", foreground=COLORS["note"])
        self.activity.grid(row=0, column=0, sticky="nsew")
        self.activity.insert("end", NO_ACTIVITY, ("muted",))
        self.activity.configure(state="disabled")

    def _number_box(self, parent, field, step, value):
        lo, hi = st.INT_RANGES[field][:2]
        box = NumberBox(parent, field, lo, hi, step, value, self._on_number,
                        self.fonts["bold"], self.fonts["normal"], self.bg)
        self.boxes[field] = box
        self.guard.register(box)
        return box

    # ----- settings changes -------------------------------------------------------------
    def _set(self, field, value):
        try:
            new = st.update(self.settings, **{field: value})
        except st.SettingError as exc:
            self._activity_local(str(exc), warn=True)
            return False
        if new == self.settings:
            return True
        self.settings = new
        self.service.update_settings(new)
        self._save()
        self._refresh_hints()
        return True

    def _save(self):
        try:
            self.saver(self.folder, self.settings)
        except OSError as exc:
            self._activity_local("Settings could not be saved: %s" % (exc.strerror or exc), warn=True)

    def _on_action(self):
        self._set("action", self.action_var.get())
        self._apply_action_state()

    def _on_key(self, key_id):
        chosen = [k for k in keycat.ORDER if self.key_vars[k].get()]
        if not chosen:
            self.key_vars[key_id].set(True)
            self.keys_note.message("Tick at least one key.")
            return
        self._set("keys", chosen)

    def _on_number(self, field, value, clamped):
        if clamped:
            lo, hi, unit, label = st.INT_RANGES[field]
            text = "%s must be %d–%d %s; set to %d." % (label, lo, hi, unit, value)
            note = {"mouse_distance_px": self.mouse_note, "interval_s": self.timing_note,
                    "variation_pct": self.timing_note}.get(field)
            if note is not None:
                note.message(text)
            else:
                self._activity_local(text, warn=True)
        self._set(field, value)

    def _refresh_hints(self):
        s = self.settings
        self.timing_note.set_base(schedule.timing_hint(s.interval_s, s.variation_pct))
        self.mouse_note.set_base(mousemove.mouse_hint(s.mouse_distance_px, s.mouse_back))

    def _apply_action_state(self):
        keys_on = self.settings.action == "keys"
        for check in self.key_checks.values():
            check.state(["!disabled"] if keys_on else ["disabled"])
        self.keys_note.set_enabled(keys_on)
        self.keys_frame.configure(style="TLabelframe" if keys_on else "Disabled.TLabelframe")
        mouse_on = not keys_on
        self.boxes["mouse_distance_px"].set_enabled(mouse_on)
        self.check_back.state(["!disabled"] if mouse_on else ["disabled"])
        self.distance_label.configure(foreground="" if mouse_on else COLORS["disabled"])
        self.mouse_note.set_enabled(mouse_on)
        self.mouse_frame.configure(style="TLabelframe" if mouse_on else "Disabled.TLabelframe")
        if self.guard.armed is self.boxes["mouse_distance_px"] and not mouse_on:
            self.guard.disarm()

    # ----- run control ---------------------------------------------------------------------
    def toggle_run(self):
        if self.service.snapshot()["state"] == "stopped":
            self._commit_all()
            self.service.start()
        else:
            self.service.stop("user")
        return "break"

    def nudge_now(self):
        self.service.nudge_now()
        return "break"

    def _commit_all(self):
        for box in self.boxes.values():
            box.commit()

    # ----- refresh from the snapshot ------------------------------------------------------
    def _tick(self):
        if self.closed:
            return
        self.refresh()
        if self._ticks % SCREEN_CHECK_TICKS == 0:
            self.keep_windows_on_screen()
        self._ticks += 1
        self.root.after(REFRESH_MS, self._tick)

    def keep_windows_on_screen(self):
        """A display may have been unplugged: bring back any window that can no longer be reached."""
        if screens.keep_on_screen(self.root):
            self.root.geometry("")          # keep the new place, but let the window size itself again
        for child in self.root.winfo_children():
            if isinstance(child, tk.Toplevel) and not child.wm_overrideredirect():
                screens.keep_on_screen(child)

    def refresh(self):
        snap = self.service.snapshot()
        state = snap["state"]
        if state == "running":
            text = "Running"
            if snap["ends_at_wall"] is not None:
                text += " – stops at " + short_clock(snap["ends_at_wall"])
        elif state == "paused_locked":
            text = "Paused – the computer is locked"
        elif snap["stop_reason"] == "time_limit":
            text = "Stopped after %d minutes, as set" % self.settings.stop_after_min
        else:
            text = "Stopped"
        self.state_lbl.configure(text=text)
        nxt = snap["next_in_s"]
        self.next_lbl.configure(text="Next nudge in: " + (schedule.mm_ss(nxt) if nxt is not None else "—"))
        self.last_lbl.configure(text="Last: " + last_text(snap["last_event"], clock_text))
        self.counts_lbl.configure(text="Nudged %d · Skipped %d ·" % (snap["nudged"], snap["skipped"]))
        if snap["blocked"]:
            self.blocked_lbl.configure(text="Blocked %d" % snap["blocked"], image=self.warn_img,
                                       compound="left", style="Warn.TLabel")
        else:
            self.blocked_lbl.configure(text="Blocked 0", image="", compound="none", style="TLabel")
        refused = snap["sleep_request"] == "refused"
        self.sleep_lbl.configure(text=sleep_request_text(snap), image=self.warn_img if refused else "",
                                 compound="left" if refused else "none", style="Warn.TLabel" if refused else "TLabel")
        label = "Start" if state == "stopped" else "Stop"
        self.start_btn.configure(text=label)
        self.file_menu.entryconfigure(0, label=label)
        self._show_state_outside(snap)
        for event in snap["events"]:
            if event["seq"] > self.seen_seq:
                self._activity_add(clock_text(event["wall"]), event["text"], event["warn"])
                self.seen_seq = event["seq"]
        if snap["error"] and not self.error_reported:
            self.error_reported = True
            path = store.write_crash(self.folder, snap["error"])
            where = (" Details were saved in %s." % path) if path else ""
            messagebox.showerror(APP_NAME, "Awake Nudge stopped because of an unexpected error." + where,
                                 parent=self.root)
        return snap

    def _activity_local(self, text, warn=False):
        self._activity_add(clock_text(time.time()), text, warn)

    def _activity_add(self, stamp, text, warn):
        a = self.activity
        at_end = a.yview()[1] >= 0.999
        a.configure(state="normal")
        if self.activity_rows == 0:
            a.delete("1.0", "end")
        else:
            a.insert("end", "\n")
        tags = ("row", "warn") if warn else ("row",)
        a.insert("end", stamp + "\t", tags)
        if warn:
            a.image_create("end", image=self.warn_img, padx=2)
        a.insert("end", text, tags)
        self.activity_rows += 1
        while self.activity_rows > 50:
            a.delete("1.0", "2.0")
            self.activity_rows -= 1
        a.configure(state="disabled")
        if at_end:
            a.see("end")

    def activity_text(self):
        return self.activity.get("1.0", "end-1c")

    # ----- windows ------------------------------------------------------------------------
    def show_about(self):
        return windows.show_about(self.root, self.folder, self.fonts)

    def show_command_line(self):
        windows.show_text_window(self.root, "Command line", windows.COMMAND_LINE, self.fonts["normal"],
                                 copy_button=True)
        return "break"

    def show_help(self):
        windows.show_text_window(self.root, "Awake Nudge Help", helptext.HELP, self.fonts["normal"],
                                 bold_font=self.fonts["bold"])
        return "break"

    # ----- state shown outside the window (title, taskbar badge) ---------------------------
    def window_handle(self):
        try:
            return int(self.root.wm_frame(), 16)
        except (ValueError, tk.TclError):
            return None

    def _show_state_outside(self, snap):
        title = status.window_title(self.base_title, snap)
        if title != self.shown_title:
            self.root.title(title)
            self.shown_title = title
        badge = status.badge_for(snap)
        if badge != self.shown_badge:
            icon = BADGE_ICONS.get(badge)
            path = (store.package_root() / "app" / "awakenudge" / "assets" / icon) if icon else None
            hwnd = self.window_handle()
            if hwnd and self.platform.set_taskbar_badge(hwnd, path, status.description(snap)):
                self.shown_badge = badge

    # ----- position and closing -----------------------------------------------------------
    def _restore_position(self):
        s = self.settings
        self.root.update_idletasks()
        x, y = s.window_x, s.window_y
        w, h = self.root.winfo_reqwidth(), self.root.winfo_reqheight()
        areas = screens.work_areas(self.root)
        if x is not None and y is not None and screens.on_screens((x, y, w, h + screens.TITLE), areas):
            self.root.geometry("+%d+%d" % (x, y))
            return
        ax, ay, aw, ah = areas[0]
        self.root.geometry("+%d+%d" % (ax + max(0, (aw - w) // 2), ay + max(0, (ah - h) // 3)))

    def _on_configure(self, event):
        if event.widget is not self.root:
            return
        if self._pos_after is not None:
            self.root.after_cancel(self._pos_after)
        self._pos_after = self.root.after(1000, self._save_position)

    def _save_position(self):
        self._pos_after = None
        if self.closed:
            return
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if (x, y) != (self.settings.window_x, self.settings.window_y):
            self.settings = self.settings._replace(window_x=x, window_y=y)
            self.service.update_settings(self.settings)
            self._save()

    def request_close(self):
        if self.service.snapshot()["state"] != "stopped":
            win, result = windows.ask_stop_and_exit(self.root, self.fonts)
            win.grab_set()
            self.root.wait_window(win)
            if not result["stop"]:
                return "break"
        self.close()
        return "break"

    def close(self):
        if self.closed:
            return
        self._commit_all()
        if self._pos_after is not None:
            self.root.after_cancel(self._pos_after)
            self._save_position()
        self.closed = True
        self.service.close()
        self.root.destroy()


def run():
    """Start the window. Returns an exit code."""
    from ..platform import PlatformNotSupported, get_platform
    from ..service import Service
    from ..version import APP_USER_MODEL_ID

    try:
        platform = get_platform()
    except PlatformNotSupported as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_NAME, str(exc), parent=root)
        root.destroy()
        return 4
    platform.set_dpi_awareness()
    platform.set_app_id(APP_USER_MODEL_ID)
    root = tk.Tk()
    if not platform.acquire_single_instance():
        root.withdraw()
        messagebox.showinfo(APP_NAME, "Awake Nudge is already running (in another window or at the command line).",
                            parent=root)
        root.destroy()
        return 3
    folder, moved = store.data_folder()
    loaded = store.load(folder)
    messages = list(loaded.messages)
    if moved:
        messages.insert(0, store.MSG_MOVED % folder)
    icon = store.package_root() / "app" / "awakenudge" / "assets" / "awakenudge.ico"
    if sys.platform == "win32" and icon.exists():
        try:
            root.iconbitmap(default=str(icon))
        except tk.TclError:
            pass

    def report(exc_type, exc, tb):
        import traceback
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        path = store.write_crash(folder, text)
        where = (" Details were saved in %s." % path) if path else ""
        try:
            messagebox.showerror(APP_NAME, "Awake Nudge met an unexpected error." + where, parent=root)
        except tk.TclError:
            pass

    root.report_callback_exception = report
    service = Service(platform, loaded.settings)
    service.start_thread()
    App(root, platform, service, folder, messages)
    root.mainloop()
    service.close()
    return 0
