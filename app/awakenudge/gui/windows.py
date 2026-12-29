"""Secondary windows: About, Help, and the 'Stop and exit?' question."""

import tkinter as tk
import urllib.parse
import webbrowser
from tkinter import ttk

from ..version import APP_NAME, COPYRIGHT_YEAR, FEEDBACK_EMAIL, PUBLISHER, WEBSITE, __version__
from . import screens
from .widgets import COLORS

DISCLAIMER = (
    'Awake Nudge is provided free of charge and "as is", without warranty of any kind. It presses keys '
    "or moves the mouse pointer on your behalf; the window in front, or the one under the pointer, "
    "receives them. Neo Time Consulting is not liable, to the fullest extent the law allows, for any loss "
    "or damage arising from its use. Check your organisation's IT policy before using it on a work "
    "computer. Awake Nudge is not affiliated with or endorsed by Microsoft.")

PRIVACY = (
    "Awake Nudge collects no personal data and makes no network connections: no account, no advertising, "
    "no analytics. It never reads what you type; it asks Windows only for the time of the last keyboard "
    "or mouse input and, for the mouse action, where the pointer and the screens are. Settings are stored "
    "only on this computer in:")

LICENCE = "Copyright © %d %s. All rights reserved." % (COPYRIGHT_YEAR, PUBLISHER)
NOTICES = ("Python 3.13 (Python Software Foundation License) and Tcl/Tk 8.6 (Tcl/Tk licence). "
           "Full texts in THIRD-PARTY-NOTICES.txt.")

COMMAND_LINE = """Command line: run-cli.bat [options]

With no options it starts at once with the last saved settings. Ctrl+C stops it.

  --action keys|mouse      action for this run
  --keys LIST              keys, e.g. pgup,pgdn (pgup, pgdn, f15, shift)
  --distance PIXELS        mouse distance, up to (1–100)
  --back / --stay          move the pointer back, or leave it
  --interval SECONDS       interval (10–3600)
  --variation PERCENT      random variation (0–50)
  --when-away / --always   only nudge when you are away, or every wait
  --no-sleep / --allow-sleep  ask Windows not to sleep, or only when nudges are blocked
  --screen-on / --screen-off  keep the screen on, or let it turn off
  --stop-after MINUTES     stop after (0–1440, 0 = never)
  --save                   save these options as the new last settings, then run
  --show                   print the saved settings and the data folder
  --dry-run                decide and print, but send no input
  --version                print the version
  -h, --help               show the options

Examples:
  run-cli.bat
  run-cli.bat --action mouse --distance 20
  run-cli.bat --action keys --keys f15 --interval 120 --stop-after 60

Exit codes: 0 stopped normally, 1 unexpected error, 2 invalid options, 3 already running, 4 not supported."""


def _base_toplevel(parent, title):
    win = tk.Toplevel(parent)
    win.title(title)
    win.transient(parent)
    win.configure(bg=COLORS["bg"])
    win.resizable(False, False)
    win.bind("<Escape>", lambda e: win.destroy())
    return win


def _readonly_text(parent, width_chars, height_lines, font):
    text = tk.Text(parent, width=width_chars, height=height_lines, wrap="word", bg=COLORS["white"],
                   fg=COLORS["text"], relief="solid", bd=1, highlightthickness=0, padx=14, pady=12,
                   font=font, cursor="arrow")
    return text


def _place_over(win, parent):
    """Over the parent, inside the work area of the screen the parent is on, and never taller than it."""
    win.update_idletasks()
    w, h = win.winfo_reqwidth(), win.winfo_reqheight()
    x, y, height = screens.place_over(screens.outer_rect(parent), w, h, screens.work_areas(parent),
                                      keep_below=screens.TITLE + 8)
    win.geometry("+%d+%d" % (x, y) if height == h else "%dx%d+%d+%d" % (w, height, x, y))


def show_text_window(parent, title, body, font, copy_button=False, bold_font=None):
    win = _base_toplevel(parent, title)
    text = _readonly_text(win, 78, 30, font)
    text.insert("1.0", body)
    if bold_font is not None:      # headings: lines in capitals
        text.tag_configure("h", font=bold_font)
        for i, line in enumerate(body.split("\n"), start=1):
            if line.strip() and line == line.upper() and any(c.isalpha() for c in line):
                text.tag_add("h", "%d.0" % i, "%d.end" % i)
    text.configure(state="disabled")
    bar = ttk.Scrollbar(win, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=bar.set)
    text.grid(row=0, column=0, columnspan=2, padx=(12, 0), pady=(12, 0), sticky="nsew")
    bar.grid(row=0, column=2, sticky="ns", padx=(0, 12), pady=(12, 0))
    if copy_button:
        def copy():
            win.clipboard_clear()
            win.clipboard_append(body)
        ttk.Button(win, text="Copy", command=copy).grid(row=1, column=0, sticky="e", padx=(12, 4), pady=12)
    close = ttk.Button(win, text="Close", command=win.destroy, default="active")
    close.grid(row=1, column=1, columnspan=2, sticky="e", padx=12, pady=12)
    win.grid_columnconfigure(0, weight=1)
    win.grid_rowconfigure(0, weight=1)       # on a small screen the text gets shorter, not the buttons
    close.focus_set()
    win.bind("<Return>", lambda e: win.destroy())
    _place_over(win, parent)
    return win, text


