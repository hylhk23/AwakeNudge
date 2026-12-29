"""Help text (F1). Every control and setting in the window is described here; a test checks that."""

# Each settings field and the label it has in the window.
FIELD_LABELS = {
    "action": ("Press a key", "Move the mouse"),
    "keys": ("Page Up", "Page Down", "F15", "Shift"),
    "mouse_distance_px": ("Distance (pixels, up to)",),
    "mouse_back": ("Move the pointer back to where it was",),
    "interval_s": ("Interval (seconds)",),
    "variation_pct": ("Random variation (± %)",),
    "only_when_away": ("Only nudge when I'm away",),
    "keep_system_awake": ("Also ask Windows not to sleep",),
    "keep_screen_on": ("Keep the screen on",),
    "stop_after_min": ("Stop after (minutes, 0 = never)",),
    "start_on_open": ("Start when the window opens",),
    "window_x": None,   # saved window position: not a control
    "window_y": None,
}

HELP = """Awake Nudge – Help

Awake Nudge keeps your computer awake with a small "nudge" at random times: a key press or a short mouse movement. Windows counts each nudge as if you had used the keyboard or mouse, so the screen does not turn off, lock or go to sleep while nudges get through. Windows can block nudges, so by default Awake Nudge also asks Windows not to go to sleep. Neither stops someone from putting the computer to sleep with the power button, the lid or the Start menu.


ACTION

Press a key
  Each nudge presses one of the keys you tick under "Keys to press" (key down and key up). Choose this if mouse movement disturbs a program you use.

Move the mouse
  Each nudge moves the pointer a few pixels in a random direction, and by default back again. No key is sent, so the keyboard is never affected. Choose this if a key has a visible effect in the program you keep in front.

Test once
  Does one nudge straight away, with the action and settings you chose, and checks that Windows accepts it. The result shows under Status: "Nudged" goes up, or "Blocked" if Windows refused the input. Use it after changing settings, or on a new computer, to check that Awake Nudge works there. With "Press a key", the key goes to the Awake Nudge window itself (it is in front when you click), so it does not show what the key does in other programs. Keyboard: F6.


KEYS TO PRESS (with "Press a key")

One ticked key is chosen at random for each nudge. At least one key stays ticked.

Page Up
Page Down
  Move the page in the window in front, for example the selected cell in Excel or the slide in a running PowerPoint show. Ticked by default. Untick them if that matters to you.

F15
  A function key that most keyboards do not have, so most programs ignore it. A few programs may still react to it; if one does, use Shift or the mouse instead.

Shift
  Does nothing on its own in most programs. Awake Nudge never presses a key while you are holding Shift, Ctrl, Alt or the Windows key, so it cannot turn into a shortcut.


MOUSE MOVEMENT (with "Move the mouse")

Distance (pixels, up to)
  How far the pointer may move: 1 to 100 pixels, default 10. Each move picks a random distance from 1 pixel up to this value. A small distance is hardly visible; increase it only if a program needs a larger movement. The pointer always stays on its own screen.

Move the pointer back to where it was
  On (default): the pointer glides to the new spot and straight back, in well under a second. Off: it stays where it lands, and wanders slowly over time. Leave it on unless the return movement disturbs a program. If you move the mouse yourself during a nudge, Awake Nudge stops at once and leaves the pointer to you.


TIMING

Interval (seconds)
  The average time between nudges: 10 to 3600 seconds, default 60 (1 minute). The longest wait (interval plus the variation) must be shorter than the time after which Windows turns off the screen, locks or sleeps; otherwise those can still happen.

Random variation (± %)
  How much each wait may differ from the interval, at random: 0 to 50 %, default 30. With 60 seconds and 30 %, each wait is between 42 and 78 seconds. 0 makes every wait exactly the interval.


OPTIONS

Only nudge when I'm away
  On (default): no nudge while you are using the keyboard or mouse; the next wait starts from your last input, so the computer still never stays idle longer than one wait. Turn it off only if you want a nudge at every wait regardless.

Also ask Windows not to sleep
  On (default): Awake Nudge also asks Windows not to go to sleep while it runs, even while the computer is locked. This works without nudges, so the computer stays awake when they are blocked. It does not keep the screen on, and it does not stop the screen saver or an automatic lock. On a laptop it uses more battery: some laptops on battery go to sleep in spite of it, 5 minutes after their sleep time. Example: a long download or backup while the computer is locked with Windows+L.
  Off: Awake Nudge asks Windows only when it has to: after two blocked nudges in a row, until a nudge gets through again. Turn it off if you want the computer to go to sleep normally after you lock it.
  If you used an earlier version, your saved choice is kept, so check that this box is ticked.

Keep the screen on
  Off (default). On: Awake Nudge asks Windows to keep the screen on, and the computer awake, while it runs, even if nudges are blocked. While the computer is locked, the screen may turn off as usual. It does not stop the screen saver or an automatic lock; only nudges do that. It uses more power, so leave it off unless the screen must stay visible. Example: a dashboard or a recipe you look at without touching the computer.

Stop after (minutes, 0 = never)
  0 to 1440 minutes, default 0 (runs until you stop it). Set a limit if you want Awake Nudge to stop by itself, for example at the end of a meeting. While running, the status shows the stop time.

Start when the window opens
  Off (default). On: nudging starts as soon as you open Awake Nudge, without pressing Start. Turn it on if you open Awake Nudge only when you want it to run.


START / STOP

Start begins nudging with the settings shown; Stop ends it. Keyboard: F5. Settings changed while running apply from the next wait or nudge.


STATUS AND ACTIVITY

Status shows Running, Stopped, or Paused while the computer is locked, the time to the next nudge, the last nudge, and three counts since Start:
  Nudged – nudges that Windows accepted.
  Skipped – waits with no nudge because you were using the computer, or a key or mouse button was held down.
  Blocked – nudges that did not work. Activity says which of three things happened: "Windows refused it"; "it had no effect", when Windows took the input but its idle timer did not restart (a window running as administrator may be in front or under the pointer; Windows does not let other programs send it input); or "the pointer could not be read" (a permission prompt or another secure screen may be showing).
Sleep request shows whether Awake Nudge is asking Windows not to go to sleep:
  on – Windows accepted the request;
  on, and the screen stays on – "Keep the screen on" is ticked too;
  on, because nudges are blocked – the option is off, but two nudges in a row were blocked, so Awake Nudge asks until one gets through;
  off – not asking: stopped, or the option is off and nudges work;
  refused by Windows – the computer may go to sleep. Set Sleep to Never in Windows Settings > System > Power.
Activity lists the last 50 events with their times. It also says when the computer was asleep or suspended while Awake Nudge was running, and for about how long.


TASKBAR

While Awake Nudge runs, its taskbar button shows a small badge, so you can see the state when the window is minimised:
  play sign in a blue circle – running;
  warning triangle – running, but the last nudge was blocked;
  pause sign – paused while the computer is locked;
  no badge – stopped.
The window title says the same ("– Running"). The badge is not shown if the taskbar uses small icons; the title still is.


NUMBER BOXES

Click a number box before using the mouse wheel on it: the clicked box shows bold text and a blue outline, and only that box changes with the wheel. Clicking elsewhere removes the outline. The keyboard (typing, Up and Down arrows) works without clicking first. Values outside the allowed range are set to the nearest limit, with a short message.


KEYBOARD

F5 – Start or Stop        F6 – Test once        F1 – this Help
Ctrl+Q – Exit             Alt + underlined letter – go to that section or button
Tab moves through the controls; Space ticks a box; Up and Down change a number box.


MENUS

File: Start (F5), Test once (F6), Exit (Ctrl+Q).
Help: Help (F1), Command line (the options of run-cli.bat), About Awake Nudge (version, website, feedback address, disclaimer, privacy statement, licence).


COMMAND LINE

run-cli.bat starts nudging at once with the settings last saved in this window. See Help > Command line for the options.


SECURITY AND WORK COMPUTERS

Keeping a computer from locking while you are away lets anyone at your desk use it. Lock the computer with Windows+L when you leave it: Awake Nudge pauses while it is locked. Check your organisation's IT policy before using Awake Nudge on a work computer.


SETTINGS AND PRIVACY

Settings are saved at once, in data\\settings.json in the Awake Nudge folder (or in %LOCALAPPDATA%\\AwakeNudge if that folder cannot be written). Awake Nudge makes no network connections and collects no data. It never reads what you type: it asks Windows only when the keyboard or mouse was last used, whether a key or button is held, and, for the mouse action, where the pointer and the screens are.
"""