def show_about(parent, data_folder, fonts):
    win = _base_toplevel(parent, "About " + APP_NAME)
    text = _readonly_text(win, 58, 34, fonts["normal"])
    text.tag_configure("title", font=fonts["title"])
    text.tag_configure("h", font=fonts["bold"], spacing1=10)
    text.tag_configure("muted", foreground=COLORS["note"])
    subject = "%s %s" % (APP_NAME, __version__)
    links = {
        "site": WEBSITE,
        "mail": "mailto:%s?subject=%s" % (FEEDBACK_EMAIL, urllib.parse.quote(subject)),
    }
    for name, url in links.items():
        tag = "link_" + name
        text.tag_configure(tag, foreground=COLORS["outline"], underline=True)
        text.tag_bind(tag, "<Button-1>", lambda e, u=url: webbrowser.open(u))
        text.tag_bind(tag, "<Enter>", lambda e: text.configure(cursor="hand2"))
        text.tag_bind(tag, "<Leave>", lambda e: text.configure(cursor="arrow"))
    site_label = WEBSITE.replace("https://", "")
    text.insert("end", APP_NAME + "\n", "title")
    text.insert("end", "Version %s\n%s\n\n" % (__version__, PUBLISHER))
    text.insert("end", "Website: ")
    text.insert("end", site_label, "link_site")
    text.insert("end", "\nComments and bug reports: ")
    text.insert("end", FEEDBACK_EMAIL, "link_mail")
    text.insert("end", "\nSupport this app: ")
    text.insert("end", site_label, "link_site")
    text.insert("end", "\n")
    text.insert("end", "Disclaimer\n", "h")
    text.insert("end", DISCLAIMER + "\n")
    text.insert("end", "Privacy\n", "h")
    text.insert("end", PRIVACY + "\n")
    text.insert("end", str(data_folder) + "\n", "muted")
    text.insert("end", "Licence\n", "h")
    text.insert("end", LICENCE + "\n")
    text.insert("end", "Third-party notices\n", "h")
    text.insert("end", NOTICES)
    text.configure(state="disabled")
    text.grid(row=0, column=0, padx=12, pady=(12, 0), sticky="nsew")
    win.grid_rowconfigure(0, weight=1)
    close = ttk.Button(win, text="Close", command=win.destroy, default="active")
    close.grid(row=1, column=0, sticky="e", padx=12, pady=12)
    close.focus_set()
    win.bind("<Return>", lambda e: win.destroy())
    _place_over(win, parent)
    return win, text


def ask_stop_and_exit(parent, fonts):
    """'Awake Nudge is running. Stop and exit?' with Stop and exit / Cancel."""
    win = _base_toplevel(parent, APP_NAME)
    result = {"stop": False}
    body = tk.Frame(win, bg=COLORS["white"])
    body.grid(row=0, column=0, sticky="nsew")
    icon = tk.Canvas(body, width=32, height=32, bg=COLORS["white"], highlightthickness=0)
    icon.create_oval(2, 2, 30, 30, fill=COLORS["outline"], outline=COLORS["outline"])
    icon.create_text(16, 16, text="?", fill=COLORS["white"], font=fonts["title"])
    icon.grid(row=0, column=0, padx=(16, 12), pady=16)
    tk.Label(body, text="Awake Nudge is running. Stop and exit?", bg=COLORS["white"],
             fg=COLORS["text"], font=fonts["normal"]).grid(row=0, column=1, padx=(0, 24), pady=16, sticky="w")
    bar = ttk.Frame(win, padding=(12, 10))
    bar.grid(row=1, column=0, sticky="ew")

    def choose(stop):
        result["stop"] = stop
        win.destroy()

    stop_btn = ttk.Button(bar, text="Stop and exit", command=lambda: choose(True), default="active")
    cancel_btn = ttk.Button(bar, text="Cancel", command=lambda: choose(False))
    bar.grid_columnconfigure(0, weight=1)
    stop_btn.grid(row=0, column=1, padx=(0, 8))
    cancel_btn.grid(row=0, column=2)
    win.bind("<Return>", lambda e: choose(True))
    win.bind("<Escape>", lambda e: choose(False))
    win.protocol("WM_DELETE_WINDOW", lambda: choose(False))
    stop_btn.focus_set()
    _place_over(win, parent)
    return win, result
